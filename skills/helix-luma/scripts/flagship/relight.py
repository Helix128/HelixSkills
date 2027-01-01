"""Version 1 local 2D pools and relative matte normal-map shading."""
from __future__ import annotations

import math
import os
from pathlib import Path

import numpy as np

from . import common

POOL = 'flagship.relight.pool'
SURFACE = 'flagship.relight.surface'
DEFAULT_DIRECTION = [-0.5, -0.5, 0.7071]


def _vector(value, name, length, minimum=None, maximum=None):
    if not isinstance(value, (list, tuple)) or len(value) != length:
        raise ValueError(f'invalid {name}')
    return np.asarray([
        common.finite_number(component, name, minimum, maximum)
        for component in value
    ], dtype=np.float64)


def _light(op):
    color = common.parse_color(op.get('light_color', '#ffffff'), 'light_color')
    luminance = float(common.luminance(color))
    if not math.isfinite(luminance) or luminance <= 0:
        raise ValueError('light_color must have nonzero luminance')
    return color.astype(np.float64) / luminance


def _direction(value):
    direction = _vector(value, 'direction', 3)
    # Scaling first accepts every finite nonzero direction without overflow or
    # subnormal-length underflow during normalization.
    scale = float(np.max(np.abs(direction)))
    if scale == 0:
        raise ValueError('invalid direction')
    scaled = direction / scale
    return scaled / math.sqrt(float(scaled @ scaled))


def _pool_parameters(op, shape):
    height, width = shape
    center = _vector(op.get('center', [(width - 1) / 2, (height - 1) / 2]),
                     'center', 2)
    radii = _vector(op.get('radii', [width / 2, height / 2]),
                    'radii', 2, 0.01, 100000)
    return {
        'center': center,
        'radii': radii,
        'falloff': common.finite_number(op.get('falloff', 2), 'falloff', 0.01, 8),
        'ev': common.finite_number(op.get('ev', 1), 'ev', -4, 4),
        'color': _light(op),
        'color_strength': common.finite_number(
            op.get('color_strength', 0), 'color_strength', 0, 1),
    }


def _surface_parameters(op, shape):
    if 'normals' not in op:
        raise ValueError('invalid or missing normals')
    normals = op['normals']
    if not isinstance(normals, (str, os.PathLike)):
        raise ValueError('invalid normals')
    return {
        'normals': normals,
        'direction': _direction(op.get('direction', DEFAULT_DIRECTION)),
        'ambient': common.finite_number(op.get('ambient', 0.2), 'ambient', 0, 1),
        'diffuse': common.finite_number(op.get('diffuse', 0.8), 'diffuse', 0, 4),
        'ev': common.finite_number(op.get('ev', 0), 'ev', -4, 4),
        'color': _light(op),
        'color_strength': common.finite_number(
            op.get('color_strength', 0), 'color_strength', 0, 1),
        'size': (shape[1], shape[0]),
    }


def _normal_path(value, root):
    try:
        path = Path(value)
        if not path.is_absolute():
            path = Path(root) / path
    except (TypeError, ValueError, OSError) as exc:
        raise ValueError('invalid normals') from exc
    return path


def _preserve_alpha(source, rgb):
    result = np.concatenate((
        np.clip(rgb, 0, 1).astype(np.float32), source[..., 3:4]), axis=-1)
    result[source[..., 3] == 0] = source[source[..., 3] == 0]
    return result


def pool(data, op, root):
    """Apply a same-pixel elliptical 2D dodge/burn field; ``root`` is unused."""
    del root
    common.validate_rgba(data)
    parameters = _pool_parameters(op, data.shape[:2])
    strength = parameters['color_strength']
    if parameters['ev'] == 0 and strength == 0:
        return data.copy()

    height, width = data.shape[:2]
    cx, cy = parameters['center']
    rx, ry = parameters['radii']
    # Integer raster pixel centers: array[y, x] has coordinate (x, y), with
    # deliberately no analytic-field +0.5 conversion.
    with np.errstate(over='ignore', invalid='ignore'):
        x = (np.arange(width, dtype=np.float64) - cx) / rx
        y = (np.arange(height, dtype=np.float64) - cy) / ry
        radius_squared = y[:, None] ** 2 + x[None, :] ** 2
        weight = np.maximum(0, 1 - radius_squared) ** parameters['falloff']
    weighted_strength = strength * weight
    tint = ((1 - weighted_strength[..., None]) +
            weighted_strength[..., None] * parameters['color'])
    exposure = np.exp2(parameters['ev'] * weight)
    rgb = (data[..., :3].astype(np.float64) * exposure[..., None] * tint)
    return _preserve_alpha(data, rgb)


def _shade(data, normals, parameters):
    """Shade decoded normals; private separability also supports tiny references."""
    if (not isinstance(normals, np.ndarray) or normals.shape != data.shape[:2] + (3,) or
            normals.dtype.kind not in ('i', 'u', 'f') or not np.isfinite(normals).all()):
        raise ValueError('invalid decoded normals')
    vectors = normals.astype(np.float64)
    lengths = np.sqrt(np.sum(vectors * vectors, axis=-1))
    if np.any(lengths < 1e-6):
        raise ValueError('normal vectors must have length at least 1e-6')
    vectors = vectors / lengths[..., None]

    ambient = parameters['ambient']
    diffuse = parameters['diffuse']
    nz = np.maximum(0, vectors[..., 2])
    d0 = ambient + diffuse * nz
    if np.any(d0 < 1e-6):
        raise ValueError('surface reference illumination denominator is zero')
    direction = parameters['direction']
    if (parameters['ev'] == 0 and parameters['color_strength'] == 0 and
            np.array_equal(direction, np.array([0.0, 0.0, 1.0]))):
        return data.copy()

    d1 = ambient + diffuse * np.maximum(0, vectors @ direction)
    gain = d1 / d0
    tint = (1 - parameters['color_strength']) + parameters['color_strength'] * parameters['color']
    rgb = (data[..., :3].astype(np.float64) * gain[..., None] *
           (2 ** parameters['ev']) * tint)
    return _preserve_alpha(data, rgb)


def surface(data, op, root):
    """Apply relative matte shading from aligned, untagged raw RGB normals."""
    common.validate_rgba(data)
    parameters = _surface_parameters(op, data.shape[:2])
    path = _normal_path(parameters['normals'], root)
    normals = common.load_data_png(path, parameters['size'], 'normal')
    return _shade(data, normals, parameters)


OPERATIONS = {POOL: pool, SURFACE: surface}
