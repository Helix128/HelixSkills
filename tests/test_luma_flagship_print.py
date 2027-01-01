"""Numerical, CLI, installed-runtime and visual-evidence tests for flagship print."""
from __future__ import annotations

import copy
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
import unittest
from unittest import mock

import numpy as np
import PIL
from PIL import Image, ImageOps

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / 'skills/helix-luma'
SCRIPTS = SKILL / 'scripts'
FIXTURES = SKILL / 'examples/flagship/print'
sys.path.insert(0, str(SCRIPTS))
import effects
import luma
from flagship import common, print as print_ops, registry

DUOTONE = 'flagship.print.duotone'
RISO = 'flagship.print.riso'
HALFTONE = 'flagship.print.halftone'
OPERATION_IDS = (DUOTONE, RISO, HALFTONE)
FIXTURE_IDS = ('PRI-01', 'PRI-02', 'PRI-03')
WEIGHTS = np.array([.2126, .7152, .0722], dtype=np.float64)


def decode_color(value):
    """Independent hex/sRGB decoder for tiny analytic references."""
    if not isinstance(value, str) or not value.startswith('#') or len(value) != 7:
        raise ValueError('reference expects #rrggbb')
    encoded = np.array([int(value[index:index + 2], 16) / 255 for index in (1, 3, 5)])
    return np.where(encoded <= .04045, encoded / 12.92,
                    ((encoded + .055) / 1.055) ** 2.4)


def scalar_sample(source, x, y):
    """Independent scalar bilinear reference with transparent-zero taps."""
    height, width = source.shape
    x0, y0 = math.floor(x), math.floor(y)
    result = 0.0
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        xi, yi = x0 + dx, y0 + dy
        if 0 <= xi < width and 0 <= yi < height:
            result += (source[yi, xi] * (1 - abs(x - xi)) * (1 - abs(y - yi)))
    return result


def riso_reference(data, op):
    """Independent per-pixel hard-step/no-grain ordered-transmittance reference."""
    paper = decode_color(op.get('paper_color', '#f4eedd'))
    height, width = data.shape[:2]
    result = data.copy()
    inks = op['inks']
    for y in range(height):
        for x in range(width):
            printed = paper.copy()
            for ink in inks:
                px = np.clip(data[..., :3].astype(np.float64) @ WEIGHTS, 0, 1)
                tone = data[..., 3].astype(np.float64) * (1 - px)
                density = ink.get('density', 1)
                gamma = ink.get('gamma', 1)
                base = np.clip(density * tone, 0, 1) ** gamma
                dx, dy = ink.get('offset', [0, 0])
                coverage = np.clip(scalar_sample(base, x - dx, y - dy), 0, 1)
                q = coverage * ink.get('opacity', .85)
                ink_rgb = decode_color(ink['color'])
                transmittance = 1 - q * (1 - ink_rgb / paper)
                printed = printed * transmittance
            result[y, x, :3] = np.clip(printed, 0, 1)
    result[..., 3] = data[..., 3]
    result[data[..., 3] == 0] = data[data[..., 3] == 0]
    return result


def halftone_reference(data, cell=8, angle=0, shape='circle', dot_gain=1, antialias=.25):
    """Independent indexed-array inscribed-square/disk rasterization reference."""
    height, width = data.shape[:2]
    tone = data[..., 3].astype(np.float64) * (
        1 - data[..., :3].astype(np.float64) @ WEIGHTS)
    yy, xx = np.indices((height, width), dtype=np.float64)
    theta = math.radians(angle)
    c, s = math.cos(theta), math.sin(theta)
    u, v = c * xx + s * yy, -s * xx + c * yy
    fi, fj = np.floor(u / cell), np.floor(v / cell)
    cu, cv = (fi + .5) * cell, (fj + .5) * cell
    qx, qy = u - cu, v - cv
    sx, sy = c * cu - s * cv, s * cu + c * cv
    dark = np.zeros((height, width), dtype=np.float64)
    for y in range(height):
        for x in range(width):
            if 0 <= sx[y, x] <= width - 1 and 0 <= sy[y, x] <= height - 1:
                dark[y, x] = scalar_sample(tone, float(sx[y, x]), float(sy[y, x]))
    dark = np.clip(dark, 0, 1) ** dot_gain
    if shape == 'circle':
        sdf = np.hypot(qx, qy) - cell * np.sqrt(dark) / 2
    else:
        sdf = np.maximum(np.abs(qx), np.abs(qy)) - cell * dark / 2
    return np.clip(.5 - sdf / antialias, 0, 1)


def base_image(height=5, width=7):
    data = np.empty((height, width, 4), dtype=np.float32)
    yy, xx = np.mgrid[:height, :width]
    data[..., 0] = xx / max(1, width - 1)
    data[..., 1] = yy / max(1, height - 1)
    data[..., 2] = .25
    data[..., 3] = 1
    data[0, 0] = [230 / 255, 45 / 255, 180 / 255, 0]
    data[1, 1, 3] = .5
    return data


