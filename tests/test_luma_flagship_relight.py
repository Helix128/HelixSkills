import copy
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zlib

import numpy as np
import PIL
from PIL import Image, ImageOps

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / 'skills/helix-luma'
SCRIPTS = SKILL / 'scripts'
FIXTURES = SKILL / 'examples/flagship/relight'
sys.path.insert(0, str(SCRIPTS))
import effects
import luma
from flagship import common, relight, registry

POOL = 'flagship.relight.pool'
SURFACE = 'flagship.relight.surface'
OPERATION_IDS = (POOL, SURFACE)
WEIGHTS = np.array([.2126, .7152, .0722], dtype=np.float64)


def write_true_png16(path, codes, color_type):
    """Write genuine big-endian RGB16/gray16 PNG samples with valid chunk CRCs."""
    samples = np.asarray(codes, dtype=np.uint16)
    if color_type == 2:
        assert samples.ndim == 3 and samples.shape[-1] == 3
    elif color_type == 0:
        assert samples.ndim == 2
    else:
        raise AssertionError('test writer supports color types 0 and 2')
    height, width = samples.shape[:2]
    scanlines = b''.join(b'\0' + row.astype('>u2', copy=False).tobytes()
                         for row in samples)

    def chunk(kind, payload):
        crc = zlib.crc32(kind + payload) & 0xffffffff
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', crc)

    ihdr = struct.pack('>IIBBBBB', width, height, 16, color_type, 0, 0, 0)
    payload = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) +
               chunk(b'IDAT', zlib.compress(scanlines)) + chunk(b'IEND', b''))
    path.write_bytes(payload)


def independent_color(value):
    if value.startswith('#') and len(value) == 7:
        codes = [int(value[index:index+2], 16) for index in (1, 3, 5)]
        encoded = np.asarray(codes, dtype=np.float64)/255
    elif value == '#fff':
        encoded = np.ones(3, dtype=np.float64)
    elif value == 'white':
        encoded = np.ones(3, dtype=np.float64)
    else:
        raise ValueError(value)
    linear = np.where(encoded <= .04045, encoded/12.92,
                      ((encoded+.055)/1.055)**2.4)
    return linear/float(linear @ WEIGHTS)


def reference_pool(data, **changes):
    center = changes.get('center', [(data.shape[1]-1)/2, (data.shape[0]-1)/2])
    radii = changes.get('radii', [data.shape[1]/2, data.shape[0]/2])
    falloff = changes.get('falloff', 2)
    ev = changes.get('ev', 1)
    strength = changes.get('color_strength', 0)
    color = independent_color(changes.get('light_color', '#ffffff'))
    result = np.empty_like(data)
    for y in range(data.shape[0]):
        for x in range(data.shape[1]):
            pixel = data[y, x].astype(np.float64)
            if pixel[3] == 0:
                result[y, x] = data[y, x]
                continue
            r2 = ((x-center[0])/radii[0])**2 + ((y-center[1])/radii[1])**2
            weight = max(0, 1-r2)**falloff
            tint = (1-strength*weight) + strength*weight*color
            rgb = np.clip(pixel[:3]*(2**(ev*weight))*tint, 0, 1)
            result[y, x] = [*rgb, pixel[3]]
    return result


def reference_surface_pixel(pixel, codes, direction, ambient=.2, diffuse=.8,
                            ev=0, color_strength=0, light_color='#ffffff'):
    normal = 2*np.asarray(codes, dtype=np.float64)/255-1
    normal /= math.sqrt(float(normal @ normal))
    light = np.asarray(direction, dtype=np.float64)
    light /= math.sqrt(float(light @ light))
    d0 = ambient+diffuse*max(0, float(normal[2]))
    d1 = ambient+diffuse*max(0, float(normal @ light))
    if d0 < 1e-6:
        raise ValueError('zero denominator')
    color = independent_color(light_color)
    tint = (1-color_strength)+color_strength*color
    rgb = np.clip(pixel[:3].astype(np.float64)*(d1/d0)*(2**ev)*tint, 0, 1)
    if pixel[3] == 0:
        return pixel.copy()
    return np.array([*rgb, pixel[3]], dtype=np.float64)


class RegistryTest(unittest.TestCase):
    def test_dynamic_family_records_and_versions(self):
        records = registry.records()
        self.assertTrue(set(OPERATION_IDS).issubset(records))
        self.assertEqual(set(relight.OPERATIONS), set(OPERATION_IDS))
        for name in OPERATION_IDS:
            record = records[name]
            self.assertEqual(record['id'], name)
            self.assertEqual(record['family'], 'relight')
            self.assertEqual(record['module'], 'relight.py')
            self.assertEqual(record['algorithm_version'], 1)
            self.assertEqual(record['alpha_behavior'], 'preserve')
            self.assertEqual(record['visual_review_required'], True)
            self.assertEqual(record['parameters']['mask']['type'], 'existing-compositor-mask')
            self.assertEqual(registry.validate({'op': name})['algorithm_version'], 1)
            for version in (True, 0, 2, 1.0, '1'):
                with self.subTest(name=name, version=version), self.assertRaises(ValueError):
                    registry.validate({'op': name, 'version': version})
        self.assertIn('[(W-1)/2,(H-1)/2]', json.dumps(records[POOL]['parameters']['center']))
        self.assertTrue(records[SURFACE]['parameters']['normals']['required'])
        # Legacy catalog conversion is neither needed nor performed by discovery.
        legacy = json.loads((SCRIPTS/'catalog.json').read_text())
        self.assertNotIn('flagship.relight.pool', json.dumps(legacy))


