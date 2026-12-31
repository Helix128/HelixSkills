import copy
import hashlib
import importlib.util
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
from types import SimpleNamespace
import unittest

import numpy as np
import PIL
from PIL import Image, ImageCms, ImageOps

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / 'skills/helix-luma'
SCRIPTS = SKILL / 'scripts'
FIXTURES = SKILL / 'examples/flagship/optics'
sys.path.insert(0, str(SCRIPTS))
import effects
import luma
from flagship import common, optics, registry


OPERATION_IDS = ('flagship.optics.halation', 'flagship.optics.bloom')


def direct_reference(data, name, **changes):
    """Independent tiny-array, two-dimensional convolution reference."""
    halation = name == OPERATION_IDS[0]
    threshold = changes.get('threshold', .65 if halation else .55)
    knee = changes.get('knee', .20 if halation else .25)
    sigma = changes.get('sigma', 8 if halation else 6)
    amount = changes.get('amount', .45 if halation else .35)
    source_chroma = changes.get('source_chroma', .25 if halation else .75)
    tint = common.parse_color(changes.get('tint', '#ff6030'))
    h, w = data.shape[:2]
    y = data[..., :3].astype(np.float64) @ np.array([.2126, .7152, .0722])
    t = np.clip((y-threshold)/knee, 0, 1)
    t = t*t*(3-2*t)
    g = data[..., 3].astype(np.float64)*t
    e = data[..., :3].astype(np.float64)*g[..., None]

    def blur(values, sig):
        radius = math.ceil(3*sig)
        d = np.arange(-radius, radius+1)
        kernel = np.exp(-d*d/(2*sig*sig))
        kernel /= kernel.sum()
        result = np.zeros_like(values, dtype=np.float64)
        for dy in range(-radius, radius+1):
            for dx in range(-radius, radius+1):
                weight = kernel[dy+radius]*kernel[dx+radius]
                for yy in range(h):
                    for xx in range(w):
                        sy, sx = yy-dy, xx-dx
                        if 0 <= sy < h and 0 <= sx < w:
                            result[yy, xx] += values[sy, sx]*weight
        return result

    be = blur(e, sigma)*2/3 + blur(e, 2*sigma)/3
    bg = blur(g, sigma)*2/3 + blur(g, 2*sigma)/3
    c = np.zeros_like(be)
    np.divide(be, bg[..., None], out=c, where=bg[..., None] >= 1e-8)
    if halation:
        hue = tint.astype(np.float64)/float(common.luminance(tint))
        hue = hue*((1-source_chroma)+source_chroma*np.clip(c, 0, 1))
    else:
        hue = (1-source_chroma)+source_chroma*c
    light = np.clip(amount*bg[..., None]*hue, 0, 1)
    out = 1-(1-data[..., :3].astype(np.float64))*(1-light)
    result = np.concatenate((np.clip(out, 0, 1), data[..., 3:4]), axis=-1).astype(np.float32)
    result[data[..., 3] == 0] = data[data[..., 3] == 0]
    return result


