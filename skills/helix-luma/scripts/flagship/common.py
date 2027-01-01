"""Shared numerical primitives for version 1 flagship operations.

Image arrays are straight linear-sRGB RGBA unless a function explicitly says
otherwise. Raster samples use integer pixel centers; analytic fields alone use
the area-center coordinates returned by :func:`pixel_area_centers`.
"""
from __future__ import annotations

import math
import zlib
from numbers import Integral
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageOps

COMMON_API_VERSION = 1
UINT32_MAX = 2**32 - 1
LUMA_WEIGHTS = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)

__all__ = [
    'COMMON_API_VERSION', 'UINT32_MAX', 'LUMA_WEIGHTS',
    'finite_number', 'finite_integer', 'validate_seed', 'validate_rgba',
    'smoothstep', 'srgb_to_linear', 'linear_to_srgb', 'luminance',
    'parse_color', 'premultiply', 'unpremultiply', 'sample_premultiplied',
    'gaussian_kernel', 'separable_gaussian', 'load_data_png', 'random_field',
    'hash2', 'value_noise', 'fbm', 'pixel_area_centers',
    'linear_srgb_to_oklab', 'oklab_to_linear_srgb', 'oklab_to_oklch',
    'oklch_to_oklab', 'gamut_map_oklab',
]


def _check_array_inputs(value, message):
    """Reject booleans, strings, complex values and non-numeric dtypes early.

    Python lists and tuples are inspected element-wise before NumPy can coerce
    mixed values such as ``[True, 0.5]`` into a numeric dtype.
    """
    if isinstance(value, np.ndarray):
        if value.dtype.kind not in ('i', 'u', 'f'):
            raise ValueError(message)
        return
    if isinstance(value, (list, tuple)):
        for item in value:
            _check_array_inputs(item, message)
        return
    if isinstance(value, (bool, np.bool_, str, bytes, bytearray,
                          complex, np.complexfloating)):
        raise ValueError(message)


def _float64_array(value, message):
    """Coerce a numeric array-like to float64 or raise a clean ValueError.

    Only natural integer and floating dtypes are accepted. Booleans, strings,
    complex values, object arrays (including numeric objects), and values that
    cannot be represented as finite float64 are rejected rather than coerced.
    """
    _check_array_inputs(value, message)
    try:
        source = np.asarray(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(message) from exc
    if source.dtype.kind not in ('i', 'u', 'f'):
        raise ValueError(message)
    try:
        return source.astype(np.float64, copy=False)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(message) from exc


def finite_number(value, name, minimum=None, maximum=None):
    """Return *value* as float after rejecting invalid or overflowing numbers.

    Booleans, non-numeric values, non-finite floats and integers too large to
    convert to a finite float64 raise ``ValueError`` instead of leaking a
    host overflow error or rounding through an inaccurate value.
    """
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating)):
        raise ValueError(f'invalid {name}')
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f'invalid {name}') from exc
    if (not math.isfinite(value) or
            (minimum is not None and value < minimum) or
            (maximum is not None and value > maximum)):
        raise ValueError(f'invalid {name}')
    return value


def finite_integer(value, name, minimum=None, maximum=None):
    """Return an integer without accepting booleans or integral floats."""
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral):
        raise ValueError(f'invalid {name}')
    try:
        value = int(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f'invalid {name}') from exc
    if ((minimum is not None and value < minimum) or
            (maximum is not None and value > maximum)):
        raise ValueError(f'invalid {name}')
    return value


def validate_seed(value=0):
    """Validate and return an unsigned 32-bit deterministic seed."""
    return finite_integer(value, 'seed', 0, UINT32_MAX)


def validate_rgba(data):
    """Require a nonempty H x W x 4 finite float32 array and return it."""
    if (not isinstance(data, np.ndarray) or data.dtype != np.float32 or
            data.ndim != 3 or data.shape[2] != 4 or
            not data.shape[0] or not data.shape[1] or not np.isfinite(data).all()):
        raise ValueError('image must be a nonempty finite float32 HxWx4 array')
    return data


