import copy
import hashlib
import json
import math
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import PIL
from PIL import Image, ImageCms, ImageOps

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / 'skills/helix-luma'
SCRIPTS = SKILL / 'scripts'
FIXTURES = SKILL / 'examples/flagship/color'
sys.path.insert(0, str(SCRIPTS))
import effects
import luma
from flagship import color, common, registry

GRADE = 'flagship.color.grade'
SELECTIVE = 'flagship.color.selective'
OPERATION_IDS = (GRADE, SELECTIVE)
WEIGHTS = np.array([.2126, .7152, .0722], dtype=np.float64)


def scalar_lab(rgb):
    rgb = np.asarray(rgb, dtype=np.float64)
    l = np.dot(rgb, [0.4122214708, 0.5363325363, 0.0514459929])
    m = np.dot(rgb, [0.2119034982, 0.6806995451, 0.1073969566])
    s = np.dot(rgb, [0.0883024619, 0.2817188376, 0.6299787005])
    root = np.cbrt([l, m, s])
    return np.array([np.dot(root, [0.2104542553, 0.7936177850, -0.0040720468]),
                     np.dot(root, [1.9779984951, -2.4285922050, 0.4505937099]),
                     np.dot(root, [0.0259040371, 0.7827717662, -0.8086757660])])


def scalar_rgb(lab):
    lab = np.asarray(lab, dtype=np.float64)
    l, m, s = (lab[0] + .3963377774 * lab[1] + .2158037573 * lab[2],
               lab[0] - .1055613458 * lab[1] - .0638541728 * lab[2],
               lab[0] - .0894841775 * lab[1] - 1.2914855480 * lab[2])
    l, m, s = l ** 3, m ** 3, s ** 3
    return np.array([4.0767416621 * l - 3.3077115913 * m + .2309699292 * s,
                     -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s,
                     -.0041960863 * l - .7034186147 * m + 1.7076147010 * s])


def scalar_lch(lab):
    return np.array([lab[0], math.hypot(lab[1], lab[2]), math.atan2(lab[2], lab[1]) % (2 * math.pi)])


def scalar_lab_from_lch(lch):
    return np.array([lch[0], lch[1] * math.cos(lch[2]), lch[1] * math.sin(lch[2])])


def wrapped_weight(hue, center, width, feather):
    delta = abs(hue - center)
    distance = min(delta, 360 - delta)
    inner = width / 2
    if distance <= inner:
        return 1.0
    if feather == 0 or distance >= inner + feather:
        return 0.0
    return .5 + .5 * math.cos(math.pi * (distance - inner) / feather)


def reference_selective_pixel(pixel, selectors):
    lch = scalar_lch(scalar_lab(pixel[:3]))
    for selector in selectors:
        # Deliberately reconstruct LCh after each scalar Lab result.
        if selector is not selectors[0]:
            lch = scalar_lch(scalar_lab_from_lch(lch))
        weight = wrapped_weight(math.degrees(lch[2]), selector['center'],
                                selector.get('width', 30), selector.get('feather', 15))
        lch = np.array([np.clip(lch[0] + weight * selector.get('lightness', 0), 0, 1),
                        lch[1] * ((1 - weight) + weight * selector.get('saturation', 1)),
                        lch[2] + math.radians(weight * selector.get('hue_shift', 0))])
    lab = scalar_lab_from_lch(lch)
    requested = scalar_rgb(lab)
    if np.all((requested >= -1e-7) & (requested <= 1 + 1e-7)):
        rgb = requested
    else:
        chroma = lch[1]
        if chroma:
            unit = np.array([math.cos(lch[2]), math.sin(lch[2])])
        else:
            unit = np.zeros(2)
        low, high = 0.0, chroma
        for _ in range(10):
            middle = (low + high) / 2
            candidate = np.array([lch[0], middle * unit[0], middle * unit[1]])
            candidate_rgb = scalar_rgb(candidate)
            if np.all((candidate_rgb >= -1e-7) & (candidate_rgb <= 1 + 1e-7)):
                low = middle
            else:
                high = middle
        rgb = scalar_rgb([lch[0], low * unit[0], low * unit[1]])
    rgb = np.clip(rgb, 0, 1)
    if pixel[3] == 0:
        return pixel.copy()
    return np.array([*rgb, pixel[3]], dtype=np.float64)