class CommonTest(unittest.TestCase):
    def test_validation_colors_luminance_and_roundtrip(self):
        valid = np.zeros((2, 3, 4), dtype=np.float32)
        self.assertIs(common.validate_rgba(valid), valid)
        invalid = [valid.astype(np.float64), np.zeros((2, 3), dtype=np.float32),
                   np.zeros((0, 3, 4), dtype=np.float32)]
        for value in invalid:
            with self.subTest(shape=value.shape, dtype=value.dtype), self.assertRaises(ValueError):
                common.validate_rgba(value)
        bad = valid.copy(); bad[0, 0, 0] = np.nan
        with self.assertRaises(ValueError): common.validate_rgba(bad)
        for value in (True, False, float('nan'), float('inf'), '0.5'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                common.finite_number(value, 'value')
        self.assertEqual(common.finite_number(1, 'value'), 1.0)
        self.assertEqual(common.finite_integer(np.int64(3), 'value'), 3)
        with self.assertRaises(ValueError): common.finite_integer(1.0, 'value')
        np.testing.assert_array_equal(common.parse_color('#000000'), [0, 0, 0])
        np.testing.assert_array_equal(common.parse_color('#ffffff'), [1, 1, 1])
        np.testing.assert_allclose(common.parse_color('#80808080', alpha=True),
                                   [.2158605, .2158605, .2158605, 128/255], atol=2e-7)
        for color in ('', '#00000000', '#12345', None, 123, [1, 2, 3]):
            with self.subTest(color=color), self.assertRaises(ValueError): common.parse_color(color)
        rgb = np.ones(3, dtype=np.float32)
        self.assertAlmostEqual(float(common.luminance(rgb)), 1.0, places=6)
        np.testing.assert_allclose(common.luminance(np.eye(3, dtype=np.float32)), [.2126,.7152,.0722], atol=2e-7)
        rng = np.random.default_rng(9)
        encoded = rng.random((40, 3), dtype=np.float32)
        np.testing.assert_allclose(common.srgb_to_linear(common.linear_to_srgb(encoded)),
                                   encoded, rtol=0, atol=2e-6)
        np.testing.assert_allclose(common.smoothstep(0, 1, [-1, .5, 2]), [0, .5, 1])
        with self.assertRaises(ValueError): common.smoothstep(1, 1, 0)

    def test_premultiplied_sampling_and_gaussian_reference(self):
        data = np.zeros((2, 2, 4), dtype=np.float32)
        data[0, 0] = [123/255, 45/255, 67/255, 0]
        data[0, 1] = [1, 0, 0, .5]
        data[1, 0] = [0, 0, 1, 1]
        data[1, 1] = [0, 1, 0, .25]
        np.testing.assert_array_equal(common.sample_premultiplied(data, 0, 0)[..., 3], data[0, 0, 3])
        np.testing.assert_array_equal(common.sample_premultiplied(data, 0, 0)[..., :3], [0, 0, 0])
        at_one = common.sample_premultiplied(data, 1, 0)
        np.testing.assert_allclose(at_one, [1, 0, 0, .5], atol=2e-7)
        self.assertFalse(np.any(common.sample_premultiplied(data, -1, 0)))
        left = common.sample_premultiplied(data, 0.5, 0)
        np.testing.assert_allclose(left, [1,0,0,.25], atol=2e-7)
        np.testing.assert_array_equal(common.sample_premultiplied(data, -.5, 0), [0,0,0,0])
        impulse = np.zeros((5, 5), dtype=np.float32); impulse[2, 2] = 1
        actual = common.separable_gaussian(impulse, 1)
        d = np.arange(-3, 4)
        kernel = np.exp(-d*d/2); kernel /= kernel.sum()
        expected = np.outer(kernel, kernel).astype(np.float32)[1:6,1:6]
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
        self.assertEqual(common.separable_gaussian(impulse, 0).dtype, np.float32)
        np.testing.assert_array_equal(common.separable_gaussian(impulse, 0), impulse)
        np.testing.assert_array_equal(common.gaussian_kernel(0), [1])

    def test_raw_data_png_orientation_no_color_conversion_and_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            depth = Image.fromarray(np.arange(6, dtype=np.uint8).reshape(3, 2)*30, 'L')
            exif = depth.getexif(); exif[274] = 6
            depth.save(root/'depth.png', exif=exif)
            with Image.open(root/'depth.png') as source:
                expected = np.asarray(ImageOps.exif_transpose(source), dtype=np.float32)/255
            np.testing.assert_array_equal(common.load_data_png(root/'depth.png', (3, 2), 'depth'), expected)
            normal = Image.new('RGB', (2, 1)); normal.putdata([(128, 64, 32), (255, 0, 128)])
            normal.save(root/'normals.png')
            raw = common.load_data_png(root/'normals.png', (2, 1), 'normal')
            np.testing.assert_array_equal(raw[0, 0], (2*np.array([128, 64, 32], dtype=np.float32)/255-1).astype(np.float32))
            self.assertNotAlmostEqual(float(raw[0, 0, 0]), float(common.srgb_to_linear(np.array(128/255))*2-1))
            tagged = root/'tagged.png'; normal.save(tagged, icc_profile=luma.SRGB)
            wrong_mode = root/'rgba.png'; Image.new('RGBA', (2, 1)).save(wrong_mode)
            wrong_size = root/'wrong.png'; Image.new('RGB', (1, 1)).save(wrong_size)
            for path, kind in ((tagged, 'normal'), (wrong_mode, 'normal'), (wrong_size, 'normal'),
                               (root/'missing.png', 'depth'), (root/'normals.png', 'depth')):
                with self.subTest(path=path.name), self.assertRaises(ValueError):
                    common.load_data_png(path, (2, 1), kind)
            with self.assertRaises(ValueError): common.load_data_png(root/'normals.png', (2, 1), 'image')
            for size in (None, (2,), (2, 0), (2, True)):
                with self.subTest(size=size), self.assertRaises(ValueError):
                    common.load_data_png(root/'normals.png', size, 'normal')

    def test_pcg64_hash_value_noise_fbm_and_coordinates(self):
        expected = np.random.Generator(np.random.PCG64(42)).random((2, 3, 4), dtype=np.float64).astype(np.float32)
        np.testing.assert_array_equal(common.random_field((2, 3, 4), 42), expected)
        for seed in (-1, 2**32, True, 1.0):
            with self.subTest(seed=seed), self.assertRaises(ValueError): common.random_field((1,), seed)

        def reference_hash(ix, iy, seed):
            mask = 2**32-1
            h = ((ix & mask)*0x1f123bb5 ^ (iy & mask)*0x5f356495 ^ seed) & mask
            h ^= h >> 16; h = h*0x7feb352d & mask
            h ^= h >> 15; h = h*0x846ca68b & mask
            h ^= h >> 16
            return (h >> 8)/16777216

        for ix, iy, seed in ((-1, -2, 0), (0, 0, 3), (9, 7, 2**32-1), (2**32+1, 0, 4)):
            self.assertEqual(float(common.hash2(ix, iy, seed)), np.float32(reference_hash(ix, iy, seed)))
        x, y = np.array([0., .25, .75, 1.]), np.array([0., .5, .5, 1.])
        for xx, yy in zip(x, y):
            x0, y0 = math.floor(xx), math.floor(yy)
            tx, ty = xx-x0, yy-y0
            tx, ty = tx*tx*(3-2*tx), ty*ty*(3-2*ty)
            values = [reference_hash(x0+dx, y0+dy, 11) for dx, dy in ((0,0),(1,0),(0,1),(1,1))]
            expected_value = (values[0]*(1-tx)+values[1]*tx)*(1-ty)+(values[2]*(1-tx)+values[3]*tx)*ty
            self.assertAlmostEqual(float(common.value_noise(xx, yy, 11)), expected_value, places=6)
        repeated = common.fbm(np.arange(8), np.arange(8)[::-1], 5)
        np.testing.assert_array_equal(repeated, common.fbm(np.arange(8), np.arange(8)[::-1], 5))
        xx, yy = common.pixel_area_centers((2, 2))
        self.assertEqual(list(zip(xx.ravel(), yy.ravel())), [(.5,.5),(1.5,.5),(.5,1.5),(1.5,1.5)])
        xx, yy = common.pixel_area_centers((3, 3))
        self.assertEqual((float(xx[1,1]-1.5)/(3/3), float(yy[1,1]-1.5)/(3/3)), (0.0, 0.0))

    def test_oklab_matrices_and_gamut_mapping(self):
        rgb = np.array([[1,0,0], [0,1,0], [0,0,1], [.5,.5,.5], [0,0,0]], dtype=np.float32)
        lab = common.linear_srgb_to_oklab(rgb)
        np.testing.assert_allclose(lab[0], [.6279554, .2248631, .1258463], atol=2e-6)
        np.testing.assert_allclose(common.oklab_to_linear_srgb(lab), rgb, atol=2e-6)
        lch = common.oklab_to_oklch(lab)
        np.testing.assert_allclose(common.oklch_to_oklab(lch), lab, atol=2e-6)
        requested = np.array([[.6, .45, .12], [.4, -.35, .25], [.7, 0, 0]], dtype=np.float32)
        mapped = common.gamut_map_oklab(requested)
        np.testing.assert_allclose(mapped[..., 0], requested[..., 0], atol=0)
        angles = np.arctan2(requested[..., 2], requested[..., 1])
        mapped_angles = np.arctan2(mapped[..., 2], mapped[..., 1])
        np.testing.assert_allclose(np.sin(angles-mapped_angles), 0, atol=2e-6)
        roundtrip = common.oklab_to_linear_srgb(mapped)
        self.assertTrue(np.all(roundtrip >= -2e-6) and np.all(roundtrip <= 1+2e-6))
        with self.assertRaises(ValueError): common.gamut_map_oklab(np.array([1.1, .1, .1]))

    def test_lab_tiff_matches_littlecms_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'lab.tif'
            profile = ImageCms.ImageCmsProfile(ImageCms.createProfile('LAB'))
            image = Image.new('LAB', (2, 1))
            image.putdata([(130, 120, 140), (80, 150, 110)])
            image.save(path, icc_profile=profile.tobytes())
            with Image.open(path) as source:
                expected = ImageCms.profileToProfile(
                    source, profile, ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')), outputMode='RGB')
            actual = luma.png_image(luma.load(path))
            self.assertEqual([actual.getpixel((x,0)) for x in range(2)],
                             [(*expected.getpixel((x,0)),255) for x in range(2)])


class RegistryTest(unittest.TestCase):
    def test_exact_architecture_and_current_records(self):
        self.assertEqual(len(registry.OPERATION_MODULES), 17)
        expected_families = {
            'optics':('flagship.optics.halation','flagship.optics.bloom'),
            'color':('flagship.color.grade','flagship.color.selective'),
            'bokeh':('flagship.bokeh.lens','flagship.bokeh.depth'),
            'texture':('flagship.texture.grain','flagship.texture.paper'),
            'print':('flagship.print.duotone','flagship.print.riso','flagship.print.halftone'),
            'relight':('flagship.relight.pool','flagship.relight.surface'),
            'stylize':('flagship.stylize.paint',),
            'procedural':('flagship.procedural.sdf','flagship.procedural.flow','flagship.procedural.noise'),
        }
        self.assertEqual(registry.FAMILY_MODULES, expected_families)
        self.assertEqual(common.COMMON_API_VERSION, 1)
        current = registry.records()
        required = set(OPERATION_IDS) | set(expected_families['color'])
        self.assertLessEqual(required, set(current))

        # Discovery is modular, but its records must exactly cover every
        # installed family module and no records may be duplicated in source.
        installed_modules = {module for module in set(registry.OPERATION_MODULES.values())
                             if (SCRIPTS/'flagship'/module).is_file()}
        expected_current = {name for name, module in registry.OPERATION_MODULES.items()
                            if module in installed_modules}
        self.assertEqual(set(current), expected_current)
        source_ids = []
        for path in sorted((SCRIPTS/'flagship/catalog').glob('*.json')):
            payload = json.loads(path.read_text())
            records = payload if isinstance(payload, list) else [payload]
            source_ids.extend(record['id'] for record in records)
        self.assertEqual(len(source_ids), len(set(source_ids)))
        self.assertEqual(set(current), set(source_ids))

        current_families = {record['family'] for record in current.values()}
        for family, operation_ids in expected_families.items():
            module = f'{family}.py'
            if module not in installed_modules:
                self.assertNotIn(family, current_families)
                self.assertFalse((SCRIPTS/'flagship'/module).exists())
                self.assertTrue(set(operation_ids).isdisjoint(current))
        for name, record in current.items():
            family = name.split('.')[1]
            self.assertEqual(record['algorithm_version'], 1)
            self.assertEqual(record['family'], family)
            self.assertEqual(record['module'], registry.OPERATION_MODULES[name])
            self.assertEqual(record['module'], f'{family}.py')
            self.assertEqual(record['dependencies'], list(registry.DEPENDENCIES))
            self.assertTrue(record['visual_review_required'])
        with self.assertRaises(ValueError): registry.validate({'op':'exposure'})

    def test_duplicate_version_dependency_and_module_validation(self):
        source = json.loads((SCRIPTS/'flagship/catalog/optics.json').read_text())
        cases = []
        duplicate = copy.deepcopy(source); duplicate.append(copy.deepcopy(source[0])); cases.append(duplicate)
        missing_version = copy.deepcopy(source); del missing_version[0]['algorithm_version']; cases.append(missing_version)
        wrong_version = copy.deepcopy(source); wrong_version[0]['algorithm_version'] = 2; cases.append(wrong_version)
        wrong_dependencies = copy.deepcopy(source); wrong_dependencies[1]['dependencies'] = ['numpy>=1.24']; cases.append(wrong_dependencies)
        null_dependencies = copy.deepcopy(source); null_dependencies[0]['dependencies'] = None; cases.append(null_dependencies)
        wrong_module = copy.deepcopy(source); wrong_module[0]['module'] = 'other.py'; cases.append(wrong_module)
        unknown = copy.deepcopy(source); unknown[0]['id'] = 'flagship.optics.unknown'; cases.append(unknown)
        functions = {name: (lambda data, op, root: data.copy()) for name in OPERATION_IDS}
        for payload in cases:
            with self.subTest(case=cases.index(payload)), tempfile.TemporaryDirectory() as directory:
                root = Path(directory); (root/'catalog').mkdir(); (root/'optics.py').write_text('# test sibling')
                (root/'catalog/optics.json').write_text(json.dumps(payload))
                with self.assertRaises(ValueError):
                    registry.Registry(root, lambda module: SimpleNamespace(OPERATIONS=functions))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root/'catalog').mkdir(); (root/'optics.py').write_text('# test sibling')
            (root/'catalog/optics.json').write_text(json.dumps(source))
            valid = registry.Registry(root, lambda module: SimpleNamespace(OPERATIONS=functions))
            for version in (0, 2, True, '1', None):
                with self.subTest(version=version), self.assertRaises(ValueError):
                    valid.validate({'op':OPERATION_IDS[0], 'version':version})
            self.assertEqual(valid.validate({'op':OPERATION_IDS[0]})['algorithm_version'], 1)

    def test_complete_record_contract_rejected_before_module_load(self):
        source = json.loads((SCRIPTS/'flagship/catalog/optics.json').read_text())
        cases = []

        def changed(label, field, value):
            payload = copy.deepcopy(source)
            payload[0][field] = value
            cases.append((label, payload))

        required_fields = ('parameters', 'working_color_space', 'cpu_tolerance', 'edge_behavior', 'limits')
        for field in required_fields:
            missing = copy.deepcopy(source)
            del missing[0][field]
            cases.append((f'{field}-missing', missing))
        for value in (None, [], {}, '', '   ', 42):
            for field in ('working_color_space', 'edge_behavior', 'limits'):
                changed(f'{field}-{value!r}', field, value)
        for value in (None, [], {}, {'sigma':'number'}, {'sigma':{}},
                      {'sigma':{'type':''}}, {'sigma':{'type':'number','min':True}},
                      {'sigma':{'type':'number','min':1,'max':0}},
                      {'sigma':{'type':'number','default':float('nan')}},
                      {'sigma':{'type':'number','enum':[]}},
                      {'sigma':{'type':'number','required':'yes'}}):
            changed(f'parameters-invalid-{len(cases)}', 'parameters', value)
        for value in (None, [], {}, '', 1):
            changed(f'cpu_tolerance-shape-{value!r}', 'cpu_tolerance', value)
        for key in ('rtol', 'atol', 'png_code_max'):
            missing_key = copy.deepcopy(source)
            del missing_key[0]['cpu_tolerance'][key]
            cases.append((f'cpu_tolerance-missing-{key}', missing_key))
            for value in (None, True, False, float('nan'), float('inf'), float('-inf'), -1, '0', [], {}):
                payload = copy.deepcopy(source)
                payload[0]['cpu_tolerance'][key] = value
                cases.append((f'cpu_tolerance-{key}-{value!r}', payload))
        fractional_codes = copy.deepcopy(source)
        fractional_codes[0]['cpu_tolerance']['png_code_max'] = .5
        cases.append(('cpu_tolerance-fractional-png-code', fractional_codes))
        extra_key = copy.deepcopy(source)
        extra_key[0]['cpu_tolerance']['unexpected'] = 0
        cases.append(('cpu_tolerance-unexpected-key', extra_key))

        functions = {name: (lambda data, op, root: data.copy()) for name in OPERATION_IDS}
        for label, payload in cases:
            loaded = []
            def loader(module):
                loaded.append(module)
                return SimpleNamespace(OPERATIONS=functions)
            with self.subTest(case=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory); (root/'catalog').mkdir(); (root/'optics.py').write_text('# test sibling')
                # Python's JSON spelling lets the registry, not the test writer,
                # handle and reject NaN/Infinity in malformed source records.
                (root/'catalog/optics.json').write_text(json.dumps(payload))
                with self.assertRaises(ValueError):
                    registry.Registry(root, loader)
                self.assertEqual(loaded, [], 'invalid metadata must fail before module loading')
        loaded = []
        def valid_loader(module):
            loaded.append(module)
            return SimpleNamespace(OPERATIONS=functions)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root/'catalog').mkdir(); (root/'optics.py').write_text('# test sibling')
            (root/'catalog/optics.json').write_text(json.dumps(source))
            valid = registry.Registry(root, valid_loader)
            self.assertEqual(set(valid.records()), set(OPERATION_IDS))
            self.assertEqual(loaded, ['optics.py'])