def smoothstep(a, b, x):
    """Evaluate the clamped cubic smoothstep, requiring ``b > a``."""
    a = finite_number(a, 'smoothstep minimum')
    b = finite_number(b, 'smoothstep maximum')
    if b <= a:
        raise ValueError('smoothstep maximum must exceed minimum')
    values = _float64_array(x, 'smoothstep input must be finite')
    if not np.isfinite(values).all():
        raise ValueError('smoothstep input must be finite')
    t = np.clip((values - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def srgb_to_linear(rgb):
    """Decode the last three or one sRGB channel(s) to linear light."""
    values = _float64_array(rgb, 'sRGB values must be finite')
    if not np.isfinite(values).all():
        raise ValueError('sRGB values must be finite')
    result = np.where(values <= 0.04045, values / 12.92,
                      ((values + 0.055) / 1.055) ** 2.4)
    return result.astype(np.float32)


def linear_to_srgb(rgb):
    """Encode clipped linear-light values to sRGB."""
    values = _float64_array(rgb, 'linear RGB values must be finite')
    if not np.isfinite(values).all():
        raise ValueError('linear RGB values must be finite')
    values = np.clip(values, 0, 1)
    result = np.where(values <= 0.0031308, values * 12.92,
                      1.055 * values ** (1 / 2.4) - 0.055)
    return result.astype(np.float32)


def luminance(rgb):
    """Compute Rec.709/D65 linear luminance from an RGB final axis."""
    values = _float64_array(rgb, 'luminance requires finite RGB values')
    if values.ndim < 1 or values.shape[-1] != 3 or not np.isfinite(values).all():
        raise ValueError('luminance requires finite RGB values')
    return (values @ LUMA_WEIGHTS).astype(np.float32)


def parse_color(value, name='color', alpha=False):
    """Parse a straight sRGB color and return linear float32 RGB or RGBA."""
    if not isinstance(value, str) or not value:
        raise ValueError(f'{name} must be a nonempty sRGB color string')
    try:
        channels = ImageColor.getrgb(value)
    except (ValueError, TypeError) as exc:
        raise ValueError(f'invalid {name}') from exc
    if len(channels) not in (3, 4) or (len(channels) == 4 and not alpha):
        raise ValueError(f'invalid {name}')
    if alpha and len(channels) == 3:
        channels = (*channels, 255)
    encoded = np.asarray(channels, dtype=np.float32) / 255
    if alpha:
        return np.concatenate((srgb_to_linear(encoded[:3]), encoded[3:4])).astype(np.float32)
    return srgb_to_linear(encoded)


def _validate_color_array(data):
    if (not isinstance(data, np.ndarray) or data.dtype != np.float32 or
            data.ndim < 1 or data.shape[-1] != 4 or not data.size or
            not np.isfinite(data).all()):
        raise ValueError('colors must be nonempty finite float32 RGBA values')
    return data


def premultiply(data):
    """Premultiply straight float32 RGBA values by their final alpha channel."""
    _validate_color_array(data)
    result = data.copy()
    result[..., :3] *= result[..., 3:4]
    return result


def unpremultiply(data):
    """Return straight RGBA; fully transparent output RGB is zero."""
    _validate_color_array(data)
    result = data.copy()
    alpha = result[..., 3:4]
    np.divide(result[..., :3], alpha, out=result[..., :3], where=alpha > 0)
    result[..., :3][result[..., 3] == 0] = 0
    return result


def sample_premultiplied(data, x, y):
    """Bilinearly sample straight RGBA using integer-center coordinates.

    Filtering occurs in premultiplied linear light. Outside samples are
    transparent black and no half-pixel offset is introduced.
    """
    validate_rgba(data)
    x = _float64_array(x, 'sample coordinates must be finite')
    y = _float64_array(y, 'sample coordinates must be finite')
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError('sample coordinates must be finite')
    h, w = data.shape[:2]
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    shape = np.broadcast_shapes(x.shape, y.shape)
    source = premultiply(data).astype(np.float64)
    result = np.zeros((*shape, 4), dtype=np.float64)
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        xi, yi = x0 + dx, y0 + dy
        valid = (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h)
        weight = (1 - np.abs(x - xi)) * (1 - np.abs(y - yi)) * valid
        result += source[np.clip(yi, 0, h - 1), np.clip(xi, 0, w - 1)] * weight[..., None]
    return unpremultiply(np.clip(result, 0, 1).astype(np.float32))


def gaussian_kernel(sigma):
    """Return normalized float64 Gaussian weights with ceil(3*sigma) support."""
    sigma = finite_number(sigma, 'sigma', 0)
    if sigma == 0:
        return np.ones(1, dtype=np.float64)
    try:
        radius = int(math.ceil(3 * sigma))
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError('invalid sigma') from exc
    distance = np.arange(-radius, radius + 1, dtype=np.float64)
    kernel = np.exp(-(distance * distance) / (2 * sigma * sigma))
    return kernel / kernel.sum()


def _blur_axis64(values, kernel, axis):
    """Convolve one axis in float64, accumulating shifted source slices."""
    radius = len(kernel) // 2
    size = values.shape[axis]
    result = np.zeros_like(values, dtype=np.float64)
    for index, weight in enumerate(kernel):
        offset = index - radius
        if offset >= size or offset <= -size:
            continue
        destination = [slice(None)] * values.ndim
        source = [slice(None)] * values.ndim
        if offset >= 0:
            destination[axis] = slice(0, size - offset)
            source[axis] = slice(offset, size)
        else:
            destination[axis] = slice(-offset, size)
            source[axis] = slice(0, size + offset)
        result[tuple(destination)] += values[tuple(source)] * weight
    return result


def separable_gaussian(values, sigma):
    """Filter an HxW or HxWxC array with transparent-zero outside samples.

    Sigma zero returns an exact copy. Arithmetic accumulates in float64 and
    the emitted array is float32. This helper does not premultiply implicitly;
    callers filtering RGB must supply premultiplied channels.
    """
    try:
        array = np.asarray(values)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError('Gaussian input must be a nonempty finite float32 HxW or HxWxC array') from exc
    if (array.dtype != np.float32 or array.ndim not in (2, 3) or
            not array.shape[0] or not array.shape[1] or not np.isfinite(array).all()):
        raise ValueError('Gaussian input must be a nonempty finite float32 HxW or HxWxC array')
    sigma = finite_number(sigma, 'sigma', 0)
    if sigma == 0:
        return array.copy()
    kernel = gaussian_kernel(sigma)
    horizontal = _blur_axis64(array, kernel, 1)
    return _blur_axis64(horizontal, kernel, 0).astype(np.float32)


def load_data_png(path, size, kind):
    """Load an untagged raw depth or normal PNG after EXIF transposition.

    ``size`` is ``(width, height)``. Depth returns HxW ``code/255``; normals
    return HxWx3 ``2*code/255-1``. Neither ICC conversion nor sRGB decoding is
    performed.
    """
    if kind not in ('depth', 'normal'):
        raise ValueError('data PNG kind must be depth or normal')
    if not isinstance(size, (tuple, list)) or len(size) != 2:
        raise ValueError('data PNG size must be (width, height)')
    size = tuple(finite_integer(value, 'data PNG dimension', 1) for value in size)
    path = Path(path)
    if not path.is_file():
        raise ValueError(f'missing {kind} PNG: {path}')
    try:
        # Pillow reports both RGB8 and RGB16 as RGB. Inspect only the bounded
        # PNG signature/IHDR prefix so RGB16 is never accepted via its low byte.
        with path.open('rb') as stream:
            header = stream.read(33)
        if (len(header) != 33 or header[:8] != b'\x89PNG\r\n\x1a\n' or
                header[8:12] != b'\x00\x00\x00\x0d' or
                header[12:16] != b'IHDR'):
            raise ValueError(f'invalid {kind} PNG: {path}')
        if (zlib.crc32(header[12:29]) & 0xffffffff) != int.from_bytes(header[29:33], 'big'):
            raise ValueError(f'invalid {kind} PNG: {path}')
        expected_mode = 'L' if kind == 'depth' else 'RGB'
        expected_color_type = 0 if kind == 'depth' else 2
        if header[24] != 8 or header[25] != expected_color_type:
            raise ValueError(f'{kind} map must be 8-bit {expected_mode}')
        with Image.open(path) as source:
            if source.format != 'PNG' or source.info.get('icc_profile'):
                raise ValueError(f'{kind} map must be an untagged PNG')
            if source.mode != expected_mode:
                raise ValueError(f'{kind} map must be 8-bit {expected_mode}')
            image = ImageOps.exif_transpose(source)
            if tuple(size) != image.size:
                raise ValueError(f'{kind} map dimensions must match layer')
            codes = np.asarray(image, dtype=np.float32) / 255
    except (OSError, SyntaxError) as exc:
        raise ValueError(f'invalid {kind} PNG: {path}') from exc
    return codes if kind == 'depth' else (2 * codes - 1).astype(np.float32)


def random_field(shape, seed=0):
    """Generate a complete float64 PCG64 field, converting once to float32."""
    seed = validate_seed(seed)
    if not isinstance(shape, (tuple, list)) or not shape:
        raise ValueError('random field shape must be a nonempty sequence')
    dimensions = tuple(finite_integer(n, 'random field dimension', 1) for n in shape)
    rng = np.random.Generator(np.random.PCG64(seed))
    return rng.random(dimensions, dtype=np.float64).astype(np.float32)


def hash2(ix, iy, seed=0):
    """Evaluate the specified overflow-defined two-dimensional integer hash."""
    seed = validate_seed(seed)
    ix, iy = np.asarray(ix), np.asarray(iy)
    if (not np.issubdtype(ix.dtype, np.integer) or
            not np.issubdtype(iy.dtype, np.integer)):
        raise ValueError('hash2 lattice coordinates must be integers')
    # Cast through uint64 so negative Python/NumPy integers become two's complement.
    x = (ix.astype(np.uint64) & np.uint64(UINT32_MAX)).astype(np.uint32)
    y = (iy.astype(np.uint64) & np.uint64(UINT32_MAX)).astype(np.uint32)
    with np.errstate(over='ignore'):
        h = np.bitwise_xor(np.bitwise_xor(x * np.uint32(0x1f123bb5),
                                         y * np.uint32(0x5f356495)), np.uint32(seed))
        h ^= h >> np.uint32(16)
        h = h * np.uint32(0x7feb352d)
        h ^= h >> np.uint32(15)
        h = h * np.uint32(0x846ca68b)
    h ^= h >> np.uint32(16)
    unit = (h >> np.uint32(8)).astype(np.float64) / 16777216.0
    return unit.astype(np.float32)[()]


def value_noise(x, y, seed=0):
    """Sample cubic value noise at floating-point lattice coordinates."""
    seed = validate_seed(seed)
    x = _float64_array(x, 'noise coordinates must be finite')
    y = _float64_array(y, 'noise coordinates must be finite')
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError('noise coordinates must be finite')
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    tx, ty = smoothstep(0, 1, x - x0), smoothstep(0, 1, y - y0)
    a = hash2(x0, y0, seed).astype(np.float64)
    b = hash2(x0 + 1, y0, seed).astype(np.float64)
    c = hash2(x0, y0 + 1, seed).astype(np.float64)
    d = hash2(x0 + 1, y0 + 1, seed).astype(np.float64)
    top = a + (b - a) * tx
    bottom = c + (d - c) * tx
    return (top + (bottom - top) * ty).astype(np.float32)


def fbm(x, y, seed=0, octaves=4, lacunarity=2, gain=0.5):
    """Evaluate normalized fBm with the frozen octave seed progression."""
    seed = validate_seed(seed)
    octaves = finite_integer(octaves, 'octaves', 1, 6)
    lacunarity = finite_number(lacunarity, 'lacunarity', 1.5, 3)
    gain = finite_number(gain, 'gain', 0.1, 0.9)
    x = _float64_array(x, 'noise coordinates must be finite')
    y = _float64_array(y, 'noise coordinates must be finite')
    try:
        x, y = np.broadcast_arrays(x, y)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError('noise coordinates must be finite') from exc
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError('noise coordinates must be finite')
    result = np.zeros(x.shape, dtype=np.float64)
    amplitude_sum = 0.0
    for octave in range(octaves):
        amplitude = gain ** octave
        frequency = lacunarity ** octave
        octave_seed = (seed + octave * 0x9e3779b9) & UINT32_MAX
        result += value_noise(x * frequency, y * frequency, octave_seed) * amplitude
        amplitude_sum += amplitude
    return (result / amplitude_sum).astype(np.float32)


def pixel_area_centers(shape):
    """Return float32 X,Y analytic area centers for an ``(H, W)`` shape."""
    if not isinstance(shape, (tuple, list)) or len(shape) != 2:
        raise ValueError('shape must be (height, width)')
    h = finite_integer(shape[0], 'height', 1)
    w = finite_integer(shape[1], 'width', 1)
    y, x = np.mgrid[:h, :w].astype(np.float32)
    return x + np.float32(0.5), y + np.float32(0.5)


def linear_srgb_to_oklab(rgb):
    """Convert linear sRGB to OKLab using the published frozen matrices."""
    values = _float64_array(rgb, 'OKLab conversion requires finite RGB values')
    if values.ndim < 1 or values.shape[-1] != 3 or not np.isfinite(values).all():
        raise ValueError('OKLab conversion requires finite RGB values')
    l = values @ np.array([0.4122214708, 0.5363325363, 0.0514459929])
    m = values @ np.array([0.2119034982, 0.6806995451, 0.1073969566])
    s = values @ np.array([0.0883024619, 0.2817188376, 0.6299787005])
    roots = np.cbrt(np.stack((l, m, s), axis=-1))
    result = np.stack((
        roots @ np.array([0.2104542553, 0.7936177850, -0.0040720468]),
        roots @ np.array([1.9779984951, -2.4285922050, 0.4505937099]),
        roots @ np.array([0.0259040371, 0.7827717662, -0.8086757660]),
    ), axis=-1)
    return result.astype(np.float32)


def oklab_to_linear_srgb(lab):
    """Convert OKLab to unclipped linear sRGB."""
    values = _float64_array(lab, 'OKLab conversion requires finite Lab values')
    if values.ndim < 1 or values.shape[-1] != 3 or not np.isfinite(values).all():
        raise ValueError('OKLab conversion requires finite Lab values')
    l = values @ np.array([1.0, 0.3963377774, 0.2158037573])
    m = values @ np.array([1.0, -0.1055613458, -0.0638541728])
    s = values @ np.array([1.0, -0.0894841775, -1.2914855480])
    cubes = np.stack((l, m, s), axis=-1) ** 3
    result = np.stack((
        cubes @ np.array([4.0767416621, -3.3077115913, 0.2309699292]),
        cubes @ np.array([-1.2684380046, 2.6097574011, -0.3413193965]),
        cubes @ np.array([-0.0041960863, -0.7034186147, 1.7076147010]),
    ), axis=-1)
    return result.astype(np.float32)


def oklab_to_oklch(lab):
    """Convert OKLab to OKLCh with hue in radians."""
    values = _float64_array(lab, 'OKLCh conversion requires finite Lab values')
    if values.ndim < 1 or values.shape[-1] != 3 or not np.isfinite(values).all():
        raise ValueError('OKLCh conversion requires finite Lab values')
    chroma = np.hypot(values[..., 1], values[..., 2])
    hue = np.arctan2(values[..., 2], values[..., 1]) % (2 * np.pi)
    return np.stack((values[..., 0], chroma, hue), axis=-1).astype(np.float32)


def oklch_to_oklab(lch):
    """Convert OKLCh (hue in radians) to OKLab."""
    values = _float64_array(lch, 'OKLab conversion requires finite LCh values')
    if values.ndim < 1 or values.shape[-1] != 3 or not np.isfinite(values).all():
        raise ValueError('OKLab conversion requires finite LCh values')
    return np.stack((values[..., 0], values[..., 1] * np.cos(values[..., 2]),
                     values[..., 1] * np.sin(values[..., 2])), axis=-1).astype(np.float32)


def gamut_map_oklab(lab, steps=10):
    """Reduce OKLab chroma at fixed L/hue with deterministic bisection.

    Lightness must already lie in [0,1]. Only numerical residue should be
    clipped after converting the returned Lab value back to linear sRGB.
    """
    values = _float64_array(lab, 'gamut mapping requires finite OKLab values with L in [0,1]')
    steps = finite_integer(steps, 'gamut bisection steps', 1, 32)
    if (values.ndim < 1 or values.shape[-1] != 3 or not np.isfinite(values).all() or
            np.any(values[..., 0] < 0) or np.any(values[..., 0] > 1)):
        raise ValueError('gamut mapping requires finite OKLab values with L in [0,1]')
    lightness = values[..., 0]
    chroma = np.hypot(values[..., 1], values[..., 2])
    unit = np.zeros((*values.shape[:-1], 2), dtype=np.float64)
    np.divide(values[..., 1:3], chroma[..., None], out=unit, where=chroma[..., None] > 0)
    low = np.zeros_like(chroma)
    high = chroma.copy()
    requested = values.copy()
    requested_rgb = oklab_to_linear_srgb(requested)
    inside = ((requested_rgb >= -1e-7) & (requested_rgb <= 1 + 1e-7)).all(axis=-1)
    for _ in range(steps):
        middle = (low + high) / 2
        candidate = np.stack((lightness, unit[..., 0] * middle,
                              unit[..., 1] * middle), axis=-1)
        rgb = oklab_to_linear_srgb(candidate)
        valid = ((rgb >= -1e-7) & (rgb <= 1 + 1e-7)).all(axis=-1)
        low = np.where(valid, middle, low)
        high = np.where(valid, high, middle)
    mapped_chroma = np.where(inside, chroma, low)
    return np.stack((lightness, unit[..., 0] * mapped_chroma,
                     unit[..., 1] * mapped_chroma), axis=-1).astype(np.float32)
