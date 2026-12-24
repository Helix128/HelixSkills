"""Optional exposure acceleration for straight linear float32 RGBA."""
import time

import numpy as np

FLOAT_TOLERANCE = 2e-6
_AUTO = {}
SHADER = '''
@group(0) @binding(0) var<storage, read> src: array<vec4f>;
@group(0) @binding(1) var<storage, read> settings: array<f32>;
@group(0) @binding(2) var<storage, read_write> dst: array<vec4f>;
@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) p: vec3<u32>) {
  let i = p.x;
  if (i >= arrayLength(&src)) { return; }
  let rgba = src[i];
  dst[i] = vec4f(clamp(rgba.rgb * settings[0], vec3f(0.), vec3f(1.)), rgba.a);
}
'''


def _gpu(image, op):
    import wgpu.utils
    from wgpu.utils.compute import compute_with_buffers

    device = wgpu.utils.get_default_device()
    info = dict(device.adapter.info)
    info['device_instance'] = id(device)
    kind = str(info.get('adapter_type', '')).lower()
    name = str(info.get('device', '')).lower()
    if (any(s in name for s in ('llvmpipe', 'swiftshader', 'software', 'lavapipe', 'basic render')) or
            (kind not in ('discretegpu', 'integratedgpu') and
             not (kind == 'unknown' and name.startswith('d3d12 (nvidia ')))):
        raise ValueError(f'missing or software adapter: {info}')
    count = image.size // 4
    limits = device.limits
    if (image.nbytes > limits['max-buffer-size'] or
            image.nbytes > limits['max-storage-buffer-binding-size'] or
            (count + 63) // 64 > limits['max-compute-workgroups-per-dimension'] or
            limits['max-compute-invocations-per-workgroup'] < 64 or
            limits['max-compute-workgroup-size-x'] < 64):
        raise ValueError('device limits exceeded')
    src = np.ascontiguousarray(image)
    gain = np.array([2 ** op['ev']], dtype=np.float32)
    output = compute_with_buffers({0: src, 1: gain}, {2: (image.size, 'f')}, SHADER,
                                  n=((count + 63) // 64, 1, 1))
    return np.frombuffer(output[2], dtype=np.float32).reshape(image.shape).copy(), info


def _png_codes(image):
    rgb = np.clip(image[..., :3], 0, 1)
    rgb = np.where(rgb <= .0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - .055)
    return np.rint(np.concatenate((rgb, np.clip(image[..., 3:4], 0, 1)), axis=-1) * 255).astype(np.int16)


def select(image, op, cpu, mode):
    event = {'backend': 'cpu', 'op': op['op']}
    supported = (op['op'] == 'exposure' and isinstance(image, np.ndarray) and
                 image.dtype == np.float32 and image.ndim == 3 and image.shape[2] == 4 and
                 image.size and np.isfinite(image).all())
    key = (image.shape, image.dtype.str, op['ev']) if supported else None
    cached = mode == 'auto' and key in _AUTO
    start = time.perf_counter()
    reference = cpu(image, op)
    cpu_ms = (time.perf_counter() - start) * 1000
    event['cpu_ms'] = cpu_ms
    if mode == 'cpu' or not supported or cached:
        event['total_ms'] = cpu_ms
        event['reason'] = ('CPU requested' if mode == 'cpu' else
                           'unsupported GPU operation or format' if not supported else
                           'CPU preferred after earlier GPU check')
        return reference, event
    start = time.perf_counter()
    try:
        result, info = _gpu(image, op)
        gpu_ms = (time.perf_counter() - start) * 1000
        event.update(gpu_ms=gpu_ms, adapter=info)
        validation_start = time.perf_counter()
        valid = (isinstance(result, np.ndarray) and result.dtype == np.float32 and
                 result.shape == image.shape and np.isfinite(result).all() and
                 np.array_equal(result[..., 3], image[..., 3]))
        if valid:
            valid = (np.allclose(result, reference, rtol=0, atol=FLOAT_TOLERANCE) and
                     np.max(np.abs(_png_codes(result) - _png_codes(reference))) <= 1)
        validation_ms = (time.perf_counter() - validation_start) * 1000
        event.update(validation_ms=validation_ms,
                     total_ms=cpu_ms + gpu_ms + validation_ms)
        if not valid:
            event['reason'] = 'GPU precision, adapter or readback parity failure'
        elif mode == 'gpu':
            event.update(backend='gpu', reason='GPU validated against CPU')
            return result, event
        else:
            event['reason'] = 'CPU preferred: full GPU validation already requires the CPU result'
    except Exception as exc:
        event['gpu_ms'] = (time.perf_counter() - start) * 1000
        event['total_ms'] = cpu_ms + event['gpu_ms']
        event['reason'] = f'GPU unavailable or readback failure: {type(exc).__name__}: {exc}'
    if mode == 'auto' and key:
        _AUTO[key] = True
    return reference, event