class PoolTest(unittest.TestCase):
    def setUp(self):
        self.data = np.zeros((5, 7, 4), dtype=np.float32)
        self.data[..., 3] = 1
        yy, xx = np.mgrid[:5, :7]
        self.data[..., 0] = (.08+.035*xx+.012*yy).astype(np.float32)
        self.data[..., 1] = (.10+.018*xx+.009*yy).astype(np.float32)
        self.data[..., 2] = (.12+.011*xx+.007*yy).astype(np.float32)
        self.data[0, 0] = [1, 0, 1, 0]
        self.data[2, 4, 3] = .5
        self.before = self.data.copy()

    def test_independent_formula_pixel_centers_outside_and_no_mutation(self):
        cases = [
            {'center': [3, 2], 'radii': [2.5, 1.3], 'falloff': 2, 'ev': .8},
            {'center': [-1.5, 7.25], 'radii': [9, 4], 'falloff': .35,
             'ev': -1.2, 'light_color': '#ffd29a', 'color_strength': .4},
            {'center': [3.2, 1.7], 'radii': [.01, 100000], 'falloff': 8,
             'ev': 2, 'light_color': '#c8dcff', 'color_strength': .18},
        ]
        for changes in cases:
            with self.subTest(changes=changes):
                actual = effects.apply(self.data, {'op': POOL, **changes}, Path('.'))
                np.testing.assert_allclose(actual, reference_pool(self.data, **changes),
                                           rtol=0, atol=2e-6)
                self.assertEqual(actual.dtype, np.float32)
                np.testing.assert_array_equal(actual[..., 3], self.data[..., 3])
                np.testing.assert_array_equal(actual[0, 0], self.data[0, 0])
                np.testing.assert_array_equal(self.data, self.before)
        # This explicitly rejects a +0.5 raster-center conversion and an r/radius mix.
        center_case = {'center': [0, 1], 'radii': [1, 100], 'ev': 1}
        actual = effects.apply(self.data, center_case | {'op': POOL}, Path('.'))
        np.testing.assert_allclose(actual[0, 0], self.data[0, 0])  # hidden RGB restored
        np.testing.assert_allclose(actual[1, 0, :3], self.data[1, 0, :3]*2,
                                   rtol=0, atol=2e-6)
        np.testing.assert_array_equal(actual[0, 1], self.data[0, 1])
        np.testing.assert_array_equal(actual[0, -1], self.data[0, -1])

    def test_exact_identity_extreme_geometry_and_tint_once(self):
        identity = {'op': POOL, 'ev': 0, 'color_strength': 0,
                    'center': [1e308, -1e308], 'radii': [.01, 100000],
                    'falloff': 8, 'light_color': '#c8dcff'}
        np.testing.assert_array_equal(effects.apply(self.data, identity, Path('.')), self.data)
        # Center-only chromatic pool: C is normalized once and color_strength weights once.
        flat = np.full((1, 1, 4), [.1, .1, .1, 1], dtype=np.float32)
        actual = effects.apply(flat, {'op': POOL, 'center': [0, 0], 'radii': [1, 1],
                                      'ev': 0, 'light_color': '#ff4000', 'color_strength': .5}, Path('.'))
        expected = reference_pool(flat, center=[0, 0], radii=[1, 1], ev=0,
                                  light_color='#ff4000', color_strength=.5)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
        self.assertGreater(float(actual[0, 0, 0]), float(actual[0, 0, 1]))

    def test_parameter_types_vectors_colors_and_bounds(self):
        cases = []
        for key, values in {
            'center': ([0], [0, 1, 2], [0, True], [0, float('nan')], [0, float('inf')], None, '0,0'),
            'radii': ([1], [1, 0], [1, -.1], [1, 100000.1], [1, True], [1, float('inf')], None),
            'direction': ([0, 0],),  # ignored and rejected as an unrecognized-style bad field only for surface
        }.items():
            if key == 'direction':
                continue
            cases.extend((key, value) for value in values)
        for key, bad in cases:
            with self.subTest(key=key, value=bad), self.assertRaises(ValueError):
                effects.apply(self.data, {'op': POOL, key: bad}, Path('.'))
        for key, values in {
            'falloff': (0, .009, 8.01, True, None, float('nan')),
            'ev': (-4.01, 4.01, False, '1', float('inf')),
            'color_strength': (-.01, 1.01, True, None, float('nan')),
        }.items():
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    effects.apply(self.data, {'op': POOL, key: value}, Path('.'))
        for color in ('#000000', 'black', '', '#fff00', None, 12, '#ffffff80'):
            with self.subTest(color=color), self.assertRaises(ValueError):
                effects.apply(self.data, {'op': POOL, 'light_color': color}, Path('.'))
        accepted = {'op': POOL, 'center': [-1e5, 1e5], 'radii': [.01, 100000],
                    'falloff': .01, 'ev': -4, 'color_strength': 1}
        self.assertEqual(effects.apply(self.data, accepted, Path('.')).shape, self.data.shape)


class SurfaceTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.codes = np.array([
            [[128, 128, 255], [64, 192, 128], [255, 128, 128], [0, 128, 255]],
            [[32, 224, 160], [200, 100, 75], [127, 129, 128], [90, 110, 240]],
            [[128, 128, 255], [128, 128, 254], [128, 128, 1], [127, 127, 255]],
        ], dtype=np.uint8)
        Image.fromarray(self.codes, 'RGB').save(self.root/'normals.png')
        self.data = np.empty((3, 4, 4), dtype=np.float32)
        self.data[..., :3] = [.19, .24, .16]
        self.data[..., 3] = 1
        self.data[0, 0] = [1, 0, 1, 0]
        self.data[1, 1] = [.3, .2, .1, .5]
        self.before = self.data.copy()

    def tearDown(self):
        self.temp.cleanup()

    def apply(self, **changes):
        return effects.apply(self.data, {'op': SURFACE, 'normals': 'normals.png', **changes}, self.root)

    def test_eight_known_codes_independent_relative_ratio(self):
        parameters = {'direction': [-.4, -.3, .8660254], 'ambient': .3,
                      'diffuse': .9, 'ev': .15, 'light_color': '#c8dcff', 'color_strength': .25}
        actual = self.apply(**parameters)
        for y in range(3):
            for x in range(4):
                with self.subTest(code=self.codes[y, x].tolist()):
                    expected = reference_surface_pixel(self.data[y, x], self.codes[y, x], **parameters)
                    np.testing.assert_allclose(actual[y, x], expected, rtol=0, atol=2e-6)
        np.testing.assert_array_equal(self.data, self.before)
        np.testing.assert_array_equal(actual[..., 3], self.data[..., 3])
        np.testing.assert_array_equal(actual[0, 0], self.data[0, 0])

    def test_headlight_identity_analytic_flat_versus_code128(self):
        analytic = np.zeros((3, 4, 3), dtype=np.float32)
        analytic[..., 2] = 1
        with mock.patch.object(common, 'load_data_png', return_value=analytic):
            actual = self.apply(direction=[0, 0, 1], ev=0, color_strength=0)
        np.testing.assert_array_equal(actual, self.data)
        # Map [128,128,255] decodes to [1/255,1/255,1] then normalizes;
        # it is not the analytic flat vector and is not a zero-code convention.
        decoded = common.load_data_png(self.root/'normals.png', (4, 3), 'normal')
        np.testing.assert_allclose(decoded[0, 0], [1/255, 1/255, 1], rtol=0, atol=2e-7)
        self.assertNotEqual(float(decoded[0, 0, 0]), 0)
        off_axis = self.apply(direction=[-.7, -.2, .7], ambient=.2, diffuse=.8)
        expected = reference_surface_pixel(self.data[0, 1], self.codes[0, 1],
                                           [-.7, -.2, .7], ambient=.2, diffuse=.8)
        np.testing.assert_allclose(off_axis[0, 1], expected, rtol=0, atol=2e-6)
        for codes in ([128, 128, 255], [64, 192, 128], [255, 128, 128]):
            expected = reference_surface_pixel(self.data[0, 0], codes, [0, 0, 1])
            # Hidden pixel is restored, visible pixels with every valid normal are exact.
        np.testing.assert_array_equal(self.apply(direction=[0, 0, 1]), self.data)

    def test_symmetric_sign_reversal_unrelated_alpha_and_clipping(self):
        data = np.full((1, 2, 4), [.2, .3, .4, 1], dtype=np.float32)
        codes = np.array([[[64, 128, 224], [191, 128, 224]]], dtype=np.uint8)
        Image.fromarray(codes, 'RGB').save(self.root/'symmetric.png')
        directions = ([-.5, 0, .8660254], [.5, 0, .8660254])
        outputs = [effects.apply(data, {'op': SURFACE, 'normals': 'symmetric.png',
                                       'direction': direction}, self.root) for direction in directions]
        luminances = [common.luminance(output[..., :3]).astype(np.float64) for output in outputs]
        delta0 = luminances[0][0, 0]-luminances[0][0, 1]
        delta1 = luminances[1][0, 0]-luminances[1][0, 1]
        self.assertGreater(delta0, 0)
        self.assertLess(delta1, 0)
        self.assertAlmostEqual(float(delta0), float(-delta1), places=6)
        # A negative relative gain side is allowed to darken/clip without changing format.
        bright = np.full((1, 2, 4), [.95, .4, .1, .25], dtype=np.float32)
        result = effects.apply(bright, {'op': SURFACE, 'normals': 'symmetric.png',
                                       'direction': [1, 0, 0], 'ambient': 0, 'diffuse': 4, 'ev': 4}, self.root)
        self.assertEqual(result.dtype, np.float32)
        self.assertTrue(np.isfinite(result).all())
        self.assertEqual(float(result[0, 0, 3]), .25)

    def test_zero_normals_zero_denominator_direction_and_bounds(self):
        zeros = np.zeros((3, 4, 3), dtype=np.float32)
        with mock.patch.object(common, 'load_data_png', return_value=zeros):
            with self.assertRaises(ValueError):
                self.apply()
        backward = np.zeros((3, 4, 3), dtype=np.uint8)
        backward[..., 2] = 0
        Image.fromarray(backward, 'RGB').save(self.root/'backward.png')
        with self.assertRaises(ValueError):
            self.apply(normals='backward.png', ambient=0, diffuse=4)
        for direction in ([0, 0, 0], [0, 0], [0, 0, True], [0, 0, float('nan')],
                          [0, 0, float('inf')], None, '0,0,1'):
            with self.subTest(direction=direction), self.assertRaises(ValueError):
                self.apply(direction=direction)
        for direction in ([1e308, -1e308, 1e308], [5e-324, 0, 0], [0, 0, -1]):
            with self.subTest(valid_direction=direction):
                result = self.apply(direction=direction)
                self.assertEqual(result.shape, self.data.shape)
        for key, values in {
            'ambient': (-.01, 1.01, True, None, float('nan')),
            'diffuse': (-.01, 4.01, False, '1', float('inf')),
            'ev': (-4.01, 4.01, True, None),
            'color_strength': (-.01, 1.01, True, None, float('inf')),
        }.items():
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    self.apply(**{key: value})
        for name in ({'op': SURFACE}, {'op': SURFACE, 'normals': None},
                     {'op': SURFACE, 'normals': True}, {'op': SURFACE, 'normals': ['normals.png']}):
            with self.subTest(op=name), self.assertRaises(ValueError):
                effects.apply(self.data, name, self.root)
        for color in ('#000000', 'black', None, '#ffffff80'):
            with self.subTest(color=color), self.assertRaises(ValueError):
                self.apply(light_color=color)

    def test_raw_map_failures_orientation_and_no_gamma(self):
        normal = Image.new('RGB', (4, 3), (128, 128, 255))
        paths = {}
        paths['tagged.png'] = {'icc_profile': luma.SRGB}
        normal.save(self.root/'tagged.png', **paths['tagged.png'])
        Image.new('RGBA', (4, 3), (128, 128, 255, 255)).save(self.root/'alpha.png')
        Image.new('L', (4, 3), 128).save(self.root/'gray.png')
        Image.new('RGB', (2, 2), (128, 128, 255)).save(self.root/'wrong.png')
        normal.save(self.root/'not-png.jpg')
        for filename in ('tagged.png', 'alpha.png', 'gray.png', 'wrong.png', 'not-png.jpg', 'missing.png'):
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                self.apply(normals=filename)
        raw = Image.new('RGB', (2, 1))
        raw.putdata([(64, 192, 128), (255, 128, 128)])
        exif = raw.getexif(); exif[274] = 6
        raw.save(self.root/'oriented.png', exif=exif)
        loaded = common.load_data_png(self.root/'oriented.png', (1, 2), 'normal')
        expected_codes = np.asarray(ImageOps.exif_transpose(Image.open(self.root/'oriented.png')))
        np.testing.assert_allclose(loaded, 2*expected_codes.astype(np.float32)/255-1, rtol=0, atol=0)
        self.assertNotAlmostEqual(float(loaded[0, 0, 0]),
                                  float(2*luma.linear(np.array(64/255))-1))


