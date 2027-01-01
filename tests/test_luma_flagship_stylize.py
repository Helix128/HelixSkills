import copy
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import numpy as np
import PIL
from PIL import Image, ImageCms, ImageOps

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / 'skills/helix-luma'
SCRIPTS = SKILL / 'scripts'
FIXTURES = SKILL / 'examples/flagship/stylize'
sys.path.insert(0, str(SCRIPTS))
import effects
import luma
from flagship import color, common, registry, stylize

PAINT = stylize.PAINT
OPERATION_IDS = (PAINT,)
WEIGHTS = np.array([.2126, .7152, .0722], dtype=np.float64)


def scalar_lab(rgb):
    """Independent scalar OKLab matrix implementation for bilateral references."""
    rgb = np.asarray(rgb, dtype=np.float64)
    l = np.dot(rgb, [0.4122214708, 0.5363325363, 0.0514459929])
    m = np.dot(rgb, [0.2119034982, 0.6806995451, 0.1073969566])
    s = np.dot(rgb, [0.0883024619, 0.2817188376, 0.6299787005])
    root = np.cbrt([l, m, s])
    return np.array([
        np.dot(root, [0.2104542553, 0.7936177850, -0.0040720468]),
        np.dot(root, [1.9779984951, -2.4285922050, 0.4505937099]),
        np.dot(root, [0.0259040371, 0.7827717662, -0.8086757660]),
    ])


def scalar_rgb(lab):
    lab = np.asarray(lab, dtype=np.float64)
    l = lab[0] + .3963377774 * lab[1] + .2158037573 * lab[2]
    m = lab[0] - .1055613458 * lab[1] - .0638541728 * lab[2]
    s = lab[0] - .0894841775 * lab[1] - 1.2914855480 * lab[2]
    l, m, s = l ** 3, m ** 3, s ** 3
    return np.array([
        4.0767416621 * l - 3.3077115913 * m + .2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s,
        -.0041960863 * l - .7034186147 * m + 1.7076147010 * s,
    ])


def reflect(index, size):
    if size == 1:
        return 0
    period = 2 * size - 2
    folded = index % period
    return folded if folded < size else period - folded


def reference_bilateral(lab, alpha, parameters):
    """Scalar neighborhood loops with one explicitly retained complete source."""
    previous = np.asarray(lab, dtype=np.float32).copy()
    radius = parameters['radius']
    if radius == 0:
        return previous
    h, w = alpha.shape
    for _ in range(parameters['iterations']):
        source = previous.copy()
        result = np.zeros_like(source)
        for y in range(h):
            for x in range(w):
                total = np.zeros(3, dtype=np.float64)
                weight_sum = 0.0
                for dy in range(-radius, radius + 1):
                    yy = reflect(y + dy, h)
                    for dx in range(-radius, radius + 1):
                        xx = reflect(x + dx, w)
                        coverage = float(alpha[yy, xx])
                        if coverage == 0:
                            continue
                        difference = source[yy, xx].astype(np.float64) - source[y, x].astype(np.float64)
                        distance2 = float(difference @ difference)
                        weight = (math.exp(-(dx * dx + dy * dy) /
                                           (2 * parameters['spatial_sigma'] ** 2) -
                                           distance2 / (2 * parameters['range_sigma'] ** 2)) * coverage)
                        total += source[yy, xx].astype(np.float64) * weight
                        weight_sum += weight
                if weight_sum:
                    result[y, x] = total / weight_sum
                if alpha[y, x] > 0:
                    # Center dx=dy=0 makes an empty-neighbor fallback impossible.
                    assert math.exp(0) * float(alpha[y, x]) > 0
        previous = result
    return previous


def reference_sobel(data):
    visible = data[..., 3] > 0
    rgb = np.where(visible[..., None], data[..., :3], 0).astype(np.float64)
    y = rgb @ WEIGHTS
    h, w = y.shape
    gx = np.zeros((h, w), dtype=np.float64)
    gy = np.zeros((h, w), dtype=np.float64)
    kx = ((-1, 0, 1), (-2, 0, 2), (-1, 0, 1))
    ky = ((-1, -2, -1), (0, 0, 0), (1, 2, 1))
    for row in range(h):
        for column in range(w):
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    sample = y[reflect(row + dy, h), reflect(column + dx, w)]
                    gx[row, column] += sample * kx[dy + 1][dx + 1] / 8
                    gy[row, column] += sample * ky[dy + 1][dx + 1] / 8
    return np.hypot(gx, gy)


def maximum_matched_edge_f1(reference, actual, tolerance=1):
    """One-to-one maximum bipartite matching within Manhattan-square tolerance.

    This evaluates the stated F1=2TP/(2TP+FP+FN) directly, rather than using a
    one-directional dilation score that could count a thick edge many times.
    """
    reference_points = [tuple(point) for point in np.argwhere(reference)]
    actual_points = [tuple(point) for point in np.argwhere(actual)]
    lookup = {point: index for index, point in enumerate(reference_points)}
    adjacency = []
    for y, x in actual_points:
        candidates = []
        for dy in range(-tolerance, tolerance + 1):
            for dx in range(-tolerance, tolerance + 1):
                index = lookup.get((y + dy, x + dx))
                if index is not None:
                    candidates.append((abs(dy) + abs(dx), index))
        adjacency.append([index for _, index in sorted(candidates)])
    matched_reference = [-1] * len(reference_points)

    def augment(actual_index, visited):
        for reference_index in adjacency[actual_index]:
            if reference_index in visited:
                continue
            visited.add(reference_index)
            if (matched_reference[reference_index] == -1 or
                    augment(matched_reference[reference_index], visited)):
                matched_reference[reference_index] = actual_index
                return True
        return False

    for index in range(len(actual_points)):
        augment(index, set())
    tp = sum(index >= 0 for index in matched_reference)
    fp = len(actual_points) - tp
    fn = len(reference_points) - tp
    return 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 1.0, (tp, fp, fn)


