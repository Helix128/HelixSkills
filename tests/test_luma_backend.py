import importlib.util
from pathlib import Path
import unittest
import sys
import time
import types
from unittest import mock

import numpy as np

spec = importlib.util.spec_from_file_location('luma_backend', Path(__file__).resolve().parents[1] / 'skills/helix-luma/scripts/backend.py')
backend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backend)


def cpu(image, op):
    out = image.copy()
    out[..., :3] = np.clip(out[..., :3] * (2 ** op['ev']), 0, 1)
    return out


class BackendTests(unittest.TestCase):
    def setUp(self):
        backend._AUTO.clear()
        self.image = np.array([[[0.1, 0.6, 1, 0], [0.01, 0.4, 0.9, 0.3]]], dtype=np.float32)
        self.op = {'op': 'exposure', 'ev': 1}

    def test_cpu_and_unsupported(self):
        with mock.patch.object(backend, '_gpu', side_effect=AssertionError('must not run')):
            result, event = backend.select(self.image, self.op, cpu, 'cpu')
            np.testing.assert_array_equal(result, cpu(self.image, self.op))
            self.assertEqual(event['backend'], 'cpu')
            _, event = backend.select(self.image, {'op': 'other', 'ev': 1}, cpu, 'gpu')
            self.assertIn('unsupported', event['reason'])

    def test_failure_and_bad_readback_fall_back(self):
        for outcome in (RuntimeError('no adapter'), (np.zeros_like(self.image), {})):
            with self.subTest(outcome=outcome), mock.patch.object(backend, '_gpu', side_effect=outcome if isinstance(outcome, Exception) else None, return_value=outcome):
                result, event = backend.select(self.image, self.op, cpu, 'gpu')
                np.testing.assert_array_equal(result, cpu(self.image, self.op))
                self.assertEqual(event['backend'], 'cpu')
                self.assertTrue(event['reason'])

    def test_auto_uses_current_cpu_without_stale_gpu_preference(self):
        calls = []
        def variable_cpu(data, op):
            time.sleep(.05 if not calls else .001)
            calls.append(data.shape)
            return cpu(data, op)
        def gpu(data, op):
            time.sleep(.005)
            return cpu(data, op), {}
        with mock.patch.object(backend, '_gpu', side_effect=gpu) as candidate:
            result, event = backend.select(self.image, self.op, variable_cpu, 'auto')
            self.assertEqual(event['backend'], 'cpu')
            self.assertIn('CPU preferred', event['reason'])
            self.assertGreaterEqual(event['total_ms'], event['cpu_ms'] + event['gpu_ms'])
            np.testing.assert_array_equal(result, cpu(self.image, self.op))
            result, event = backend.select(self.image, self.op, variable_cpu, 'auto')
            self.assertEqual(event['backend'], 'cpu')
            self.assertEqual(candidate.call_count, 1)
            self.assertEqual(len(calls), 2)
            np.testing.assert_array_equal(result, cpu(self.image, self.op))

    def test_corruption_outside_old_sample_never_used(self):
        image = np.full((1, 512, 4), .5, dtype=np.float32)
        corrupted = cpu(image, self.op)
        corrupted[0, 1, 0] = 0
        with mock.patch.object(backend, '_gpu', return_value=(corrupted, {})) as candidate:
            result, event = backend.select(image, self.op, cpu, 'auto')
            self.assertEqual(event['backend'], 'cpu')
            self.assertIn('parity failure', event['reason'])
            np.testing.assert_array_equal(result, cpu(image, self.op))
            result, event = backend.select(image, self.op, cpu, 'auto')
            self.assertEqual(event['backend'], 'cpu')
            self.assertEqual(candidate.call_count, 1)
            np.testing.assert_array_equal(result, cpu(image, self.op))
            result, event = backend.select(image, self.op, cpu, 'gpu')
            self.assertEqual(event['backend'], 'cpu')
            self.assertIn('parity failure', event['reason'])
            np.testing.assert_array_equal(result, cpu(image, self.op))

    def test_software_and_limits_rejected(self):
        limits = {'max-buffer-size': 1024, 'max-storage-buffer-binding-size': 1024,
                  'max-compute-workgroups-per-dimension': 100,
                  'max-compute-invocations-per-workgroup': 64, 'max-compute-workgroup-size-x': 64}
        adapter = types.SimpleNamespace(info={'adapter_type': 'CPU', 'device': 'llvmpipe'})
        device = types.SimpleNamespace(adapter=adapter, limits=limits)
        utils = types.ModuleType('wgpu.utils')
        utils.get_default_device = lambda: device
        compute = types.ModuleType('wgpu.utils.compute')
        compute.compute_with_buffers = lambda *args, **kwargs: self.fail('must not dispatch')
        wgpu = types.ModuleType('wgpu')
        wgpu.utils = utils
        with mock.patch.dict(sys.modules, {'wgpu': wgpu, 'wgpu.utils': utils, 'wgpu.utils.compute': compute}):
            _, event = backend.select(self.image, self.op, cpu, 'gpu')
            self.assertIn('software adapter', event['reason'])
            adapter.info = {'adapter_type': 'DiscreteGPU', 'device': 'test GPU'}
            limits['max-buffer-size'] = 1
            _, event = backend.select(self.image, self.op, cpu, 'gpu')
            self.assertIn('limits exceeded', event['reason'])

    def test_real_gpu_if_available(self):
        result, event = backend.select(self.image, self.op, cpu, 'gpu')
        if event['backend'] != 'gpu':
            self.skipTest(event['reason'])
        np.testing.assert_allclose(result, cpu(self.image, self.op), rtol=0, atol=backend.FLOAT_TOLERANCE)
        np.testing.assert_array_equal(result[..., 3], self.image[..., 3])
        self.assertLessEqual(np.max(np.abs(backend._png_codes(result) - backend._png_codes(cpu(self.image, self.op)))), 1)


if __name__ == '__main__':
    unittest.main()
