"""Error-contract coverage for flagship numeric validation and optics CLI."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / 'skills/helix-luma'
SCRIPTS = SKILL / 'scripts'
CATALOG_PATH = SCRIPTS / 'flagship/catalog/optics.json'
sys.path.insert(0, str(SCRIPTS))
import effects
from flagship import common, registry

OPERATION_IDS = ('flagship.optics.halation', 'flagship.optics.bloom')
HUGE = 10 ** 400
NEGATIVE_HUGE = -(10 ** 400)


class CommonNumericValidationTest(unittest.TestCase):
    def test_finite_number_and_integer_overflow_and_type_rejection(self):
        for value in (HUGE, NEGATIVE_HUGE, True, False, np.bool_(True),
                      float('nan'), float('inf'), float('-inf'),
                      '0.5', None, [0.5], {'value': 0.5}):
            with self.subTest(kind='number', value=value):
                with self.assertRaises(ValueError) as caught:
                    common.finite_number(value, 'threshold')
                self.assertEqual(str(caught.exception), 'invalid threshold')
        for value in (HUGE, NEGATIVE_HUGE):
            with self.subTest(kind='bounded-integer', value=value):
                with self.assertRaises(ValueError) as caught:
                    common.finite_integer(value, 'count', 0, 1)
                self.assertEqual(str(caught.exception), 'invalid count')
        for value in (True, False, np.bool_(False), 1.0, 0.5,
                      float('nan'), float('inf'), float('-inf'),
                      '1', None, [1], {'value': 1}):
            with self.subTest(kind='integer', value=value):
                with self.assertRaises(ValueError) as caught:
                    common.finite_integer(value, 'count')
                self.assertEqual(str(caught.exception), 'invalid count')
        for value in (HUGE, NEGATIVE_HUGE, True, False, 1.0,
                      float('nan'), float('inf'), '0', None, [0]):
            with self.subTest(kind='seed', value=value):
                with self.assertRaises(ValueError) as caught:
                    common.validate_seed(value)
                self.assertEqual(str(caught.exception), 'invalid seed')

        # Valid controls and integer precision remain unchanged.
        self.assertEqual(common.finite_number(1, 'value'), 1.0)
        self.assertEqual(common.finite_number(np.int64(3), 'value'), 3.0)
        self.assertEqual(common.finite_number(0, 'value', 0, 1), 0.0)
        self.assertEqual(common.finite_number(1, 'value', 0, 1), 1.0)
        self.assertEqual(common.finite_integer(np.int64(3), 'value'), 3)
        self.assertEqual(common.finite_integer(HUGE, 'value'), HUGE)
        self.assertEqual(common.validate_seed(0), 0)
        self.assertEqual(common.validate_seed(common.UINT32_MAX), common.UINT32_MAX)

    def test_array_helpers_reject_overflow_bool_nan_inf_strings_and_shapes(self):
        data = np.zeros((2, 2, 4), dtype=np.float32)
        data[..., 3] = 1
        data[0, 0, :3] = [.2, .4, .6]

        def assert_value_error(callable_, label):
            with self.subTest(label=label):
                with self.assertRaises(ValueError):
                    callable_()

        assert_value_error(lambda: common.smoothstep(HUGE, 1, 0), 'smoothstep-min-overflow')
        assert_value_error(lambda: common.smoothstep(0, NEGATIVE_HUGE, 0), 'smoothstep-max-overflow')
        assert_value_error(lambda: common.smoothstep(0, 1, HUGE), 'smoothstep-x-overflow')
        assert_value_error(lambda: common.smoothstep(0, 1, NEGATIVE_HUGE), 'smoothstep-x-negative-overflow')
        assert_value_error(lambda: common.smoothstep(0, 1, True), 'smoothstep-bool')
        assert_value_error(lambda: common.smoothstep(0, 1, '0.5'), 'smoothstep-string')
        assert_value_error(lambda: common.smoothstep(0, 1, [float('nan')]), 'smoothstep-nan')

        for label, callable_ in (
            ('srgb-overflow', lambda: common.srgb_to_linear(HUGE)),
            ('srgb-negative-overflow', lambda: common.srgb_to_linear(NEGATIVE_HUGE)),
            ('srgb-bool', lambda: common.srgb_to_linear(True)),
            ('srgb-string', lambda: common.srgb_to_linear('0.5')),
            ('srgb-nan', lambda: common.srgb_to_linear(float('nan'))),
            ('srgb-inf', lambda: common.srgb_to_linear(float('inf'))),
            ('srgb-complex', lambda: common.srgb_to_linear(1 + 2j)),
            ('linear-overflow', lambda: common.linear_to_srgb(HUGE)),
            ('linear-negative-overflow', lambda: common.linear_to_srgb(NEGATIVE_HUGE)),
            ('linear-bool', lambda: common.linear_to_srgb(False)),
            ('linear-string', lambda: common.linear_to_srgb('0.5')),
            ('linear-nan', lambda: common.linear_to_srgb(float('nan'))),
            ('linear-inf', lambda: common.linear_to_srgb(float('inf'))),
            ('linear-negative-inf', lambda: common.linear_to_srgb(float('-inf'))),
            ('luminance-overflow', lambda: common.luminance(HUGE)),
            ('luminance-scalar-shape', lambda: common.luminance(0.5)),
            ('luminance-wrong-shape', lambda: common.luminance(np.zeros((2, 4), dtype=np.float32))),
            ('luminance-bool', lambda: common.luminance(np.ones(3, dtype=bool))),
            ('luminance-string', lambda: common.luminance('0.5')),
            ('luminance-nan', lambda: common.luminance(np.array([0, float('nan'), 0], dtype=np.float32))),
            ('luminance-inf', lambda: common.luminance(np.array([0, float('inf'), 0], dtype=np.float32))),
            ('sample-x-overflow', lambda: common.sample_premultiplied(data, HUGE, 0)),
            ('sample-y-negative-overflow', lambda: common.sample_premultiplied(data, 0, NEGATIVE_HUGE)),
            ('sample-x-bool', lambda: common.sample_premultiplied(data, True, 0)),
            ('sample-x-string', lambda: common.sample_premultiplied(data, '0', 0)),
            ('sample-x-nan', lambda: common.sample_premultiplied(data, float('nan'), 0)),
            ('gaussian-overflow', lambda: common.gaussian_kernel(HUGE)),
            ('gaussian-negative-overflow', lambda: common.gaussian_kernel(NEGATIVE_HUGE)),
            ('gaussian-finite-overflow', lambda: common.gaussian_kernel(1e308)),
            ('gaussian-bool', lambda: common.gaussian_kernel(True)),
            ('gaussian-string', lambda: common.gaussian_kernel('1')),
            ('gaussian-nan', lambda: common.gaussian_kernel(float('nan'))),
            ('gaussian-inf', lambda: common.gaussian_kernel(float('inf'))),
            ('separable-overflow', lambda: common.separable_gaussian(data[..., 0], HUGE)),
            ('separable-bool', lambda: common.separable_gaussian(data.astype(bool), 1)),
            ('value-noise-x-overflow', lambda: common.value_noise(HUGE, 0)),
            ('value-noise-y-overflow', lambda: common.value_noise(0, NEGATIVE_HUGE)),
            ('value-noise-string', lambda: common.value_noise('0', 0)),
            ('fbm-overflow', lambda: common.fbm(HUGE, 0)),
            ('fbm-octaves-overflow', lambda: common.fbm(0, 0, octaves=HUGE)),
            ('fbm-octaves-bool', lambda: common.fbm(0, 0, octaves=True)),
            ('oklab-overflow', lambda: common.linear_srgb_to_oklab(HUGE)),
            ('oklab-wrong-shape', lambda: common.linear_srgb_to_oklab(np.zeros((2, 2)))),
            ('oklab-lab-overflow', lambda: common.oklab_to_linear_srgb(NEGATIVE_HUGE)),
            ('oklab-oklch-overflow', lambda: common.oklab_to_oklch(HUGE)),
            ('oklch-overflow', lambda: common.oklch_to_oklab(HUGE)),
            ('gamut-overflow', lambda: common.gamut_map_oklab(HUGE)),
            ('gamut-steps-overflow', lambda: common.gamut_map_oklab([.5, 0, 0], steps=HUGE)),
            ('gamut-steps-bool', lambda: common.gamut_map_oklab([.5, 0, 0], steps=True)),
            ('gamut-wrong-shape', lambda: common.gamut_map_oklab(np.zeros((2, 2)))),
            ('gamut-nan', lambda: common.gamut_map_oklab(np.array([.5, float('nan'), 0]))),
        ):
            assert_value_error(callable_, label)

        # Valid controls remain unchanged.
        np.testing.assert_allclose(common.smoothstep(0, 1, [-1, .5, 2]), [0, .5, 1])
        np.testing.assert_array_equal(common.gaussian_kernel(0), [1])
        self.assertEqual(common.separable_gaussian(data[..., 0], 0).dtype, np.float32)
        np.testing.assert_array_equal(common.separable_gaussian(data[..., 0], 0), data[..., 0])
        self.assertEqual(common.sample_premultiplied(data, 0, 0).shape, (4,))
        rgb = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [.5, .5, .5], [0, 0, 0]], dtype=np.float32)
        np.testing.assert_allclose(common.oklab_to_linear_srgb(common.linear_srgb_to_oklab(rgb)), rgb, atol=2e-6)
        self.assertTrue(np.isfinite(common.value_noise(0, 0, 1)))
        self.assertTrue(np.isfinite(common.fbm(0, 0, 1)).all())
        mapped = common.gamut_map_oklab(np.array([[.6, .45, .12]], dtype=np.float32))
        self.assertEqual(mapped.shape, (1, 3))

    def test_bool_string_and_object_arrays_rejected_before_float_cast(self):
        data = np.zeros((2, 2, 4), dtype=np.float32)
        data[..., 3] = 1

        # Exact independent-QA regressions: no coercion through bool/object/string.
        for label, call in (
            ('smoothstep-mixed-bool-list', lambda: common.smoothstep(0, 1, [True, .5])),
            ('smoothstep-object-string-array',
             lambda: common.smoothstep(0, 1, np.array(['0.5'], dtype=object))),
            ('srgb-object-string-array',
             lambda: common.srgb_to_linear(np.array(['0.5'], dtype=object))),
        ):
            with self.subTest(label=label):
                with self.assertRaises(ValueError):
                    call()

        invalid_arrays = [
            ('bool-list', [True, .5]),
            ('bool-tuple', (False, .5)),
            ('numpy-bool-list', [np.bool_(True), .5]),
            ('bool-array', np.array([True, False], dtype=bool)),
            ('bool-2d-array', np.array([[True], [False]], dtype=bool)),
            ('unicode-array', np.array(['0.5', '0.25'])),
            ('bytes-array', np.array([b'0.5'], dtype='S')),
            ('unicode-mixed-list', ['0.5', .5]),
            ('object-float-array', np.array([0.5, 0.25], dtype=object)),
            ('object-int-array', np.array([1, 2], dtype=object)),
            ('object-2d-array', np.array([[0.5]], dtype=object)),
            ('object-string-array', np.array(['0.5'], dtype=object)),
            ('complex-array', np.array([0.5, 0.25 + 1j])),
            ('complex-list', [0.5 + 1j, 0.25]),
            ('none-mixed-list', [None, 0.5]),
        ]
        for label, value in invalid_arrays:
            for helper_label, call in (
                ('smoothstep', lambda value=value: common.smoothstep(0, 1, value)),
                ('srgb_to_linear', lambda value=value: common.srgb_to_linear(value)),
                ('linear_to_srgb', lambda value=value: common.linear_to_srgb(value)),
                ('sample-x', lambda value=value: common.sample_premultiplied(data, value, 0)),
                ('sample-y', lambda value=value: common.sample_premultiplied(data, 0, value)),
                ('value-noise-x', lambda value=value: common.value_noise(value, 0)),
                ('value-noise-y', lambda value=value: common.value_noise(0, value)),
                ('fbm-x', lambda value=value: common.fbm(value, 0)),
                ('fbm-y', lambda value=value: common.fbm(0, value)),
            ):
                with self.subTest(label=label, helper=helper_label):
                    with self.assertRaises(ValueError):
                        call()

        invalid_rgb_arrays = [
            ('bool-list', [True, .5, .25]),
            ('bool-tuple', (False, .5, .25)),
            ('numpy-bool-list', [np.bool_(True), .5, .25]),
            ('bool-array', np.array([True, False, True], dtype=bool)),
            ('unicode-array', np.array(['0.5', '0.25', '0.25'])),
            ('bytes-array', np.array([b'0.5', b'0.5', b'0.5'], dtype='S')),
            ('unicode-mixed-list', ['0.5', .5, .25]),
            ('object-float-array', np.array([0.5, 0.25, 0.25], dtype=object)),
            ('object-int-array', np.array([1, 2, 3], dtype=object)),
            ('object-2d-array', np.array([[[0.5, 0.5, 0.5]]], dtype=object)),
            ('object-string-array', np.array(['0.5', '0.5', '0.5'], dtype=object)),
            ('complex-array', np.array([0.5 + 0j, 0.25, 0.25])),
            ('complex-list', [0.5 + 1j, 0.25, 0.25]),
            ('none-mixed-list', [None, 0.5, 0.25]),
        ]
        for label, value in invalid_rgb_arrays:
            for helper_label, call in (
                ('luminance', lambda value=value: common.luminance(value)),
                ('oklab-rgb', lambda value=value: common.linear_srgb_to_oklab(value)),
                ('oklab-lab', lambda value=value: common.oklab_to_linear_srgb(value)),
                ('oklab-oklch', lambda value=value: common.oklab_to_oklch(value)),
                ('oklch-oklab', lambda value=value: common.oklch_to_oklab(value)),
                ('gamut-map', lambda value=value: common.gamut_map_oklab(value)),
            ):
                with self.subTest(label=label, helper=helper_label):
                    with self.assertRaises(ValueError):
                        call()

        # Helpers that require a float32 image array reject non-float dtypes too.
        for label, value in (
            ('bool', np.array([[1, 0], [0, 1]], dtype=bool)),
            ('unicode', np.array([['0.5']], dtype='U')),
            ('object-number', np.array([0.5], dtype=object)),
            ('complex', np.array([0.5 + 0j])),
        ):
            with self.subTest(label=label, helper='separable_gaussian'):
                with self.assertRaises(ValueError):
                    common.separable_gaussian(value, 1)

    def test_natural_numeric_arrays_preserve_identical_valid_results(self):
        data = np.zeros((2, 2, 4), dtype=np.float32)
        data[..., 3] = 1
        data[0, 0, :3] = [.2, .4, .6]

        natural_1d = [
            ('list', [0, .5, 1]),
            ('tuple', (0, .5, 1)),
            ('numpy-scalar-list', [np.float64(0), np.float32(.5), np.int64(1)]),
            ('int-array', np.array([0, 0, 1], dtype=np.int64)),
            ('unsigned-array', np.array([0, 0, 1], dtype=np.uint8)),
            ('float16-array', np.array([0, .5, 1], dtype=np.float16)),
            ('float32-array', np.array([0, .5, 1], dtype=np.float32)),
            ('float64-array', np.array([0, .5, 1], dtype=np.float64)),
            ('nested-list', [[0, .5], [1, .5]]),
            ('nested-float32', np.array([[0, .5], [1, .5]], dtype=np.float32)),
        ]
        for label, value in natural_1d:
            with self.subTest(label=label):
                control = common.smoothstep(0, 1, np.array(value, dtype=np.float64))
                np.testing.assert_array_equal(common.smoothstep(0, 1, value), control)

        for label, value in (
            ('list', [0, .5, 1]),
            ('tuple', (0, .5, 1)),
            ('int-array', np.array([0, 0, 1], dtype=np.int64)),
            ('unsigned-array', np.array([0, 0, 1], dtype=np.uint8)),
            ('float16-array', np.array([0, .5, 1], dtype=np.float16)),
            ('float32-array', np.array([0, .5, 1], dtype=np.float32)),
            ('float64-array', np.array([0, .5, 1], dtype=np.float64)),
            ('numpy-scalar', np.float32(.5)),
            ('python-scalar', .5),
        ):
            with self.subTest(label=label, helper='srgb-linear'):
                control = np.asarray(value, dtype=np.float64)
                np.testing.assert_array_equal(
                    common.srgb_to_linear(value), common.srgb_to_linear(control))
                np.testing.assert_array_equal(
                    common.linear_to_srgb(value), common.linear_to_srgb(control))

        valid_rgb = [
            ('list', [[1, 0, 0], [0, 1, 0], [0, 0, 1], [.5, .5, .5]]),
            ('tuple', ((1, 0, 0), (0, 1, 0), (0, 0, 1), (.5, .5, .5))),
            ('int-array', np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=np.int64)),
            ('unsigned-array', np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=np.uint8)),
            ('float16-array',
             np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [.5, .5, .5]], dtype=np.float16)),
            ('float32-array',
             np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [.5, .5, .5]], dtype=np.float32)),
            ('float64-array',
             np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [.5, .5, .5]], dtype=np.float64)),
        ]
        for label, value in valid_rgb:
            with self.subTest(label=label, helper='rgb-family'):
                control = np.asarray(value, dtype=np.float64)
                np.testing.assert_array_equal(common.luminance(value), common.luminance(control))
                np.testing.assert_array_equal(
                    common.linear_srgb_to_oklab(value), common.linear_srgb_to_oklab(control))
                lab = common.linear_srgb_to_oklab(control)
                np.testing.assert_array_equal(
                    common.oklab_to_linear_srgb(value), common.oklab_to_linear_srgb(control))
                np.testing.assert_array_equal(
                    common.oklab_to_oklch(value), common.oklab_to_oklch(control))
                lch = common.oklab_to_oklch(control)
                np.testing.assert_array_equal(
                    common.oklch_to_oklab(common.oklab_to_oklch(value)),
                    common.oklch_to_oklab(lch))
                np.testing.assert_array_equal(
                    common.gamut_map_oklab(value), common.gamut_map_oklab(control))

        for label, coords in (
            ('list', [0, .5, 1]),
            ('int-array', np.array([0, 0, 1], dtype=np.int64)),
            ('float16-array', np.array([0, .5, 1], dtype=np.float16)),
            ('float32-array', np.array([0, .5, 1], dtype=np.float32)),
            ('float64-array', np.array([0, .5, 1], dtype=np.float64)),
        ):
            with self.subTest(label=label, helper='sampling-noise'):
                control = np.asarray(coords, dtype=np.float64)
                np.testing.assert_array_equal(
                    common.sample_premultiplied(data, coords, 0),
                    common.sample_premultiplied(data, control, 0))
                np.testing.assert_array_equal(
                    common.value_noise(coords, 0, 1), common.value_noise(control, 0, 1))
                np.testing.assert_array_equal(
                    common.fbm(coords, 0, 1), common.fbm(control, 0, 1))


class RegistryNumericValidationTest(unittest.TestCase):
    def setUp(self):
        self.source = json.loads(CATALOG_PATH.read_text(encoding='utf-8'))

    def _load(self, payload):
        functions = {name: (lambda data, op, root: data.copy()) for name in OPERATION_IDS}
        loaded = []
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'catalog').mkdir()
            (root / 'optics.py').write_text('# test sibling')
            (root / 'catalog/optics.json').write_text(json.dumps(payload))
            def loader(module):
                loaded.append(module)
                return SimpleNamespace(OPERATIONS=functions)
            try:
                registry.Registry(root, loader)
            finally:
                self.assertEqual(loaded, [], 'invalid metadata must fail before module loading')
        return None

    def _assert_registry_rejects(self, label, payload):
        with self.subTest(case=label):
            with self.assertRaises(ValueError):
                self._load(payload)

    def test_extreme_tolerance_bounds_defaults_and_record_constraints(self):
        cases = []
        for key in ('rtol', 'atol', 'png_code_max'):
            for value in (HUGE, NEGATIVE_HUGE, True, False, float('nan'),
                          float('inf'), float('-inf'), -1, '0', None, [], {}):
                payload = copy.deepcopy(self.source)
                payload[0]['cpu_tolerance'][key] = value
                cases.append((f'tolerance-{key}-{value!r}', payload))
        for key in ('rtol', 'atol', 'png_code_max'):
            payload = copy.deepcopy(self.source)
            del payload[0]['cpu_tolerance'][key]
            cases.append((f'missing-tolerance-{key}', payload))
        payload = copy.deepcopy(self.source)
        payload[0]['cpu_tolerance']['png_code_max'] = .5
        cases.append(('fractional-png-code', payload))
        payload = copy.deepcopy(self.source)
        payload[0]['cpu_tolerance']['unexpected'] = 0
        cases.append(('unexpected-tolerance-key', payload))
        for value in (None, [], {}, '', 1):
            payload = copy.deepcopy(self.source)
            payload[0]['cpu_tolerance'] = value
            cases.append((f'tolerance-shape-{value!r}', payload))

        for field in ('working_color_space', 'edge_behavior', 'limits', 'parameters',
                      'cpu_tolerance', 'id', 'algorithm_version', 'dependencies',
                      'module', 'family', 'schema_version'):
            payload = copy.deepcopy(self.source)
            del payload[0][field]
            cases.append((f'missing-{field}', payload))
        for field, value in (('id', 'flagship.optics.unknown'),
                             ('algorithm_version', 2),
                             ('schema_version', True),
                             ('dependencies', ['numpy>=1.24']),
                             ('visual_review_required', False),
                             ('alpha_behavior', 'drop'),
                             ('determinism', 'other')):
            payload = copy.deepcopy(self.source)
            payload[0][field] = value
            cases.append((f'invalid-{field}', payload))

        for bound in ('min', 'max', 'min_exclusive', 'max_exclusive'):
            for value in (HUGE, NEGATIVE_HUGE, True, float('nan'), float('inf'), '0', None):
                payload = copy.deepcopy(self.source)
                payload[0]['parameters']['sigma'][bound] = value
                cases.append((f'bound-{bound}-{value!r}', payload))
        for value in (HUGE, NEGATIVE_HUGE, True, float('nan'), float('inf'), '0', None):
            payload = copy.deepcopy(self.source)
            payload[0]['parameters']['sigma']['default'] = value
            cases.append((f'default-{value!r}', payload))
        payload = copy.deepcopy(self.source)
        payload[0]['parameters']['sigma']['min'] = 4
        payload[0]['parameters']['sigma']['max'] = 1
        cases.append(('inverted-bounds', payload))
        payload = copy.deepcopy(self.source)
        payload[0]['parameters']['sigma']['enum'] = []
        cases.append(('empty-enum', payload))

        for label, payload in cases:
            self._assert_registry_rejects(label, payload)

    def test_valid_registry_control_and_operation_version_errors(self):
        functions = {name: (lambda data, op, root: data.copy()) for name in OPERATION_IDS}
        loaded = []
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'catalog').mkdir()
            (root / 'optics.py').write_text('# test sibling')
            (root / 'catalog/optics.json').write_text(json.dumps(self.source))
            def loader(module):
                loaded.append(module)
                return SimpleNamespace(OPERATIONS=functions)
            valid = registry.Registry(root, loader)
            self.assertEqual(set(valid.records()), set(OPERATION_IDS))
            self.assertEqual(loaded, ['optics.py'])
            self.assertEqual(valid.validate({'op': OPERATION_IDS[0]})['algorithm_version'], 1)
            for version in (0, 2, True, False, HUGE, NEGATIVE_HUGE,
                            float('nan'), float('inf'), '1', None):
                with self.subTest(version=version), self.assertRaises(ValueError):
                    valid.validate({'op': OPERATION_IDS[0], 'version': version})
            for op in (None, [], 'exposure', {}, {'op': 123}, {'op': 'flagship.optics.unknown'},
                       {'op': ['flagship.optics.halation']}):
                with self.subTest(op=op), self.assertRaises(ValueError):
                    valid.validate(op)
            with self.assertRaises(ValueError):
                valid.record(['flagship.optics.halation'])
        # The isolated valid fixture above remains optics-only and retains all
        # targeted negative checks. Global discovery instead follows whichever
        # complete flagship family modules are currently installed.
        current = registry.records()
        required_current = set(OPERATION_IDS) | {
            'flagship.color.grade', 'flagship.color.selective',
        }
        self.assertLessEqual(required_current, set(current))
        installed_modules = {
            module for module in set(registry.OPERATION_MODULES.values())
            if (SCRIPTS / 'flagship' / module).is_file()
        }
        expected_current = {
            name for name, module in registry.OPERATION_MODULES.items()
            if module in installed_modules
        }
        self.assertEqual(set(current), expected_current)
        self.assertEqual(current, registry.Registry().records())


class OpticsCliExtremeTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        pixels = np.zeros((4, 4, 4), dtype=np.uint8)
        pixels[..., 3] = 255
        pixels[1, 1, :3] = [255, 128, 64]
        pixels[2, 2, :3] = [64, 128, 255]
        self.input_path = self.root / 'input.png'
        Image.fromarray(pixels, 'RGBA').save(self.input_path)
        self.recipe = {
            'version': 1,
            'size': [4, 4],
            'layers': [{
                'type': 'image',
                'path': 'input.png',
                'operations': [
                    {'op': 'flagship.optics.halation', 'version': 1,
                     'threshold': .65, 'knee': .2, 'sigma': 2, 'amount': .6,
                     'tint': '#ff6030', 'source_chroma': .25},
                    {'op': 'flagship.optics.bloom', 'version': 1,
                     'threshold': .55, 'knee': .25, 'sigma': 3, 'amount': .25,
                     'source_chroma': .75},
                ],
            }],
        }

    def tearDown(self):
        self.temp.cleanup()

    def _render_cli(self, recipe, output):
        return subprocess.run(
            [sys.executable, '-B', str(SCRIPTS / 'luma.py'), 'render',
             str(recipe), str(output), '--backend', 'cpu'],
            text=True, capture_output=True)

    def test_direct_optics_apply_rejects_extreme_parameters(self):
        data = np.zeros((4, 4, 4), dtype=np.float32)
        data[..., 3] = 1
        data[1, 1, :3] = [1, .5, .25]
        before = data.copy()
        for name in OPERATION_IDS:
            with self.subTest(name=name, case='valid-control'):
                result = effects.apply(data, {'op': name, 'sigma': 2}, Path('.'))
                self.assertEqual(result.shape, data.shape)
                self.assertEqual(result.dtype, np.float32)
                np.testing.assert_array_equal(data, before)
            for field in ('threshold', 'knee', 'sigma', 'amount', 'source_chroma'):
                for value in (HUGE, NEGATIVE_HUGE, True, False, float('nan'),
                              float('inf'), float('-inf'), '0.5', [0.5], {'x': 0.5}):
                    with self.subTest(name=name, field=field, value=value):
                        with self.assertRaises(ValueError) as caught:
                            effects.apply(data, {'op': name, field: value}, Path('.'))
                        self.assertEqual(str(caught.exception), f'invalid {field}')
                        np.testing.assert_array_equal(data, before)
            for value in (HUGE, NEGATIVE_HUGE, True, float('nan'), float('inf')):
                with self.subTest(name=name, version=value):
                    with self.assertRaises(ValueError):
                        effects.apply(data, {'op': name, 'version': value}, Path('.'))

    def test_current_optics_cli_rejects_extreme_inputs_without_output_or_traceback(self):
        first = self.root / 'control-first.png'
        second = self.root / 'control-second.png'
        input_bytes = self.input_path.read_bytes()
        recipe_bytes = json.dumps(self.recipe).encode()
        control_recipe = self.root / 'control.json'
        control_recipe.write_bytes(recipe_bytes)
        result = self._render_cli(control_recipe, first)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(first.exists())
        self.assertEqual(control_recipe.read_bytes(), recipe_bytes)
        self.assertEqual(self.input_path.read_bytes(), input_bytes)
        repeated = self._render_cli(control_recipe, second)
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        events = json.loads(result.stdout)['events']
        self.assertEqual(len(events), 2)
        for event in events:
            self.assertEqual(event['algorithm_version'], 1)

        invalid_cases = []
        for name in OPERATION_IDS:
            for field, value in (
                ('threshold', HUGE), ('threshold', NEGATIVE_HUGE),
                ('threshold', True), ('threshold', '0.5'), ('threshold', [0.5]),
                ('knee', HUGE), ('sigma', HUGE), ('sigma', NEGATIVE_HUGE),
                ('amount', HUGE), ('amount', NEGATIVE_HUGE),
                ('amount', float('nan')), ('amount', float('inf')),
                ('amount', float('-inf')), ('amount', False),
                ('source_chroma', HUGE), ('source_chroma', '0.75'),
                ('amount', [True, 0.5]), ('amount', ['0.5']),
            ):
                invalid_cases.append((f'{name}-{field}-{value!r}', name, field, value))
        for name in OPERATION_IDS:
            for value in (HUGE, NEGATIVE_HUGE, True, float('nan'), float('inf'), '1'):
                invalid_cases.append((f'{name}-version-{value!r}', name, 'version', value))

        for index, (label, name, field, value) in enumerate(invalid_cases):
            with self.subTest(case=label):
                recipe = copy.deepcopy(self.recipe)
                target = next(op for op in recipe['layers'][0]['operations'] if op['op'] == name)
                target[field] = value
                recipe_path = self.root / f'invalid-{index}.json'
                recipe_path.write_text(json.dumps(recipe))
                output_path = self.root / f'invalid-{index}.png'
                invalid = self._render_cli(recipe_path, output_path)
                self.assertEqual(invalid.returncode, 2, invalid.stderr)
                self.assertFalse(output_path.exists())
                self.assertNotIn('Traceback', invalid.stderr)
                self.assertNotIn('OverflowError', invalid.stderr)
                self.assertTrue(invalid.stderr.startswith('luma: '), invalid.stderr)
        self.assertEqual(self.input_path.read_bytes(), input_bytes)


if __name__ == '__main__':
    unittest.main()