def fixture_operation(root, recipe='recipe.json'):
    spec = json.loads((root / recipe).read_text())
    for layer in spec['layers']:
        for op in layer.get('operations', []):
            if op.get('op') == PAINT:
                return op
    raise AssertionError(f'{root} has no stylize operation')


class StylizationCoreTest(unittest.TestCase):
    def setUp(self):
        self.parameters = {
            'radius': 2, 'spatial_sigma': 1.4, 'range_sigma': .08,
            'iterations': 2, 'levels': 6, 'quantize': .75,
            'edge_amount': .35, 'edge_threshold': .08, 'edge_softness': .06,
        }
        self.data = np.array([
            [[.1, .2, .3, 1], [.3, .2, .1, 1], [.6, .5, .1, .5], [123 / 255, 45 / 255, 67 / 255, 0]],
            [[.7, .3, .1, 1], [.15, .65, .25, 1], [.25, .2, .55, .2], [1, 0, 1, 0]],
            [[.1, .4, .8, 1], [.5, .55, .5, 1], [.02, .03, .04, 1], [.9, .7, .2, 1]],
        ], dtype=np.float32)
        self.before = self.data.copy()

    def test_exact_identity_fast_path_precedes_oklab_and_preserves_input(self):
        variants = [
            {'op': PAINT, 'radius': 0, 'quantize': 0, 'edge_amount': 0},
            {'op': PAINT, 'version': 1, 'radius': 0, 'iterations': 4,
             'spatial_sigma': 6, 'range_sigma': .5, 'levels': 64,
             'quantize': 0, 'edge_amount': 0, 'edge_threshold': 1,
             'edge_softness': .5},
        ]
        for op in variants:
            with self.subTest(op=op):
                with mock.patch.object(common, 'linear_srgb_to_oklab',
                                       side_effect=AssertionError('OKLab conversion reached')):
                    actual = effects.apply(self.data, op, Path('.'))
                self.assertIsNot(actual, self.data)
                self.assertEqual(actual.dtype, np.float32)
                np.testing.assert_array_equal(actual, self.data)
        np.testing.assert_array_equal(self.data, self.before)
        # Radius zero alone is not identity: quantization and/or edges may act.
        changed = effects.apply(self.data, {'op': PAINT, 'radius': 0}, Path('.'))
        self.assertFalse(np.array_equal(changed, self.data))

    def test_identity_cli_repeat_png_and_exact_layer_rgba(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            Image.fromarray(np.rint(np.concatenate((
                luma.encoded(self.data[..., :3]), self.data[..., 3:4]), axis=-1) * 255).astype(np.uint8),
                'RGBA').save(root / 'source.png')
            spec = {'version': 1, 'size': [4, 3], 'layers': [{
                'type': 'image', 'path': 'source.png',
                'operations': [{'op': PAINT, 'version': 1, 'radius': 0,
                                'quantize': 0, 'edge_amount': 0}]}]}
            (root / 'identity.json').write_text(json.dumps(spec))
            outputs = []
            for name in ('first.png', 'repeat.png'):
                completed = subprocess.run([
                    sys.executable, '-B', str(SCRIPTS / 'luma.py'), 'render',
                    str(root / 'identity.json'), str(root / name), '--backend', 'cpu'],
                    text=True, capture_output=True, timeout=30)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                outputs.append((root / name).read_bytes())
            self.assertEqual(outputs[0], outputs[1])
            np.testing.assert_array_equal(luma.load(root / 'first.png'), luma.load(root / 'source.png'))

    def test_independent_bilateral_weights_normalization_and_complete_iterations(self):
        parameters = dict(self.parameters, radius=2, spatial_sigma=1.15,
                          range_sigma=.065, iterations=3)
        lab = np.stack([scalar_lab(pixel[:3]) for pixel in self.data.reshape(-1, 4)]).reshape(3, 4, 3).astype(np.float32)
        expected = reference_bilateral(lab, self.data[..., 3], parameters)
        actual = stylize._bilateral(lab, self.data[..., 3], parameters)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
        self.assertEqual(actual.dtype, np.float32)
        # A single visible output has a literal center-plus-neighbor scalar
        # denominator, including reflected retrieval of an excluded hidden tap.
        one_iteration = dict(parameters, iterations=1)
        expected_one = reference_bilateral(lab, self.data[..., 3], one_iteration)
        actual_one = stylize._bilateral(lab, self.data[..., 3], one_iteration)
        np.testing.assert_allclose(actual_one[0, 0], expected_one[0, 0], rtol=0, atol=2e-6)
        np.testing.assert_array_equal(self.data, self.before)

    def test_reflect_coordinates_boundaries_singleton_and_hidden_rejection(self):
        indexes = np.arange(-9, 12)
        expected = [reflect(int(index), 4) for index in indexes]
        np.testing.assert_array_equal(stylize._reflect_indices(indexes, 4), expected)
        np.testing.assert_array_equal(stylize._reflect_indices(indexes, 1), 0)
        hidden_magenta = self.data.copy()
        hidden_green = self.data.copy()
        hidden_magenta[hidden_magenta[..., 3] == 0] = [1, 0, 1, 0]
        hidden_green[hidden_green[..., 3] == 0] = [0, 1, 0, 0]
        op = {'op': PAINT, **self.parameters}
        first = effects.apply(hidden_magenta, op, Path('.'))
        second = effects.apply(hidden_green, op, Path('.'))
        visible = hidden_magenta[..., 3] > 0
        np.testing.assert_array_equal(first[visible], second[visible])
        np.testing.assert_array_equal(first[~visible], hidden_magenta[~visible])
        np.testing.assert_array_equal(second[~visible], hidden_green[~visible])
        # Place hidden colors at reflected outer boundaries as well as corners.
        boundary = np.zeros((3, 3, 4), np.float32)
        boundary[..., 3] = 1
        boundary[..., :3] = [.35, .45, .25]
        boundary[0, 0] = [1, 0, 1, 0]
        boundary[0, 1] = [.2, .5, .3, 1]
        actual = effects.apply(boundary, op, Path('.'))
        replacement = boundary.copy()
        replacement[0, 0] = [0, 1, 0, 0]
        other = effects.apply(replacement, op, Path('.'))
        np.testing.assert_array_equal(actual[1:, :, :3], other[1:, :, :3])
        np.testing.assert_array_equal(actual[0, 1:, :3], other[0, 1:, :3])

    def test_sobel_normalization_vector_alignment_and_original_source(self):
        step = np.zeros((3, 5, 4), np.float32)
        step[..., 3] = 1
        step[:, 3:, :3] = 1
        actual = stylize._sobel_magnitude(step)
        np.testing.assert_allclose(actual, reference_sobel(step), rtol=0, atol=2e-6)
        np.testing.assert_allclose(actual[1], [0, 0, .5, .5, 0], rtol=0, atol=1e-8)
        impulse = np.zeros((5, 5, 4), np.float32)
        impulse[..., 3] = 1
        impulse[2, 2, :3] = [.3, .6, .9]
        np.testing.assert_allclose(stylize._sobel_magnitude(impulse), reference_sobel(impulse), rtol=0, atol=2e-6)
        flat = np.full((2, 2, 4), .25, dtype=np.float32)
        np.testing.assert_array_equal(stylize._sobel_magnitude(flat), 0)
        # Keep a smoothed image different from the source: edge_weight=1 at an
        # authored step must still use the original gradient, not a smudged one.
        source = np.zeros((5, 9, 4), np.float32)
        source[..., 3] = 1
        source[:, :4, :3] = .08
        source[:, 5:, :3] = .85
        edge_only = effects.apply(source, {
            'op': PAINT, 'radius': 0, 'quantize': 0, 'edge_amount': 1,
            'edge_threshold': 0, 'edge_softness': .001}, Path('.'))
        self.assertTrue(np.isfinite(edge_only).all())
        manual_edge = common.smoothstep(0, .001, reference_sobel(source)[2, 3])
        self.assertEqual(float(manual_edge), 1.0)
        observed = []
        original_sobel = stylize._sobel_magnitude
        def record_source(image):
            observed.append(image.copy())
            return original_sobel(image)
        with mock.patch.object(stylize, '_sobel_magnitude', side_effect=record_source):
            effects.apply(source, {'op': PAINT, 'radius': 1, 'iterations': 2,
                                   'quantize': .6, 'edge_amount': .4}, Path('.'))
        self.assertEqual(len(observed), 1)
        # The argument is the untouched original RGBA, not either bilateral
        # iteration or the lightness-quantized intermediate.
        np.testing.assert_array_equal(observed[0], source)

    def test_soft_lightness_quantization_exact_level_ab_and_not_rgb_palette(self):
        for level in (0, 1, 2, 3, 4, 5):
            lab = np.array([level / 5, 0, 0], dtype=np.float32)
            rgb = common.oklab_to_linear_srgb(lab)
            source = np.array([[[*rgb, 1]]], dtype=np.float32)
            actual = effects.apply(source, {
                'op': PAINT, 'radius': 0, 'levels': 6, 'quantize': 1,
                'edge_amount': 0}, Path('.'))
            np.testing.assert_allclose(actual[0, 0, :3], rgb, rtol=0, atol=2e-6)
        # A nonzero-chroma in-gamut sample exactly on a level also roundtrips;
        # this does not collapse smoothed a/b into a cheap RGB posterization.
        chromatic_lab = np.array([.6, .012, -.009], dtype=np.float32)
        chromatic_rgb = common.oklab_to_linear_srgb(chromatic_lab)
        chromatic = effects.apply(np.array([[[*chromatic_rgb, 1]]], dtype=np.float32), {
            'op': PAINT, 'radius': 0, 'levels': 6, 'quantize': 1,
            'edge_amount': 0}, Path('.'))
        np.testing.assert_allclose(chromatic[0, 0, :3], chromatic_rgb, rtol=0, atol=2e-6)
        lab = np.array([[.42, .035, -.027], [.77, -.022, .018]], dtype=np.float32)
        quantized = stylize._quantize_lightness(lab, 8, .65)
        expected_l = .35 * lab[:, 0] + .65 * np.rint(lab[:, 0].astype(np.float64) * 7) / 7
        np.testing.assert_allclose(quantized[:, 0], expected_l, rtol=0, atol=1e-7)
        np.testing.assert_array_equal(quantized[:, 1:], lab[:, 1:])
        # Two lightness values sharing quantized RGB codes in one channel do not
        # define a finite palette; only the scalar OKLab L field is quantized.
        record = registry.records()[PAINT]
        self.assertIn('not an RGB palette', record['parameters']['levels']['units'])

    def test_frozen_t401_gamut_interface_batch_symmetry_and_call_signature(self):
        lab = np.array([[.6, .45, .12], [.42, -.27, .31], [.8, .05, -.08]], dtype=np.float32)
        np.testing.assert_array_equal(stylize._gamut_map(lab), color._gamut_map(lab))
        np.testing.assert_array_equal(stylize._gamut_map(lab), common.gamut_map_oklab(lab, steps=10))
        data = self.data.copy()
        original = common.gamut_map_oklab
        calls = []
        def counted(value, steps=10):
            calls.append(steps)
            return original(value, steps=steps)
        with mock.patch.object(common, 'gamut_map_oklab', side_effect=counted):
            result = effects.apply(data, {'op': PAINT, 'radius': 1, 'iterations': 1}, Path('.'))
        self.assertGreaterEqual(len(calls), 2)
        self.assertTrue(set(calls) <= {10})
        self.assertEqual(result.dtype, np.float32)
        self.assertTrue(np.isfinite(result).all())
        self.assertTrue(np.all((result >= 0) & (result <= 1)))

    def test_row_tiling_is_bit_exact_and_no_input_mutation(self):
        parameters = {'op': PAINT, **self.parameters, 'radius': 2, 'iterations': 3}
        original_tile = stylize._ROW_TILE
        try:
            stylize._ROW_TILE = 64
            whole = effects.apply(self.data, parameters, Path('.'))
            stylize._ROW_TILE = 1
            tiled = effects.apply(self.data, parameters, Path('.'))
        finally:
            stylize._ROW_TILE = original_tile
        np.testing.assert_array_equal(whole, tiled)
        np.testing.assert_array_equal(self.data, self.before)
        self.assertEqual(whole.dtype, np.float32)
        self.assertTrue(np.isfinite(whole).all())
        self.assertEqual(whole.shape, self.data.shape)
        np.testing.assert_array_equal(whole[..., 3], self.data[..., 3])

    def test_zero_and_partial_masks_match_current_premultiplied_compositor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rgba = np.rint(np.concatenate((luma.encoded(self.data[..., :3]), self.data[..., 3:4]), axis=-1) * 255).astype(np.uint8)
            Image.fromarray(rgba, 'RGBA').save(root / 'source.png')
            mask = np.zeros(self.data.shape[:2], dtype=np.uint8)
            mask[:, 2:] = 128
            mask[0, 2] = 255
            Image.fromarray(mask, 'L').save(root / 'mask.png')
            op = {'op': PAINT, **self.parameters, 'mask': 'mask.png'}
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

    def test_all_numeric_bounds_types_nonfinite_and_versions(self):
        integer_limits = {'radius': (0, 6), 'iterations': (1, 4), 'levels': (2, 64)}
        number_limits = {'spatial_sigma': (.1, 6), 'range_sigma': (.005, .5),
                         'quantize': (0, 1), 'edge_amount': (0, 1),
                         'edge_threshold': (0, 1), 'edge_softness': (.001, .5)}
        for key, (minimum, maximum) in integer_limits.items():
            for value in (minimum - 1, maximum + 1, True, False, minimum + .0,
                          maximum + .0, float('nan'), float('inf'), float('-inf'),
                          str(minimum), None, [minimum], 10 ** 400):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    effects.apply(self.data, {'op': PAINT, key: value}, Path('.'))
            for value in (minimum, maximum):
                actual = effects.apply(self.data, self.identity_op(**{key: value}), Path('.'))
                self.assertEqual(actual.shape, self.data.shape)
        for key, (minimum, maximum) in number_limits.items():
            delta = max(.001, (maximum - minimum) * .01)
            for value in (minimum - delta, maximum + delta, True, False,
                          float('nan'), float('inf'), float('-inf'), str(minimum),
                          None, [minimum], 10 ** 400):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    effects.apply(self.data, {'op': PAINT, key: value}, Path('.'))
            for value in (minimum, maximum):
                actual = effects.apply(self.data, self.identity_op(**{key: value}), Path('.'))
                self.assertEqual(actual.shape, self.data.shape)
        for version in (True, False, 1.0, 0, 2, '1', None):
            with self.subTest(version=version), self.assertRaises(ValueError):
                effects.apply(self.data, {'op': PAINT, 'version': version}, Path('.'))
        np.testing.assert_array_equal(self.data, self.before)

    @staticmethod
    def identity_op(**changes):
        # Valid extreme controls reach the algorithm through an identity path;
        # parameter parsing itself is tested above for the non-default route.
        return {'op': PAINT, 'radius': 0, 'quantize': 0, 'edge_amount': 0, **changes}

    def test_wrong_shape_dtype_nan_inf_and_nonfinite_hidden_arrays(self):
        for malformed in (None, np.zeros((2, 2, 3), np.float32),
                          np.zeros((0, 2, 4), np.float32), self.data.astype(np.float64),
                          np.zeros((2, 2, 4), bool), np.zeros((2, 2, 4), object)):
            with (self.subTest(shape=getattr(malformed, 'shape', None),
                               dtype=getattr(malformed, 'dtype', None)),
                  self.assertRaises(ValueError)):
                effects.apply(malformed, {'op': PAINT}, Path('.'))
        for value in (float('nan'), float('inf'), float('-inf')):
            malformed = self.data.copy()
            malformed[0, 0, 0] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                effects.apply(malformed, {'op': PAINT}, Path('.'))
        np.testing.assert_array_equal(self.data, self.before)


class RegistryStylizeTest(unittest.TestCase):
    def test_dynamic_record_and_no_legacy_catalog_edit(self):
        records = registry.records()
        record = records[PAINT]
        self.assertEqual(record['schema_version'], 1)
        self.assertEqual(record['algorithm_version'], 1)
        self.assertEqual(record['family'], 'stylize')
        self.assertEqual(record['module'], 'stylize.py')
        self.assertEqual(record['alpha_behavior'], 'preserve')
        self.assertEqual(record['determinism'], 'none')
        self.assertEqual(record['cpu_tolerance'], {'rtol': 0, 'atol': .00002, 'png_code_max': 1})
        self.assertEqual(record['dependencies'], list(registry.DEPENDENCIES))
        self.assertTrue(record['visual_review_required'])
        expected_defaults = {'radius': 2, 'spatial_sigma': 1.4, 'range_sigma': .08,
                             'iterations': 2, 'levels': 6, 'quantize': .75,
                             'edge_amount': .35, 'edge_threshold': .08, 'edge_softness': .06}
        for key, default in expected_defaults.items():
            self.assertEqual(record['parameters'][key]['default'], default)
        self.assertEqual(record['parameters']['mask']['type'], 'existing-compositor-mask')


class FixtureNumericTest(unittest.TestCase):
    def test_sty01_structure_quantization_alpha_manifest_and_edit(self):
        root = FIXTURES / 'STY-01'
        original = luma.load(root / 'input.png')
        previous = luma.load(root / 'previous.png')
        result = luma.load(root / 'output.png')
        self.assertEqual(result.shape, (192, 256, 4))
        self.assertTrue(np.isfinite(result).all())
        np.testing.assert_array_equal(result[..., 3], previous[..., 3])
        invisible = original[..., 3] == 0
        np.testing.assert_array_equal(result[invisible], previous[invisible])
        structure = json.loads((root / 'structure.json').read_text())
        before_y = common.luminance(previous[..., :3]).astype(np.float64)
        after_y = common.luminance(result[..., :3]).astype(np.float64)
        shifts = []
        for probe in structure['silhouette_probes']:
            y, x0, x1 = probe['y'], probe['x0'], probe['x1']
            expected = probe['expected_boundary']
            lo, hi = max(x0, expected - 6), min(x1, expected + 7)
            before_gradient = np.abs(np.diff(before_y[y, lo:hi + 1]))
            after_gradient = np.abs(np.diff(after_y[y, lo:hi + 1]))
            before_position = lo + int(np.argmax(before_gradient))
            after_position = lo + int(np.argmax(after_gradient))
            shifts.append(abs(after_position - before_position))
            self.assertLessEqual(shifts[-1], 1, (probe, before_position, after_position))
        self.assertTrue(np.any(np.abs(result - previous) > .005))
        manifest = json.loads((root / 'manifest.json').read_text())
        self.assertEqual(manifest['seed'], 701)
        self.assertEqual(manifest['generator']['sha256'], hashlib.sha256((FIXTURES / 'generate.py').read_bytes()).hexdigest())
        self.assertEqual(manifest['input_sha256'], hashlib.sha256((root / 'input.png').read_bytes()).hexdigest())
        edited = luma.load(root / 'edited.png')
        self.assertGreater(float(np.abs(edited - result).max()), .01)

    def test_sty02_protection_texture_change_and_wide_edge_f1(self):
        root = FIXTURES / 'STY-02'
        previous = luma.load(root / 'previous.png')
        result = luma.load(root / 'output.png')
        op = fixture_operation(root)
        coverage = luma.coverage(op['mask'], root, [320, 224])
        np.testing.assert_array_equal(result[coverage == 0], previous[coverage == 0])
        regions = json.loads((root / 'regions.json').read_text())
        x0, y0, x1, y1 = regions['texture_roi']
        difference = result[y0:y1, x0:x1, :3].astype(np.float64) - previous[y0:y1, x0:x1, :3].astype(np.float64)
        self.assertGreater(float(np.mean(np.abs(difference))), .0005)
        self.assertGreater(float(np.sqrt(np.mean(difference * difference))), .001)
        self.assertGreater(float(np.mean(np.abs(difference) > 1e-5)), .10)
        control_input = luma.load(root / 'edge-control-input.png')
        control_output = luma.load(root / 'edge-control-output.png')
        threshold = json.loads((root / 'edge-control.json').read_text())['edge_threshold']
        reference = reference_sobel(control_input) > threshold
        actual = reference_sobel(control_output) > threshold
        f1, counts = maximum_matched_edge_f1(reference, actual, tolerance=1)
        self.assertGreaterEqual(f1, .90, (f1, counts))
        self.assertGreaterEqual(json.loads((root / 'edge-control.json').read_text())['authored_minimum_stroke_width'], 3)
        edited = luma.load(root / 'edited.png')
        edited_mask = luma.coverage('edit-mask.png', root, [320, 224])
        np.testing.assert_array_equal(edited[edited_mask == 0], previous[edited_mask == 0])
        self.assertTrue(np.any(np.abs(edited - result) > .005))

    def test_sty03_icc_orientation_layer_alpha_eyes_hidden_and_no_fringe_input(self):
        root = FIXTURES / 'STY-03'
        with Image.open(root / 'backing.jpg') as source:
            self.assertEqual(source.size, (120, 180))
            self.assertEqual(source.getexif().get(274), 6)
            self.assertTrue(source.info.get('icc_profile'))
            oriented = ImageOps.exif_transpose(source)
            self.assertEqual(oriented.size, (180, 120))
            profile = ImageCms.ImageCmsProfile(__import__('io').BytesIO(source.info['icc_profile']))
            expected_rgb = ImageCms.profileToProfile(oriented, profile,
                ImageCms.ImageCmsProfile(__import__('io').BytesIO(luma.SRGB)), outputMode='RGB')
            imported = luma.load(root / 'backing.jpg')
            np.testing.assert_array_equal(np.asarray(luma.png_image(imported).convert('RGB')), np.asarray(expected_rgb))
        previous = luma.load(root / 'previous.png')
        result = luma.load(root / 'output.png')
        self.assertEqual(result.shape, (120, 180, 4))
        op = fixture_operation(root)
        coverage = luma.coverage(op['mask'], root, [180, 120])
        np.testing.assert_array_equal(result[coverage == 0], previous[coverage == 0])
        layer_previous = luma.load(root / 'cutout-previous.png')
        layer_result = luma.load(root / 'cutout-output.png')
        np.testing.assert_array_equal(layer_result[..., 3], layer_previous[..., 3])
        invisible = layer_previous[..., 3] == 0
        np.testing.assert_array_equal(layer_result[invisible], layer_previous[invisible])
        np.testing.assert_array_equal(layer_result[coverage == 0], layer_previous[coverage == 0])
        protection = json.loads((root / 'protection.json').read_text())
        for x0, y0, x1, y1 in protection['eye_zero_boxes']:
            self.assertTrue(np.all(coverage[y0:y1, x0:x1] == 0))
        x0, y0, x1, y1 = protection['muzzle_zero_box']
        self.assertTrue(np.all(coverage[y0:y1, x0:x1] == 0))
        np.testing.assert_array_equal(layer_result[y0:y1, x0:x1], layer_previous[y0:y1, x0:x1])
        self.assertTrue(np.any((layer_previous[..., 3] > 0) & (layer_previous[..., 3] < 1)))
        # An independent hidden-color replacement proves no visible toy sample
        # depends on invisible magenta despite bilateral reflection.
        cutout = luma.load(root / 'cutout.png')
        replacement = cutout.copy()
        replacement[invisible] = [0, .8, .2, 0]
        pure_op = {key: value for key, value in op.items() if key != 'mask'}
        first = effects.apply(cutout, pure_op, root)
        second = effects.apply(replacement, pure_op, root)
        visible = ~invisible
        np.testing.assert_array_equal(first[visible], second[visible])
        np.testing.assert_array_equal(first[..., 3], cutout[..., 3])
        with Image.open(root / 'output.png') as image:
            self.assertEqual(image.size, (180, 120))
            self.assertTrue(image.info.get('icc_profile'))
            self.assertEqual(image.info['icc_profile'], luma.SRGB)

    def test_fixture_provenance_evidence_review_and_distinct_assets(self):
        hashes = []
        for fixture_id, seed in zip(('STY-01', 'STY-02', 'STY-03'), (701, 702, 703)):
            with self.subTest(fixture=fixture_id):
                root = FIXTURES / fixture_id
                manifest = json.loads((root / 'manifest.json').read_text())
                self.assertEqual(manifest['seed'], seed)
                self.assertEqual(manifest['schema_version'], 1)
                self.assertEqual(manifest['family'], 'stylize')
                self.assertEqual(manifest['origin']['kind'], 'original-procedural')
                self.assertIsNone(manifest['origin']['source_url'])
                self.assertEqual(manifest['license_permission']['spdx'], 'CC0-1.0')
                self.assertIn('CC0', (FIXTURES / 'generate.py').read_text().splitlines()[1])
                self.assertEqual(manifest['alternatives'], [])
                self.assertEqual(manifest['expected']['size'], list(luma.load(root / manifest['output']).shape[:2][::-1]))
                self.assertEqual(manifest['expected']['sha256'], hashlib.sha256((root / manifest['output']).read_bytes()).hexdigest())
                self.assertEqual(manifest['generator']['sha256'], hashlib.sha256((FIXTURES / 'generate.py').read_bytes()).hexdigest())
                for name, expected in manifest['source_sha256'].items():
                    self.assertEqual(hashlib.sha256((root / name).read_bytes()).hexdigest(), expected)
                evidence = manifest['evidence']
                earlier = root / evidence.get('original', manifest['input'])
                self.assertNotEqual((root / manifest['previous']).read_bytes(), earlier.read_bytes())
                for key in ('contact_sheet', 'delivery_contact_sheet', 'mask_overlay', 'delivery', 'previous_delivery'):
                    self.assertTrue((root / evidence[key]).is_file(), (fixture_id, key))
                for crop in evidence['native_crops']:
                    self.assertTrue((root / crop).is_file())
                    self.assertIn(crop, evidence['crop_boxes_native'])
                review = manifest['review']
                self.assertEqual(review['status'], 'reviewed-local')
                self.assertIn('self-review', review['reviewer'])
                self.assertNotIn('independent', review['reviewer'].lower())
                self.assertTrue(review['notes'])
                datetime.date.fromisoformat(review['date'])
                self.assertIn('SelfQA', review['notes'])
                self.assertEqual(manifest['performance']['status'], 'expensive-stress-opt-in-not-run-by-default')
                hashes.append(hashlib.sha256((root / manifest['input']).read_bytes()).hexdigest())
        self.assertEqual(len(set(hashes)), 3)


class CliHelper:
    @staticmethod
    def render(script, recipe, output, backend='cpu', preview=None):
        command = [sys.executable, '-B', str(script), 'render', str(recipe), str(output), '--backend', backend]
        if preview is not None:
            command.extend(('--preview', str(preview)))
        return subprocess.run(command, text=True, capture_output=True, timeout=120)


class InstalledFixtureTest(unittest.TestCase, CliHelper):
    def test_three_key_recipes_source_installed_twice_previous_delivery_and_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            installed = scratch / 'installed skill with spaces/helix-luma'
            shutil.copytree(SKILL, installed)
            script = installed / 'scripts/luma.py'
            script_hash = hashlib.sha256(script.read_bytes()).hexdigest()
            source_script_hash = hashlib.sha256((SCRIPTS / 'luma.py').read_bytes()).hexdigest()
            static_pairs = [
                (SCRIPTS / 'flagship/stylize.py', installed / 'scripts/flagship/stylize.py'),
                (SCRIPTS / 'flagship/catalog/stylize.json', installed / 'scripts/flagship/catalog/stylize.json'),
                (FIXTURES / 'generate.py', installed / 'examples/flagship/stylize/generate.py'),
            ]
            static_hashes = {
                pair: (hashlib.sha256(pair[0].read_bytes()).hexdigest(),
                       hashlib.sha256(pair[1].read_bytes()).hexdigest())
                for pair in static_pairs}
            self.assertTrue(all(source == copied for source, copied in static_hashes.values()))
            for fixture_id in ('STY-01', 'STY-02', 'STY-03'):
                with self.subTest(fixture=fixture_id):
                    fixture = installed / 'examples/flagship/stylize' / fixture_id
                    manifest = json.loads((fixture / 'manifest.json').read_text())
                    watched = [fixture / name for name in manifest['source_sha256']]
                    watched += [fixture / manifest['previous'], fixture / manifest['output']]
                    before = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in watched}
                    first = scratch / f'{fixture_id}-first.png'
                    second = scratch / f'{fixture_id}-second.png'
                    completed = self.render(script, fixture / manifest['recipe'], first)
                    self.assertEqual(completed.returncode, 0, completed.stderr)
                    repeat = self.render(script, fixture / manifest['recipe'], second)
                    self.assertEqual(repeat.returncode, 0, repeat.stderr)
                    self.assertEqual(first.read_bytes(), second.read_bytes())
                    self.assertEqual(first.read_bytes(), (fixture / manifest['output']).read_bytes())
                    self.assertEqual(hashlib.sha256(first.read_bytes()).hexdigest(), manifest['expected']['sha256'])
                    previous = scratch / f'{fixture_id}-previous.png'
                    previous_result = self.render(script, fixture / manifest['evidence']['previous_recipe'], previous)
                    self.assertEqual(previous_result.returncode, 0, previous_result.stderr)
                    self.assertEqual(previous.read_bytes(), (fixture / manifest['previous']).read_bytes())
                    delivery = scratch / f'{fixture_id}-delivery.png'
                    delivered = self.render(script, fixture / manifest['recipe'], delivery, preview=160)
                    self.assertEqual(delivered.returncode, 0, delivered.stderr)
                    self.assertEqual(delivery.read_bytes(), (fixture / manifest['evidence']['delivery']).read_bytes())
                    edited = scratch / f'{fixture_id}-edited.png'
                    edit = self.render(script, fixture / manifest['evidence']['edited_recipe'], edited)
                    self.assertEqual(edit.returncode, 0, edit.stderr)
                    self.assertEqual(edited.read_bytes(), (fixture / manifest['evidence']['edited_output']).read_bytes())
                    self.assertNotEqual(edited.read_bytes(), first.read_bytes())
                    original_bytes = first.read_bytes()
                    refused = self.render(script, fixture / manifest['recipe'], first)
                    self.assertEqual(refused.returncode, 2, refused.stderr)
                    self.assertEqual(first.read_bytes(), original_bytes)
                    invalid_spec = json.loads((fixture / manifest['recipe']).read_text())
                    for layer in invalid_spec['layers']:
                        for operation in layer.get('operations', []):
                            if operation.get('op') == PAINT:
                                operation['version'] = 2
                    invalid_recipe = scratch / f'{fixture_id}-version.json'
                    invalid_recipe.write_text(json.dumps(invalid_spec))
                    invalid_output = scratch / f'{fixture_id}-version.png'
                    rejected = self.render(script, invalid_recipe, invalid_output)
                    self.assertEqual(rejected.returncode, 2, rejected.stderr)
                    self.assertFalse(invalid_output.exists())
                    self.assertEqual(before, {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in watched})
            self.assertEqual(hashlib.sha256(script.read_bytes()).hexdigest(), script_hash)
            self.assertEqual(hashlib.sha256((SCRIPTS / 'luma.py').read_bytes()).hexdigest(), source_script_hash)
            for (source, copied), expected in static_hashes.items():
                self.assertEqual((hashlib.sha256(source.read_bytes()).hexdigest(),
                                  hashlib.sha256(copied.read_bytes()).hexdigest()), expected)

    def test_optional_gpu_request_reports_real_cpu_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recipe = FIXTURES / 'STY-01/recipe.json'
            output = root / 'gpu.png'
            completed = self.render(SCRIPTS / 'luma.py', recipe, output, backend='gpu')
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(output.read_bytes(), (FIXTURES / 'STY-01/output.png').read_bytes())
            events = [event for event in json.loads(completed.stdout)['events'] if event.get('op') == PAINT]
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]['backend'], 'cpu')
            self.assertEqual(events[0]['reason'], 'unsupported GPU operation or format')
            self.assertEqual(events[0]['algorithm_version'], 1)


