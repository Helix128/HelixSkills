"""Independent numerical and installed-CLI conformance for flagship bokeh."""
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

import numpy as np
import PIL
from PIL import Image, ImageOps

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / 'skills/helix-luma'
SCRIPTS = SKILL / 'scripts'
FIXTURES = SKILL / 'examples/flagship/bokeh'
sys.path.insert(0, str(SCRIPTS))
import effects
import luma
from flagship import aperture, bokeh, common, registry

LENS = 'flagship.bokeh.lens'
DEPTH = 'flagship.bokeh.depth'
OPERATION_IDS = (LENS, DEPTH)


def smooth(a, b, value):
    t = min(1.0, max(0.0, (value - a) / (b - a)))
    return t * t * (3 - 2 * t)


def taps(samples, rotation):
    result = [(0.0, 0.0)]
    for index in range(samples):
        rho = math.sqrt((index + .5) / samples)
        angle = math.radians(rotation) + index * math.pi * (3 - math.sqrt(5))
        dx, dy = rho * math.cos(angle), rho * math.sin(angle)
        result.extend(((dx, dy), (-dx, -dy)))
    return result


def bilinear(source, x, y):
    """Scalar four-neighbor reference, independent of production NumPy gathers."""
    h, w = source.shape[:2]
    x0, y0 = math.floor(x), math.floor(y)
    result = np.zeros(4, dtype=np.float64)
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        xi, yi = x0 + dx, y0 + dy
        if 0 <= xi < w and 0 <= yi < h:
            weight = (1 - abs(x - xi)) * (1 - abs(y - yi))
            result += source[yi, xi] * weight
    return result


def premultiplied(data):
    source = data.astype(np.float64)
    source[..., :3] *= source[..., 3:4]
    return source


def finish(rgb_sum, alpha_sum, denominator):
    alpha = alpha_sum / denominator
    rgb = np.zeros(3, dtype=np.float64)
    if alpha > 0:
        rgb = rgb_sum / denominator / alpha
    return np.concatenate((np.clip(rgb, 0, 1), [np.clip(alpha, 0, 1)]))


def lens_reference(data, radius=8, samples=24, rotation=0):
    if radius == 0:
        return data.copy()
    source = premultiplied(data)
    h, w = data.shape[:2]
    result = np.empty_like(data)
    for y in range(h):
        for x in range(w):
            rgb_sum = np.zeros(3, dtype=np.float64)
            alpha_sum = 0.0
            for dx, dy in taps(samples, rotation):
                value = bilinear(source, x - radius * dx, y - radius * dy)
                rgb_sum += value[:3]
                alpha_sum += value[3]
            result[y, x] = finish(rgb_sum, alpha_sum, 2 * samples + 1)
    return result


def depth_reference(data, z, focus=.75, depth_scale=.35, max_radius=12,
                    samples=24, rotation=0, depth_tolerance=.025,
                    aperture_mode='sampled'):
    if max_radius == 0:
        return data.copy()
    source = premultiplied(data)
    if aperture_mode == 'quadratic':
        kernel = aperture.aperture_kernel(max_radius)
        extent = kernel.shape[0] // 2
        center = kernel[extent, extent]
        offset_taps = [(float(dx), float(dy), float(kernel[row, column] / center))
                       for row, dy in enumerate(range(-extent, extent + 1))
                       for column, dx in enumerate(range(-extent, extent + 1))
                       if (dx != 0 or dy != 0) and kernel[row, column] > 0]
    else:
        offset_taps = [(max_radius * dx, max_radius * dy, 1.0)
                       for dx, dy in taps(samples, rotation)[1:]]
    h, w = data.shape[:2]
    result = np.empty_like(data)
    for y in range(h):
        for x in range(w):
            r_o = max_radius * min(1, abs(float(z[y, x]) - focus) / depth_scale)
            if r_o == 0:
                result[y, x] = data[y, x]
                continue
            rgb_sum = source[y, x, :3].copy()
            alpha_sum = float(source[y, x, 3])
            denominator = 1.0
            for dx, dy, aperture_weight in offset_taps:
                sx, sy = x - dx, y - dy
                ix = min(w - 1, max(0, math.floor(sx + .5)))
                iy = min(h - 1, max(0, math.floor(sy + .5)))
                z_s = float(z[iy, ix])
                r_s = max_radius * min(1, abs(z_s - focus) / depth_scale)
                distance = math.hypot(dx, dy)
                weight = aperture_weight * smooth(-.75, .75, r_s - distance)
                if r_o < 1:
                    weight *= 1 - smooth(depth_tolerance, 2 * depth_tolerance,
                                         abs(z_s - float(z[y, x])))
                value = bilinear(source, sx, sy)
                rgb_sum += value[:3] * weight
                alpha_sum += value[3] * weight
                denominator += weight
            result[y, x] = finish(rgb_sum, alpha_sum, denominator)
    return result


def linear_codes(path):
    with Image.open(path) as image:
        assert image.mode == 'L' and not image.info.get('icc_profile')
        return np.asarray(ImageOps.exif_transpose(image), dtype=np.uint8)