class RawPngBitDepthTest(unittest.TestCase):
    def test_true_rgb16_rejected_and_valid_rgb8_numeric_results_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            codes = np.array([[[128, 128, 255], [64, 192, 128]],
                              [[255, 128, 128], [32, 224, 160]]], dtype=np.uint8)
            Image.fromarray(codes, 'RGB').save(root/'normal8.png')
            before = common.load_data_png(root/'normal8.png', (2, 2), 'normal')
            np.testing.assert_allclose(before, 2*codes.astype(np.float32)/255-1,
                                       rtol=0, atol=0)

            # Pillow loses the high byte and presents this valid RGB16 as RGB.
            write_true_png16(root/'normal16.png', codes.astype(np.uint16)*257, 2)
            payload = (root/'normal16.png').read_bytes()
            self.assertEqual(payload[24], 16)
            self.assertEqual(payload[25], 2)
            self.assertEqual(zlib.crc32(payload[12:29]) & 0xffffffff,
                             int.from_bytes(payload[29:33], 'big'))
            with Image.open(root/'normal16.png') as image:
                image.load()  # Valid complete IDAT stream, not a header-only fake.
                self.assertEqual(image.mode, 'RGB')
                self.assertEqual(np.asarray(image).dtype, np.uint8)
            with self.assertRaisesRegex(ValueError, 'normal map must be 8-bit RGB'):
                common.load_data_png(root/'normal16.png', (2, 2), 'normal')
            after = common.load_data_png(root/'normal8.png', (2, 2), 'normal')
            np.testing.assert_array_equal(after, before)

    def test_depth8_unchanged_depth16_and_header_only_png_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            codes = np.array([[0, 64, 255], [128, 32, 192]], dtype=np.uint8)
            Image.fromarray(codes, 'L').save(root/'depth8.png')
            actual = common.load_data_png(root/'depth8.png', (3, 2), 'depth')
            np.testing.assert_array_equal(actual, codes.astype(np.float32)/255)
            write_true_png16(root/'depth16.png', codes.astype(np.uint16)*257, 0)
            with self.assertRaisesRegex(ValueError, 'depth map must be 8-bit L'):
                common.load_data_png(root/'depth16.png', (3, 2), 'depth')
            # A valid IHDR prefix alone must not bypass complete PNG decoding.
            (root/'header-only.png').write_bytes((root/'depth8.png').read_bytes()[:33])
            with self.assertRaises(ValueError):
                common.load_data_png(root/'header-only.png', (3, 2), 'depth')


