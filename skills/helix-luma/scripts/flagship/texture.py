"""Version 1 seeded linear-light grain and authored paper/material texture."""
from __future__ import annotations

import math

import numpy as np

from . import common

GRAIN = 'flagship.texture.grain'
PAPER = 'flagship.texture.paper'


def _grain_parameters(op):
    """Validate every grain control before allocating a random field."""
    return {
        'amount': common.finite_number(op.get('amount', .06), 'amount', 0, .5),
        'sigma': common.finite_number(op.get('sigma', .65), 'sigma', 0, 8),
        'chroma': common.finite_number(op.get('chroma', 0), 'chroma', 0, 1),
        'highlight_protection': common.finite_number(
            op.get('highlight_protection', .5), 'highlight_protection', 0, 1),
        'seed': common.validate_seed(op.get('seed', 0)),
    }


def _paper_parameters(op):
    """Validate every paper control before constructing analytic coordinates."""
    return {
        'scale': common.finite_number(op.get('scale', 18), 'scale', 1, 256),
        'octaves': common.finite_integer(op.get('octaves', 4), 'octaves', 1, 6),
        'lacunarity': common.finite_number(op.get('lacunarity', 2), 'lacunarity', 1.5, 3),
        'gain': common.finite_number(op.get('gain', .5), 'gain', .1, .9),
        'fiber': common.finite_number(op.get('fiber', .35), 'fiber', 0, 1),
        'fiber_length': common.finite_number(op.get('fiber_length', 48), 'fiber_length', 2, 256),
        'fiber_width': common.finite_number(op.get('fiber_width', 1.5), 'fiber_width', .5, 32),
        'strength': common.finite_number(op.get('strength', .12), 'strength', 0, 1),
        'relief': common.finite_number(op.get('relief', .15), 'relief', 0, 1),
        'seed': common.validate_seed(op.get('seed', 0)),
    }


def _normal_draw(rng, shape):
    """Take one complete ordered float64 draw, then convert once to float32."""
    return rng.standard_normal(shape, dtype=np.float64).astype(np.float32)


def _filter_axis64(values, kernel, axis):
    """Convolve one axis with zero padding, accumulating in float64."""
    radius = len(kernel) // 2
    size = values.shape[axis]
    result = np.zeros(values.shape, dtype=np.float64)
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


def _filtered_extended_channel(rng, shape, sigma, kernel, radius):
    """Draw/filter one extended channel without normalizing image edges."""
    field = _normal_draw(rng, shape)
    if sigma == 0:
        return field
    # Each normalized Gaussian axis is divided by its own L2 norm. Extension
    # by ceil(3*sigma) supplies true random neighbors instead of clipped input
    # borders; only after both filters do callers crop the original boundary.
    norm = math.sqrt(float(np.sum(kernel * kernel)))
    field = _filter_axis64(field, kernel, 1) / norm
    field = _filter_axis64(field, kernel, 0) / norm
    return field[radius:-radius, radius:-radius]


def _grain_noise(shape, sigma, chroma, seed):
    """Return compensated R/G/B noise or one shared monochrome HxW field.

    Draw order is always complete extended R, then G, then B. Only one extended
    channel exists at a time. Chroma zero never retains a three-channel array.
    """
    height, width = shape
    radius = int(math.ceil(3 * sigma))
    extended_shape = (height + 2 * radius, width + 2 * radius)
    kernel = common.gaussian_kernel(sigma) if sigma > 0 else None
    rng = np.random.Generator(np.random.PCG64(seed))
    channels = np.empty((height, width, 3), dtype=np.float32) if chroma > 0 else None
    mono = np.zeros((height, width), dtype=np.float64)
    for channel in range(3):
        field = _filtered_extended_channel(
            rng, extended_shape, sigma, kernel, radius)
        # Sigma zero deliberately retains these independent per-pixel standard
        # normals; it is not an identity fast path.
        mono += np.asarray(field, dtype=np.float64)
        if channels is not None:
            channels[..., channel] = field
    mono /= 3.0
    compensation = 1.0 / math.sqrt(1.0 / 3.0 + 2.0 / 3.0 * chroma * chroma)
    if channels is None:
        return (mono * compensation).astype(np.float32)
    mixed = (1.0 - chroma) * mono[..., None] + chroma * channels.astype(np.float64)
    return (mixed * compensation).astype(np.float32)


def grain(data, op, root):
    """Add deterministic, highlight-protected Gaussian noise in linear RGB."""
    del root
    common.validate_rgba(data)
    parameters = _grain_parameters(op)
    if parameters['amount'] == 0:
        return data.copy()
    noise = _grain_noise(data.shape[:2], parameters['sigma'],
                         parameters['chroma'], parameters['seed'])
    if noise.ndim == 2:
        noise = noise[..., None]
    luminance = common.luminance(data[..., :3])
    protection = 1 - parameters['highlight_protection'] * common.smoothstep(
        .5, 1, luminance)
    delta = (parameters['amount'] * protection[..., None].astype(np.float64) *
             noise.astype(np.float64))
    rgb = np.clip(data[..., :3].astype(np.float64) + delta, 0, 1)
    result = np.concatenate((rgb, data[..., 3:4]), axis=-1).astype(np.float32)
    result[..., 3] = data[..., 3]
    result[data[..., 3] == 0] = data[data[..., 3] == 0]
    return result


def _paper_height(shape, parameters):
    """Evaluate the authored zero-centered fBm/fiber height field."""
    x, y = common.pixel_area_centers(shape)
    base = 2 * common.fbm(
        x / parameters['scale'], y / parameters['scale'], parameters['seed'],
        parameters['octaves'], parameters['lacunarity'], parameters['gain']) - 1
    fiber = 2 * common.value_noise(
        x / parameters['fiber_length'], y / parameters['fiber_width'],
        parameters['seed'] ^ 0xa53a9e71) - 1
    blend = parameters['fiber']
    return ((1 - blend) * base + blend * fiber).astype(np.float32)


def _central_relief(height):
    """Return clipped relief from replicate-boundary one-pixel differences."""
    padded = np.pad(height.astype(np.float64), ((1, 1), (1, 1)), mode='edge')
    dx = (padded[1:-1, 2:] - padded[1:-1, :-2]) / 2.0
    dy = (padded[2:, 1:-1] - padded[:-2, 1:-1]) / 2.0
    # This is the directional numerator for fixed normalized L=(-.4,-.6,.7).
    # The common normal component does not alter this v1 slope formulation.
    return np.clip(-.4 * dx - .6 * dy, -1, 1).astype(np.float32)


def paper(data, op, root):
    """Multiply existing linear RGB by authored height and low-relief light."""
    del root
    common.validate_rgba(data)
    parameters = _paper_parameters(op)
    if parameters['strength'] == 0 and parameters['relief'] == 0:
        return data.copy()
    height = _paper_height(data.shape[:2], parameters)
    multiplier = 1 + parameters['strength'] * height.astype(np.float64)
    if parameters['relief']:
        multiplier = multiplier + parameters['relief'] * _central_relief(height).astype(np.float64)
    multiplier = np.maximum(0, multiplier)
    rgb = np.clip(data[..., :3].astype(np.float64) * multiplier[..., None], 0, 1)
    result = np.concatenate((rgb, data[..., 3:4]), axis=-1).astype(np.float32)
    result[..., 3] = data[..., 3]
    result[data[..., 3] == 0] = data[data[..., 3] == 0]
    return result


OPERATIONS = {GRAIN: grain, PAPER: paper}
