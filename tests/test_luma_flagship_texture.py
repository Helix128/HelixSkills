"""Numerical, fixture and installed-CLI checks for flagship grain and paper."""
import copy
import hashlib
import io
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
from unittest import mock

import numpy as np
import PIL
from PIL import Image, ImageCms, ImageOps

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / 'skills/helix-luma'
SCRIPTS = SKILL / 'scripts'
FIXTURES = SKILL / 'examples/flagship/texture'
sys.path.insert(0, str(SCRIPTS))
import effects
import luma
from flagship import common, registry, texture

GRAIN = 'flagship.texture.grain'
PAPER = 'flagship.texture.paper'
OPERATION_IDS = (GRAIN, PAPER)
FIXTURE_SEEDS = {'GRA-01': 401, 'GRA-02': 402, 'GRA-03': 403}


def reference_grain(data, op):
    """Independent scalar/two-dimensional-tap grain reference for tiny arrays."""
    amount = op.get('amount', .06)
    sigma = op.get('sigma', .65)
    chroma = op.get('chroma', 0)
    highlight = op.get('highlight_protection', .5)
    seed = op.get('seed', 0)
    if amount == 0:
        return data.copy()
    h, w = data.shape[:2]
    radius = math.ceil(3 * sigma)
    if sigma:
        distances = np.arange(-radius, radius + 1, dtype=np.float64)
        kernel = np.exp(-distances * distances / (2 * sigma * sigma))
        kernel /= kernel.sum()
        divisor = float(np.sum(kernel * kernel))
    rng = np.random.Generator(np.random.PCG64(seed))
    fields = []
    mono = np.zeros((h, w), dtype=np.float64)
    for _ in range(3):
        extended = rng.standard_normal((h + 2 * radius, w + 2 * radius),
                                       dtype=np.float64).astype(np.float32)
        field = np.zeros((h, w), dtype=np.float64)
        for y in range(h):
            for x in range(w):
                if sigma:
                    for dy in range(-radius, radius + 1):
                        for dx in range(-radius, radius + 1):
                            field[y, x] += (float(extended[y + radius + dy, x + radius + dx]) *
                                            kernel[dy + radius] * kernel[dx + radius] / divisor)
                else:
                    field[y, x] = float(extended[y, x])
        mono += field
        fields.append(field.astype(np.float32) if chroma else field)
    mono /= 3
    compensation = 1 / math.sqrt(1 / 3 + 2 / 3 * chroma * chroma)
    if chroma:
        noise = ((1 - chroma) * mono[..., None] +
                 chroma * np.stack(fields, axis=-1).astype(np.float64)) * compensation
    else:
        noise = np.broadcast_to((mono * compensation)[..., None], (h, w, 3))
    result = data.copy()
    for y in range(h):
        for x in range(w):
            if data[y, x, 3] == 0:
                continue
            luminance = float(np.dot(data[y, x, :3], [.2126, .7152, .0722]))
            t = min(1, max(0, (luminance - .5) / .5))
            protection = 1 - highlight * t * t * (3 - 2 * t)
            result[y, x, :3] = np.clip(
                data[y, x, :3].astype(np.float64) + amount * protection * noise[y, x], 0, 1)
    return result.astype(np.float32)


def reference_hash(ix, iy, seed):
    mask = 2 ** 32 - 1
    h = ((ix & mask) * 0x1f123bb5 ^ (iy & mask) * 0x5f356495 ^ seed) & mask
    h ^= h >> 16
    h = h * 0x7feb352d & mask
    h ^= h >> 15
    h = h * 0x846ca68b & mask
    h ^= h >> 16
    return float(np.float32((h >> 8) / 16777216))


def reference_value(x, y, seed):
    x0, y0 = math.floor(x), math.floor(y)
    tx, ty = x - x0, y - y0
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    a = reference_hash(x0, y0, seed)
    b = reference_hash(x0 + 1, y0, seed)
    c = reference_hash(x0, y0 + 1, seed)
    d = reference_hash(x0 + 1, y0 + 1, seed)
    return float(np.float32((a * (1 - tx) + b * tx) * (1 - ty) +
                            (c * (1 - tx) + d * tx) * ty))


def reference_fbm(x, y, seed, octaves, lacunarity, gain):
    total = 0.0
    amplitude_sum = 0.0
    for octave in range(octaves):
        amplitude = gain ** octave
        frequency = lacunarity ** octave
        octave_seed = (seed + octave * 0x9e3779b9) & 0xffffffff
        total += reference_value(x * frequency, y * frequency, octave_seed) * amplitude
        amplitude_sum += amplitude
    return float(np.float32(total / amplitude_sum))


def reference_height(shape, op):
    h, w = shape
    result = np.zeros((h, w), dtype=np.float32)
    for y in range(h):
        for x in range(w):
            px, py = x + .5, y + .5
            base = float(np.float32(2 * reference_fbm(
                px / op.get('scale', 18), py / op.get('scale', 18), op.get('seed', 0),
                op.get('octaves', 4), op.get('lacunarity', 2), op.get('gain', .5)) - 1))
            fiber = float(np.float32(2 * reference_value(
                px / op.get('fiber_length', 48), py / op.get('fiber_width', 1.5),
                op.get('seed', 0) ^ 0xa53a9e71) - 1))
            blend = op.get('fiber', .35)
            result[y, x] = (1 - blend) * base + blend * fiber
    return result