def reference_grade_pixel(pixel, **changes):
    ev = changes.get('ev', 0)
    lift = changes.get('lift', [0, 0, 0])
    gamma = changes.get('gamma', [1, 1, 1])
    gain = changes.get('gain', [1, 1, 1])
    contrast = changes.get('contrast', 1)
    saturation = changes.get('saturation', 1)
    amount = changes.get('split_amount', 0)
    balance = changes.get('split_balance', 0)
    shadow = common.parse_color(changes.get('shadow_color', '#30405f')).astype(np.float64)
    highlight = common.parse_color(changes.get('highlight_color', '#f2d2a0')).astype(np.float64)
    shadow /= np.dot(shadow, WEIGHTS)
    highlight /= np.dot(highlight, WEIGHTS)
    if pixel[3] == 0:
        return pixel.copy()
    x = np.asarray(pixel[:3], dtype=np.float64) * 2 ** ev
    x = np.maximum(0, x * gain + lift) ** (1 / np.asarray(gamma))
    x = np.where(x == 0, 0, .18 * (x / .18) ** contrast)
    y = float(np.clip(np.dot(x, WEIGHTS) + balance, 0, 1))
    t = y * y * (3 - 2 * y)
    x *= 1 + amount * ((1 - t) * shadow + t * highlight - 1)
    y = np.dot(x, WEIGHTS)
    rgb = np.clip(y + saturation * (x - y), 0, 1)
    return np.array([*rgb, pixel[3]], dtype=np.float64)


