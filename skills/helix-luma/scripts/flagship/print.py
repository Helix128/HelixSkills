"""Version 1 duotone, ordered two-ink riso and clustered-dot halftone.

All colors are decoded from straight sRGB into linear sRGB. Raster coordinates
use integer pixel centers. These are deterministic local print appearances,
not measured press, ink, spectral or fluorescent-color simulations.
"""
from __future__ import annotations

import math

import numpy as np

from . import common

DUOTONE = 'flagship.print.duotone'
RISO = 'flagship.print.riso'
HALFTONE = 'flagship.print.halftone'
_RISO_SEEDS = (0x68bc21eb, 0x02e5be93)
_ROW_TILE = 128


def _required_color(op, name):
    if name not in op:
        raise ValueError(f'{name} is required')
    return common.parse_color(op[name], name)


def _restore_source(data, rgb):
    """Emit bounded straight float32 RGB while preserving source alpha/hidden RGB."""
    result = np.concatenate((np.clip(rgb, 0, 1), data[..., 3:4]), axis=-1).astype(np.float32)
    result[..., 3] = data[..., 3]
    result[data[..., 3] == 0] = data[data[..., 3] == 0]
    return result


def _sample_scalar64(source, x, y):
    """Bilinearly sample HxW scalar values with zero outside contributions.

    The four-neighbor order and integer-center weights match common.py's image
    sampler, but no RGB unpremultiplication or alpha conversion is performed.
    """
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    x0 = np.floor(x).astype(np.int64)
    y0 = np.floor(y).astype(np.int64)
    h, w = source.shape
    result = np.zeros(np.broadcast_shapes(x.shape, y.shape), dtype=np.float64)
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        xi = x0 + dx
        yi = y0 + dy
        valid = (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h)
        weight = (1 - np.abs(x - xi)) * (1 - np.abs(y - yi)) * valid
        result += source[np.clip(yi, 0, h - 1), np.clip(xi, 0, w - 1)] * weight
    return result


def _tone(data):
    """Return alpha-premultiplied Rec.709 darkness without using hidden RGB."""
    luminance = common.luminance(data[..., :3]).astype(np.float64)
    return data[..., 3].astype(np.float64) * (1 - luminance)


def _duotone_parameters(op):
    return {
        'dark': _required_color(op, 'dark_color').astype(np.float64),
        'light': _required_color(op, 'light_color').astype(np.float64),
        'gamma': common.finite_number(op.get('gamma', 1), 'gamma', .1, 10),
    }


def duotone(data, op, root):
    """Map clipped Rec.709 luminance through ``Y**gamma`` between two colors."""
    del root
    common.validate_rgba(data)
    parameters = _duotone_parameters(op)
    y = np.clip(common.luminance(data[..., :3]).astype(np.float64), 0, 1)
    t = np.power(y, parameters['gamma'])[..., None]
    rgb = (1 - t) * parameters['dark'] + t * parameters['light']
    return _restore_source(data, rgb)


def _offset(value, name):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f'{name} must be exactly two integers')
    return tuple(common.finite_integer(channel, f'{name}[{index}]', -16, 16)
                 for index, channel in enumerate(value))


def _riso_parameters(op):
    paper = common.parse_color(op.get('paper_color', '#f4eedd'), 'paper_color').astype(np.float64)
    if np.any(paper <= 0):
        raise ValueError('paper_color must have a positive divisor in every channel')
    values = op.get('inks')
    if not isinstance(values, list) or len(values) != 2:
        raise ValueError('inks must be a list containing exactly two objects')
    inks = []
    for index, value in enumerate(values):
        prefix = f'inks[{index}]'
        if not isinstance(value, dict) or 'color' not in value:
            raise ValueError(f'{prefix} must be an object with color')
        color = common.parse_color(value['color'], f'{prefix}.color').astype(np.float64)
        if not np.any(color > 0):
            raise ValueError(f'{prefix}.color must be nonzero sRGB')
        if np.any(color > paper):
            raise ValueError(f'{prefix}.color channels must not exceed paper_color')
        inks.append({
            'color': color,
            'opacity': common.finite_number(value.get('opacity', .85), f'{prefix}.opacity', 0, 1),
            'density': common.finite_number(value.get('density', 1), f'{prefix}.density', 0, 2),
            'offset': _offset(value.get('offset', [0, 0]), f'{prefix}.offset'),
            'gamma': common.finite_number(value.get('gamma', 1), f'{prefix}.gamma', .1, 10),
        })
    return {
        'paper': paper,
        'inks': inks,
        'seed': common.validate_seed(op.get('seed', 0)),
        'grain': common.finite_number(op.get('grain', .10), 'grain', 0, .5),
        'grain_scale': common.finite_number(op.get('grain_scale', 3), 'grain_scale', .5, 32),
    }