def reference_relief(height):
    h, w = height.shape
    result = np.zeros((h, w), dtype=np.float32)
    for y in range(h):
        for x in range(w):
            dx = (float(height[y, min(w - 1, x + 1)]) -
                  float(height[y, max(0, x - 1)])) / 2
            dy = (float(height[min(h - 1, y + 1), x]) -
                  float(height[max(0, y - 1), x])) / 2
            result[y, x] = np.clip(-.4 * dx - .6 * dy, -1, 1)
    return result


def reference_paper(data, op):
    strength = op.get('strength', .12)
    relief = op.get('relief', .15)
    if strength == 0 and relief == 0:
        return data.copy()
    height = reference_height(data.shape[:2], op)
    slopes = reference_relief(height)
    result = data.copy()
    for y, x in np.ndindex(data.shape[:2]):
        if data[y, x, 3] == 0:
            continue
        multiplier = max(0, 1 + strength * float(height[y, x]) +
                         relief * float(slopes[y, x]))
        result[y, x, :3] = np.clip(data[y, x, :3].astype(np.float64) * multiplier, 0, 1)
    return result.astype(np.float32)


def autocorrelation(field, dy, dx):
    centered = field.astype(np.float64) - float(field.mean())
    left = centered[max(0, dy):centered.shape[0] + min(0, dy),
                    max(0, dx):centered.shape[1] + min(0, dx)]
    right = centered[max(0, -dy):centered.shape[0] + min(0, -dy),
                     max(0, -dx):centered.shape[1] + min(0, -dx)]
    return float(np.mean(left * right) / np.mean(centered * centered))