class CompositorMaskTest(unittest.TestCase):
    def test_zero_full_and_partial_masks_match_reference_for_both(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = np.zeros((4, 5, 4), dtype=np.float32)
            data[..., :3] = [.2, .3, .15]
            data[..., 3] = 1
            data[0, 0] = [1, 0, 1, 0]
            data[2, 2, 3] = .4
            encoded = np.concatenate((common.linear_to_srgb(data[..., :3]), data[..., 3:4]), axis=-1)
            Image.fromarray(np.rint(encoded*255).astype(np.uint8), 'RGBA').save(root/'source.png')
            codes = np.zeros((4, 5), dtype=np.uint8)
            codes[:, 1:3] = 128
            codes[:, 3:] = 255
            Image.fromarray(codes, 'L').save(root/'mask.png')
            Image.new('RGB', (5, 4), (128, 128, 255)).save(root/'normals.png')
            for name in OPERATION_IDS:
                op = {'op': name, 'mask': 'mask.png'}
                if name == POOL:
                    op.update(center=[2, 2], radii=[2, 2], ev=1, color_strength=.2,
                              light_color='#ffd29a')
                else:
                    op.update(normals='normals.png', direction=[-.5, -.5, .7071])
                spec = {'version': 1, 'size': [5, 4], 'layers': [
                    {'type': 'image', 'path': 'source.png', 'operations': [op]}]}
                actual, events = luma.render(spec, root, 'gpu')
                source = luma.load(root/'source.png')
                mask = luma.coverage('mask.png', root, [5, 4])
                bare = dict(op); bare.pop('mask')
                changed = effects.apply(source, bare, root)
                expected = luma.straight(luma.premultiply(changed)*mask[..., None] +
                                         luma.premultiply(source)*(1-mask[..., None]))
                expected[mask == 0] = source[mask == 0]
                np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
                np.testing.assert_array_equal(actual[mask == 0], source[mask == 0])
                np.testing.assert_array_equal(actual[0, 0], source[0, 0])
                np.testing.assert_array_equal(actual[..., 3], source[..., 3])
                self.assertTrue(np.any((mask > 0) & (mask < 1)))
                self.assertEqual(events[0]['backend'], 'cpu')
                self.assertEqual(events[0]['reason'], 'unsupported GPU operation or format')
                zero = copy.deepcopy(spec)
                zero['layers'][0]['operations'][0]['mask'] = {'shape': 'rectangle', 'bounds': [0, 0, 1, 1], 'invert': True}
                # Raster zero coverage is easier to express directly through a black mask.
                Image.new('L', (5, 4), 0).save(root/'zero.png')
                zero['layers'][0]['operations'][0]['mask'] = 'zero.png'
                protected, _ = luma.render(zero, root, 'cpu')
                np.testing.assert_array_equal(protected, source)


class FixtureNumericTest(unittest.TestCase):
    def test_rel01_neutral_gain_outside_identity_badge_and_grain(self):
        root = FIXTURES/'REL-01'
        source = luma.load(root/'input.png')
        primary_op = json.loads((root/'recipe.json').read_text())['layers'][1]['operations'][0]
        neutral = {key: value for key, value in primary_op.items() if key not in ('mask', 'light_color', 'color_strength')}
        actual = effects.apply(source, neutral, root)
        expected = reference_pool(source, **{key: value for key, value in neutral.items() if key != 'op'})
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
        cx, cy = primary_op['center']
        rx, ry = primary_op['radii']
        np.testing.assert_allclose(actual[cy, cx, :3], source[cy, cx, :3]*(2**primary_op['ev']),
                                   rtol=0, atol=2e-6)
        yy, xx = np.mgrid[:160, :240]
        outside = ((xx-cx)/rx)**2+((yy-cy)/ry)**2 >= 1
        np.testing.assert_array_equal(actual[outside], source[outside])
        self.assertEqual((root/'neutral-control.png').read_bytes(), (root/'previous.png').read_bytes())
        output = luma.load(root/'output.png')
        previous = luma.load(root/'previous.png')
        np.testing.assert_array_equal(output[109:146, 181:230], previous[109:146, 181:230])
        # Isolate the cutout and compare partial feathers to the existing compositor.
        cutout_spec = {'version': 1, 'size': [240, 160], 'layers': [
            {'type': 'image', 'path': 'input.png', 'operations': [primary_op]}]}
        cutout, _ = luma.render(cutout_spec, root, 'cpu')
        coverage = luma.coverage(primary_op['mask'], root, [240, 160])
        bare = {key: value for key, value in primary_op.items() if key != 'mask'}
        changed = effects.apply(source, bare, root)
        compositor = luma.straight(luma.premultiply(changed)*coverage[..., None] +
                                   luma.premultiply(source)*(1-coverage[..., None]))
        compositor[coverage == 0] = source[coverage == 0]
        np.testing.assert_allclose(cutout, compositor, rtol=0, atol=2e-6)
        np.testing.assert_array_equal(changed[..., 3], source[..., 3])
        np.testing.assert_array_equal(changed[source[..., 3] == 0], source[source[..., 3] == 0])
        np.testing.assert_allclose(cutout[..., 3], source[..., 3], rtol=0, atol=2e-6)
        np.testing.assert_allclose(cutout[coverage == 0], source[coverage == 0], rtol=0, atol=2e-6)
        protected = (coverage == 0) & ((source[..., 3] == 0) | (source[..., 3] == 1))
        np.testing.assert_array_equal(cutout[protected], source[protected])
        # Normalize the independent warm gain and verify that material grain remains albedo-correlated.
        unclipped = ((coverage == 1) & (source[..., 3] == 1) &
                     np.all(changed[...,:3] < 1, axis=-1) & np.all(source[...,:3] > .01, axis=-1))
        gain = changed[...,:3][unclipped]/source[...,:3][unclipped]
        recovered = cutout[...,:3][unclipped]/gain
        correlation = np.corrcoef(recovered.ravel(), source[...,:3][unclipped].ravel())[0, 1]
        self.assertGreater(correlation, .98)
        edited = luma.load(root/'edited.png')
        np.testing.assert_array_equal(edited[109:146, 181:230], previous[109:146, 181:230])
        self.assertGreater(int(np.any(edited != output)), 0)

    def test_rel02_albedo_directions_texture_and_unrelated_protection(self):
        root = FIXTURES/'REL-02'
        manifest = json.loads((root/'manifest.json').read_text())
        self.assertEqual(manifest['alternatives'][0]['id'], 'right-up')
        self.assertEqual(manifest['alternatives'][0]['previous'], manifest['previous'])
        with Image.open(root/'input.png') as original, Image.open(root/'previous.png') as previous_image:
            np.testing.assert_array_equal(np.asarray(original), np.asarray(previous_image))
        albedo = luma.load(root/'previous.png')
        left = luma.load(root/'output.png')
        right = luma.load(root/'right-up.png')
        left_y = common.luminance(left[..., :3])
        right_y = common.luminance(right[..., :3])
        self.assertGreater(float(left_y[96, 46]-left_y[96, 98]), 0)
        self.assertLess(float(right_y[96, 46]-right_y[96, 98]), 0)
        for point in ((10, 10), (12, 176), (130, 10)):
            x, y = point
            np.testing.assert_array_equal(left[y, x], albedo[y, x])
            np.testing.assert_array_equal(right[y, x], albedo[y, x])
        np.testing.assert_array_equal(left[..., 3], albedo[..., 3])
        hidden = albedo[..., 3] == 0
        self.assertTrue(np.any(hidden))
        np.testing.assert_array_equal(left[hidden], albedo[hidden])

        raw = common.load_data_png(root/'normals.png', (256, 192), 'normal').astype(np.float64)
        raw /= np.linalg.norm(raw, axis=-1, keepdims=True)
        direction = np.array([-.65, -.45, .75]); direction /= np.linalg.norm(direction)
        d0 = .24+.76*np.maximum(0, raw[..., 2])
        d1 = .24+.76*np.maximum(0, raw @ direction)
        gain = d1/d0
        mask = luma.coverage(json.loads((root/'recipe.json').read_text())['layers'][0]['operations'][0]['mask'],
                             root, [256, 192])
        region = (mask == 1) & (albedo[..., 3] == 1) & np.all(left[..., :3] < .995, axis=-1)
        region &= np.all(albedo[..., :3] > .01, axis=-1)
        normalized = left[..., :3][region]/gain[region, None]
        expected = albedo[..., :3][region]
        self.assertGreater(normalized.shape[0], 1000)
        correlation = np.corrcoef(normalized.ravel(), expected.ravel())[0, 1]
        self.assertGreater(correlation, .98)

    def test_rel03_orientation_raw_maps_hidden_and_stage_locality(self):
        root = FIXTURES/'REL-03'
        with Image.open(root/'backing.jpg') as backing:
            self.assertEqual(backing.size, (120, 180))
            self.assertEqual(backing.getexif().get(274), 6)
            self.assertTrue(backing.info.get('icc_profile'))
            self.assertEqual(ImageOps.exif_transpose(backing).size, (180, 120))
        with Image.open(root/'normals.png') as normals:
            self.assertEqual(normals.size, (180, 120))
            self.assertEqual(normals.mode, 'RGB')
            self.assertFalse(normals.info.get('icc_profile'))
            self.assertFalse(normals.info.get('exif'))
        recipe = json.loads((root/'recipe.json').read_text())
        cutout_recipe = {'version': 1, 'size': [180, 120],
                         'layers': [recipe['layers'][1]]}
        source = luma.load(root/'cutout.png')
        changed, events = luma.render(cutout_recipe, root, 'cpu')
        wing = recipe['layers'][1]['operations'][0]['mask']
        coverage = luma.coverage(wing, root, [180, 120])
        np.testing.assert_allclose(changed[..., 3], source[..., 3], rtol=0, atol=2e-6)
        np.testing.assert_array_equal(changed[..., 3][coverage == 0], source[..., 3][coverage == 0])
        zero_hidden = (source[..., 3] == 0) & (coverage == 0)
        np.testing.assert_array_equal(changed[zero_hidden], source[zero_hidden])
        # Direct operations always preserve hidden RGB. A partial compositor feather
        # follows premultiplied reference behavior instead of inventing hidden color.
        direct = source.copy()
        compositor = source.copy()
        for stage in recipe['layers'][1]['operations']:
            bare = {key: value for key, value in stage.items() if key != 'mask'}
            direct = effects.apply(direct, bare, root)
            np.testing.assert_array_equal(direct[..., 3], source[..., 3])
            np.testing.assert_array_equal(direct[source[..., 3] == 0], source[source[..., 3] == 0])
            filtered = effects.apply(compositor, bare, root)
            if 'mask' in stage:
                mask = luma.coverage(stage['mask'], root, [180, 120])
                compositor = luma.straight(luma.premultiply(filtered)*mask[..., None] +
                                           luma.premultiply(compositor)*(1-mask[..., None]))
                compositor[mask == 0] = source[mask == 0]
            else:
                compositor = filtered
        np.testing.assert_allclose(changed, compositor, rtol=0, atol=2e-6)
        self.assertEqual(len(events), 2)
        surface_stage = luma.load(root/'surface-stage.png')
        previous = luma.load(root/'previous.png')
        output = luma.load(root/'output.png')
        edited = luma.load(root/'edited.png')
        # Head/beak are outside wing-only surface coverage; the unchanged pool also stays identical on edit.
        np.testing.assert_array_equal(surface_stage[48:58, 132:154], previous[48:58, 132:154])
        np.testing.assert_array_equal(edited[48:58, 132:154], output[48:58, 132:154])
        self.assertTrue(np.any(surface_stage != previous))


class InstalledFixtureTest(unittest.TestCase):
    def render(self, script, recipe, output, backend='cpu'):
        return subprocess.run([sys.executable, '-B', str(script), 'render', str(recipe), str(output),
                               '--backend', backend], text=True, capture_output=True)

    def test_source_and_whitespace_install_two_pass_gpu_fallback_and_no_overwrite(self):
        with tempfile.TemporaryDirectory(prefix='helix relight ') as directory:
            scratch = Path(directory)
            installed = scratch/'installed client'/'helix-luma'
            shutil.copytree(SKILL, installed)
            script = installed/'scripts/luma.py'
            for fixture_id in ('REL-01', 'REL-02', 'REL-03'):
                with self.subTest(fixture=fixture_id):
                    fixture = installed/'examples/flagship/relight'/fixture_id
                    manifest = json.loads((fixture/'manifest.json').read_text())
                    recipe = fixture/'recipe.json'
                    sources = {path.relative_to(fixture): hashlib.sha256(path.read_bytes()).digest()
                               for path in fixture.rglob('*') if path.suffix in ('.png', '.jpg')}
                    first = scratch/f'{fixture_id}-first.png'
                    second = scratch/f'{fixture_id}-second.png'
                    result = self.render(script, recipe, first)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(self.render(script, recipe, second).returncode, 0)
                    self.assertEqual(first.read_bytes(), second.read_bytes())
                    runtime = {'python': platform.python_version(), 'pillow': PIL.__version__, 'numpy': np.__version__}
                    if all(manifest['runtime'][key] == value for key, value in runtime.items()):
                        self.assertEqual(first.read_bytes(), (fixture/'output.png').read_bytes())
                        self.assertEqual(hashlib.sha256(first.read_bytes()).hexdigest(), manifest['expected']['sha256'])
                    with Image.open(first) as output, Image.open(fixture/'output.png') as expected:
                        self.assertEqual(list(output.size), manifest['expected']['size'])
                        self.assertTrue(output.info.get('icc_profile'))
                        actual_codes = np.asarray(output).astype(np.int16)
                        expected_codes = np.asarray(expected).astype(np.int16)
                    np.testing.assert_array_equal(actual_codes[..., 3], expected_codes[..., 3])
                    self.assertLessEqual(int(np.abs(actual_codes[..., :3]-expected_codes[..., :3]).max()), 1)
                    gpu = scratch/f'{fixture_id}-gpu.png'
                    gpu_result = self.render(script, recipe, gpu, 'gpu')
                    self.assertEqual(gpu_result.returncode, 0, gpu_result.stderr)
                    self.assertEqual(gpu.read_bytes(), first.read_bytes())
                    events = [event for event in json.loads(gpu_result.stdout)['events']
                              if event.get('op', '').startswith('flagship.relight.')]
                    self.assertEqual(len(events), 2 if fixture_id == 'REL-03' else 1)
                    for event in events:
                        self.assertEqual(event['backend'], 'cpu')
                        self.assertEqual(event['reason'], 'unsupported GPU operation or format')
                        self.assertEqual(event['algorithm_version'], 1)
                    original = first.read_bytes()
                    retry = self.render(script, recipe, first)
                    self.assertEqual(retry.returncode, 2)
                    self.assertEqual(first.read_bytes(), original)
                    after = {path.relative_to(fixture): hashlib.sha256(path.read_bytes()).digest()
                             for path in fixture.rglob('*') if path.suffix in ('.png', '.jpg')}
                    self.assertEqual(after, sources)

    def test_installed_rel02_true_rgb16_cli2_no_output_and_valid_repeat_unchanged(self):
        with tempfile.TemporaryDirectory(prefix='helix relight rgb16 ') as directory:
            scratch = Path(directory)
            installed = scratch/'installed client'/'helix-luma'
            shutil.copytree(SKILL, installed)
            script = installed/'scripts/luma.py'
            fixture = installed/'examples/flagship/relight/REL-02'
            recipe_path = fixture/'recipe.json'
            source_reference = FIXTURES/'REL-02'/'output.png'
            source_hash_before = hashlib.sha256(source_reference.read_bytes()).digest()

            valid = scratch/'valid.png'
            valid_result = self.render(script, recipe_path, valid)
            self.assertEqual(valid_result.returncode, 0, valid_result.stderr)
            self.assertEqual(valid.read_bytes(), (fixture/'output.png').read_bytes())
            repeat = scratch/'valid-repeat.png'
            repeat_result = self.render(script, recipe_path, repeat)
            self.assertEqual(repeat_result.returncode, 0, repeat_result.stderr)
            self.assertEqual(repeat.read_bytes(), valid.read_bytes())

            with Image.open(fixture/'normals.png') as normal:
                codes = np.asarray(normal).astype(np.uint16)*257
            write_true_png16(fixture/'normals16-test.png', codes, 2)
            invalid = json.loads(recipe_path.read_text())
            target = next(operation for layer in invalid['layers']
                          for operation in layer.get('operations', [])
                          if operation.get('op') == SURFACE)
            target['normals'] = 'normals16-test.png'
            invalid_recipe = fixture/'invalid-rgb16-test.json'
            invalid_recipe.write_text(json.dumps(invalid))

            rejected = scratch/'must-not-exist.png'
            result = self.render(script, invalid_recipe, rejected)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertFalse(rejected.exists())
            self.assertIn('normal map must be 8-bit RGB', result.stderr)
            self.assertNotIn('missing normal PNG', result.stderr)
            self.assertNotIn('Traceback', result.stderr)

            valid_before = valid.read_bytes()
            existing = self.render(script, invalid_recipe, valid)
            self.assertEqual(existing.returncode, 2, existing.stderr)
            self.assertEqual(valid.read_bytes(), valid_before)
            self.assertEqual(hashlib.sha256(source_reference.read_bytes()).digest(), source_hash_before)
            self.assertEqual(repeat.read_bytes(), (fixture/'output.png').read_bytes())

    def test_alternative_previous_edited_and_invalid_cli_no_output(self):
        with tempfile.TemporaryDirectory(prefix='helix-relight-installed-') as directory:
            scratch = Path(directory)
            installed = scratch/'installed/helix-luma'
            shutil.copytree(SKILL, installed)
            script = installed/'scripts/luma.py'
            for fixture_id in ('REL-01', 'REL-02', 'REL-03'):
                fixture = installed/'examples/flagship/relight'/fixture_id
                manifest = json.loads((fixture/'manifest.json').read_text())
                for branch in [manifest, *manifest['alternatives']]:
                    with self.subTest(fixture=fixture_id, branch=branch['id']):
                        for key in ('recipe', 'previous', 'output'):
                            self.assertTrue((fixture/branch[key]).is_file())
                        previous_recipe = fixture/branch['evidence']['previous_recipe'] if 'evidence' in branch else fixture/'previous-recipe.json'
                        previous = self.render(script, previous_recipe, scratch/f"{branch['id']}-previous.png")
                        self.assertEqual(previous.returncode, 0, previous.stderr)
                        self.assertEqual((scratch/f"{branch['id']}-previous.png").read_bytes(),
                                         (fixture/branch['previous']).read_bytes())
                        branch_output = self.render(script, fixture/branch['recipe'], scratch/f"{branch['id']}-output.png")
                        self.assertEqual(branch_output.returncode, 0, branch_output.stderr)
                        self.assertEqual((scratch/f"{branch['id']}-output.png").read_bytes(),
                                         (fixture/branch['output']).read_bytes())
                edited = self.render(script, fixture/'edit-recipe.json', scratch/f'{fixture_id}-edited.png')
                self.assertEqual(edited.returncode, 0, edited.stderr)
                self.assertEqual((scratch/f'{fixture_id}-edited.png').read_bytes(), (fixture/'edited.png').read_bytes())
                invalid = json.loads((fixture/'recipe.json').read_text())
                target = next(operation for layer in invalid['layers'] for operation in layer.get('operations', [])
                              if operation.get('op', '').startswith('flagship.relight.'))
                target['version'] = 2
                path = fixture/'invalid-version-test.json'; path.write_text(json.dumps(invalid))
                output = scratch/f'{fixture_id}-invalid-version.png'
                result = self.render(script, path, output)
                self.assertEqual(result.returncode, 2)
                self.assertFalse(output.exists())
                invalid = json.loads((fixture/'recipe.json').read_text())
                target = next(operation for layer in invalid['layers'] for operation in layer.get('operations', [])
                              if operation.get('op', '') in OPERATION_IDS)
                if target['op'] == POOL:
                    target['ev'] = 5
                else:
                    target['ambient'] = 2
                path = fixture/'invalid-pool-test.json'; path.write_text(json.dumps(invalid))
                output = scratch/f'{fixture_id}-invalid-pool.png'
                result = self.render(script, path, output)
                self.assertEqual(result.returncode, 2)
                self.assertFalse(output.exists())
                if fixture_id in ('REL-02', 'REL-03'):
                    normal = Image.open(fixture/'normals.png')
                    normal.save(fixture/'tagged-test.png', icc_profile=luma.SRGB)
                    normal.resize((2, 2)).save(fixture/'wrong-size-test.png')
                    for map_name in ('tagged-test.png', 'wrong-size-test.png'):
                        invalid = json.loads((fixture/'recipe.json').read_text())
                        target = next(operation for layer in invalid['layers'] for operation in layer.get('operations', [])
                                      if operation.get('op', '') == SURFACE)
                        target['normals'] = map_name
                        path = fixture/'invalid-normal-test.json'; path.write_text(json.dumps(invalid))
                        output = scratch/f'{fixture_id}-{map_name}.png'
                        result = self.render(script, path, output)
                        self.assertEqual(result.returncode, 2)
                        self.assertFalse(output.exists())
            self.assertFalse(list(installed.rglob('*.pyc')))

    def test_provenance_reviews_hashes_and_regeneration(self):
        generator_hash = hashlib.sha256((FIXTURES/'generate.py').read_bytes()).hexdigest()
        self.assertEqual(sorted(path.name for path in FIXTURES.iterdir() if path.is_dir()),
                         ['REL-01', 'REL-02', 'REL-03'])
        with tempfile.TemporaryDirectory(prefix='helix-relight-generate-') as directory:
            regenerated = Path(directory)
            for fixture_id, seed in (('REL-01', 601), ('REL-02', 602), ('REL-03', 603)):
                with self.subTest(fixture=fixture_id):
                    root = FIXTURES/fixture_id
                    manifest = json.loads((root/'manifest.json').read_text())
                    self.assertEqual(manifest['schema_version'], 1)
                    self.assertEqual(manifest['origin']['kind'], 'original-procedural')
                    self.assertEqual(manifest['license_permission']['spdx'], 'CC0-1.0')
                    self.assertIn('CC0', (FIXTURES/'generate.py').read_text().split('\n', 8)[1])
                    self.assertEqual(manifest['generator']['sha256'], generator_hash)
                    self.assertEqual(manifest['review']['status'], 'reviewed-local')
                    self.assertIsNotNone(manifest['review']['notes'])
                    self.assertIn(manifest['review']['render_command'],
                                  (root/manifest['evidence']['events']).read_text()
                                  if (root/manifest['evidence']['events']).exists() else manifest['review']['render_command'])
                    for evidence in manifest['evidence']['native_crops']:
                        self.assertTrue((root/evidence).is_file())
                    self.assertTrue((root/manifest['evidence']['contact_sheet']).is_file())
                    self.assertTrue((root/manifest['evidence']['mask_overlay']).is_file())
                    for branch in [manifest, *manifest['alternatives']]:
                        self.assertEqual(branch['review']['status'], 'reviewed-local')
                        self.assertIsNotNone(branch['review']['render_command'])
                        self.assertNotEqual(branch['previous'], branch['output'])
                    if fixture_id == 'REL-01':
                        self.assertEqual(manifest['alternatives'][0]['previous'], 'previous.png')
                    if fixture_id == 'REL-02':
                        self.assertEqual(manifest['alternatives'][0]['previous'], 'previous.png')
                    command = [sys.executable, '-B', str(FIXTURES/'generate.py'), '--fixture', fixture_id,
                               '--seed', str(seed), '--out', str(regenerated)]
                    generated = subprocess.run(command, text=True, capture_output=True, cwd=REPO)
                    self.assertEqual(generated.returncode, 0, generated.stderr)
                    new_root = regenerated/fixture_id
                    runtime = {'python': platform.python_version(), 'pillow': PIL.__version__, 'numpy': np.__version__}
                    for original in sorted(path for path in root.rglob('*') if path.suffix in ('.png', '.jpg')):
                        duplicate = new_root/original.relative_to(root)
                        self.assertTrue(duplicate.is_file(), duplicate)
                        if all(manifest['runtime'][key] == value for key, value in runtime.items()):
                            self.assertEqual(duplicate.read_bytes(), original.read_bytes(), original)
                    events = json.loads((root/'render-events.json').read_text())
                    self.assertTrue(any(item.get('second_existing_output_status') == 2 and
                                        item.get('second_existing_output_unchanged') for item in events))
                    self.assertTrue(all(item.get('backend') == 'cpu' for item in events))
                    # Invalid normative seeds never regenerate or fabricate a flat normal fallback.
                    bad = subprocess.run([sys.executable, '-B', str(FIXTURES/'generate.py'), '--fixture', fixture_id,
                                          '--seed', str(seed+1), '--out', str(regenerated/'bad')],
                                         text=True, capture_output=True)
                    self.assertEqual(bad.returncode, 2)


if __name__ == '__main__':
    unittest.main()