class OpticsTest(unittest.TestCase):
    def setUp(self):
        self.data = np.zeros((5, 7, 4), dtype=np.float32)
        self.data[..., 3] = 1
        self.data[2, 3, :3] = [1, .8, .6]
        self.data[0, 0] = [123/255, 45/255, 67/255, 0]
        self.data[3, 3] = [.2, .4, .6, .5]
        self.before = self.data.copy()

    def test_tiny_independent_formula_hidden_color_alpha_and_no_mutation(self):
        for name in OPERATION_IDS:
            for parameters in ({'sigma':1,'amount':1,'threshold':.1,'knee':.2},
                               {'sigma':1,'amount':.8,'threshold':0,'knee':1,'source_chroma':0},
                               {'sigma':1,'amount':.4,'threshold':.5,'knee':.3,'source_chroma':1}):
                with self.subTest(name=name, parameters=parameters):
                    op = {'op':name, **parameters}
                    if name == OPERATION_IDS[0]: op['tint'] = '#ff6030'
                    actual = effects.apply(self.data, op, Path('.'))
                    expected = direct_reference(self.data, name, **op)
                    np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
                    self.assertEqual(actual.dtype, np.float32)
                    np.testing.assert_array_equal(actual[..., 3], self.data[..., 3])
                    np.testing.assert_array_equal(actual[0, 0], self.data[0, 0])
                    np.testing.assert_array_equal(self.data, self.before)

    def test_identity_and_parameter_bounds(self):
        for name in OPERATION_IDS:
            for op in ({'amount':0}, {'sigma':0}, {'amount':0,'sigma':0}):
                with self.subTest(name=name, op=op):
                    np.testing.assert_array_equal(effects.apply(self.data, {'op':name, **op}, Path('.')), self.data)
            cases = [('threshold', -.01), ('threshold',1.01), ('knee',0), ('knee',-.1), ('knee',1.01),
                     ('sigma',-.1), ('sigma',32.1), ('amount',-.1), ('amount',4.1),
                     ('source_chroma',-.1), ('source_chroma',1.1)]
            for key, value in cases:
                with self.subTest(name=name, key=key, value=value), self.assertRaises(ValueError):
                    effects.apply(self.data, {'op':name, key:value}, Path('.'))
            for key in ('threshold','knee','sigma','amount','source_chroma'):
                for value in (True, float('nan'), float('inf'), None):
                    with self.subTest(name=name, key=key, bad=value), self.assertRaises(ValueError):
                        effects.apply(self.data, {'op':name, key:value}, Path('.'))
            # Inclusive limits are accepted, including threshold+knee > 1.
            for op in ({'threshold':0,'knee':1,'sigma':0,'amount':4,'source_chroma':0},
                       {'threshold':1,'knee':1,'sigma':32,'amount':0,'source_chroma':1}):
                self.assertEqual(effects.apply(self.data, {'op':name, **op}, Path('.')).shape, self.data.shape)
        for tint in ('#000000', 'black', '', '#fff00', None, 12, '#ff603080'):
            with self.subTest(tint=tint), self.assertRaises(ValueError):
                effects.apply(self.data, {'op':OPERATION_IDS[0], 'tint':tint}, Path('.'))

    def test_zero_and_partial_masks_match_existing_compositor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.data
            # Encode through the existing straight-sRGB source boundary.
            Image.fromarray(np.rint(np.concatenate((luma.encoded(data[...,:3]), data[...,3:4]),axis=-1)*255).astype(np.uint8),'RGBA').save(root/'source.png')
            mask = np.zeros(data.shape[:2], dtype=np.uint8); mask[:, 3:] = 128; mask[2, 3] = 255
            Image.fromarray(mask, 'L').save(root/'mask.png')
            for name in OPERATION_IDS:
                op = {'op':name,'sigma':1,'amount':1,'mask':'mask.png'}
                recipe = {'version':1,'size':[data.shape[1],data.shape[0]],'layers':[{'type':'image','path':'source.png','operations':[op]}]}
                actual, events = luma.render(recipe, root, 'gpu')
                source = luma.load(root/'source.png')
                m = luma.coverage('mask.png', root, [data.shape[1],data.shape[0]])
                changed = effects.apply(source, {key:value for key,value in op.items() if key != 'mask'}, root)
                expected = luma.straight(luma.premultiply(changed)*m[...,None]+luma.premultiply(source)*(1-m[...,None]))
                expected[m == 0] = source[m == 0]
                np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
                np.testing.assert_array_equal(actual[m == 0], source[m == 0])
                self.assertEqual(events[0]['backend'], 'cpu')
                self.assertEqual(events[0]['reason'], 'unsupported GPU operation or format')
                self.assertEqual(events[0]['algorithm_version'], 1)