def _ink_coverage(tone, ink, seed, grain, grain_scale):
    """Return each ink's registered, clamped and optionally noisy coverage."""
    h, w = tone.shape
    darkness = np.power(np.clip(ink['density'] * tone, 0, 1), ink['gamma'])
    coverage = np.empty((h, w), dtype=np.float64)
    dx, dy = ink['offset']
    for top in range(0, h, _ROW_TILE):
        bottom = min(top + _ROW_TILE, h)
        yy, xx = np.mgrid[top:bottom, :w].astype(np.float64)
        sampled = _sample_scalar64(darkness, xx - dx, yy - dy)
        if grain:
            noise = 2 * common.value_noise(
                xx / grain_scale, yy / grain_scale, seed).astype(np.float64) - 1
            sampled = sampled + grain * noise
        coverage[top:bottom] = np.clip(sampled, 0, 1)
    return coverage


def riso(data, op, root):
    """Multiply two ordered ink transmittances over one positive paper color."""
    del root
    common.validate_rgba(data)
    parameters = _riso_parameters(op)
    h, w = data.shape[:2]
    tone = _tone(data)
    printed = np.broadcast_to(parameters['paper'], (h, w, 3)).copy()
    for index, ink in enumerate(parameters['inks']):
        coverage = _ink_coverage(
            tone, ink, parameters['seed'] ^ _RISO_SEEDS[index],
            parameters['grain'], parameters['grain_scale'])
        q = coverage * ink['opacity']
        transmittance = 1 - q[..., None] * (1 - ink['color'] / parameters['paper'])
        printed *= transmittance
    return _restore_source(data, printed)


def _halftone_parameters(op):
    cell_size = common.finite_integer(op.get('cell_size', 8), 'cell_size', 2, 64)
    angle = common.finite_number(op.get('angle', 15), 'angle', 0, 90)
    if angle >= 90:
        raise ValueError('invalid angle')
    shape = op.get('shape', 'circle')
    if not isinstance(shape, str) or shape not in ('circle', 'square'):
        raise ValueError('invalid shape')
    # Validate every scalar, enum and color before tone/coordinate allocation.
    return {
        'cell_size': cell_size,
        'angle': angle,
        'shape': shape,
        'ink': common.parse_color(op.get('ink_color', '#172b35'), 'ink_color').astype(np.float64),
        'paper': common.parse_color(op.get('paper_color', '#f4eedd'), 'paper_color').astype(np.float64),
        'dot_gain': common.finite_number(op.get('dot_gain', 1), 'dot_gain', .1, 10),
        'antialias': common.finite_number(op.get('antialias', 1), 'antialias', .25, 2),
    }


def halftone(data, op, root):
    """Sample tone at rotated cell centers and draw one antialiased SDF dot."""
    del root
    common.validate_rgba(data)
    parameters = _halftone_parameters(op)
    h, w = data.shape[:2]
    cell = parameters['cell_size']
    angle = math.radians(parameters['angle'])
    cosine, sine = math.cos(angle), math.sin(angle)
    tone = _tone(data)
    rgb = np.empty((h, w, 3), dtype=np.float64)
    for top in range(0, h, _ROW_TILE):
        bottom = min(top + _ROW_TILE, h)
        yy, xx = np.mgrid[top:bottom, :w].astype(np.float64)
        u = cosine * xx + sine * yy
        v = -sine * xx + cosine * yy
        i = np.floor(u / cell)
        j = np.floor(v / cell)
        center_u = (i + .5) * cell
        center_v = (j + .5) * cell
        qx = u - center_u
        qy = v - center_v
        cx = cosine * center_u - sine * center_v
        cy = sine * center_u + cosine * center_v
        darkness = _sample_scalar64(tone, cx, cy)
        # A cell whose center lies beyond the oriented source has no source tone.
        darkness[(cx < 0) | (cx > w - 1) | (cy < 0) | (cy > h - 1)] = 0
        darkness = np.power(np.clip(darkness, 0, 1), parameters['dot_gain'])
        if parameters['shape'] == 'circle':
            sdf = np.hypot(qx, qy) - (cell / 2) * np.sqrt(darkness)
        else:
            sdf = np.maximum(np.abs(qx), np.abs(qy)) - (cell / 2) * darkness
        coverage = np.clip(.5 - sdf / parameters['antialias'], 0, 1)[..., None]
        rgb[top:bottom] = ((1 - coverage) * parameters['paper'] +
                           coverage * parameters['ink'])
    return _restore_source(data, rgb)


OPERATIONS = {DUOTONE: duotone, RISO: riso, HALFTONE: halftone}