class ColorOperationTest(unittest.TestCase):
    def setUp(self):
        self.data = np.array([
            [[0, 0, 0, 1], [.18, .18, .18, 1], [1, 1, 1, 1], [1, 0, 0, 1]],
            [[0, 1, 0, 1], [0, 0, 1, 1], [.65, .31, .19, 1], [.12, .52, .29, 1]],
            [[.2, .4, .6, .5], [.5, .5, .5, .25], [123 / 255, 45 / 255, 67 / 255, 0], [.9, .1, .8, 0]],
        ], dtype=np.float32)
        self.before = self.data.copy()

    def test_default_grade_is_bit_exact_before_image_arithmetic(self):
        variants = [{'op': GRADE}, {'op': GRADE, 'version': 1},
                    {'op': GRADE, 'ev': 0, 'lift': [0, 0, 0], 'gamma': [1, 1, 1],
                     'gain': [1, 1, 1], 'contrast': 1, 'saturation': 1,
                     'shadow_color': 'rgb(48,64,95)', 'highlight_color': '#f2d2a0',
                     'split_amount': 0, 'split_balance': 0}]
        for op in variants:
            with self.subTest(op=op):
                actual = effects.apply(self.data, op, Path('.'))
                self.assertIsNot(actual, self.data)
                np.testing.assert_array_equal(actual, self.data)
                self.assertEqual(actual.dtype, np.float32)
        np.testing.assert_array_equal(self.data, self.before)

    def test_independent_one_pixel_grade_formula_and_black_anchor(self):
        cases = [
            {'ev': .4, 'lift': [.01, -.02, .03], 'gamma': [.8, 1.1, 1.3],
             'gain': [1.2, .9, 1.05], 'contrast': 1.2, 'saturation': 1.3,
             'split_amount': .4, 'split_balance': -.1},
            {'ev': -1, 'contrast': 0, 'saturation': 0, 'split_amount': 1, 'split_balance': 1},
            {'lift': [-.25, .25, 0], 'gamma': [5, .2, 1], 'gain': [0, 4, 1],
             'contrast': 4, 'saturation': 4, 'split_amount': .8},
        ]
        for parameters in cases:
            expected = np.stack([reference_grade_pixel(pixel, **parameters) for pixel in self.data.reshape(-1, 4)]).reshape(self.data.shape)
            for protected in (False, True):
                self.data[self.data[..., 3] == 0] = self.before[self.before[..., 3] == 0]
                op = {'op': GRADE, **parameters}
                if protected:
                    op['mask'] = 'unused-mask'
                actual = effects.apply(self.data, op, Path('.'))
                np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
                np.testing.assert_array_equal(actual[..., 3], self.data[..., 3])
        black = self.data.copy()
        black[..., :3] = 0
        black[0, 0, :3] = 0
        actual = effects.apply(black, {'op': GRADE, 'shadow_color': '#000001', 'highlight_color': '#000001',
                                      'split_amount': 1}, Path('.'))
        np.testing.assert_array_equal(actual[black[..., 3] != 0, :3], 0)
        np.testing.assert_array_equal(self.data, self.before)

    def test_grade_validation_bounds_and_versions(self):
        limits = {'ev': (-8, 8), 'contrast': (0, 4), 'saturation': (0, 4),
                  'split_amount': (0, 1), 'split_balance': (-1, 1)}
        for key, (minimum, maximum) in limits.items():
            for value in (minimum - .01, maximum + .01, True, float('nan'), float('inf'), None, '0'):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    effects.apply(self.data, {'op': GRADE, key: value}, Path('.'))
            self.assertEqual(effects.apply(self.data, {'op': GRADE, key: minimum}, Path('.')).shape, self.data.shape)
            self.assertEqual(effects.apply(self.data, {'op': GRADE, key: maximum}, Path('.')).shape, self.data.shape)
        vector_limits = {'lift': (-.25, .25), 'gamma': (.2, 5), 'gain': (0, 4)}
        for key, (minimum, maximum) in vector_limits.items():
            for value in ([1, 1], [1, 1, 1, 1], '111', None, [True, 1, 1],
                          [float('nan'), 1, 1], [minimum - .01, 1, 1], [1, maximum + .01, 1]):
                with self.subTest(key=key, vector=value), self.assertRaises(ValueError):
                    effects.apply(self.data, {'op': GRADE, key: value}, Path('.'))
            self.assertEqual(effects.apply(self.data, {'op': GRADE, key: [maximum] * 3}, Path('.')).shape, self.data.shape)
            self.assertEqual(effects.apply(self.data, {'op': GRADE, key: [minimum] * 3}, Path('.')).shape, self.data.shape)
        for key in ('shadow_color', 'highlight_color'):
            for value in ('#000000', 'black', '', '#ffff', '#ff00', None, True, 12):
                with self.subTest(key=key, color=value), self.assertRaises(ValueError):
                    effects.apply(self.data, {'op': GRADE, key: value}, Path('.'))
        for version in (True, 1.0, 0, 2, '1'):
            with self.subTest(version=version), self.assertRaises(ValueError):
                effects.apply(self.data, {'op': GRADE, 'version': version}, Path('.'))

    def test_wrapped_weights_include_zero_width_and_hard_boundaries(self):
        selector = {'center': 5, 'width': 35, 'feather': 20}
        hues = np.array([359, 0, 1, 22.5, 32.5, 42.5, 180], dtype=np.float64)
        expected = np.array([wrapped_weight(hue, 5, 35, 20) for hue in hues])
        np.testing.assert_allclose(color._selector_weight(hues, selector), expected, rtol=0, atol=0)
        self.assertEqual(wrapped_weight(359, 5, 35, 20), 1)
        self.assertEqual(wrapped_weight(0, 5, 35, 20), 1)
        self.assertEqual(wrapped_weight(1, 5, 35, 20), 1)
        hard = dict(selector, feather=0)
        np.testing.assert_array_equal(color._selector_weight(np.array([22.5, 22.5001, 352.5]), hard), [1, 0, 1])
        full = dict(selector, width=360, feather=0)
        np.testing.assert_array_equal(color._selector_weight(hues, full), np.ones(len(hues)))

    def test_unselected_hues_roundtrip_within_pointwise_tolerance(self):
        selector = {'center': 5, 'width': 20, 'feather': 10,
                    'hue_shift': 75, 'saturation': 3, 'lightness': .2}
        initial = common.oklab_to_oklch(common.linear_srgb_to_oklab(self.data[..., :3]))
        weight = color._selector_weight(np.degrees(initial[..., 2]), selector)
        unselected = (weight == 0) & (self.data[..., 3] > 0)
        self.assertTrue(np.any(unselected))
        self.assertTrue(np.any(weight > 0))
        actual = effects.apply(self.data, {'op': SELECTIVE, 'selectors': [selector]}, Path('.'))
        # Conversion and fixed-ten-step gamut processing may round, but an
        # unselected hue cannot acquire the requested shift/lightness/chroma.
        np.testing.assert_allclose(actual[unselected, :3], self.data[unselected, :3], rtol=0, atol=2e-6)
        np.testing.assert_array_equal(actual[..., 3], self.data[..., 3])
        np.testing.assert_array_equal(actual[self.data[..., 3] == 0], self.data[self.data[..., 3] == 0])

    def test_independent_selective_formula_order_hidden_alpha_and_gamut(self):
        selectors = [
            {'center': 5, 'width': 160, 'feather': 30, 'hue_shift': 130, 'saturation': 3.8, 'lightness': .16},
            {'center': 180, 'width': 120, 'feather': 40, 'hue_shift': -75, 'saturation': .35, 'lightness': -.08},
        ]
        expected = np.stack([reference_selective_pixel(pixel, selectors) for pixel in self.data.reshape(-1, 4)]).reshape(self.data.shape)
        actual = effects.apply(self.data, {'op': SELECTIVE, 'selectors': selectors}, Path('.'))
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
        np.testing.assert_array_equal(actual[..., 3], self.data[..., 3])
        np.testing.assert_array_equal(actual[self.data[..., 3] == 0], self.data[self.data[..., 3] == 0])
        self.assertTrue(np.isfinite(actual).all())
        self.assertTrue(np.all((actual >= 0) & (actual <= 1)))
        # Swap order: an implementation reusing one initial LCh or combining
        # selectors commutatively cannot satisfy both independent results.
        reverse = list(reversed(selectors))
        reversed_expected = np.stack([reference_selective_pixel(pixel, reverse) for pixel in self.data.reshape(-1, 4)]).reshape(self.data.shape)
        reversed_actual = effects.apply(self.data, {'op': SELECTIVE, 'selectors': reverse}, Path('.'))
        np.testing.assert_allclose(reversed_actual, reversed_expected, rtol=0, atol=2e-6)
        self.assertGreater(float(np.abs(actual - reversed_actual).max()), 2e-5)
        np.testing.assert_array_equal(self.data, self.before)

    def test_selective_validation_and_tile_boundary_determinism(self):
        valid = {'center': 0}
        for selectors in (None, [], {}, 'center', [None], [{}], [valid] * 9):
            op = {'op': SELECTIVE}
            if selectors is not None:
                op['selectors'] = selectors
            with self.subTest(selectors=selectors), self.assertRaises(ValueError):
                effects.apply(self.data, op, Path('.'))
        fields = {'center': (0, 359.999), 'width': (.001, 360), 'feather': (0, 180),
                  'hue_shift': (-180, 180), 'saturation': (0, 4), 'lightness': (-.5, .5)}
        for key, (lower, upper) in fields.items():
            base = {'center': 0, 'feather': 0}
            if key == 'feather':
                base['width'] = 0.001
            for value in (True, float('nan'), float('inf'), None, '0'):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    effects.apply(self.data, {'op': SELECTIVE, 'selectors': [{**base, key: value}]}, Path('.'))
            if key == 'center':
                invalid = (-.01, 360, 361)
            elif key == 'width':
                invalid = (-1, 0, 361)
            elif key == 'feather':
                invalid = (-.01, 181)
            elif key == 'hue_shift':
                invalid = (-181, 181)
            elif key == 'saturation':
                invalid = (-.01, 4.01)
            else:
                invalid = (-.51, .51)
            for value in invalid:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    effects.apply(self.data, {'op': SELECTIVE, 'selectors': [{**base, key: value}]}, Path('.'))
        for selector in ({'center': 0, 'width': 2, 'feather': 180},
                         {'center': 0, 'width': 360, 'feather': .01},
                         {'center': 0, 'width': 181, 'feather': 90}):
            with self.subTest(selector=selector), self.assertRaises(ValueError):
                effects.apply(self.data, {'op': SELECTIVE, 'selectors': [selector]}, Path('.'))
        for selector in (valid, {'center': 359.999, 'width': 360, 'feather': 0, 'hue_shift': 180,
                                'saturation': 4, 'lightness': .5}):
            self.assertEqual(effects.apply(self.data, {'op': SELECTIVE, 'selectors': [selector]}, Path('.')).shape, self.data.shape)
        # Force the internal tile size through 2/3 rows without changing results.
        tiled = effects.apply(self.data, {'op': SELECTIVE, 'selectors': [valid]}, Path('.'))
        original_tile = color._ROW_TILE
        try:
            color._ROW_TILE = 2
            untiled = effects.apply(self.data, {'op': SELECTIVE, 'selectors': [valid]}, Path('.'))
        finally:
            color._ROW_TILE = original_tile
        np.testing.assert_array_equal(tiled, untiled)

    def test_numeric_overflow_and_array_types_raise_stable_value_errors(self):
        overflowing = 10**400
        cases = [({'op': GRADE, 'ev': overflowing}, 'invalid ev'),
                 ({'op': SELECTIVE, 'selectors': [{'center': overflowing}]},
                  'invalid selectors[0].center')]
        for op, message in cases:
            with self.subTest(op=op['op']), self.assertRaises(ValueError) as caught:
                effects.apply(self.data, op, Path('.'))
            self.assertEqual(str(caught.exception), message)
        # Color operations use the shared array validators downstream; malformed
        # source arrays must be rejected before NumPy type errors can escape.
        for dtype in (object, 'U1', bool):
            malformed = np.zeros((1, 1, 4), dtype=dtype)
            for op in ({'op': GRADE}, {'op': SELECTIVE, 'selectors': [{'center': 0}]}):
                with self.subTest(dtype=dtype, op=op['op']), self.assertRaises(ValueError):
                    effects.apply(malformed, op, Path('.'))
        np.testing.assert_array_equal(self.data, self.before)

    def test_wrong_shape_dtype_non_finite_and_unsupported_versions(self):
        for data in (None, np.zeros((2, 2, 3), np.float32), np.zeros((2, 2, 4), np.float64),
                     np.zeros((0, 2, 4), np.float32)):
            for name, op in ((GRADE, {}), (SELECTIVE, {'selectors': [{'center': 0}]})):
                with self.subTest(shape=getattr(data, 'shape', None), name=name), self.assertRaises(ValueError):
                    effects.apply(data, {'op': name, **op}, Path('.'))
        for name, op in ((GRADE, {}), (SELECTIVE, {'selectors': [{'center': 0}]})):
            bad = self.data.copy(); bad[0, 0, 0] = float('nan')
            with self.subTest(name=name, bad='nan'), self.assertRaises(ValueError):
                effects.apply(bad, {'op': name, **op}, Path('.'))
            for version in (False, 1.0, 2):
                with self.subTest(name=name, version=version), self.assertRaises(ValueError):
                    effects.apply(self.data, {'op': name, 'version': version, **op}, Path('.'))

    def test_zero_and_partial_masks_match_existing_compositor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rgba = np.rint(np.concatenate((luma.encoded(self.data[..., :3]), self.data[..., 3:4]), axis=-1) * 255).astype(np.uint8)
            Image.fromarray(rgba, 'RGBA').save(root / 'source.png')
            mask = np.zeros(self.data.shape[:2], dtype=np.uint8)
            mask[:, 2:] = 128
            mask[0, 2] = 255
            Image.fromarray(mask, 'L').save(root / 'mask.png')
            operations = [
                {'op': GRADE, 'ev': .2, 'contrast': 1.3, 'split_amount': .4, 'mask': 'mask.png'},
                {'op': SELECTIVE, 'selectors': [{'center': 5, 'width': 180, 'feather': 30,
                                                'hue_shift': 120, 'saturation': 2.2}], 'mask': 'mask.png'},
            ]
            for op in operations:
                spec = {'version': 1, 'size': [4, 3],
                        'layers': [{'type': 'image', 'path': 'source.png', 'operations': [op]}]}
                actual, events = luma.render(spec, root, 'gpu')
                source = luma.load(root / 'source.png')
                coverage = luma.coverage('mask.png', root, [4, 3])
                changed = effects.apply(source, {key: value for key, value in op.items() if key != 'mask'}, root)
                expected = luma.straight(luma.premultiply(changed) * coverage[..., None] +
                                         luma.premultiply(source) * (1 - coverage[..., None]))
                expected[coverage == 0] = source[coverage == 0]
                np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
                np.testing.assert_array_equal(actual[coverage == 0], source[coverage == 0])
                self.assertEqual(events[0]['backend'], 'cpu')
                self.assertEqual(events[0]['reason'], 'unsupported GPU operation or format')
                self.assertEqual(events[0]['algorithm_version'], 1)