class FixtureNumericTest(unittest.TestCase):
    def test_opt01_calibration_symmetry_chroma_size_and_alpha(self):
        root = FIXTURES/'OPT-01'
        with Image.open(root/'input.png') as image:
            original = np.asarray(image.convert('RGBA'))
        for filename in ('previous.png','output.png'):
            with Image.open(root/filename) as image:
                self.assertEqual(image.size, (65,65))
                self.assertTrue(image.info.get('icc_profile'))
                pixels = np.asarray(image)
            for x, y in ((0,0),(64,0),(0,64),(64,64)):
                np.testing.assert_array_equal(pixels[y,x], original[y,x])
            np.testing.assert_array_equal(pixels[...,3], original[...,3])
            self.assertLessEqual(int(np.abs(pixels.astype(np.int16)-np.rot90(pixels).astype(np.int16)).max()), 1)
            self.assertLessEqual(int(np.abs(pixels.astype(np.int16)-np.fliplr(pixels).astype(np.int16)).max()), 1)
        with Image.open(root/'previous.png') as image:
            halated = np.asarray(image)
        self.assertTrue(np.all(halated[31:34,31:34,:3] == 255))
        outside = np.zeros((65,65), dtype=bool); outside[20:45,20:45] = True
        outside[31:34,31:34] = False
        emitting = outside & (halated[...,:3].sum(axis=-1) > 0)
        self.assertTrue(np.any(emitting))
        self.assertTrue(np.all(halated[...,0][emitting] > halated[...,2][emitting]))

    def test_opt02_badge_ring_dim_control_size_and_alpha(self):
        root = FIXTURES/'OPT-02'
        original = luma.load(root/'input.png')
        previous = luma.load(root/'previous.png')
        result = luma.load(root/'output.png')
        self.assertEqual(result.shape, (128,192,4))
        self.assertTrue(np.isfinite(result).all() and np.all((result >= 0) & (result <= 1)))
        np.testing.assert_array_equal(result[...,3], original[...,3])
        # The entire flat badge is outside exact-zero halation coverage.
        np.testing.assert_array_equal(previous[16:34,16:34], original[16:34,16:34])
        for x0, y0, x1, y1 in ((42,32,57,101),(88,25,103,106),(133,34,148,99)):
            ring = np.zeros(original.shape[:2], dtype=bool)
            ring[max(0,y0-6):min(128,y1+6),max(0,x0-6):min(192,x1+6)] = True
            ring[y0:y1,x0:x1] = False
            self.assertGreater(float(common.luminance(previous[...,:3])[ring].mean()),
                               float(common.luminance(original[...,:3])[ring].mean()))
        # In a control containing only the dim geometry, emission weights are zero.
        dim = original[84:110,16:34].copy()
        self.assertLess(float(common.luminance(dim[...,:3]).max()), .55)
        for name in OPERATION_IDS:
            np.testing.assert_array_equal(effects.apply(dim, {'op':name,'sigma':1,'amount':1}, root), dim)
        with Image.open(root/'output.png') as image:
            self.assertTrue(image.info.get('icc_profile'))

    def test_opt03_orientation_icc_hidden_reference_and_source_hash(self):
        root = FIXTURES/'OPT-03'
        with Image.open(root/'background.jpg') as source:
            self.assertEqual(source.size, (80,120))
            self.assertEqual(source.getexif().get(274), 6)
            self.assertTrue(source.info.get('icc_profile'))
            self.assertEqual(ImageOps.exif_transpose(source).size, (120,80))
        source = luma.load(root/'cutout.png')
        self.assertEqual(source.shape, (80,120,4))
        self.assertTrue(np.any(source[...,3] > 0) and np.any(source[...,3] == 0))
        sanitized = source.copy(); sanitized[source[...,3] == 0,:3] = 0
        for name, sigma, amount in ((OPERATION_IDS[0],5,.7),(OPERATION_IDS[1],8,.3)):
            op = {'op':name,'sigma':sigma,'amount':amount}
            actual = effects.apply(source, op, root)
            np.testing.assert_array_equal(actual[...,3], source[...,3])
            np.testing.assert_array_equal(actual[source[...,3] == 0], source[source[...,3] == 0])
            without_hidden = effects.apply(sanitized, op, root)
            np.testing.assert_allclose(actual[source[...,3] > 0], without_hidden[source[...,3] > 0], rtol=0, atol=2e-6)
            # Keep the independent O(samples*kernel^2) reference deliberately tiny.
            miniature = source[34:41,20:31].copy()
            reference_op = {'op':name,'sigma':1,'amount':1}
            np.testing.assert_allclose(effects.apply(miniature, reference_op, root),
                                       direct_reference(miniature, name, **reference_op), rtol=0, atol=2e-6)
        manifest = json.loads((root/'manifest.json').read_text())
        self.assertEqual(hashlib.sha256((root/'background.jpg').read_bytes()).hexdigest(), manifest['input_sha256'])
        for filename in ('output.png','gray-output.png'):
            with Image.open(root/filename) as output:
                self.assertEqual(output.size, (120,80))
                self.assertEqual(output.info.get('icc_profile'), luma.SRGB)