class TextureOperationTest(unittest.TestCase):
    def setUp(self):
        self.data = np.array([
            [[.18, .18, .18, 1], [.4, .2, .1, 1], [.8, .8, .8, 1], [0, 0, 0, 1]],
            [[1, 0, 0, .5], [0, 1, 0, .25], [0, 0, 1, .75], [.2, .4, .6, .5]],
            [[123 / 255, 45 / 255, 67 / 255, 0], [1, 0, 1, 0],
             [.04, .04, .04, 1], [.95, .9, .85, 1]],
        ], dtype=np.float32)
        self.before = self.data.copy()

    def test_three_extended_draws_and_independent_tiny_grain_formula(self):
        op = {'op': GRAIN, 'amount': .08, 'sigma': .8, 'chroma': .35,
              'highlight_protection': .65, 'seed': 401}
        with mock.patch.object(texture, '_normal_draw', wraps=texture._normal_draw) as draw:
            actual = effects.apply(self.data, op, Path('.'))
        self.assertEqual(draw.call_count, 3)
        self.assertEqual([call.args[1] for call in draw.call_args_list], [(9, 10)] * 3)
        expected = reference_grain(self.data, op)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
        np.testing.assert_array_equal(actual[..., 3], self.data[..., 3])
        np.testing.assert_array_equal(actual[self.data[..., 3] == 0], self.data[self.data[..., 3] == 0])
        np.testing.assert_array_equal(self.data, self.before)

    def test_sigma_zero_draws_independent_pixels_without_filter_or_identity(self):
        data = np.full((8, 9, 4), [.3, .3, .3, 1], dtype=np.float32)
        op = {'op': GRAIN, 'amount': .08, 'sigma': 0, 'chroma': 0,
              'highlight_protection': 0, 'seed': 401}
        with mock.patch.object(texture, '_filter_axis64',
                               side_effect=AssertionError('sigma zero must skip filters')), \
                mock.patch.object(texture, '_normal_draw', wraps=texture._normal_draw) as draw:
            actual = effects.apply(data, op, Path('.'))
        self.assertEqual(draw.call_count, 3)
        self.assertTrue(all(call.args[1] == (8, 9) for call in draw.call_args_list))
        np.testing.assert_allclose(actual, reference_grain(data, op), rtol=0, atol=2e-6)
        self.assertGreater(float(np.mean(np.any(actual[..., :3] != data[..., :3], axis=-1))), .95)
        np.testing.assert_array_equal(actual[..., 0], actual[..., 1])
        np.testing.assert_array_equal(actual[..., 1], actual[..., 2])
        self.assertEqual(actual.dtype, np.float32)
        self.assertTrue(np.isfinite(actual).all())

    def test_common_mono_chroma_average_and_variance_compensation(self):
        monochrome = texture._grain_noise((97, 113), 0, 0, 77)
        chromatic = texture._grain_noise((97, 113), 0, 1, 77)
        mixed = texture._grain_noise((97, 113), 0, .35, 77)
        np.testing.assert_allclose(monochrome / math.sqrt(3), chromatic.mean(axis=-1),
                                   rtol=0, atol=2e-6)
        for name, field in (('mono', monochrome), ('independent', chromatic), ('mixed', mixed)):
            with self.subTest(name=name):
                self.assertLess(abs(float(field.mean())), .02)
                self.assertLess(abs(float(field.var()) - 1), .03)
        # For arbitrary chroma, the independent expected channel variance is
        # compensated analytically, not estimated from this particular image.
        for chroma in (0, .35, 1):
            self.assertAlmostEqual((1 / math.sqrt(1 / 3 + 2 / 3 * chroma ** 2)) ** 2 *
                                   (1 / 3 + 2 / 3 * chroma ** 2), 1)

    def test_zero_identities_validate_first_and_consume_no_fields(self):
        for op in ({'op': GRAIN, 'amount': 0, 'seed': 9},
                   {'op': PAPER, 'strength': 0, 'relief': 0, 'seed': 9}):
            with self.subTest(op=op['op']), \
                    mock.patch.object(texture, '_normal_draw',
                                      side_effect=AssertionError('identity drew random values')), \
                    mock.patch.object(texture, '_paper_height',
                                      side_effect=AssertionError('identity evaluated paper')):
                actual = effects.apply(self.data, op, Path('.'))
            self.assertIsNot(actual, self.data)
            np.testing.assert_array_equal(actual, self.data)
        for op in ({'op': GRAIN, 'amount': 0, 'seed': True},
                   {'op': PAPER, 'strength': 0, 'relief': 0, 'octaves': 1.0}):
            with self.subTest(op=op), self.assertRaises(ValueError):
                effects.apply(self.data, op, Path('.'))
        np.testing.assert_array_equal(self.data, self.before)

    def test_replicate_derivative_tiny_vector_and_octave_field_reference(self):
        height = np.array([[1, 2, 4, 7], [3, 5, 8, 12], [8, 10, 13, 17]], dtype=np.float32)
        np.testing.assert_array_equal(texture._central_relief(height), reference_relief(height))
        for octaves in (1, 2, 6):
            op = {'op': PAPER, 'scale': 2.5, 'octaves': octaves, 'lacunarity': 2,
                  'gain': .5, 'fiber': .4, 'fiber_length': 5,
                  'fiber_width': 1.25, 'seed': 91}
            with self.subTest(octaves=octaves):
                actual = texture._paper_height(self.data.shape[:2], texture._paper_parameters(op))
                np.testing.assert_allclose(actual, reference_height(self.data.shape[:2], op),
                                           rtol=0, atol=2e-6)

    def test_independent_tiny_paper_formula_black_hidden_and_alpha(self):
        op = {'op': PAPER, 'scale': 2.5, 'octaves': 3, 'lacunarity': 2.2,
              'gain': .6, 'fiber': .65, 'fiber_length': 7, 'fiber_width': 1.25,
              'strength': .4, 'relief': .5, 'seed': 402}
        actual = effects.apply(self.data, op, Path('.'))
        np.testing.assert_allclose(actual, reference_paper(self.data, op), rtol=0, atol=2e-6)
        np.testing.assert_array_equal(actual[..., 3], self.data[..., 3])
        np.testing.assert_array_equal(actual[self.data[..., 3] == 0], self.data[self.data[..., 3] == 0])
        np.testing.assert_array_equal(actual[0, 3, :3], [0, 0, 0])
        np.testing.assert_array_equal(self.data, self.before)

    def test_parameter_bounds_types_seed_and_versions(self):
        numbers = {
            GRAIN: {'amount': (0, .5), 'sigma': (0, 8), 'chroma': (0, 1),
                    'highlight_protection': (0, 1)},
            PAPER: {'scale': (1, 256), 'lacunarity': (1.5, 3), 'gain': (.1, .9),
                    'fiber': (0, 1), 'fiber_length': (2, 256), 'fiber_width': (.5, 32),
                    'strength': (0, 1), 'relief': (0, 1)},
        }
        for name, fields in numbers.items():
            for key, (minimum, maximum) in fields.items():
                for value in (minimum - .01, maximum + .01, True, False, float('nan'),
                              float('inf'), float('-inf'), None, '0', [], 10 ** 400):
                    with self.subTest(name=name, key=key, value=value), self.assertRaises(ValueError):
                        effects.apply(self.data, {'op': name, key: value}, Path('.'))
                for value in (minimum, maximum):
                    with self.subTest(name=name, key=key, valid=value):
                        actual = effects.apply(self.data, {'op': name, key: value}, Path('.'))
                        self.assertEqual(actual.shape, self.data.shape)
                        self.assertEqual(actual.dtype, np.float32)
                        self.assertTrue(np.isfinite(actual).all())
            for value in (-1, 2 ** 32, True, 1.0, float('nan'), float('inf'), '1', None, 10 ** 400):
                with self.subTest(name=name, seed=value), self.assertRaises(ValueError):
                    effects.apply(self.data, {'op': name, 'seed': value}, Path('.'))
            for seed in (0, 2 ** 32 - 1):
                self.assertEqual(effects.apply(
                    self.data, {'op': name, 'seed': seed,
                                **({'amount': 0} if name == GRAIN else {'strength': 0, 'relief': 0})},
                    Path('.')).shape, self.data.shape)
            for version in (0, 2, True, 1.0, '1', None):
                with self.subTest(name=name, version=version), self.assertRaises(ValueError):
                    effects.apply(self.data, {'op': name, 'version': version}, Path('.'))
        for value in (0, 7, 1.0, True, False, float('nan'), float('inf'), '2', None, [], 10 ** 400):
            with self.subTest(octaves=value), self.assertRaises(ValueError):
                effects.apply(self.data, {'op': PAPER, 'octaves': value}, Path('.'))
        for value in (1, 6):
            self.assertEqual(effects.apply(self.data, {'op': PAPER, 'octaves': value}, Path('.')).shape,
                             self.data.shape)

    def test_malformed_image_arrays_and_zero_partial_mask_contract(self):
        malformed = [None, np.zeros((2, 2, 3), np.float32),
                     np.zeros((2, 2, 4), np.float64), np.zeros((0, 2, 4), np.float32),
                     np.zeros((2, 2, 4), object), np.zeros((2, 2, 4), bool)]
        nonfinite = self.data.copy()
        nonfinite[0, 0, 0] = np.nan
        malformed.append(nonfinite)
        for data in malformed:
            for name in OPERATION_IDS:
                with self.subTest(name=name, shape=getattr(data, 'shape', None),
                                  dtype=getattr(data, 'dtype', None)), self.assertRaises(ValueError):
                    effects.apply(data, {'op': name}, Path('.'))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            Image.fromarray(np.asarray(luma.png_image(self.data)), 'RGBA').save(root / 'source.png')
            mask = np.zeros(self.data.shape[:2], dtype=np.uint8)
            mask[:, 2:] = 128
            mask[0, 2] = 255
            Image.fromarray(mask, 'L').save(root / 'mask.png')
            for op in ({'op': GRAIN, 'amount': .1, 'seed': 4},
                       {'op': PAPER, 'strength': .4, 'relief': .5, 'seed': 4}):
                masked = {**op, 'mask': 'mask.png'}
                spec = {'version': 1, 'size': [4, 3],
                        'layers': [{'type': 'image', 'path': 'source.png', 'operations': [masked]}]}
                actual, events = luma.render(spec, root, 'gpu')
                source = luma.load(root / 'source.png')
                coverage = luma.coverage('mask.png', root, [4, 3])
                changed = effects.apply(source, op, root)
                expected = luma.straight(luma.premultiply(changed) * coverage[..., None] +
                                         luma.premultiply(source) * (1 - coverage[..., None]))
                expected[coverage == 0] = source[coverage == 0]
                np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
                np.testing.assert_array_equal(actual[coverage == 0], source[coverage == 0])
                self.assertEqual(events[0]['backend'], 'cpu')
                self.assertEqual(events[0]['reason'], 'unsupported GPU operation or format')
                self.assertEqual(events[0]['algorithm_version'], 1)
                bad_spec = copy.deepcopy(spec)
                bad_spec['layers'][0]['operations'][0]['mask'] = 'wrong.png'
                Image.new('L', (1, 1)).save(root / 'wrong.png')
                with self.assertRaises(ValueError):
                    luma.render(bad_spec, root, 'cpu')