class RegistryColorTest(unittest.TestCase):
    def test_color_records_discover_with_full_contracts(self):
        records = registry.records()
        for name in OPERATION_IDS:
            record = records[name]
            self.assertEqual(record['schema_version'], 1)
            self.assertEqual(record['algorithm_version'], 1)
            self.assertEqual(record['family'], 'color')
            self.assertEqual(record['module'], 'color.py')
            self.assertEqual(record['alpha_behavior'], 'preserve')
            self.assertEqual(record['determinism'], 'none')
            self.assertEqual(record['cpu_tolerance'], {'rtol': 0, 'atol': .000002, 'png_code_max': 1})
            self.assertEqual(record['dependencies'], list(registry.DEPENDENCIES))
            self.assertTrue(record['visual_review_required'])
            for field in ('working_color_space', 'edge_behavior', 'limits'):
                self.assertTrue(record[field].strip())
        self.assertEqual(records[GRADE]['parameters']['gamma']['length'], 3)
        selectors = records[SELECTIVE]['parameters']['selectors']
        self.assertEqual((selectors['min_items'], selectors['max_items']), (1, 8))
        self.assertIn('width + 2*feather <= 360', selectors['constraint'])


class FixtureNumericTest(unittest.TestCase):
    def test_col01_neutral_monotonic_alpha_checker_and_manifest(self):
        root = FIXTURES / 'COL-01'
        original = luma.load(root / 'input.png')
        previous = luma.load(root / 'previous.png')
        result = luma.load(root / 'output.png')
        self.assertEqual(result.shape, (96, 192, 4))
        np.testing.assert_array_equal(result[..., 3], original[..., 3])
        np.testing.assert_array_equal(result[original[..., 3] == 0], original[original[..., 3] == 0])
        # Both grade stages use the same exact-zero checker mask.
        checker = np.zeros(original.shape[:2], dtype=bool)
        checker[62:92, 8:56] = True
        np.testing.assert_array_equal(previous[checker], original[checker])
        np.testing.assert_array_equal(result[checker], original[checker])
        ramp = common.luminance(previous[10, :, :3]).reshape(16, 12).mean(axis=1)
        graded = common.luminance(result[10, :, :3]).reshape(16, 12).mean(axis=1)
        self.assertTrue(np.all(np.diff(ramp) > 0))
        self.assertTrue(np.all(np.diff(graded) > 0))
        neutral = original[10, ::12, :4].copy()
        neutral = np.repeat(neutral[:, None, :], 12, axis=1)
        reference = effects.apply(neutral, {'op': GRADE, 'lift': [.008, .006, .012],
                                           'contrast': 1.15, 'split_amount': 0}, root)
        gray = common.luminance(reference[..., :3])
        self.assertTrue(np.all(np.diff(gray.reshape(16, 12).mean(axis=1)) >= -2e-6))
        manifest = json.loads((root / 'manifest.json').read_text())
        self.assertEqual(manifest['expected']['size'], [192, 96])
        self.assertEqual(manifest['seed'], 201)
        self.assertEqual(manifest['input_sha256'], hashlib.sha256((root / 'input.png').read_bytes()).hexdigest())

    def test_col02_wrap_unselected_badge_skin_and_alternative(self):
        root = FIXTURES / 'COL-02'
        previous = luma.load(root / 'previous.png')
        result = luma.load(root / 'output.png')
        alternative = luma.load(root / 'alternative.png')
        self.assertEqual(result.shape, (128, 256, 4))
        np.testing.assert_array_equal(result[..., 3], previous[..., 3])
        badge = np.zeros(previous.shape[:2], dtype=bool)
        badge[82:122, 202:248] = True
        np.testing.assert_array_equal(result[badge], previous[badge])
        # The fixture's ordered selectors agree with the independent scalar
        # reference in its green/cyan material region.
        op = json.loads((root / 'recipe.json').read_text())['layers'][0]['operations'][0]
        source = luma.load(root / 'input.png')
        expected = np.stack([reference_selective_pixel(pixel, op['selectors']) for pixel in source.reshape(-1, 4)]).reshape(source.shape)
        actual_float = effects.apply(source, op, root)
        # The compositor mask is applied only by luma.render, so compare direct
        # unmasked color here and exact protected output through the fixture.
        np.testing.assert_allclose(actual_float[..., 3], source[..., 3], rtol=0, atol=0)
        controls = (slice(80, 222), slice(24, 76))
        np.testing.assert_allclose(actual_float[:48, 100:150], expected[:48, 100:150], rtol=0, atol=2e-6)
        np.testing.assert_array_equal(result[badge], previous[badge])
        skin = result[96:108, 100:130, :3]
        self.assertGreater(float(common.luminance(skin[..., :3]).std()), .002)
        self.assertGreater(float(skin[..., 0].mean()), float(skin[..., 2].mean()))
        self.assertTrue(np.any(np.abs(alternative[..., :3] - result[..., :3]) > .02))
        manifest = json.loads((root / 'manifest.json').read_text())
        self.assertEqual(manifest['alternatives'][0]['previous'], manifest['previous'])
        self.assertNotEqual(manifest['alternatives'][0]['output'], manifest['output'])
        self.assertEqual(manifest['alternatives'][0]['expected']['sha256'], hashlib.sha256((root / 'alternative.png').read_bytes()).hexdigest())
        self.assertFalse(np.allclose(result[controls], previous[controls]))

    def test_col03_orientation_littlecms_alpha_mask_previous_and_sources(self):
        root = FIXTURES / 'COL-03'
        with Image.open(root / 'product.jpg') as source:
            self.assertEqual(source.size, (96, 144))
            self.assertEqual(source.getexif().get(274), 6)
            self.assertTrue(source.info.get('icc_profile'))
            oriented = ImageOps.exif_transpose(source)
            self.assertEqual(oriented.size, (144, 96))
            profile = ImageCms.ImageCmsProfile(__import__('io').BytesIO(source.info['icc_profile']))
            expected_rgb = ImageCms.profileToProfile(oriented, profile,
                ImageCms.ImageCmsProfile(__import__('io').BytesIO(luma.SRGB)), outputMode='RGB')
            imported = luma.load(root / 'product.jpg')
            actual_rgb = luma.png_image(imported).convert('RGB')
            np.testing.assert_array_equal(np.asarray(actual_rgb), np.asarray(expected_rgb))
        cutout = luma.load(root / 'cutout.png')
        self.assertTrue(np.any(cutout[..., 3] == 0))
        op = json.loads((root / 'recipe.json').read_text())['layers'][1]['operations'][1]
        selective_op = {key: value for key, value in op.items() if key != 'mask'}
        changed = effects.apply(cutout, selective_op, root)
        np.testing.assert_array_equal(changed[..., 3], cutout[..., 3])
        np.testing.assert_array_equal(changed[cutout[..., 3] == 0], cutout[cutout[..., 3] == 0])
        previous = luma.load(root / 'previous.png')
        result = luma.load(root / 'output.png')
        mask = luma.coverage(op['mask'], root, [144, 96])
        # The graded previous stage and selective current stage differ only
        # through the same mask. At exact zero the complete composite is exact.
        np.testing.assert_array_equal(result[mask == 0], previous[mask == 0])
        for filename in ('previous.png', 'output.png', 'edited.png'):
            with Image.open(root / filename) as image:
                self.assertEqual(image.size, (144, 96))
                self.assertEqual(image.info.get('icc_profile'), luma.SRGB)
        manifest = json.loads((root / 'manifest.json').read_text())
        for filename, digest in manifest['source_sha256'].items():
            self.assertEqual(hashlib.sha256((root / filename).read_bytes()).hexdigest(), digest)

    def test_manifest_provenance_review_and_native_evidence(self):
        generator_hash = hashlib.sha256((FIXTURES / 'generate.py').read_bytes()).hexdigest()
        self.assertEqual(sorted(path.name for path in FIXTURES.iterdir() if path.is_dir()), ['COL-01', 'COL-02', 'COL-03'])
        for fixture_id in ('COL-01', 'COL-02', 'COL-03'):
            root = FIXTURES / fixture_id
            manifest = json.loads((root / 'manifest.json').read_text())
            self.assertEqual(manifest['schema_version'], 1)
            self.assertEqual(manifest['origin']['kind'], 'original-procedural')
            self.assertEqual(manifest['license_permission']['spdx'], 'CC0-1.0')
            self.assertIn('CC0', (FIXTURES / 'generate.py').read_text().split('\n', 8)[1])
            self.assertTrue(manifest['attribution'])
            self.assertEqual(manifest['generator']['sha256'], generator_hash)
            self.assertEqual(manifest['generator']['algorithm_version'], 1)
            self.assertEqual(manifest['seed'], {'COL-01': 201, 'COL-02': 202, 'COL-03': 203}[fixture_id])
            self.assertEqual(manifest['expected']['sha256'], hashlib.sha256((root / 'output.png').read_bytes()).hexdigest())
            branches = [manifest, *manifest['alternatives']]
            for branch in branches:
                for key in ('input', 'previous', 'recipe', 'output'):
                    self.assertTrue((root / branch[key]).is_file(), (fixture_id, branch.get('id'), key))
                self.assertNotEqual(branch['previous'], branch['output'])
                if branch is not manifest:
                    self.assertEqual(branch['previous'], manifest['previous'])
                self.assertEqual(branch['review']['status'], 'reviewed-local')
                self.assertIsNotNone(branch['review']['reviewer'])
                self.assertIsNotNone(branch['review']['date'])
                self.assertTrue(branch['review']['notes'])
                self.assertNotIn('independent QA', branch['review']['reviewer'])
            self.assertEqual(manifest['review']['status'], 'reviewed-local')
            for evidence in manifest['evidence']['native_crops']:
                self.assertTrue((root / evidence).is_file())
                self.assertIn(evidence, manifest['evidence']['crop_boxes_native'])
            self.assertTrue((root / manifest['evidence']['contact_sheet']).is_file())
            self.assertTrue((root / manifest['evidence']['mask_overlay']).is_file())
            with Image.open(root / manifest['evidence']['contact_sheet']) as sheet:
                self.assertGreater(sheet.width, manifest['expected']['size'][0])