class InstalledFixtureTest(unittest.TestCase):
    def render(self, script, recipe, output, backend='cpu'):
        return subprocess.run([sys.executable, '-B', str(script), 'render', str(recipe), str(output), '--backend', backend],
                              text=True, capture_output=True)

    def test_all_fixture_recipes_edit_repeat_invalid_and_no_overwrite(self):
        self.assertEqual(sorted(path.name for path in FIXTURES.iterdir() if path.is_dir()), ['OPT-01','OPT-02','OPT-03'])
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            installed = scratch/'installed/helix-luma'
            shutil.copytree(SKILL, installed)
            script = installed/'scripts/luma.py'
            for fixture_id in ('OPT-01','OPT-02','OPT-03'):
                with self.subTest(fixture=fixture_id):
                    fixture = installed/'examples/flagship/optics'/fixture_id
                    recipe = fixture/'recipe.json'
                    sources = {path:hashlib.sha256(path.read_bytes()).digest() for path in fixture.iterdir() if path.suffix in ('.png','.jpg')}
                    first = scratch/f'{fixture_id}-first.png'; second = scratch/f'{fixture_id}-repeat.png'
                    before_sources = dict(sources)
                    result = self.render(script, recipe, first)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(self.render(script, recipe, second).returncode, 0)
                    self.assertEqual(first.read_bytes(), second.read_bytes())
                    manifest = json.loads((fixture/'manifest.json').read_text())
                    runtime = {'python':platform.python_version(),'pillow':PIL.__version__,'numpy':np.__version__}
                    if all(manifest['runtime'][key] == value for key,value in runtime.items()):
                        self.assertEqual(first.read_bytes(), (fixture/'output.png').read_bytes())
                        self.assertEqual(hashlib.sha256(first.read_bytes()).hexdigest(), manifest['expected']['sha256'])
                    with Image.open(first) as output, Image.open(fixture/'output.png') as expected:
                        self.assertEqual(list(output.size), manifest['expected']['size'])
                        self.assertTrue(output.info.get('icc_profile'))
                        actual_codes = np.asarray(output).astype(np.int16)
                        expected_codes = np.asarray(expected).astype(np.int16)
                    np.testing.assert_array_equal(actual_codes[...,3], expected_codes[...,3])
                    self.assertLessEqual(int(np.abs(actual_codes[...,:3]-expected_codes[...,:3]).max()), 1)
                    gpu_output = scratch/f'{fixture_id}-gpu-request.png'
                    gpu_result = self.render(script,recipe,gpu_output,backend='gpu')
                    self.assertEqual(gpu_result.returncode,0,gpu_result.stderr)
                    self.assertEqual(gpu_output.read_bytes(),first.read_bytes())
                    gpu_events = [event for event in json.loads(gpu_result.stdout)['events']
                                  if event.get('op','').startswith('flagship.')]
                    self.assertEqual(len(gpu_events),2)
                    for event in gpu_events:
                        self.assertEqual(event['backend'],'cpu')
                        self.assertEqual(event['reason'],'unsupported GPU operation or format')
                        self.assertEqual(event['algorithm_version'],1)
                    original = first.read_bytes()
                    retry = self.render(script, recipe, first)
                    self.assertEqual(retry.returncode, 2)
                    self.assertEqual(first.read_bytes(), original)
                    self.assertEqual({path:hashlib.sha256(path.read_bytes()).digest() for path in sources}, before_sources)
                    invalid_recipe = json.loads(recipe.read_text())
                    for layer in invalid_recipe['layers']:
                        for operation in layer.get('operations', []):
                            if operation.get('op','').startswith('flagship.'):
                                operation['version'] = 2
                                break
                        else:
                            continue
                        break
                    invalid_path = fixture/'invalid-test.json'; invalid_path.write_text(json.dumps(invalid_recipe))
                    invalid_output = scratch/f'{fixture_id}-invalid.png'
                    invalid = self.render(script, invalid_path, invalid_output)
                    self.assertEqual(invalid.returncode, 2)
                    self.assertFalse(invalid_output.exists())
                    edited_recipe = json.loads(recipe.read_text())
                    changed = False
                    for layer in edited_recipe['layers']:
                        for operation in layer.get('operations', []):
                            if operation.get('op','').startswith('flagship.'):
                                operation['amount'] = min(4, operation.get('amount', .45)+.11)
                                width, height = edited_recipe['size']
                                operation['mask'] = {'shape':'ellipse','bounds':[0,0,max(1,width-1),max(1,height-1)]}
                                changed = True
                                break
                        if changed: break
                    self.assertTrue(changed)
                    edit_path = fixture/'edit-test.json'; edit_path.write_text(json.dumps(edited_recipe))
                    edited = scratch/f'{fixture_id}-edited.png'
                    result = self.render(script, edit_path, edited)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertNotEqual(first.read_bytes(), edited.read_bytes())

    def test_previous_and_alternative_branches_render_in_isolation(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            installed = scratch/'installed/helix-luma'
            shutil.copytree(SKILL, installed)
            script = installed/'scripts/luma.py'
            for fixture_id in ('OPT-01','OPT-02','OPT-03'):
                fixture = installed/'examples/flagship/optics'/fixture_id
                manifest = json.loads((fixture/'manifest.json').read_text())
                for branch in [manifest,*manifest['alternatives']]:
                    with self.subTest(fixture=fixture_id,branch=branch['id']):
                        previous_output = scratch/f"{branch['id']}-previous.png"
                        previous_recipe = fixture/branch['previous'].replace('.png','-recipe.json')
                        result = self.render(script,previous_recipe,previous_output)
                        self.assertEqual(result.returncode,0,result.stderr)
                        self.assertEqual(previous_output.read_bytes(),(fixture/branch['previous']).read_bytes())
                        if branch is not manifest:
                            alternative_output = scratch/f"{branch['id']}-result.png"
                            result = self.render(script,fixture/branch['recipe'],alternative_output)
                            self.assertEqual(result.returncode,0,result.stderr)
                            self.assertEqual(alternative_output.read_bytes(),(fixture/branch['output']).read_bytes())

    def test_fixture_manifests_and_stage_evidence(self):
        generator_hash = hashlib.sha256((FIXTURES/'generate.py').read_bytes()).hexdigest()
        for fixture_id in ('OPT-01','OPT-02','OPT-03'):
            with self.subTest(fixture=fixture_id):
                root = FIXTURES/fixture_id
                manifest = json.loads((root/'manifest.json').read_text())
                self.assertEqual(manifest['schema_version'], 1)
                self.assertEqual(manifest['id'], fixture_id)
                self.assertEqual(manifest['origin']['kind'], 'original-procedural')
                self.assertEqual(manifest['license_permission']['spdx'], 'CC0-1.0')
                self.assertIn('CC0', (FIXTURES/'generate.py').read_text().split('\n', 8)[1])
                self.assertEqual(manifest['generator']['sha256'], generator_hash)
                branches = [manifest, *manifest['alternatives']]
                for branch in branches:
                    for key in ('input','previous','recipe','output'):
                        self.assertTrue((root/branch[key]).is_file(), (fixture_id, branch.get('id'), key))
                    self.assertNotEqual(branch['previous'], branch['output'])
                    for other in branches:
                        if other is not branch:
                            self.assertFalse(branch['previous'] == other['output'] and branch.get('alternative_branch'),
                                             'alternatives may not chain through another alternative')
                self.assertEqual(manifest['review']['status'], 'reviewed-local')
                self.assertIsNotNone(manifest['review']['date'])
                self.assertIsNotNone(manifest['review']['notes'])
                for evidence in manifest['evidence']['native_crops']:
                    self.assertTrue((root/evidence).is_file())
                self.assertTrue((root/manifest['evidence']['contact_sheet']).is_file())

    @unittest.skipUnless(os.environ.get('HELIX_OPTICS_STRESS') == '1', 'opt-in 2 MP optics performance smoke')
    def test_two_megapixel_default_and_max_radius_smoke(self):
        data = np.zeros((1080, 1920, 4), dtype=np.float32)
        data[400:680, 810:1110, :3] = 1; data[..., 3] = 1
        for name in OPERATION_IDS:
            for sigma in (8 if name == OPERATION_IDS[0] else 6, 32):
                with self.subTest(name=name, sigma=sigma):
                    start = time.perf_counter()
                    result = effects.apply(data, {'op':name,'sigma':sigma}, Path('.'))
                    elapsed = time.perf_counter()-start
                    self.assertEqual(result.shape, data.shape)
                    self.assertTrue(np.isfinite(result).all())
                    peak_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                    print(f'PERF {name} sigma={sigma} seconds={elapsed:.3f} process_peak_rss={peak_kib/1024:.1f}MiB strategy=two-scale-separable-float64-accumulation')


if __name__ == '__main__':
    unittest.main()