class InvalidCliTest(unittest.TestCase, CliHelper):
    def test_every_parameter_bad_bound_nan_inf_bool_and_wrong_mask_have_no_output(self):
        limits = {
            'radius': (0, 6), 'spatial_sigma': (.1, 6), 'range_sigma': (.005, .5),
            'iterations': (1, 4), 'levels': (2, 64), 'quantize': (0, 1),
            'edge_amount': (0, 1), 'edge_threshold': (0, 1), 'edge_softness': (.001, .5),
        }
        cases = []
        for key, (minimum, maximum) in limits.items():
            step = 1 if key in ('radius', 'iterations', 'levels') else .01
            cases.extend(((f'{key}-below', {key: minimum - step}),
                          (f'{key}-above', {key: maximum + step}),
                          (f'{key}-nan', {key: float('nan')}),
                          (f'{key}-inf', {key: float('inf')}),
                          (f'{key}-bool', {key: True})))
        cases.extend([
            ('levels-float', {'levels': 6.0}), ('levels-string', {'levels': '6'}),
            ('radius-string', {'radius': '2'}), ('iterations-float', {'iterations': 2.0}),
            ('version', {'version': 2}), ('negative-huge', {'spatial_sigma': -(10 ** 400)}),
        ])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = np.zeros((3, 4, 4), dtype=np.uint8)
            source[..., :3] = [82, 127, 105]
            source[..., 3] = 255
            Image.fromarray(source, 'RGBA').save(root / 'source.png')
            wrong_mask = np.zeros((4, 5), dtype=np.uint8)
            Image.fromarray(wrong_mask, 'L').save(root / 'wrong-mask.png')
            cases.append(('wrong-mask', {'mask': 'wrong-mask.png'}))
            for index, (label, changes) in enumerate(cases):
                with self.subTest(label=label):
                    operation = {'op': PAINT, **changes}
                    spec = {'version': 1, 'size': [4, 3], 'layers': [
                        {'type': 'image', 'path': 'source.png', 'operations': [operation]}]}
                    recipe = root / f'invalid-{index}.json'
                    recipe.write_text(json.dumps(spec))
                    output = root / f'invalid-{index}.png'
                    completed = self.render(SCRIPTS / 'luma.py', recipe, output)
                    self.assertEqual(completed.returncode, 2, completed.stderr)
                    self.assertFalse(output.exists())
                    self.assertNotIn('Traceback', completed.stderr)
                    self.assertEqual(completed.stdout, '')
            self.assertEqual(len(cases), len(limits) * 5 + 6 + 1)
            self.assertEqual(len(list(root.glob('*.png'))), 2)