class RegistryTextureTest(unittest.TestCase):
    def test_records_defaults_ranges_and_algorithms(self):
        records = registry.records()
        for name in OPERATION_IDS:
            record = records[name]
            self.assertEqual(record['schema_version'], 1)
            self.assertEqual(record['algorithm_version'], 1)
            self.assertEqual(record['family'], 'texture')
            self.assertEqual(record['module'], 'texture.py')
            self.assertEqual(record['alpha_behavior'], 'preserve')
            self.assertEqual(record['cpu_tolerance'], {'rtol': 0, 'atol': .00002, 'png_code_max': 1})
            self.assertEqual(record['dependencies'], list(registry.DEPENDENCIES))
            self.assertTrue(record['visual_review_required'])
        grain = records[GRAIN]
        self.assertEqual(grain['determinism'], 'PCG64')
        for key, default in {'amount': .06, 'sigma': .65, 'chroma': 0,
                             'highlight_protection': .5, 'seed': 0}.items():
            self.assertEqual(grain['parameters'][key]['default'], default)
        self.assertEqual(grain['parameters']['amount']['max'], .5)
        self.assertEqual(grain['parameters']['sigma']['max'], 8)
        paper = records[PAPER]
        self.assertEqual(paper['determinism'], 'hash2')
        defaults = {'scale': 18, 'octaves': 4, 'lacunarity': 2, 'gain': .5,
                    'fiber': .35, 'fiber_length': 48, 'fiber_width': 1.5,
                    'strength': .12, 'relief': .15, 'seed': 0}
        for key, default in defaults.items():
            self.assertEqual(paper['parameters'][key]['default'], default)
        self.assertEqual(paper['parameters']['octaves']['max'], 6)