def masked_reference(source, changed, mask):
    result = luma.straight(luma.premultiply(changed) * mask[..., None] +
                           luma.premultiply(source) * (1 - mask[..., None]))
    result[mask == 0] = source[mask == 0]
    return result


class RegistryContractTest(unittest.TestCase):
    def test_dynamic_discovery_matches_actual_sibling_modules(self):
        records = registry.records()
        installed_modules = {module for module in set(registry.OPERATION_MODULES.values())
                             if (SCRIPTS / 'flagship' / module).is_file()}
        expected = {name for name, module in registry.OPERATION_MODULES.items()
                    if module in installed_modules}
        self.assertEqual(set(records), expected)
        self.assertTrue(set(OPERATION_IDS) <= set(records))
        self.assertEqual(set(print_ops.OPERATIONS), set(OPERATION_IDS))
        for name in OPERATION_IDS:
            record = records[name]
            self.assertEqual(record['module'], 'print.py')
            self.assertEqual(record['family'], 'print')
            self.assertEqual(record['algorithm_version'], 1)
            self.assertEqual(record['alpha_behavior'], 'preserve')
            self.assertTrue(record['visual_review_required'])
            self.assertEqual(record['dependencies'], ['Pillow>=10.1', 'numpy>=1.24'])
        self.assertEqual(records[RISO]['determinism'], 'hash2')
        with self.assertRaises(ValueError):
            registry.validate({'op': DUOTONE, 'version': 2})
        with self.assertRaises(ValueError):
            registry.validate({'op': DUOTONE, 'version': True})