class BokehOperationTest(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.root = Path(self.scratch.name)
        self.data = np.zeros((5, 7, 4), dtype=np.float32)
        self.data[..., 3] = 1
        self.data[2, 3] = [1, .55, .2, .7]
        self.data[0, 0] = [123/255, 45/255, 67/255, 0]
        self.data[3, 5] = [.1, .75, .35, .35]
        self.data[1, 1] = [.8, .2, .6, 1]
        self.before = self.data.copy()
        self.codes = np.full((5, 7), 25, dtype=np.uint8)
        self.codes[1:4, 2:5] = 140
        self.codes[2, 3] = 255
        Image.fromarray(self.codes, 'L').save(self.root / 'depth.png')
        self.z = self.codes.astype(np.float64) / 255

    def tearDown(self):
        self.scratch.cleanup()

    def apply(self, name, **parameters):
        return effects.apply(self.data, {'op': name, **parameters}, self.root)

    def test_lens_independent_tiny_reference_hidden_color_and_opposite_pairs(self):
        for parameters in ({'radius': 1.3, 'samples': 4, 'rotation': 17},
                           {'radius': 2.0, 'samples': 6, 'rotation': -31}):
            with self.subTest(parameters=parameters):
                actual = self.apply(LENS, **parameters)
                expected = lens_reference(self.data, **parameters)
                np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
                self.assertEqual(actual.dtype, np.float32)
                self.assertFalse(np.array_equal(actual, self.data))
                np.testing.assert_array_equal(self.data, self.before)
        sanitized = self.data.copy()
        sanitized[sanitized[..., 3] == 0, :3] = 0
        np.testing.assert_array_equal(self.apply(LENS, radius=1.3, samples=4),
                                      effects.apply(sanitized, {'op': LENS, 'radius': 1.3, 'samples': 4}, self.root))
        # A deliberately asymmetric source cannot be explained by one-sided taps.
        asymmetric = np.zeros((5, 7, 4), dtype=np.float32)
        asymmetric[..., 3] = 1
        asymmetric[2, 1, 0] = 1
        actual = effects.apply(asymmetric, {'op': LENS, 'radius': 1.1, 'samples': 4}, self.root)
        np.testing.assert_allclose(actual, lens_reference(asymmetric, 1.1, 4), rtol=0, atol=2e-6)
        self.assertGreater(actual[2, 0, 0], 0)
        self.assertGreater(actual[2, 2, 0], 0)

    def test_depth_independent_reference_focus_guard_nearest_and_alpha(self):
        parameters = {'depth': 'depth.png', 'focus': .8, 'depth_scale': .6,
                      'max_radius': 2.2, 'samples': 4, 'rotation': 19,
                      'depth_tolerance': .025}
        actual = self.apply(DEPTH, **parameters)
        expected = depth_reference(self.data, self.z, **{k: v for k, v in parameters.items() if k != 'depth'})
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
        self.assertEqual(actual.dtype, np.float32)
        np.testing.assert_array_equal(self.data, self.before)
        # The code-255/focus-1 pixel is exact even with hidden RGB and alpha zero.
        focused = self.data.copy()
        focused[2, 3] = [123/255, 45/255, 67/255, 0]
        parameters.update(focus=1)
        changed = effects.apply(focused, {'op': DEPTH, **parameters}, self.root)
        np.testing.assert_array_equal(changed[2, 3], focused[2, 3])
        self.assertTrue(np.all(changed[changed[..., 3] == 0][..., :3] >= 0))
        # Outside map geometry clamps, while RGBA remains transparent: this is
        # covered by the scalar reference at all four borders, not just interior.
        np.testing.assert_allclose(changed, depth_reference(
            focused, self.z, **{k: v for k, v in parameters.items() if k != 'depth'}), rtol=0, atol=2e-6)

    def test_exact_code_focus_neighbors_hidden_rgb_and_no_epsilon(self):
        codes = np.full(self.data.shape[:2], 140, dtype=np.uint8)
        codes[0, 0] = 25
        codes[0, 1] = 139
        codes[0, 2] = 141
        Image.fromarray(codes, 'L').save(self.root / 'focus-codes.png')
        focused = self.data.copy()
        focused[0, 0] = [.75, .35, .2, 1]
        focused[1, 1] = [123/255, 45/255, 67/255, 0]
        before = focused.copy()
        radii = 2.2 * np.clip(np.abs(codes.astype(np.float64)/255 - 140/255) / .6, 0, 1)
        self.assertGreater(radii[0, 0], 1)
        self.assertGreater(radii[0, 1], 0)
        self.assertGreater(radii[0, 2], 0)
        self.assertEqual(radii[1, 1], 0)
        for mode in ('sampled', 'quadratic'):
            with self.subTest(mode=mode, case='exact-140'):
                op = {'op': DEPTH, 'depth': 'focus-codes.png', 'focus': 140/255,
                      'depth_scale': .6, 'max_radius': 2.2, 'samples': 4,
                      'aperture': mode}
                changed = effects.apply(focused, op, self.root)
                np.testing.assert_array_equal(changed[1, 1], focused[1, 1])
                np.testing.assert_array_equal(focused, before)
                # A nonzero r_o does not promise incidental color change when
                # all non-center weights vanish. The genuinely defocused code
                # 25 control must change; exact code 140 alone gets identity.
                self.assertFalse(np.array_equal(changed[0, 0], before[0, 0]))
                self.assertGreater(float(np.abs(changed[0, 0] - before[0, 0]).sum()), 0)
            with self.subTest(mode=mode, case='no-focus-epsilon'):
                op['focus'] = 140/255 + 1e-9
                changed = effects.apply(focused, op, self.root)
                self.assertFalse(np.array_equal(changed[1, 1], before[1, 1]))
        np.testing.assert_array_equal(codes[1, 1] / 255, 140/255)

    def test_quadratic_selection_legacy_reference_and_enum(self):
        op = {'radius': 1.3, 'samples': 4, 'rotation': 17}
        np.testing.assert_array_equal(self.apply(LENS, **op),
                                      self.apply(LENS, aperture='sampled', **op))
        np.testing.assert_array_equal(
            self.apply(LENS, aperture='quadratic', **op),
            aperture.filter_aperture(self.data, 1.3))
        depth_op = {'depth': 'depth.png', 'focus': .8, 'depth_scale': .6,
                    'max_radius': 2.2, 'samples': 4, 'rotation': 19,
                    'depth_tolerance': .025}
        np.testing.assert_array_equal(self.apply(DEPTH, **depth_op),
                                      self.apply(DEPTH, aperture='sampled', **depth_op))
        actual = self.apply(DEPTH, aperture='quadratic', **depth_op)
        expected = depth_reference(self.data, self.z, focus=.8, depth_scale=.6,
                                   max_radius=2.2, depth_tolerance=.025,
                                   aperture_mode='quadratic')
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
        np.testing.assert_array_equal(self.apply(DEPTH, aperture='quadratic', **depth_op), actual)
        np.testing.assert_array_equal(self.data, self.before)
        for name in OPERATION_IDS:
            for mode in ('gaussian', '', None, True, 1):
                with self.subTest(name=name, mode=mode), self.assertRaises(ValueError):
                    self.apply(name, aperture=mode, **({'depth': 'depth.png'} if name == DEPTH else {}))

    def test_quadratic_impulse_linear_energy_and_continuity(self):
        impulse = np.zeros((31, 31, 4), dtype=np.float32)
        impulse[15, 15] = [1, 1, 1, 1]
        sampled = effects.apply(impulse, {'op': LENS, 'radius': 10, 'samples': 36,
                                          'rotation': 11}, self.root)
        quadratic = effects.apply(impulse, {'op': LENS, 'radius': 10,
                                            'aperture': 'quadratic'}, self.root)
        sampled_energy = sampled[..., :3] * sampled[..., 3:4]
        quadratic_energy = quadratic[..., :3] * quadratic[..., 3:4]
        self.assertAlmostEqual(float(sampled_energy.sum()), 3.0, delta=2e-6)
        self.assertAlmostEqual(float(quadratic_energy.sum()), 3.0, delta=2e-6)
        sampled_variation = (np.abs(np.diff(sampled_energy, axis=0)).sum() +
                             np.abs(np.diff(sampled_energy, axis=1)).sum())
        quadratic_variation = (np.abs(np.diff(quadratic_energy, axis=0)).sum() +
                               np.abs(np.diff(quadratic_energy, axis=1)).sum())
        self.assertLess(quadratic_variation, sampled_variation)
        self.assertGreater(np.count_nonzero(quadratic_energy[..., 0] > 1e-6),
                           np.count_nonzero(sampled_energy[..., 0] > 1e-6))
        np.testing.assert_array_equal(impulse[15, 15], [1, 1, 1, 1])

    def test_exact_identities_coordinates_and_float32_repeat(self):
        for name in OPERATION_IDS:
            parameters = {'radius': 0} if name == LENS else {
                'depth': 'depth.png', 'max_radius': 0, 'focus': .4}
            first = self.apply(name, **parameters)
            np.testing.assert_array_equal(first, self.data)
            self.assertIsNot(first, self.data)
            np.testing.assert_array_equal(first, self.apply(name, **parameters))
        for name, parameters in ((LENS, {'radius': 1.3, 'samples': 4, 'rotation': 17}),
                                 (DEPTH, {'depth': 'depth.png', 'focus': .8, 'depth_scale': .6,
                                          'max_radius': 1.3, 'samples': 4, 'rotation': 17})):
            first = self.apply(name, **parameters)
            second = self.apply(name, **parameters)
            np.testing.assert_array_equal(first, second)
            self.assertFalse(np.array_equal(first, self.data))
            np.testing.assert_array_equal(self.data, self.before)
        focused_codes = np.full((5, 7), 255, dtype=np.uint8)
        Image.fromarray(focused_codes, 'L').save(self.root / 'focus.png')
        focused = self.apply(DEPTH, depth='focus.png', focus=1, max_radius=13)
        np.testing.assert_array_equal(focused, self.data)
        # Integer-center (0,0) is the top-left source-center, with no +0.5 shift.
        np.testing.assert_array_equal(focused[0, 0], self.data[0, 0])
        xx, yy = common.pixel_area_centers((2, 2))
        self.assertEqual(list(zip(xx.ravel(), yy.ravel())), [(.5, .5), (1.5, .5), (.5, 1.5), (1.5, 1.5)])

    def test_lens_and_depth_bounds_types_versions_and_bad_arrays(self):
        for name in OPERATION_IDS:
            if name == LENS:
                valid_cases = (
                    {'radius': 0, 'samples': 4, 'rotation': -360},
                    {'radius': 32, 'samples': 64, 'rotation': 360},
                )
            else:
                valid_cases = (
                    {'depth': 'depth.png', 'focus': 0, 'depth_scale': .001,
                     'max_radius': 0, 'samples': 4, 'rotation': -360,
                     'depth_tolerance': .001},
                    {'depth': 'depth.png', 'focus': 1, 'depth_scale': 1,
                     'max_radius': 32, 'samples': 64, 'rotation': 360,
                     'depth_tolerance': 1},
                )
            for valid in valid_cases:
                with self.subTest(name=name, case='valid-extrema', parameters=valid):
                    self.assertEqual(self.apply(name, **valid).shape, self.data.shape)
            for version in (0, 2, True, '1', None):
                with self.subTest(name=name, version=version), self.assertRaises(ValueError):
                    registry.validate({'op': name, 'version': version})
            with self.subTest(name=name, missing='depth' if name == DEPTH else None):
                if name == DEPTH:
                    for bad in (None, '', 3, True, '/absolute/depth.png'):
                        with self.assertRaises(ValueError):
                            self.apply(name, depth=bad)
            for bad_array in (self.data.astype(np.float64), np.zeros((2, 2, 3), dtype=np.float32),
                              np.zeros((0, 2, 4), dtype=np.float32), self.data.astype(bool)):
                with self.subTest(name=name, array=bad_array.shape), self.assertRaises(ValueError):
                    op = {'op': name, 'radius': 0} if name == LENS else {'op': name, 'depth': 'depth.png', 'max_radius': 0}
                    effects.apply(bad_array, op, self.root)
            nonfinite = self.data.copy(); nonfinite[0, 0, 0] = np.nan
            with self.assertRaises(ValueError):
                effects.apply(nonfinite, {'op': name}, self.root)

        lens_cases = [('radius', -.01), ('radius', 32.01), ('samples', 3), ('samples', 65),
                      ('samples', 4.0), ('samples', True), ('rotation', -360.1), ('rotation', 360.1)]
        depth_cases = [('focus', -.01), ('focus', 1.01), ('depth_scale', 0), ('depth_scale', .0009),
                       ('depth_scale', 1.01), ('max_radius', -.01), ('max_radius', 32.01),
                       ('samples', 3), ('samples', 65), ('samples', 4.0), ('samples', False),
                       ('rotation', -360.1), ('rotation', 360.1),
                       ('depth_tolerance', 0), ('depth_tolerance', .0009), ('depth_tolerance', 1.01)]
        for name, cases in ((LENS, lens_cases), (DEPTH, depth_cases)):
            numeric = {key for key, value in cases if key != 'samples'}
            for key in numeric:
                cases.extend((key, bad) for bad in (True, float('nan'), float('inf'), None, '0.5'))
            for key, value in cases:
                with self.subTest(name=name, key=key, value=value), self.assertRaises(ValueError):
                    parameters = {key: value}
                    if name == DEPTH:
                        parameters['depth'] = 'depth.png'
                    self.apply(name, **parameters)

    def test_registry_records_are_canonical_and_versioned(self):
        records = registry.records()
        self.assertTrue(set(OPERATION_IDS).issubset(records))
        for name in OPERATION_IDS:
            record = records[name]
            self.assertEqual(record['schema_version'], 1)
            self.assertEqual(record['algorithm_version'], 1)
            self.assertEqual(record['family'], 'bokeh')
            self.assertEqual(record['module'], 'bokeh.py')
            self.assertEqual(record['alpha_behavior'], 'filter')
            self.assertEqual(record['determinism'], 'none')
            self.assertEqual(record['dependencies'], ['Pillow>=10.1', 'numpy>=1.24'])
            self.assertEqual(record['cpu_tolerance'], {'rtol': 0, 'atol': .00002, 'png_code_max': 1})
            self.assertIn('O(HW*(2*samples+1))', record['limits'])
            self.assertEqual(record['parameters']['samples']['max'], 64)
            self.assertEqual(record['parameters']['aperture']['default'], 'sampled')
            self.assertEqual(record['parameters']['aperture']['enum'], ['sampled', 'quadratic'])
            self.assertIn('quadratic', record['limits'])
        self.assertNotIn('seed', records[LENS]['parameters'])
        self.assertNotIn('seed', records[DEPTH]['parameters'])


class MaskBackendTest(unittest.TestCase):
    def test_zero_partial_masks_and_explicit_cpu_gpu_request_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rng = np.random.Generator(np.random.PCG64(880))
            encoded = rng.integers(0, 256, (5, 7, 4), dtype=np.uint8)
            # Exact-zero controls avoid the subsequent source-over division's
            # possible 1-ULP round trip on a transparent canvas. Semi-transparent
            # samples remain in partial/full coverage columns.
            encoded[:, :2, 3] = 255
            encoded[0, 0] = [123, 45, 67, 0]
            Image.fromarray(encoded, 'RGBA').save(root / 'source.png')
            Image.fromarray(np.full((5, 7), 25, dtype=np.uint8), 'L').save(root / 'depth.png')
            mask = np.full((5, 7), 255, dtype=np.uint8)
            mask[:, :2] = 0
            mask[:, 2:4] = 128
            rgba_mask = np.zeros((5, 7, 4), dtype=np.uint8)
            rgba_mask[..., 0] = mask; rgba_mask[..., 3] = 255
            Image.fromarray(rgba_mask, 'RGBA').save(root / 'mask.png')
            source = luma.load(root / 'source.png')
            coverage = luma.coverage('mask.png', root, [7, 5])
            for name in OPERATION_IDS:
                op = {'op': name, 'samples': 4, 'rotation': 11, 'mask': 'mask.png'}
                if name == LENS:
                    op['radius'] = 1.4
                else:
                    op.update(depth='depth.png', focus=1, depth_scale=.6, max_radius=1.4)
                recipe = {'version': 1, 'size': [7, 5], 'layers': [
                    {'type': 'image', 'path': 'source.png', 'operations': [op]}]}
                actual, events = luma.render(recipe, root, 'gpu')
                unmasked = {key: value for key, value in op.items() if key != 'mask'}
                changed = effects.apply(source, unmasked, root)
                expected = luma.straight(luma.premultiply(changed) * coverage[..., None] +
                                         luma.premultiply(source) * (1 - coverage[..., None]))
                expected[coverage == 0] = source[coverage == 0]
                np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
                np.testing.assert_array_equal(actual[coverage == 0], source[coverage == 0])
                np.testing.assert_array_equal(actual[0, 0], source[0, 0])
                self.assertEqual(list(np.asarray(Image.open(root / 'source.png'))[0, 0]), [123, 45, 67, 0])
                self.assertEqual(events[0]['backend'], 'cpu')
                self.assertEqual(events[0]['reason'], 'unsupported GPU operation or format')
                self.assertEqual(events[0]['algorithm_version'], 1)


class FixtureNumericTest(unittest.TestCase):
    def test_bok01_independent_73_tap_impulses_energy_flat_and_outside_alpha(self):
        root = FIXTURES / 'BOK-01'
        source = luma.load(root / 'input.png')
        parameters = {'radius': 10, 'samples': 36, 'rotation': 11}
        actual = effects.apply(source, {'op': LENS, **parameters}, root)
        lights = ((27, 28), (78, 23), (131, 42), (31, 124), (126, 126))
        for x, y in lights:
            with self.subTest(light=(x, y)):
                # The authored sub-pixel light is a 2x2 bilinear footprint. The
                # reference uses its actual four premultiplied impulses, with no
                # production aperture/sampling code and no PNG output quantization.
                tiny = np.zeros((29, 29, 4), dtype=np.float32)
                tiny[13:15, 13:15] = source[y:y+2, x:x+2]
                reference = lens_reference(tiny, **parameters)
                expected_premul = reference[..., :3] * reference[..., 3:4]
                observed = actual[y-13:y+16, x-13:x+16, :3]
                np.testing.assert_allclose(observed, expected_premul, rtol=0, atol=2e-6)
                expected_energy = (source[y:y+2, x:x+2, :3] * source[y:y+2, x:x+2, 3:4]).sum()
                self.assertAlmostEqual(float(expected_premul.sum()), float(expected_energy), delta=2e-6)
        flat = np.full((19, 21, 4), [.18, .31, .42, 1], dtype=np.float32)
        blurred = effects.apply(flat, {'op': LENS, **parameters}, root)
        self.assertLess(abs(float(blurred[5:-5, 5:-5, :3].mean() - flat[5:-5, 5:-5, :3].mean())), 2e-5)
        impulse = np.zeros((31, 31, 4), dtype=np.float32); impulse[15, 15] = 1
        energies = []
        for rotation in (11, 137):
            changed = effects.apply(impulse, {'op': LENS, 'radius': 10, 'samples': 36, 'rotation': rotation}, root)
            energies.append(float((changed[..., :3] * changed[..., 3:4]).sum()))
        self.assertAlmostEqual(energies[0], energies[1], delta=2e-6)
        edge = np.zeros((5, 5, 4), dtype=np.float32); edge[0, 0] = [.8, .5, .2, 1]
        edge_actual = effects.apply(edge, {'op': LENS, 'radius': 1.2, 'samples': 4}, root)
        edge_expected = lens_reference(edge, 1.2, 4)
        np.testing.assert_allclose(edge_actual, edge_expected, rtol=0, atol=2e-6)
        self.assertLess(edge_actual[0, 0, 3], 1)
        with Image.open(root / 'output.png') as output:
            self.assertEqual(output.size, (161, 161))
            self.assertEqual(output.info.get('icc_profile'), luma.SRGB)

    def test_bok02_raw_depth_radii_focus_identity_variance_and_reference(self):
        root = FIXTURES / 'BOK-02'
        codes = linear_codes(root / 'depth.png')
        self.assertEqual(codes.shape, (160, 240))
        self.assertEqual(int(codes[34, 64]), 255)
        self.assertEqual(int(codes[62, 123]), 140)
        self.assertEqual(int(codes[18, 155]), 25)
        self.assertTrue({25, 140, 255}.issubset(set(np.unique(codes))))
        # Raw code/255 only; this is intentionally far from an sRGB-decoded value.
        self.assertEqual(float(codes[34, 64] / 255), 1.0)
        self.assertNotAlmostEqual(float(common.srgb_to_linear(np.array(140/255))), 140/255)
        radius = lambda code: 13 * min(1, abs(float(code) / 255 - 1) / .60)
        self.assertEqual(radius(255), 0)
        self.assertAlmostEqual(radius(140), 1495/153, places=12)
        self.assertEqual(radius(25), 13)
        self.assertLess(radius(255), radius(140)); self.assertLess(radius(140), radius(25))

        previous = luma.load(root / 'previous.png')
        op = {'op': DEPTH, 'depth': 'depth.png', 'focus': 1.0, 'depth_scale': .60,
              'max_radius': 13, 'samples': 24, 'rotation': 0, 'depth_tolerance': .025}
        changed = effects.apply(previous, op, root)
        near = codes == 255
        np.testing.assert_array_equal(changed[near], previous[near])
        self.assertGreater(float(changed[~near].std()), 0)
        # Normalized far-field crop: no edge or mid-plane ambiguity.
        far_data = previous[8:39, 146:190].copy()
        far_codes = codes[8:39, 146:190]
        self.assertTrue(np.all(far_codes == 25))
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            Image.fromarray(far_codes, 'L').save(temporary / 'depth.png')
            far_op = dict(op); far_op['depth'] = 'depth.png'
            far_actual = effects.apply(far_data, far_op, temporary)
        far_expected = depth_reference(far_data, far_codes.astype(np.float64)/255,
                                       focus=1, depth_scale=.6, max_radius=13,
                                       samples=24, rotation=0, depth_tolerance=.025)
        np.testing.assert_allclose(far_actual, far_expected, rtol=0, atol=2e-5)
        self.assertLess(float(common.luminance(far_actual[..., :3]).var()),
                        float(common.luminance(far_data[..., :3]).var()))
        np.testing.assert_allclose(far_actual.mean(axis=(0, 1)), far_expected.mean(axis=(0, 1)), atol=2e-6, rtol=0)
        protected = luma.coverage('mask.png', root, [240, 160]) == 0
        rendered = np.asarray(Image.open(root / 'output.png'))
        png_previous = luma.png_image(previous)
        np.testing.assert_array_equal(rendered[protected], np.asarray(png_previous)[protected])

    def test_bok03_same_tap_reference_transparent_rgb_and_hidden_mask(self):
        root = FIXTURES / 'BOK-03'
        source = luma.load(root / 'cutout.png')
        codes = linear_codes(root / 'depth-cutout.png')
        self.assertEqual(int(codes[64, 140]), 255)
        self.assertEqual(int(codes[64, 141]), 25)
        self.assertTrue(np.any(source[..., 3] == 0) and np.any((source[..., 3] > 0) & (source[..., 3] < 1)))
        hidden_linear = np.concatenate((common.srgb_to_linear(np.array([123, 45, 67], dtype=np.float32)/255), [0]))
        np.testing.assert_allclose(source[0, 0], hidden_linear, atol=1e-7)
        # A difficult native boundary crop, compared before PNG quantization.
        box = (60, 137, 72, 147)  # top, left, bottom, right
        top, left, bottom, right = box
        data = source[top:bottom, left:right].copy()
        raw = codes[top:bottom, left:right]
        parameters = {'focus': 1, 'depth_scale': .55, 'max_radius': 9,
                      'samples': 24, 'rotation': 7, 'depth_tolerance': .025}
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            Image.fromarray(raw, 'L').save(temporary / 'depth.png')
            actual = effects.apply(data, {'op': DEPTH, 'depth': 'depth.png', **parameters}, temporary)
        expected = depth_reference(data, raw.astype(np.float64)/255, **parameters)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-5)
        transparent = actual[..., 3] == 0
        np.testing.assert_array_equal(actual[..., :3][transparent], 0)
        np.testing.assert_allclose(actual[..., 3], expected[..., 3], rtol=0, atol=2e-6)
        # The full masked layer uses the established red*alpha coverage path.
        spec = json.loads((root / 'cutout-layer-recipe.json').read_text())
        masked, events = luma.render(spec, root, 'cpu')
        operation = spec['layers'][0]['operations'][0]
        unmasked = {key: value for key, value in operation.items() if key != 'mask'}
        changed = effects.apply(source, unmasked, root)
        coverage = luma.coverage(operation['mask'], root, [192, 128])
        expected_masked = luma.straight(luma.premultiply(changed) * coverage[..., None] +
                                        luma.premultiply(source) * (1-coverage[..., None]))
        expected_masked[coverage == 0] = source[coverage == 0]
        np.testing.assert_allclose(masked, expected_masked, rtol=0, atol=2e-6)
        np.testing.assert_array_equal(masked[coverage == 0], source[coverage == 0])
        hidden = (source[..., 3] == 0) & (coverage == 0)
        self.assertTrue(hidden.any())
        np.testing.assert_allclose(masked[hidden], np.tile(hidden_linear, (hidden.sum(),1)), atol=1e-7)
        self.assertEqual(events[0]['backend'], 'cpu')
        # Opaque near-core pixels do not let an independently blurred backing punch through.
        for previous_name, output_name in (('previous.png','output.png'),
                                           ('charcoal-previous.png','charcoal-output.png')):
            previous = np.asarray(Image.open(root / previous_name))
            output = np.asarray(Image.open(root / output_name))
            core = (codes == 255) & (source[..., 3] == 1)
            np.testing.assert_array_equal(output[core], previous[core])

    def test_baseline_recipes_remain_sampled_and_primaries_select_quadratic(self):
        for fixture_id in ('BOK-01', 'BOK-02', 'BOK-03'):
            root = FIXTURES / fixture_id
            baseline = json.loads((root / 'baseline-recipe.json').read_text())
            primary = json.loads((root / 'recipe.json').read_text())
            baseline_ops = [op for layer in baseline['layers'] for op in layer.get('operations', [])
                            if op['op'] in OPERATION_IDS]
            primary_ops = [op for layer in primary['layers'] for op in layer.get('operations', [])
                           if op['op'] in OPERATION_IDS]
            self.assertTrue(all(op.get('aperture', 'sampled') == 'sampled' for op in baseline_ops))
            self.assertTrue(all(op.get('aperture') == 'quadratic' for op in primary_ops))
            self.assertNotEqual((root / 'baseline.png').read_bytes(), (root / 'output.png').read_bytes())
            manifest = json.loads((root / 'manifest.json').read_text())
            self.assertTrue(any(branch['recipe'] == 'baseline-recipe.json'
                                for branch in manifest['alternatives']))
        root = FIXTURES / 'BOK-03'
        charcoal_baseline = json.loads((root / 'charcoal-baseline-recipe.json').read_text())
        charcoal = json.loads((root / 'charcoal-recipe.json').read_text())
        self.assertTrue(all(op.get('aperture', 'sampled') == 'sampled'
                            for layer in charcoal_baseline['layers']
                            for op in layer.get('operations', []) if op['op'] in OPERATION_IDS))
        self.assertTrue(all(op.get('aperture') == 'quadratic' for layer in charcoal['layers']
                            for op in layer.get('operations', []) if op['op'] in OPERATION_IDS))
        self.assertNotEqual((root / 'charcoal-baseline.png').read_bytes(),
                            (root / 'charcoal-output.png').read_bytes())