@unittest.skipUnless(os.environ.get('LUMA_STYLIZE_STRESS') == '1',
                     'expensive 2 MP radius-6 four-iteration stress is opt-in')
class StylizationStressTest(unittest.TestCase):
    def test_2mp_max_radius_four_iterations_actual_runtime(self):
        h, w = 1250, 1600
        rng = np.random.Generator(np.random.PCG64(706))
        data = rng.random((h, w, 4), dtype=np.float64).astype(np.float32)
        data[..., 3] = 1
        data[:2, :2] = [123 / 255, 45 / 255, 67 / 255, 0]
        started = time.perf_counter()
        result = effects.apply(data, {
            'op': PAINT, 'radius': 6, 'spatial_sigma': 1.4, 'range_sigma': .08,
            'iterations': 4, 'levels': 6, 'quantize': .75, 'edge_amount': .35,
            'edge_threshold': .08, 'edge_softness': .06}, Path('.'))
        elapsed = time.perf_counter() - started
        self.assertEqual(result.shape, data.shape)
        self.assertTrue(np.isfinite(result).all())
        np.testing.assert_array_equal(result[:2, :2], data[:2, :2])
        print(json.dumps({'stress': '2MP radius=6 iterations=4', 'seconds': elapsed,
                          'python': platform.python_version(), 'numpy': np.__version__,
                          'strategy': '16-row tiles; two complete OKLab buffers; no latency guarantee'}))


if __name__ == '__main__':
    unittest.main()