class DuotoneNumericalTest(unittest.TestCase):
    def test_independent_pointwise_endpoints_monotonicity_alpha_and_repeat(self):
        data = np.zeros((3, 5, 4), dtype=np.float32)
        levels = np.array([0, .0625, .25, .640625, 1], dtype=np.float32)
        data[..., :3] = levels[None, None, :, None]
        data[..., 3] = .75
        data[0, 0] = [210 / 255, 40 / 255, 160 / 255, 0]
        data[1, 1, :3] = [1, 0, 0]
        original = data.copy()
        op = {'op': DUOTONE, 'dark_color': '#172b45', 'light_color': '#f4eedd', 'gamma': .9}
        actual = effects.apply(data, op, REPO)
        y = np.clip(data[..., :3].astype(np.float64) @ WEIGHTS, 0, 1)
        t = y ** .9
        expected = ((1 - t[..., None]) * decode_color('#172b45') +
                    t[..., None] * decode_color('#f4eedd'))
        expected[data[..., 3] == 0] = original[data[..., 3] == 0, :3]
        np.testing.assert_allclose(actual[..., :3], expected, rtol=0, atol=2e-6)
        np.testing.assert_array_equal(actual[0, 0], original[0, 0])
        np.testing.assert_array_equal(actual[..., 3], original[..., 3])
        self.assertEqual(data.tobytes(), original.tobytes())
        self.assertEqual(actual.tobytes(), effects.apply(data, op, REPO).tobytes())
        # Endpoint identity is tested before any PNG quantization.
        black = np.zeros((1, 1, 4), dtype=np.float32); black[..., 3] = 1
        white = np.ones((1, 1, 4), dtype=np.float32)
        np.testing.assert_array_equal(effects.apply(black, op, REPO)[0, 0, :3],
                                      common.parse_color('#172b45'))
        np.testing.assert_array_equal(effects.apply(white, op, REPO)[0, 0, :3],
                                      common.parse_color('#f4eedd'))
        neutral = np.diff(t[0, 0].ravel())
        self.assertTrue(np.all(neutral >= 0))

    def test_mask_and_gpu_request_keep_cpu_and_protected_rgba(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = base_image(4, 5)
            Image.fromarray(np.rint(np.concatenate((luma.encoded(data[..., :3]), data[..., 3:4]), axis=-1) * 255).astype(np.uint8), 'RGBA').save(root / 'source.png')
            mask_codes = np.full((4, 5), 255, dtype=np.uint8)
            mask_codes[:2, :2] = 0
            Image.fromarray(mask_codes, 'L').save(root / 'mask.png')
            op = {'op': DUOTONE, 'version': 1, 'dark_color': '#102030',
                  'light_color': '#f0e0c0', 'gamma': 1.2, 'mask': 'mask.png'}
            spec = {'version': 1, 'size': [5, 4], 'layers': [
                {'type': 'image', 'path': 'source.png', 'operations': [op]}]}
            actual, events = luma.render(spec, root, 'gpu')
            source = luma.load(root / 'source.png')
            changed = effects.apply(source, {key: value for key, value in op.items() if key != 'mask'}, root)
            mask = luma.coverage('mask.png', root, (5, 4))
            np.testing.assert_allclose(actual, masked_reference(source, changed, mask), rtol=0, atol=2e-6)
            np.testing.assert_array_equal(actual[mask == 0], source[mask == 0])
            self.assertEqual(events[0]['backend'], 'cpu')
            self.assertEqual(events[0]['reason'], 'unsupported GPU operation or format')
            self.assertEqual(events[0]['algorithm_version'], 1)

    def test_invalid_colors_gamma_and_input(self):
        data = np.zeros((2, 2, 4), dtype=np.float32); data[..., 3] = 1
        bad_ops = [
            {'op': DUOTONE, 'light_color': '#ffffff'},
            {'op': DUOTONE, 'dark_color': '#000000'},
            {'op': DUOTONE, 'dark_color': '#00000000', 'light_color': '#ffffff'},
            {'op': DUOTONE, 'dark_color': '#12345', 'light_color': '#ffffff'},
            {'op': DUOTONE, 'dark_color': None, 'light_color': '#ffffff'},
        ]
        for gamma in (True, np.bool_(False), .09, 10.1, float('nan'), float('inf'), '1', None):
            bad_ops.append({'op': DUOTONE, 'dark_color': '#000000', 'light_color': '#ffffff', 'gamma': gamma})
        for op in bad_ops:
            with self.subTest(op=op), self.assertRaises(ValueError):
                effects.apply(data, op, REPO)
        with self.assertRaises(ValueError):
            effects.apply(data.astype(np.float64), bad_ops[0], REPO)


class RisoNumericalTest(unittest.TestCase):
    def setUp(self):
        self.inks = [
            {'color': '#dd7040', 'offset': [2, -1], 'density': 1, 'opacity': .82, 'gamma': 1},
            {'color': '#287d78', 'offset': [-2, 1], 'density': .65, 'opacity': .82, 'gamma': 1},
        ]

    def test_hard_step_offsets_match_independent_scalar_sampling(self):
        data = np.zeros((12, 16, 4), dtype=np.float32)
        data[:, 8:, :3] = 1
        data[..., 3] = 1
        data[3, 3] = [220 / 255, 40 / 255, 180 / 255, 0]
        data[4, 4, 3] = .5
        op = {'op': RISO, 'inks': self.inks, 'seed': 502, 'grain': 0, 'grain_scale': 3}
        actual = effects.apply(data, op, REPO)
        expected = riso_reference(data, op)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
        np.testing.assert_array_equal(actual[..., 3], data[..., 3])
        np.testing.assert_array_equal(actual[3, 3], data[3, 3])

    def test_isolated_black_opacity_and_ordered_nonincreasing_transmittance(self):
        black = np.zeros((1, 4, 4), dtype=np.float32); black[..., 3] = 1
        paper = decode_color('#f4eedd')
        orange = decode_color('#dd7040')
        for opacity, expected in ((.82, .18 * paper + .82 * orange), (1, orange)):
            inks = [dict(self.inks[0], offset=[0, 0], opacity=opacity),
                    dict(self.inks[1], offset=[0, 0], opacity=0)]
            actual = effects.apply(black, {'op': RISO, 'inks': inks, 'grain': 0}, REPO)
            np.testing.assert_allclose(actual[..., :3], np.broadcast_to(expected, actual[..., :3].shape), rtol=0, atol=2e-6)
            if opacity == .82:
                self.assertGreater(float(np.max(np.abs(actual[..., :3] - orange))), .01)
        data = base_image(12, 15)
        full = effects.apply(data, {'op': RISO, 'inks': self.inks, 'seed': 502, 'grain': .12}, REPO)
        disabled = copy.deepcopy(self.inks); disabled[1]['opacity'] = 0
        first = effects.apply(data, {'op': RISO, 'inks': disabled, 'seed': 502, 'grain': .12}, REPO)
        self.assertTrue(np.all(full[..., :3] <= first[..., :3] + 2e-6))

    def test_seed_noise_hidden_rgb_and_no_grain_zero_noise_calls(self):
        data = base_image(8, 11)
        base_op = {'op': RISO, 'inks': self.inks, 'grain': 0}
        first = effects.apply(data, dict(base_op, seed=11), REPO)
        second = effects.apply(data, dict(base_op, seed=22), REPO)
        np.testing.assert_array_equal(first, second)
        noisy = effects.apply(data, dict(base_op, seed=22, grain=.12), REPO)
        self.assertFalse(np.array_equal(first, noisy))
        with mock.patch('flagship.common.value_noise', side_effect=AssertionError('hidden noise call')):
            np.testing.assert_array_equal(effects.apply(data, base_op, REPO), first)
        sanitized = data.copy(); sanitized[sanitized[..., 3] == 0, :3] = 0
        visible = data[..., 3] > 0
        np.testing.assert_allclose(noisy[visible],
                                   effects.apply(sanitized, dict(base_op, seed=22, grain=.12), REPO)[visible],
                                   rtol=0, atol=2e-6)
        np.testing.assert_array_equal(noisy[data[..., 3] == 0], data[data[..., 3] == 0])

    def test_zero_channel_inks_are_valid_when_not_all_zero(self):
        data = np.zeros((2, 2, 4), dtype=np.float32); data[..., 3] = 1
        inks = [{'color': '#ff0000', 'opacity': 1}, {'color': '#00ff00', 'opacity': 0}]
        actual = effects.apply(data, {'op': RISO, 'paper_color': '#ffffff', 'inks': inks, 'grain': 0}, REPO)
        np.testing.assert_allclose(actual[..., :3], np.broadcast_to(decode_color('#ff0000'), actual[..., :3].shape), rtol=0, atol=2e-6)

    def test_invalid_paper_inks_offsets_seed_and_noise_parameters(self):
        data = np.zeros((2, 2, 4), dtype=np.float32); data[..., 3] = 1
        valid = {'op': RISO, 'paper_color': '#f4eedd', 'inks': self.inks, 'grain': 0}
        cases = []
        for count in (0, 1, 3):
            cases.append(dict(valid, inks=(self.inks * 2)[:count]))
        cases.extend([
            dict(valid, inks=None), dict(valid, inks={}), dict(valid, paper_color='#000000'),
            dict(valid, paper_color='#ff00ff'),
            dict(valid, inks=[{'color': '#000000'}, self.inks[1]]),
            dict(valid, inks=[{'color': '#ffffff'}, self.inks[1]]),
            dict(valid, inks=[{}, self.inks[1]]),
        ])
        for offset in ([0], [0, 0, 0], [True, 0], [0, False], [1.0, 0], [17, 0], [-17, 0], None, '0,0'):
            inks = copy.deepcopy(self.inks); inks[0]['offset'] = offset
            cases.append(dict(valid, inks=inks))
        for key, values in {
            'gamma': (True, .09, 10.1, float('nan'), '1'),
            'opacity': (False, -.1, 1.1, float('inf'), None),
            'density': (True, -.1, 2.1, float('nan'), '1'),
        }.items():
            for value in values:
                inks = copy.deepcopy(self.inks); inks[1][key] = value
                cases.append(dict(valid, inks=inks))
        for key, values in {
            'seed': (-1, 2**32, True, 1.0, float('nan'), '1'),
            'grain': (True, -.1, .51, float('nan'), None),
            'grain_scale': (False, .49, 32.1, float('inf'), '3'),
        }.items():
            for value in values:
                cases.append(dict(valid, **{key: value}))
        for op in cases:
            with self.subTest(op=op), mock.patch('flagship.common.luminance', side_effect=AssertionError('allocated tone')):
                with self.assertRaises(ValueError):
                    effects.apply(data, op, REPO)


class HalftoneNumericalTest(unittest.TestCase):
    def test_circle_center_boundary_half_and_paper_corners(self):
        data = np.zeros((12, 20, 4), dtype=np.float32); data[..., 3] = 1
        actual = effects.apply(data, {'op': HALFTONE, 'cell_size': 8, 'angle': 0,
                                      'shape': 'circle', 'antialias': .8}, REPO)
        ink = common.parse_color('#172b35').astype(np.float64)
        paper = common.parse_color('#f4eedd').astype(np.float64)
        np.testing.assert_allclose(actual[4, 4, :3], ink, rtol=0, atol=2e-6)
        np.testing.assert_allclose(actual[4, 8, :3], .5 * (paper + ink), rtol=0, atol=2e-6)
        np.testing.assert_allclose(actual[0, 0, :3], paper, rtol=0, atol=2e-6)
        self.assertFalse(np.allclose(actual[..., :3], ink))

    def test_square_sdf_and_half_coverage(self):
        data = np.zeros((8, 8, 4), dtype=np.float32); data[..., 3] = 1
        actual = effects.apply(data, {'op': HALFTONE, 'cell_size': 8, 'angle': 0,
                                      'shape': 'square', 'ink_color': '#000000',
                                      'paper_color': '#ffffff', 'antialias': 1}, REPO)
        np.testing.assert_allclose(actual[4, 4, :3], 0, rtol=0, atol=2e-6)
        np.testing.assert_allclose(actual[4, 0, :3], .5, rtol=0, atol=2e-6)
        np.testing.assert_allclose(actual[4, 1, :3], 0, rtol=0, atol=2e-6)

    def test_flat_disk_means_match_independent_antialiased_reference_and_ideal_area(self):
        for darkness, ideal in ((0, 0), (.25, math.pi / 16), (1, math.pi / 4)):
            with self.subTest(darkness=darkness):
                cell = 16
                source = np.full((32 * cell, 32 * cell, 4), 255, dtype=np.uint8)
                source[..., :3] = round((1 - darkness) * 255)
                data = np.asarray(source, dtype=np.float32) / 255
                data[..., :3] = luma.linear(data[..., :3])
                # Exact analytic linear controls avoid the neutral-code luminance distinction.
                data[..., :3] = 1 - darkness
                op = {'op': HALFTONE, 'cell_size': cell, 'angle': 0, 'shape': 'circle',
                      'ink_color': '#000000', 'paper_color': '#ffffff', 'antialias': .25}
                result = effects.apply(data, op, REPO)
                measured = np.mean(1 - result[..., 0].astype(np.float64))
                reference = halftone_reference(data, cell=cell, antialias=.25)
                sharper = halftone_reference(data, cell=cell, antialias=.05)
                self.assertLessEqual(abs(measured - float(reference.mean())), .03)
                # Sharpening the independent reference approaches the ideal area;
                # fixed pixel discretization need not converge monotonically.
                self.assertLessEqual(abs(float(sharper.mean()) - ideal), .03)
                if darkness == 1:
                    self.assertLess(measured, .90)

    def test_hidden_rgb_alpha_and_outside_cell_centers(self):
        data = base_image(5, 6)
        op = {'op': HALFTONE, 'cell_size': 7, 'angle': 17.5, 'antialias': .8}
        actual = effects.apply(data, op, REPO)
        sanitized = data.copy(); sanitized[sanitized[..., 3] == 0, :3] = 0
        visible = data[..., 3] > 0
        np.testing.assert_allclose(actual[visible], effects.apply(sanitized, op, REPO)[visible], rtol=0, atol=2e-5)
        np.testing.assert_array_equal(actual[..., 3], data[..., 3])
        np.testing.assert_array_equal(actual[data[..., 3] == 0], data[data[..., 3] == 0])
        hidden = np.zeros((1, 1, 4), dtype=np.float32)
        hidden[0, 0] = [210 / 255, 40 / 255, 160 / 255, 0]
        np.testing.assert_array_equal(effects.apply(hidden, op, REPO), hidden)

    def test_invalid_geometry_shape_gain_antialias_before_tone_allocation(self):
        data = np.zeros((2, 2, 4), dtype=np.float32); data[..., 3] = 1
        cases = []
        for cell in (1, 65, 2.0, True, np.bool_(False), float('nan'), '8', None):
            cases.append({'op': HALFTONE, 'cell_size': cell})
        for angle in (-.01, 90, 90.1, True, float('nan'), float('inf'), '17.5', None):
            cases.append({'op': HALFTONE, 'angle': angle})
        for shape in ('rosette', 'Circle', '', None, 1, True):
            cases.append({'op': HALFTONE, 'shape': shape})
        for gain in (True, .09, 10.1, float('nan'), '1'):
            cases.append({'op': HALFTONE, 'dot_gain': gain})
        for antialias in (True, .24, 2.01, float('inf'), None):
            cases.append({'op': HALFTONE, 'antialias': antialias})
        cases.extend([{'op': HALFTONE, 'ink_color': '#12345'},
                      {'op': HALFTONE, 'paper_color': None}])
        for op in cases:
            with self.subTest(op=op), mock.patch('flagship.common.luminance', side_effect=AssertionError('allocated tone')):
                with self.assertRaises(ValueError):
                    effects.apply(data, op, REPO)


class FixtureNumericTest(unittest.TestCase):
    def test_pri01_endpoints_wedge_protected_rgba_and_two_color_math(self):
        root = FIXTURES / 'PRI-01'
        source = luma.load(root / 'previous.png')
        op = json.loads((root / 'recipe.json').read_text())['layers'][0]['operations'][0]
        changed = effects.apply(source, {key: value for key, value in op.items() if key != 'mask'}, root)
        mask = luma.coverage(op['mask'], root, (240, 160))
        expected = masked_reference(source, changed, mask)
        rendered, _ = luma.render(json.loads((root / 'recipe.json').read_text()), root, 'cpu')
        np.testing.assert_allclose(rendered, expected, rtol=0, atol=2e-6)
        np.testing.assert_array_equal(rendered[..., 3], source[..., 3])
        np.testing.assert_array_equal(rendered[mask == 0], source[mask == 0])
        np.testing.assert_array_equal(changed[8, 12, :3], common.parse_color(op['dark_color']))
        np.testing.assert_array_equal(changed[8, 221, :3], common.parse_color(op['light_color']))
        wedge = common.luminance(changed[8, 12:222:10, :3])
        self.assertTrue(np.all(np.diff(wedge) >= 0))
        with Image.open(root / 'output.png') as output:
            np.testing.assert_array_equal(np.asarray(luma.png_image(rendered)), np.asarray(output))
        self.assertEqual(luma.load(root / 'output.png').shape, (160, 240, 4))

    def test_pri02_fixture_offset_first_stage_and_protected_control(self):
        root = FIXTURES / 'PRI-02'
        source = luma.load(root / 'offset-input.png')
        op = json.loads((root / 'offset-recipe.json').read_text())['layers'][0]['operations'][0]
        actual = effects.apply(source, op, root)
        np.testing.assert_allclose(actual, riso_reference(source, op), rtol=0, atol=2e-6)
        primary_spec = json.loads((root / 'recipe.json').read_text())
        first_spec = json.loads((root / 'first-ink-recipe.json').read_text())
        primary, _ = luma.render(primary_spec, root, 'cpu')
        first, _ = luma.render(first_spec, root, 'cpu')
        self.assertTrue(np.all(primary[..., :3] <= first[..., :3] + 2e-6))
        previous = luma.load(root / 'previous.png')
        mask = luma.coverage('mask.png', root, (320, 240))
        np.testing.assert_array_equal(primary[mask == 0], previous[mask == 0])
        np.testing.assert_array_equal(primary[..., 3], previous[..., 3])

    def test_pri03_orientation_icc_alpha_hidden_and_protected_type(self):
        root = FIXTURES / 'PRI-03'
        with Image.open(root / 'backing.png') as backing:
            self.assertEqual(backing.size, (192, 256))
            self.assertEqual(backing.getexif().get(274), 6)
            self.assertTrue(backing.info.get('icc_profile'))
            self.assertEqual(ImageOps.exif_transpose(backing).size, (256, 192))
        with Image.open(root / 'output.png') as output:
            self.assertEqual(output.size, (256, 256))
            self.assertEqual(output.info.get('icc_profile'), luma.SRGB)
        source = luma.load(root / 'input.png')
        legacy = json.loads((root / 'recipe.json').read_text())['layers'][1]['operations'][0]
        op = json.loads((root / 'recipe.json').read_text())['layers'][1]['operations'][1]
        previous_target = effects.apply(source, legacy, root)
        changed = effects.apply(previous_target, {key: value for key, value in op.items() if key != 'mask'}, root)
        np.testing.assert_array_equal(changed[..., 3], previous_target[..., 3])
        np.testing.assert_array_equal(changed[previous_target[..., 3] == 0], previous_target[previous_target[..., 3] == 0])
        mask = luma.coverage('mask.png', root, (256, 256))
        masked = masked_reference(previous_target, changed, mask)
        np.testing.assert_array_equal(masked[mask == 0], previous_target[mask == 0])
        primary, _ = luma.render(json.loads((root / 'recipe.json').read_text()), root, 'cpu')
        previous, _ = luma.render(json.loads((root / 'previous-recipe.json').read_text()), root, 'cpu')
        np.testing.assert_array_equal(primary[mask == 0], previous[mask == 0])

    def test_edits_change_unprotected_region_and_preserve_previous_protected_rgba(self):
        for fixture_id in FIXTURE_IDS:
            with self.subTest(fixture=fixture_id):
                root = FIXTURES / fixture_id
                manifest = json.loads((root / 'manifest.json').read_text())
                size = tuple(manifest['expected']['size'])
                mask = luma.coverage('mask.png', root, size)
                previous = luma.load(root / 'previous.png')
                primary = luma.load(root / 'output.png')
                edited = luma.load(root / 'edited.png')
                np.testing.assert_array_equal(edited[mask == 0], previous[mask == 0])
                self.assertFalse(np.array_equal(edited[mask > 0], primary[mask > 0]))
                self.assertNotEqual((root / 'input.png').read_bytes(), (root / 'previous.png').read_bytes())
                with Image.open(root / 'input.png') as source:
                    self.assertEqual(source.info.get('icc_profile'), luma.SRGB)

    def test_recorded_seed_array_benchmarks_are_actual_and_bounded(self):
        report = json.loads((FIXTURES / 'performance.json').read_text())
        self.assertIn('not a full-corpus', report['scope'])
        self.assertEqual([row['fixture'] for row in report['benchmarks']], list(FIXTURE_IDS))
        for row in report['benchmarks']:
            with self.subTest(fixture=row['fixture']):
                self.assertEqual(row['seed'], {'PRI-01': 501, 'PRI-02': 502, 'PRI-03': 503}[row['fixture']])
                self.assertEqual(row['trials'], 3)
                self.assertEqual(len(row['milliseconds']), 3)
                self.assertTrue(all(math.isfinite(value) and value >= 0 for value in row['milliseconds']))
                self.assertTrue(row['byte_identical_float32'])
                self.assertEqual(len(set(row['float32_sha256'])), 1)

    def test_manifests_provenance_hashes_material_and_actual_review_files(self):
        generator_hash = hashlib.sha256((FIXTURES / 'generate.py').read_bytes()).hexdigest()
        for fixture_id in FIXTURE_IDS:
            with self.subTest(fixture=fixture_id):
                root = FIXTURES / fixture_id
                manifest = json.loads((root / 'manifest.json').read_text())
                self.assertEqual(manifest['schema_version'], 1)
                self.assertEqual(manifest['id'], fixture_id)
                self.assertEqual(manifest['family'], 'print')
                self.assertEqual(manifest['seed'], {'PRI-01': 501, 'PRI-02': 502, 'PRI-03': 503}[fixture_id])
                self.assertEqual(manifest['origin']['kind'], 'original-procedural')
                self.assertIsNone(manifest['origin']['source_url'])
                self.assertEqual(manifest['license_permission']['spdx'], 'CC0-1.0')
                self.assertIn('CC0-1.0 dedication', (FIXTURES / 'generate.py').read_text().split('\n', 8)[1])
                self.assertEqual(manifest['generator']['sha256'], generator_hash)
                self.assertEqual(manifest['input_sha256'], hashlib.sha256((root / manifest['input']).read_bytes()).hexdigest())
                self.assertEqual(manifest['expected']['sha256'], hashlib.sha256((root / 'output.png').read_bytes()).hexdigest())
                self.assertIn('no measured press', manifest['material']['claim'])
                self.assertEqual(manifest['review']['status'], 'reviewed-local')
                self.assertIn('not independent QA', manifest['review']['reviewer'])
                self.assertTrue(manifest['review']['notes'])
                self.assertTrue(manifest['review']['measurements'])
                for alternative in manifest['alternatives']:
                    self.assertEqual(alternative['review']['status'], 'reviewed-local')
                    self.assertIn('not independent QA', alternative['review']['reviewer'])
                for key in ('contact_sheet', 'delivery_preview', 'mask_overlay'):
                    self.assertTrue((root / manifest['evidence'][key]).is_file())
                for path in manifest['evidence']['native_crops']:
                    self.assertTrue((root / path).is_file())
                    with Image.open(root / path) as image:
                        image.verify()
                for branch in (manifest, *manifest['alternatives']):
                    for key in ('input', 'previous', 'recipe', 'output'):
                        self.assertTrue((root / branch[key]).is_file())
                for key, record in manifest['auxiliary_inputs'].items():
                    self.assertEqual(record['sha256'], hashlib.sha256((root / record['path']).read_bytes()).hexdigest(), key)
                with Image.open(root / 'output.png') as output:
                    self.assertEqual(list(output.size), manifest['expected']['size'])
                with Image.open(root / manifest['evidence']['delivery_preview']) as preview:
                    self.assertLess(max(preview.size), max(manifest['expected']['size']))
                    self.assertTrue(preview.info.get('icc_profile'))


class CommandLineFixtureTest(unittest.TestCase):
    def run_render(self, script, recipe, output, backend='cpu', extra=()):
        return subprocess.run([sys.executable, '-B', str(script), 'render', str(recipe), str(output),
                               '--backend', backend, *extra], text=True, capture_output=True)

    def test_source_and_installed_repeat_auxiliary_no_overwrite_and_invalid(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            installed = scratch / 'installed/helix-luma'
            shutil.copytree(SKILL, installed)
            for label, skill in (('source', SKILL), ('installed', installed)):
                script = skill / 'scripts/luma.py'
                for fixture_id in FIXTURE_IDS:
                    with self.subTest(runtime=label, fixture=fixture_id):
                        root = skill / 'examples/flagship/print' / fixture_id
                        manifest = json.loads((root / 'manifest.json').read_text())
                        source_hashes = {path: hashlib.sha256(path.read_bytes()).hexdigest()
                                         for path in root.rglob('*') if path.is_file()}
                        first = scratch / f'{label}-{fixture_id}-first.png'
                        second = scratch / f'{label}-{fixture_id}-second.png'
                        result = self.run_render(script, root / 'recipe.json', first)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertNotIn('Traceback', result.stderr)
                        repeated = self.run_render(script, root / 'recipe.json', second)
                        self.assertEqual(repeated.returncode, 0, repeated.stderr)
                        self.assertEqual(first.read_bytes(), second.read_bytes())
                        runtime = {'python': platform.python_version(), 'pillow': PIL.__version__, 'numpy': np.__version__}
                        if all(manifest['runtime'][key] == value for key, value in runtime.items()):
                            self.assertEqual(first.read_bytes(), (root / 'output.png').read_bytes())
                        with Image.open(first) as output:
                            self.assertEqual(list(output.size), manifest['expected']['size'])
                            self.assertEqual(output.info.get('icc_profile'), luma.SRGB)
                        before = first.read_bytes()
                        retry = self.run_render(script, root / 'recipe.json', first)
                        self.assertEqual(retry.returncode, 2)
                        self.assertFalse(retry.stdout)
                        self.assertEqual(first.read_bytes(), before)
                        self.assertNotIn('Traceback', retry.stderr)
                        for recipe_name, output_name in (
                            ('previous-recipe.json', 'previous.png'),
                            ('edit-recipe.json', 'edited.png'),
                            ('alternative-recipe.json', 'alternative.png'),
                            ('first-ink-recipe.json', 'first-ink.png'),
                            ('offset-recipe.json', 'offset-output.png'),
                        ):
                            if not (root / recipe_name).is_file():
                                continue
                            destination = scratch / f'{label}-{fixture_id}-{output_name}'
                            branch = self.run_render(script, root / recipe_name, destination)
                            self.assertEqual(branch.returncode, 0, branch.stderr)
                            if all(manifest['runtime'][key] == value for key, value in runtime.items()):
                                self.assertEqual(destination.read_bytes(), (root / output_name).read_bytes(), recipe_name)
                        after_hashes = {path: hashlib.sha256(path.read_bytes()).hexdigest()
                                        for path in root.rglob('*') if path.is_file()}
                        self.assertEqual(after_hashes, source_hashes)
                        invalid_output = scratch / f'{label}-{fixture_id}-invalid.png'
                        invalid_spec = json.loads((root / 'recipe.json').read_text())
                        for layer in invalid_spec['layers']:
                            layer['path'] = str((root / layer['path']).resolve())
                            for operation in layer.get('operations', []):
                                if isinstance(operation.get('mask'), str):
                                    operation['mask'] = str((root / operation['mask']).resolve())
                                if operation.get('op', '').startswith('flagship.print.'):
                                    operation['version'] = 2
                        invalid_recipe = scratch / f'{label}-{fixture_id}-invalid.json'
                        invalid_recipe.write_text(json.dumps(invalid_spec))
                        invalid = self.run_render(script, invalid_recipe, invalid_output)
                        self.assertEqual(invalid.returncode, 2)
                        self.assertFalse(invalid_output.exists())
                        self.assertNotIn('Traceback', invalid.stderr)


class CommandLineValidationTest(unittest.TestCase):
    def test_bad_values_wrong_counts_missing_root_and_unchanged_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = np.zeros((4, 4, 4), dtype=np.uint8); source[..., 3] = 255
            Image.fromarray(source, 'RGBA').save(root / 'input.png')
            inks = [
                {'color': '#dd7040', 'offset': [2, -1], 'density': 1, 'opacity': .82},
                {'color': '#287d78', 'offset': [-2, 1], 'density': .65, 'opacity': .82},
            ]
            valid = {
                DUOTONE: {'op': DUOTONE, 'dark_color': '#172b45', 'light_color': '#f4eedd'},
                RISO: {'op': RISO, 'inks': inks, 'grain': 0},
                HALFTONE: {'op': HALFTONE, 'cell_size': 7, 'angle': 17.5, 'shape': 'circle'},
            }
            bad_ops = [
                dict(valid[DUOTONE], gamma=float('nan')),
                dict(valid[DUOTONE], gamma=True),
                dict(valid[RISO], inks=inks[:1]),
                dict(valid[RISO], inks=inks + [inks[0]]),
                dict(valid[RISO], paper_color='#000000'),
                dict(valid[RISO], inks=[dict(inks[0], offset=[True, 0]), inks[1]]),
                dict(valid[RISO], inks=[dict(inks[0], gamma=float('inf')), inks[1]]),
                dict(valid[HALFTONE], cell_size=True),
                dict(valid[HALFTONE], angle=-1),
                dict(valid[HALFTONE], shape='unknown'),
                dict(valid[HALFTONE], antialias=float('nan')),
            ]
            script = SCRIPTS / 'luma.py'
            for index, op in enumerate(bad_ops):
                with self.subTest(index=index, op=op):
                    spec = {'version': 1, 'size': [4, 4], 'layers': [
                        {'type': 'image', 'path': 'input.png', 'operations': [op]}]}
                    path = root / f'bad-{index}.json'
                    path.write_text(json.dumps(spec))
                    output = root / f'bad-{index}.png'
                    result = subprocess.run([sys.executable, '-B', str(script), 'render', str(path), str(output), '--backend', 'cpu'], text=True, capture_output=True)
                    self.assertEqual(result.returncode, 2, result.stdout)
                    self.assertFalse(output.exists())
                    self.assertNotIn('Traceback', result.stderr)
            # Invalid parameters cannot replace an older destination either.
            preserved = root / 'preserved.png'
            preserved.write_bytes(b'old destination bytes')
            spec = {'version': 1, 'size': [4, 4], 'layers': [
                {'type': 'image', 'path': 'input.png', 'operations': [dict(valid[DUOTONE], gamma=True)]}]}
            (root / 'preserved.json').write_text(json.dumps(spec))
            result = subprocess.run([sys.executable, '-B', str(script), 'render', str(root / 'preserved.json'), str(preserved), '--backend', 'cpu'], text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(preserved.read_bytes(), b'old destination bytes')
            self.assertNotIn('Traceback', result.stderr)
            missing = {'version': 1, 'size': [4, 4], 'layers': [{'type': 'image', 'path': 'missing.png', 'operations': []}]}
            (root / 'missing.json').write_text(json.dumps(missing))
            result = subprocess.run([sys.executable, '-B', str(script), 'render', str(root / 'missing.json'), str(root / 'missing-output.png'), '--backend', 'cpu'], text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertFalse((root / 'missing-output.png').exists())
            self.assertNotIn('Traceback', result.stderr)


if __name__ == '__main__':
    unittest.main()