class InstalledFixtureTest(unittest.TestCase):
    def render(self, script, recipe, output, backend='cpu'):
        return subprocess.run([sys.executable, '-B', str(script), 'render', str(recipe), str(output),
                               '--backend', backend], text=True, capture_output=True)

    def test_installed_primary_alternative_edit_repeat_readonly_sources_and_fallback(self):
        self.assertEqual(sorted(path.name for path in FIXTURES.iterdir() if path.is_dir()),
                         ['BOK-01', 'BOK-02', 'BOK-03'])
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            installed = scratch / 'installed/helix-luma'
            shutil.copytree(SKILL, installed)
            script = installed / 'scripts/luma.py'
            for fixture_id in ('BOK-01', 'BOK-02', 'BOK-03'):
                root = installed / 'examples/flagship/bokeh' / fixture_id
                manifest = json.loads((root / 'manifest.json').read_text())
                source_paths = [root / name for name in manifest['source_sha256']]
                for path in source_paths:
                    path.chmod(0o444)
                before = {path: hashlib.sha256(path.read_bytes()).digest() for path in source_paths}
                for branch in [manifest, *manifest['alternatives']]:
                    with self.subTest(fixture=fixture_id, branch=branch['id']):
                        first = scratch / f"{branch['id']}-first.png"
                        second = scratch / f"{branch['id']}-second.png"
                        completed = self.render(script, root / branch['recipe'], first)
                        self.assertEqual(completed.returncode, 0, completed.stderr)
                        self.assertEqual(self.render(script, root / branch['recipe'], second).returncode, 0)
                        self.assertEqual(first.read_bytes(), second.read_bytes())
                        runtime = {'python': platform.python_version(), 'pillow': PIL.__version__, 'numpy': np.__version__}
                        if all(manifest['runtime'][key] == value for key, value in runtime.items()):
                            self.assertEqual(first.read_bytes(), (root / branch['output']).read_bytes())
                            self.assertEqual(hashlib.sha256(first.read_bytes()).hexdigest(), branch['expected']['sha256'])
                        with Image.open(first) as output:
                            self.assertEqual(list(output.size), branch['expected']['size'])
                            self.assertEqual(output.info.get('icc_profile'), luma.SRGB)
                        previous = scratch / f"{branch['id']}-previous.png"
                        previous_recipe = root / branch['previous'].replace('.png', '-recipe.json')
                        self.assertEqual(self.render(script, previous_recipe, previous).returncode, 0)
                        self.assertEqual(previous.read_bytes(), (root / branch['previous']).read_bytes())
                        refused = self.render(script, root / branch['recipe'], first)
                        original = first.read_bytes()
                        self.assertEqual(refused.returncode, 2)
                        self.assertEqual(first.read_bytes(), original)
                        gpu = scratch / f"{branch['id']}-gpu.png"
                        requested = self.render(script, root / branch['recipe'], gpu, 'gpu')
                        self.assertEqual(requested.returncode, 0, requested.stderr)
                        self.assertEqual(gpu.read_bytes(), first.read_bytes())
                        for event in json.loads(requested.stdout)['events']:
                            if event.get('op', '').startswith('flagship.'):
                                self.assertEqual(event['backend'], 'cpu')
                                self.assertEqual(event['reason'], 'unsupported GPU operation or format')
                                self.assertEqual(event['algorithm_version'], 1)
                edited = scratch / f'{fixture_id}-edited.png'
                result = self.render(script, root / 'edit-recipe.json', edited)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(edited.read_bytes(), (root / 'edited.png').read_bytes())
                self.assertNotEqual(edited.read_bytes(), (root / 'output.png').read_bytes())
                self.assertEqual(before, {path: hashlib.sha256(path.read_bytes()).digest() for path in source_paths})
                for path in source_paths:
                    path.chmod(0o644)
            self.assertFalse(list(installed.rglob('__pycache__')), 'python -B installed copy emitted bytecode')

    def test_edited_mask_regions_and_meaningful_parameter_changes(self):
        expected = {
            'BOK-01': ('radius', 10, 14, (slice(74, 91), slice(3, 84))),
            'BOK-02': ('max_radius', 13, 17, (slice(136, 158), slice(9, 38))),
            'BOK-03': ('max_radius', 9, 13, (slice(51, 74), slice(58, 135))),
        }
        for fixture_id, (key, original_value, edited_value, region) in expected.items():
            root = FIXTURES / fixture_id
            primary = json.loads((root / 'recipe.json').read_text())
            edited = json.loads((root / 'edit-recipe.json').read_text())
            primary_ops = [op for layer in primary['layers'] for op in layer.get('operations', [])
                           if op['op'] in OPERATION_IDS]
            edited_ops = [op for layer in edited['layers'] for op in layer.get('operations', [])
                          if op['op'] in OPERATION_IDS]
            self.assertTrue(any(op.get(key) == original_value for op in primary_ops))
            self.assertTrue(any(op.get(key) == edited_value for op in edited_ops))
            previous = np.asarray(Image.open(root / 'previous.png'))
            changed = np.asarray(Image.open(root / 'edited.png'))
            np.testing.assert_array_equal(changed[region], previous[region])
            self.assertFalse(np.array_equal(changed, np.asarray(Image.open(root / 'output.png'))))

    def assert_negative_cli(self, script, root, label, spec, expected_error, scratch, hashes):
        """Exercise valid resources and exact bokeh errors on both output states."""
        recipe_path = root / f'.negative-{label}.json'
        recipe_path.write_text(json.dumps(spec))
        self.addCleanup(recipe_path.unlink, missing_ok=True)
        try:
            for preserved in (False, True):
                output = scratch / f'{label}-{ "existing" if preserved else "absent"}.png'
                sentinel = b'preexisting-output-must-not-change'
                if preserved:
                    output.write_bytes(sentinel)
                else:
                    output.unlink(missing_ok=True)
                result = self.render(script, recipe_path, output)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(expected_error, result.stderr, 'CLI failed for an unrelated/missing input')
                self.assertNotIn('Traceback', result.stderr)
                if preserved:
                    self.assertTrue(output.is_file())
                    self.assertEqual(output.read_bytes(), sentinel)
                else:
                    self.assertFalse(output.exists())
                for path, digest in hashes.items():
                    self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), digest)
        finally:
            recipe_path.unlink(missing_ok=True)

    def test_positive_source_and_installed_recipe_reproduces_committed_png(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            installed = scratch / 'installed/helix-luma'
            shutil.copytree(SKILL, installed)
            kits = ((SCRIPTS, FIXTURES / 'BOK-02'),
                    (installed / 'scripts', installed / 'examples/flagship/bokeh/BOK-02'))
            for label, (scripts, root) in enumerate(kits):
                manifest = json.loads((root / 'manifest.json').read_text())
                paths = [root / name for name in manifest['source_sha256']]
                before = {path: hashlib.sha256(path.read_bytes()).digest() for path in paths}
                output = scratch / f'positive-{label}.png'
                repeat = scratch / f'positive-{label}-repeat.png'
                for destination in (output, repeat):
                    result = self.render(scripts / 'luma.py', root / 'recipe.json', destination)
                    self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(output.read_bytes(), repeat.read_bytes())
                self.assertEqual(output.read_bytes(), (root / 'output.png').read_bytes())
                self.assertEqual(before, {path: hashlib.sha256(path.read_bytes()).digest() for path in paths})

    def test_negative_cli_parameters_versions_and_depth_maps_leave_no_output(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            installed = scratch / 'installed/helix-luma'
            shutil.copytree(SKILL, installed)
            kits = ((SCRIPTS, FIXTURES), (installed / 'scripts', installed / 'examples/flagship/bokeh'))
            for kit_index, (scripts, fixtures) in enumerate(kits):
                for fixture_id in ('BOK-01', 'BOK-02', 'BOK-03'):
                    root = fixtures / fixture_id
                    base = json.loads((root / 'recipe.json').read_text())
                    manifest = json.loads((root / 'manifest.json').read_text())
                    hashes = {root / name: hashlib.sha256((root / name).read_bytes()).digest()
                              for name in manifest['source_sha256']}
                    invalid_cases = [
                        ('version', 'version', 2, 'algorithm version'),
                        ('aperture', 'aperture', 'gaussian', 'invalid aperture'),
                        ('samples', 'samples', 3, 'invalid samples'),
                        ('rotation', 'rotation', True, 'invalid rotation'),
                    ]
                    if fixture_id == 'BOK-01':
                        invalid_cases.append(('radius', 'radius', -1, 'invalid radius'))
                    else:
                        invalid_cases.extend((
                            ('focus', 'focus', -.1, 'invalid focus'),
                            ('depth-scale', 'depth_scale', float('nan'), 'invalid depth_scale'),
                        ))
                    for label, key, value, expected in invalid_cases:
                        invalid = copy.deepcopy(base)
                        operation = next(op for layer in invalid['layers'] for op in layer.get('operations', [])
                                          if op['op'] in OPERATION_IDS)
                        operation[key] = value
                        self.assert_negative_cli(scripts / 'luma.py', root,
                                                 f'{kit_index}-{fixture_id}-{label}', invalid,
                                                 expected, scratch, hashes)
                root = fixtures / 'BOK-02'
                base = json.loads((root / 'recipe.json').read_text())
                manifest = json.loads((root / 'manifest.json').read_text())
                hashes = {root / name: hashlib.sha256((root / name).read_bytes()).digest()
                          for name in manifest['source_sha256']}
                with Image.open(root / 'depth.png') as source:
                    oriented = ImageOps.exif_transpose(source)
                auxiliaries = {}
                for label in ('wrong-size.png', 'rgb-depth.png', 'profiled-depth.png', 'wrong-mask.png'):
                    path = root / f'.negative-{label}'
                    if label == 'wrong-size.png':
                        Image.new('L', (3, 3), 25).save(path)
                    elif label == 'rgb-depth.png':
                        Image.new('RGB', oriented.size, (25, 25, 25)).save(path)
                    elif label == 'profiled-depth.png':
                        oriented.save(path, icc_profile=luma.SRGB)
                    else:
                        Image.new('RGBA', (3, 3), (255, 0, 0, 255)).save(path)
                    auxiliaries[label] = path
                    self.addCleanup(path.unlink, missing_ok=True)
                map_cases = [
                    ('wrong-size.png', 'depth map dimensions must match layer'),
                    ('rgb-depth.png', 'depth map must be 8-bit L'),
                    ('profiled-depth.png', 'depth map must be an untagged PNG'),
                    ('missing.png', 'missing depth PNG'),
                ]
                for label, expected in map_cases:
                    invalid = copy.deepcopy(base)
                    operation = next(op for layer in invalid['layers'] for op in layer.get('operations', [])
                                      if op['op'] == DEPTH)
                    operation['depth'] = f'.negative-{label}' if label != 'missing.png' else label
                    self.assert_negative_cli(scripts / 'luma.py', root,
                                             f'{kit_index}-BOK-02-{label}', invalid,
                                             expected, scratch, hashes)
                invalid = copy.deepcopy(base)
                operation = next(op for layer in invalid['layers'] for op in layer.get('operations', [])
                                  if op['op'] == DEPTH)
                operation['mask'] = '.negative-wrong-mask.png'
                self.assert_negative_cli(scripts / 'luma.py', root,
                                         f'{kit_index}-BOK-02-wrong-mask', invalid,
                                         'mask dimensions must match layer', scratch, hashes)

    def test_icc_exif_routes_provenance_stage_dag_and_review_metadata(self):
        generator_hash = hashlib.sha256((FIXTURES / 'generate.py').read_bytes()).hexdigest()
        for fixture_id, seed in (('BOK-01',301),('BOK-02',302),('BOK-03',303)):
            root = FIXTURES / fixture_id
            manifest = json.loads((root / 'manifest.json').read_text())
            self.assertEqual(manifest['schema_version'], 1)
            self.assertEqual(manifest['seed'], seed)
            self.assertEqual(manifest['generator']['sha256'], generator_hash)
            self.assertEqual(manifest['license_permission']['spdx'], 'CC0-1.0')
            self.assertIn('CC0', (FIXTURES / 'generate.py').read_text().split('\n', 8)[1])
            self.assertEqual(manifest['expected']['size'], {'BOK-01':[161,161],'BOK-02':[240,160],'BOK-03':[192,128]}[fixture_id])
            for name, digest in manifest['source_sha256'].items():
                self.assertEqual(hashlib.sha256((root / name).read_bytes()).hexdigest(), digest)
            for branch in [manifest, *manifest['alternatives']]:
                for key in ('input','previous','recipe','output'):
                    self.assertTrue((root / branch[key]).is_file(), (fixture_id, branch.get('id'), key))
                self.assertNotEqual(branch['previous'], branch['output'])
                self.assertEqual(branch['review']['status'], 'reviewed-local')
                self.assertIn('_observed', branch['review']['reviewer'])
                self.assertTrue(branch['review']['notes'])
                self.assertTrue(branch['review']['date'])
                if branch.get('alternative_branch'):
                    self.assertFalse(any(branch['previous'] == other['output'] for other in manifest['alternatives']))
            self.assertTrue((root / manifest['evidence']['contact_sheet']).is_file())
            self.assertTrue((root / manifest['evidence']['mask_overlay']).is_file())
            for crop in manifest['evidence']['native_crops']:
                self.assertTrue((root / crop).is_file())
                self.assertIn(crop, manifest['evidence']['crop_boxes_native'])
        with Image.open(FIXTURES / 'BOK-02/depth.png') as depth:
            self.assertEqual(depth.getexif().get(274), 6)
            self.assertFalse(depth.info.get('icc_profile'))
            self.assertEqual(depth.mode, 'L')
            self.assertEqual(ImageOps.exif_transpose(depth).size, (240,160))
        # The BOK-03 receiving layers exercise normal ICC + EXIF input, while
        # the adjacent raw maps on the same canvas remain non-color data.
        for filename in ('white-receiver.jpg', 'charcoal-receiver.jpg'):
            with Image.open(FIXTURES / 'BOK-03' / filename) as source:
                self.assertEqual(source.size, (128,192))
                self.assertEqual(source.getexif().get(274), 6)
                self.assertTrue(source.info.get('icc_profile'))
                self.assertEqual(ImageOps.exif_transpose(source).size, (192,128))
        loaded = common.load_data_png(FIXTURES / 'BOK-02/depth.png', (240,160), 'depth')
        expected = linear_codes(FIXTURES / 'BOK-02/depth.png').astype(np.float32)/255
        np.testing.assert_array_equal(loaded, expected)

    @unittest.skipUnless(os.environ.get('HELIX_BOKEH_STRESS') == '1', 'opt-in 2 MP bokeh performance smoke')
    def test_two_megapixel_default_and_maximum_aperture_smoke(self):
        data = np.zeros((1080, 1920, 4), dtype=np.float32)
        data[300:780, 640:1280, :3] = 1; data[..., 3] = 1
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            codes = np.full((1080,1920), 25, dtype=np.uint8)
            codes[300:780, 640:1280] = 255
            Image.fromarray(codes, 'L').save(root / 'depth.png')
            for name in OPERATION_IDS:
                for samples, maximum in ((24, False), (64, True)):
                    with self.subTest(name=name, samples=samples):
                        op = {'op': name, 'samples': samples}
                        if name == LENS:
                            op['radius'] = 32 if maximum else 8
                        else:
                            op.update(depth='depth.png', max_radius=32 if maximum else 12,
                                      focus=1, depth_scale=.6)
                        start = time.perf_counter()
                        result = effects.apply(data, op, root)
                        elapsed = time.perf_counter() - start
                        self.assertEqual(result.shape, data.shape)
                        self.assertTrue(np.isfinite(result).all())
                        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                        print(f'PERF {name} samples={samples} max={maximum} seconds={elapsed:.3f} '
                              f'process_peak_rss={peak/1024:.1f}MiB gathers={data.shape[0]*data.shape[1]*(2*samples+1)} '
                              'strategy=64-row-tiles-float64-premultiplied-rgba')


if __name__ == '__main__':
    unittest.main()