class FixtureNumericTest(unittest.TestCase):
    def test_gra01_statistics_seed_alpha_and_edit(self):
        root = FIXTURES / 'GRA-01'
        source = luma.load(root / 'input.png')
        previous = luma.load(root / 'previous.png')
        result = luma.load(root / 'output.png')
        op = json.loads((root / 'recipe.json').read_text())['layers'][0]['operations'][0]
        direct_primary = effects.apply(source, op, root)
        self.assertEqual(result.shape, (256, 256, 4))
        np.testing.assert_array_equal(result[..., 3], source[..., 3])
        np.testing.assert_array_equal(result[source[..., 3] == 0], source[source[..., 3] == 0])
        primary_delta = direct_primary[..., :3] - source[..., :3]
        np.testing.assert_array_equal(primary_delta[..., 0], primary_delta[..., 1])
        np.testing.assert_array_equal(primary_delta[..., 1], primary_delta[..., 2])
        # The original 18%-linear branch deliberately keeps its signed clipping
        # and photographic artifacts; it is not the statistical population.
        self.assertGreater(int(np.sum((direct_primary[..., :3] == 0) &
                                      (source[..., :3] > 0))), 0)
        mask = luma.coverage('mask.png', root, [256, 256])
        edited = luma.load(root / 'edited.png')
        np.testing.assert_array_equal(edited[mask == 0], previous[mask == 0])
        self.assertTrue(np.any(edited[mask > 0] != result[mask > 0]))

        calibration_source = luma.load(root / 'calibration-input.png')
        calibration_png = luma.load(root / 'calibration-output.png')
        calibration_direct = effects.apply(calibration_source, op, root)
        luminance = common.luminance(calibration_source[..., :3])
        # This typed mask is entirely source-defined, before seeing either
        # result: opaque neutral pixels with linear luminance in [0.25,0.75].
        population = ((calibration_source[..., 3] == 1) &
                      np.all(calibration_source[..., :3] == calibration_source[..., :1], axis=-1) &
                      (luminance >= .25) & (luminance <= .75))
        self.assertEqual(int(population.sum()), 256 * 256)
        self.assertGreaterEqual(int(population.sum()), 50000)
        protection = op['amount'] * (1 - op['highlight_protection'] * common.smoothstep(
            .5, 1, luminance))
        # Correct for both constant and heterogeneous protection fields. Use
        # this same population for mean, RMS and the no-clipping equivalence.
        predicted_sigma = math.sqrt(float(np.mean(protection[population].astype(np.float64) ** 2)))

        def assert_literal_statistics(label, actual):
            delta = (actual[..., :3] - calibration_source[..., :3]).astype(np.float64)
            np.testing.assert_array_equal(delta[..., 0], delta[..., 1])
            np.testing.assert_array_equal(delta[..., 1], delta[..., 2])
            unclipped = population & np.all(
                (actual[..., :3] > 0) & (actual[..., :3] < 1), axis=-1)
            # Filtering by output is only an equivalence check here, never a
            # selector that replaces or removes samples from the statistic.
            np.testing.assert_array_equal(unclipped, population)
            lower = int(np.sum(population & np.all(actual[..., :3] <= 0, axis=-1)))
            upper = int(np.sum(population & np.all(actual[..., :3] >= 1, axis=-1)))
            self.assertEqual((lower, upper), (0, 0))
            observed = delta[population, 0]
            count = int(observed.size)
            self.assertGreaterEqual(count, 50000)
            mean = float(observed.mean())
            rms = float(np.sqrt(np.mean((observed - mean) ** 2)))
            tolerance = max(2e-4, 5 * predicted_sigma / math.sqrt(count))
            self.assertLessEqual(abs(mean), tolerance)
            self.assertLessEqual(abs(rms - predicted_sigma) / predicted_sigma, .08)
            print(f'GRA01_CAL route={label} N={count} unclipped={int(unclipped.sum())} '
                  f'lower={lower} upper={upper} mean={mean:.12f} tolerance={tolerance:.12f} '
                  f'rms={rms:.12f} predicted_sigma={predicted_sigma:.12f}')

        with self.subTest(route='direct-float32'):
            assert_literal_statistics('direct-float32', calibration_direct)
        with self.subTest(route='installed-cli-png-reread'):
            assert_literal_statistics('installed-cli-png-reread', calibration_png)
        changed = effects.apply(calibration_source, {**op, 'seed': 402}, root)
        changed_values = np.any(changed[population, :3] != calibration_direct[population, :3], axis=-1)
        self.assertGreaterEqual(float(changed_values.mean()), .95)

    def test_gra02_stage_badge_black_multiplier_and_authored_anisotropy(self):
        root = FIXTURES / 'GRA-02'
        source = luma.load(root / 'input.png')
        previous = luma.load(root / 'previous.png')
        result = luma.load(root / 'output.png')
        primary = json.loads((root / 'recipe.json').read_text())
        previous_spec = json.loads((root / 'previous-recipe.json').read_text())
        operations = primary['layers'][0]['operations']
        self.assertEqual([op['op'] for op in operations], [GRAIN, PAPER])
        self.assertEqual(len(previous_spec['layers'][0]['operations']), 1)
        self.assertEqual(previous_spec['layers'][0]['operations'][0], operations[0])
        coverage = luma.coverage(operations[1]['mask'], root, [320, 240])
        np.testing.assert_array_equal(previous[coverage == 0], source[coverage == 0])
        np.testing.assert_array_equal(result[coverage == 0], previous[coverage == 0])
        changed_spec = copy.deepcopy(primary)
        for op in changed_spec['layers'][0]['operations']:
            op['seed'] = 403
        changed, _ = luma.render(changed_spec, root, 'cpu')
        baseline, _ = luma.render(primary, root, 'cpu')
        np.testing.assert_array_equal(changed[coverage == 0], baseline[coverage == 0])
        for control in (np.s_[134:142, 140:156], np.s_[211:219, 284:300]):
            np.testing.assert_array_equal(previous[control][..., :3], 0)
            np.testing.assert_array_equal(result[control][..., :3], 0)
        panel = np.s_[145:207, 160:278]
        before = previous[panel][..., :3]
        after = result[panel][..., :3]
        valid = before > .02
        multiplier = after[valid] / before[valid]
        self.assertLess(abs(float(multiplier.mean()) - 1), .02)
        paper_op = texture._paper_parameters(operations[1])
        authored = np.load(root / 'height.npy', allow_pickle=False)
        actual_height = texture._paper_height((240, 320), paper_op)
        np.testing.assert_allclose(actual_height, authored, rtol=0, atol=2e-5)
        # Directional evidence concerns the authored field, not a natural-paper benchmark.
        self.assertGreater(autocorrelation(authored, 0, 4), autocorrelation(authored, 4, 0) + .5)
        edit_mask = luma.coverage('edit-mask.png', root, [320, 240])
        edited = luma.load(root / 'edited.png')
        np.testing.assert_array_equal(edited[edit_mask == 0], previous[edit_mask == 0])
        self.assertTrue(np.any(edited[edit_mask > 0] != result[edit_mask > 0]))

    def test_gra03_orientation_icc_alpha_hidden_masks_and_edge_variance(self):
        root = FIXTURES / 'GRA-03'
        manifest = json.loads((root / 'manifest.json').read_text())
        self.assertTrue(manifest['capabilities']['littlecms'])
        with Image.open(root / 'backing.png') as backing:
            self.assertEqual(backing.size, (120, 180))
            self.assertEqual(backing.getexif().get(274), 6)
            self.assertTrue(backing.info.get('icc_profile'))
            oriented = ImageOps.exif_transpose(backing)
            self.assertEqual(oriented.size, (180, 120))
            source_profile = ImageCms.ImageCmsProfile(io.BytesIO(backing.info['icc_profile']))
            expected_rgb = ImageCms.profileToProfile(
                oriented.convert('RGB'), source_profile,
                ImageCms.ImageCmsProfile(io.BytesIO(luma.SRGB)), outputMode='RGB')
        imported = luma.load(root / 'backing.png')
        np.testing.assert_array_equal(np.asarray(luma.png_image(imported).convert('RGB')),
                                      np.asarray(expected_rgb))
        original = luma.load(root / 'original.png')
        previous = luma.load(root / 'previous.png')
        result = luma.load(root / 'output.png')
        np.testing.assert_array_equal(result[..., 3], imported[..., 3])
        np.testing.assert_array_equal(result[imported[..., 3] == 0], imported[imported[..., 3] == 0])
        primary = json.loads((root / 'recipe.json').read_text())
        grain_op, paper_op = primary['layers'][0]['operations']
        coverage = luma.coverage(grain_op['mask'], root, [180, 120])
        self.assertTrue(np.any(coverage == 0))
        self.assertTrue(np.any((coverage > 0) & (coverage < 1)))
        np.testing.assert_array_equal(previous[coverage == 0], original[coverage == 0])
        np.testing.assert_array_equal(result[coverage == 0], previous[coverage == 0])
        with Image.open(root / 'output.png') as output:
            self.assertEqual(output.size, (180, 120))
            self.assertEqual(output.info.get('icc_profile'), luma.SRGB)
        edited = luma.load(root / 'edited.png')
        edit_coverage = luma.coverage(paper_op['mask'], root, [180, 120])
        edit_op = json.loads((root / 'edit-recipe.json').read_text())['layers'][0]['operations'][1]
        edit_coverage_changed = luma.coverage(edit_op['mask'], root, [180, 120])
        self.assertFalse(np.array_equal(edit_coverage, edit_coverage_changed))
        np.testing.assert_array_equal(edited[edit_coverage_changed == 0],
                                      previous[edit_coverage_changed == 0])
        control = luma.load(root / 'control-output.png') - luma.load(root / 'opaque-control.png')
        yy, xx = np.mgrid[:120, :180]
        outer = (xx < 16) | (xx >= 164) | (yy < 16) | (yy >= 104)
        outer_variance = float(control[..., :3][outer].var())
        inner_variance = float(control[..., :3][~outer].var())
        self.assertGreaterEqual(outer_variance / inner_variance, .92)

    def test_manifest_provenance_previous_edit_and_native_evidence(self):
        self.assertEqual(sorted(path.name for path in FIXTURES.iterdir() if path.is_dir()),
                         ['GRA-01', 'GRA-02', 'GRA-03'])
        generator_hash = hashlib.sha256((FIXTURES / 'generate.py').read_bytes()).hexdigest()
        for fixture_id in ('GRA-01', 'GRA-02', 'GRA-03'):
            with self.subTest(fixture=fixture_id):
                root = FIXTURES / fixture_id
                manifest = json.loads((root / 'manifest.json').read_text())
                self.assertEqual(manifest['schema_version'], 1)
                self.assertEqual(manifest['id'], fixture_id)
                self.assertEqual(manifest['origin']['kind'], 'original-procedural')
                self.assertEqual(manifest['license_permission']['spdx'], 'CC0-1.0')
                self.assertIn('CC0', (FIXTURES / 'generate.py').read_text().split('\n', 8)[1])
                self.assertEqual(manifest['generator']['sha256'], generator_hash)
                self.assertEqual(manifest['seed'], FIXTURE_SEEDS[fixture_id])
                self.assertEqual(manifest['expected']['sha256'], sha256(root / 'output.png'))
                self.assertEqual(manifest['previous_sha256'], sha256(root / 'previous.png'))
                self.assertNotEqual(manifest['previous'], manifest['output'])
                self.assertEqual(manifest['alternatives'], [])
                self.assertEqual(manifest['review']['status'], 'unreviewed')
                self.assertIsNone(manifest['review']['reviewer'])
                for name, digest in manifest['source_sha256'].items():
                    self.assertEqual(sha256(root / name), digest)
                self.assertEqual(manifest['input_sha256'], sha256(root / manifest['input']))
                for evidence in (*manifest['evidence']['native_crops'],
                                 manifest['evidence']['contact_sheet'],
                                 manifest['evidence']['delivery_size'],
                                 manifest['evidence']['mask_overlay']):
                    self.assertTrue((root / evidence).is_file(), evidence)
                with Image.open(root / manifest['evidence']['delivery_size']) as delivery:
                    width, height = manifest['expected']['size']
                    self.assertEqual(delivery.size, (width * 2 + 16, height + 28))
                self.assertTrue(manifest['expected']['numeric'])
                self.assertTrue(manifest['expected']['visual_evidence'])
                if fixture_id == 'GRA-01':
                    calibration = manifest['calibration']
                    self.assertEqual(calibration['mid_gray_definition']['type'],
                                     'opaque-neutral-linear-sRGB')
                    self.assertEqual(calibration['mid_gray_definition']['linear_luminance_range'], [.25, .75])
                    self.assertEqual(calibration['sample_count'], 256 * 256)
                    self.assertEqual(calibration['expected']['lower_clips'], 0)
                    self.assertEqual(calibration['expected']['upper_clips'], 0)
                    self.assertEqual(calibration['expected']['sha256'],
                                     sha256(root / 'calibration-output.png'))
                    self.assertEqual(calibration['generator']['sha256'],
                                     sha256(FIXTURES / 'calibrate_gra01.py'))
                    self.assertTrue((root / manifest['evidence']['calibration_delivery_size']).is_file())


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class InstalledFixtureTest(unittest.TestCase):
    def render(self, script, recipe, output, backend='cpu'):
        return subprocess.run([sys.executable, '-B', str(script), 'render', str(recipe), str(output),
                               '--backend', backend], text=True, capture_output=True)

    def test_source_and_installed_cpu_repeat_gpu_fallback_edit_invalid_and_no_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            installed = scratch / 'installed/helix-luma'
            shutil.copytree(SKILL, installed, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            for fixture_id in ('GRA-01', 'GRA-02', 'GRA-03'):
                with self.subTest(fixture=fixture_id):
                    source_fixture = FIXTURES / fixture_id
                    fixture = installed / 'examples/flagship/texture' / fixture_id
                    manifest = json.loads((fixture / 'manifest.json').read_text())
                    source_paths = [source_fixture / name for name in manifest['source_sha256']]
                    before = {path: sha256(path) for path in source_paths}
                    outputs = []
                    for origin, script, recipe in (
                            ('source-first', SCRIPTS / 'luma.py', source_fixture / 'recipe.json'),
                            ('source-repeat', SCRIPTS / 'luma.py', source_fixture / 'recipe.json'),
                            ('installed-first', installed / 'scripts/luma.py', fixture / 'recipe.json'),
                            ('installed-repeat', installed / 'scripts/luma.py', fixture / 'recipe.json')):
                        destination = scratch / f'{fixture_id}-{origin}.png'
                        completed = self.render(script, recipe, destination)
                        self.assertEqual(completed.returncode, 0, completed.stderr)
                        outputs.append(destination.read_bytes())
                    self.assertTrue(all(value == outputs[0] for value in outputs))
                    self.assertEqual(outputs[0], (source_fixture / 'output.png').read_bytes())
                    self.assertEqual(sha256(scratch / f'{fixture_id}-source-first.png'),
                                     manifest['expected']['sha256'])
                    gpu = scratch / f'{fixture_id}-gpu-request.png'
                    requested = self.render(installed / 'scripts/luma.py', fixture / 'recipe.json', gpu, 'gpu')
                    self.assertEqual(requested.returncode, 0, requested.stderr)
                    self.assertEqual(gpu.read_bytes(), outputs[0])
                    events = [event for event in json.loads(requested.stdout)['events']
                              if event.get('op', '').startswith('flagship.')]
                    self.assertTrue(events)
                    for event in events:
                        self.assertEqual(event['backend'], 'cpu')
                        self.assertEqual(event['reason'], 'unsupported GPU operation or format')
                        self.assertEqual(event['algorithm_version'], 1)
                    previous = scratch / f'{fixture_id}-previous.png'
                    completed = self.render(installed / 'scripts/luma.py', fixture / 'previous-recipe.json', previous)
                    self.assertEqual(completed.returncode, 0, completed.stderr)
                    self.assertEqual(previous.read_bytes(), (fixture / 'previous.png').read_bytes())
                    edited = scratch / f'{fixture_id}-edited.png'
                    completed = self.render(installed / 'scripts/luma.py', fixture / 'edit-recipe.json', edited)
                    self.assertEqual(completed.returncode, 0, completed.stderr)
                    self.assertEqual(edited.read_bytes(), (fixture / 'edited.png').read_bytes())
                    if fixture_id == 'GRA-01':
                        calibration_outputs = []
                        for origin, script, recipe in (
                                ('calibration-source', SCRIPTS / 'luma.py',
                                 source_fixture / 'calibration-recipe.json'),
                                ('calibration-installed-first', installed / 'scripts/luma.py',
                                 fixture / 'calibration-recipe.json'),
                                ('calibration-installed-repeat', installed / 'scripts/luma.py',
                                 fixture / 'calibration-recipe.json')):
                            destination = scratch / f'{origin}.png'
                            completed = self.render(script, recipe, destination)
                            self.assertEqual(completed.returncode, 0, completed.stderr)
                            with Image.open(destination) as rendered:
                                rendered.load()
                                self.assertEqual(rendered.size, (256, 256))
                                self.assertEqual(rendered.info.get('icc_profile'), luma.SRGB)
                            calibration_outputs.append(destination.read_bytes())
                        self.assertTrue(all(value == calibration_outputs[0]
                                            for value in calibration_outputs))
                        self.assertEqual(calibration_outputs[0],
                                         (source_fixture / 'calibration-output.png').read_bytes())
                        self.assertEqual(sha256(scratch / 'calibration-installed-first.png'),
                                         manifest['calibration']['expected']['sha256'])
                    original_bytes = outputs[0]
                    destination = scratch / f'{fixture_id}-source-first.png'
                    refused = self.render(SCRIPTS / 'luma.py', source_fixture / 'recipe.json', destination)
                    self.assertEqual(refused.returncode, 2)
                    self.assertEqual(destination.read_bytes(), original_bytes)
                    golden = json.loads((fixture / 'recipe.json').read_text())
                    changes = [('grain-nan', GRAIN, 'amount', float('nan')),
                               ('grain-bool-seed', GRAIN, 'seed', True),
                               ('grain-string', GRAIN, 'amount', '0.08'),
                               ('grain-inf', GRAIN, 'sigma', float('inf')),
                               ('paper-float-octaves', PAPER, 'octaves', 1.0),
                               ('paper-bad-scale', PAPER, 'scale', float('inf')),
                               ('version', None, 'version', 2)]
                    for label, operation, key, value in changes:
                        invalid = copy.deepcopy(golden)
                        selected = None
                        for candidate in invalid['layers'][0]['operations']:
                            if operation is None or candidate['op'] == operation:
                                selected = candidate
                                break
                        if selected is None:
                            continue
                        selected[key] = value
                        invalid_path = fixture / 'invalid-test.json'
                        invalid_path.write_text(json.dumps(invalid))
                        rejected_output = scratch / f'{fixture_id}-{label}.png'
                        sentinel = b'existing destination must survive invalid input'
                        rejected_output.write_bytes(sentinel)
                        rejected = self.render(installed / 'scripts/luma.py', invalid_path, rejected_output)
                        self.assertEqual(rejected.returncode, 2, (label, rejected.stdout, rejected.stderr))
                        self.assertEqual(rejected_output.read_bytes(), sentinel)
                        invalid_path.unlink()
                    self.assertEqual(before, {path: sha256(path) for path in source_paths})
            self.assertFalse(list(installed.rglob('__pycache__')))
            self.assertFalse(list(installed.rglob('*.pyc')))

    def test_original_generator_reproduces_every_committed_file(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            for fixture_id in ('GRA-01', 'GRA-02', 'GRA-03'):
                with self.subTest(fixture=fixture_id):
                    completed = subprocess.run(
                        [sys.executable, '-B', str(FIXTURES / 'generate.py'), '--fixture', fixture_id,
                         '--seed', str(FIXTURE_SEEDS[fixture_id]), '--out', str(scratch)],
                        text=True, capture_output=True)
                    self.assertEqual(completed.returncode, 0, completed.stderr)
                    if fixture_id == 'GRA-01':
                        calibrated = subprocess.run(
                            [sys.executable, '-B', str(FIXTURES / 'calibrate_gra01.py'),
                             '--out', str(scratch / fixture_id)],
                            text=True, capture_output=True)
                        self.assertEqual(calibrated.returncode, 0, calibrated.stderr)
                    expected_root = FIXTURES / fixture_id
                    actual_root = scratch / fixture_id
                    expected_files = sorted(path.relative_to(expected_root) for path in expected_root.rglob('*')
                                            if path.is_file())
                    actual_files = sorted(path.relative_to(actual_root) for path in actual_root.rglob('*')
                                          if path.is_file())
                    self.assertEqual(actual_files, expected_files)
                    for relative in expected_files:
                        self.assertEqual((actual_root / relative).read_bytes(),
                                         (expected_root / relative).read_bytes(), relative)

    @unittest.skipUnless(os.environ.get('HELIX_TEXTURE_STRESS') == '1',
                         'opt-in 2 MP grain/paper performance smoke')
    def test_two_megapixel_default_and_max_smoke(self):
        data = np.full((1080, 1920, 4), [.3, .35, .4, 1], dtype=np.float32)
        cases = [(GRAIN, {'sigma': .65, 'octaves': None}), (GRAIN, {'sigma': 8}),
                 (PAPER, {'octaves': 4}), (PAPER, {'octaves': 6, 'sigma': None})]
        for name, parameters in cases:
            parameters = {key: value for key, value in parameters.items() if value is not None}
            with self.subTest(name=name, parameters=parameters):
                start = time.perf_counter()
                result = effects.apply(data, {'op': name, **parameters}, Path('.'))
                elapsed = time.perf_counter() - start
                self.assertEqual(result.shape, data.shape)
                self.assertTrue(np.isfinite(result).all())
                peak_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                strategy = ('three-ordered-draws-one-extended-channel' if name == GRAIN else
                            'vectorized-hash-value-noise-six-octave-cap')
                print(f'PERF {name} {parameters} seconds={elapsed:.3f} '
                      f'process_peak_rss={peak_kib / 1024:.1f}MiB strategy={strategy}')


if __name__ == '__main__':
    unittest.main()