class InstalledFixtureTest(unittest.TestCase):
    def render(self, script, recipe, output, backend='cpu'):
        return subprocess.run([sys.executable, '-B', str(script), 'render', str(recipe), str(output),
                               '--backend', backend], text=True, capture_output=True)

    def test_render_edit_previous_alternative_repeat_invalid_no_overwrite_and_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            installed = scratch / 'installed/helix-luma'
            shutil.copytree(SKILL, installed)
            script = installed / 'scripts/luma.py'
            for fixture_id in ('COL-01', 'COL-02', 'COL-03'):
                with self.subTest(fixture=fixture_id):
                    fixture = installed / 'examples/flagship/color' / fixture_id
                    manifest = json.loads((fixture / 'manifest.json').read_text())
                    source_paths = [fixture / filename for filename in manifest['source_sha256']]
                    source_hashes = {path: hashlib.sha256(path.read_bytes()).digest() for path in source_paths}
                    for branch in [manifest, *manifest['alternatives']]:
                        recipe = fixture / branch['recipe']
                        first = scratch / f"{branch['id']}-first.png"
                        second = scratch / f"{branch['id']}-repeat.png"
                        completed = self.render(script, recipe, first)
                        self.assertEqual(completed.returncode, 0, completed.stderr)
                        repeat = self.render(script, recipe, second)
                        self.assertEqual(repeat.returncode, 0, repeat.stderr)
                        self.assertEqual(first.read_bytes(), second.read_bytes())
                        self.assertEqual(first.read_bytes(), (fixture / branch['output']).read_bytes())
                        self.assertEqual(hashlib.sha256(first.read_bytes()).hexdigest(), branch['expected']['sha256'])
                        gpu = scratch / f"{branch['id']}-gpu.png"
                        requested = self.render(script, recipe, gpu, backend='gpu')
                        self.assertEqual(requested.returncode, 0, requested.stderr)
                        self.assertEqual(gpu.read_bytes(), first.read_bytes())
                        flagship_events = [event for event in json.loads(requested.stdout)['events']
                                           if event.get('op', '').startswith('flagship.')]
                        self.assertTrue(flagship_events)
                        for event in flagship_events:
                            self.assertEqual(event['backend'], 'cpu')
                            self.assertEqual(event['reason'], 'unsupported GPU operation or format')
                            self.assertEqual(event['algorithm_version'], 1)
                        previous = scratch / f"{branch['id']}-previous.png"
                        previous_recipe = fixture / branch['previous'].replace('.png', '-recipe.json')
                        previous_result = self.render(script, previous_recipe, previous)
                        self.assertEqual(previous_result.returncode, 0, previous_result.stderr)
                        self.assertEqual(previous.read_bytes(), (fixture / branch['previous']).read_bytes())
                        original_bytes = first.read_bytes()
                        refused = self.render(script, recipe, first)
                        self.assertEqual(refused.returncode, 2)
                        self.assertEqual(first.read_bytes(), original_bytes)
                        invalid_spec = json.loads(recipe.read_text())
                        flagged = False
                        for layer in invalid_spec['layers']:
                            for operation in layer.get('operations', []):
                                if operation.get('op', '').startswith('flagship.'):
                                    operation['version'] = 2
                                    flagged = True
                                    break
                            if flagged:
                                break
                        self.assertTrue(flagged)
                        invalid_path = fixture / f"{branch['id']}-invalid.json"
                        invalid_path.write_text(json.dumps(invalid_spec))
                        invalid_output = scratch / f"{branch['id']}-invalid.png"
                        rejected = self.render(script, invalid_path, invalid_output)
                        self.assertEqual(rejected.returncode, 2)
                        self.assertFalse(invalid_output.exists())
                        self.assertEqual(source_hashes, {path: hashlib.sha256(path.read_bytes()).digest() for path in source_paths})
                    edit = scratch / f'{fixture_id}-edited.png'
                    edited = self.render(script, fixture / 'edit-recipe.json', edit)
                    self.assertEqual(edited.returncode, 0, edited.stderr)
                    self.assertEqual(edit.read_bytes(), (fixture / 'edited.png').read_bytes())
                    self.assertNotEqual(edit.read_bytes(), (fixture / 'output.png').read_bytes())

    def test_invalid_parameters_and_all_failure_outputs_are_absent(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            installed = scratch / 'installed/helix-luma'
            shutil.copytree(SKILL, installed)
            script = installed / 'scripts/luma.py'
            cases = [
                {'op': GRADE, 'lift': [0, 0]},
                {'op': GRADE, 'ev': float('nan')},
                {'op': GRADE, 'contrast': True},
                {'op': SELECTIVE, 'selectors': [{'center': 0, 'width': 0}]},
                {'op': SELECTIVE, 'selectors': [{'center': 0, 'width': 2, 'feather': 180}]},
                {'op': SELECTIVE, 'selectors': [{'center': 360}]},
                {'op': SELECTIVE, 'selectors': [{'center': 0, 'saturation': False}]},
            ]
            for index, operation in enumerate(cases):
                with self.subTest(index=index):
                    spec = {'version': 1, 'size': [2, 2],
                            'layers': [{'type': 'shape', 'shape': 'rectangle', 'size': [2, 2],
                                        'color': '#4b8060', 'operations': [operation]}]}
                    recipe = scratch / f'invalid-{index}.json'
                    # Python's JSON spelling preserves NaN for the CLI parser to
                    # reject, rather than silently normalizing an invalid case.
                    recipe.write_text(json.dumps(spec))
                    output = scratch / f'invalid-{index}.png'
                    result = self.render(script, recipe, output)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertFalse(output.exists())

    def test_overflow_cli_field_errors_have_no_output_or_traceback(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            installed = scratch / 'installed/helix-luma'
            shutil.copytree(SKILL, installed)
            script = installed / 'scripts/luma.py'
            cases = [({'op': GRADE, 'ev': 10**400}, 'luma: invalid ev\n'),
                     ({'op': SELECTIVE, 'selectors': [{'center': 10**400}]},
                      'luma: invalid selectors[0].center\n')]
            for index, (operation, expected_error) in enumerate(cases):
                with self.subTest(operation=operation['op']):
                    spec = {'version': 1, 'size': [2, 2],
                            'layers': [{'type': 'shape', 'shape': 'rectangle', 'size': [2, 2],
                                        'color': '#4b8060', 'operations': [operation]}]}
                    recipe = scratch / f'overflow-{index}.json'
                    recipe.write_text(json.dumps(spec))
                    output = scratch / f'overflow-{index}.png'
                    result = self.render(script, recipe, output)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertEqual(result.stderr, expected_error)
                    self.assertEqual(result.stdout, '')
                    self.assertNotIn('Traceback', result.stderr)
                    self.assertNotIn('OverflowError', result.stderr)
                    self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()
