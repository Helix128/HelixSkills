"""Version 1 disc-lens and raw-depth screen-space bokeh.

Both operations gather at integer-center raster coordinates in premultiplied
linear RGBA.  ``common.sample_premultiplied`` establishes the sampling
convention but returns straight float32 for a single tap; the private sampler
below keeps the same four-neighbor rule while retaining premultiplied float64
values for the required multi-tap accumulation.  No shared API is changed.

The default sampled path preserves the canonical golden-angle algorithm.
``aperture="quadratic"`` explicitly selects the approved finite radial
filter, or its center-normalized weights for depth. Neither route is a Gaussian
blur, measured lens PSF, or physically correct occlusion simulation.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from . import aperture, common

LENS = 'flagship.bokeh.lens'
DEPTH = 'flagship.bokeh.depth'
_ROW_TILE = 64


def _aperture(samples, rotation):
    """Return the center followed by each deterministic opposite offset pair."""
    offsets = [(0.0, 0.0)]
    base = math.radians(rotation)
    golden_angle = math.pi * (3 - math.sqrt(5))
    for index in range(samples):
        rho = math.sqrt((index + .5) / samples)
        theta = base + index * golden_angle
        dx, dy = rho * math.cos(theta), rho * math.sin(theta)
        offsets.extend(((dx, dy), (-dx, -dy)))
    return tuple(offsets)


def _aperture_mode(op):
    """Select compatibility sampling or the approved smooth finite aperture."""
    value = op.get('aperture', 'sampled')
    if not isinstance(value, str) or value not in ('sampled', 'quadratic'):
        raise ValueError('invalid aperture')
    return value


def _lens_parameters(op):
    return {
        'radius': common.finite_number(op.get('radius', 8), 'radius', 0, 32),
        'samples': common.finite_integer(op.get('samples', 24), 'samples', 4, 64),
        'rotation': common.finite_number(op.get('rotation', 0), 'rotation', -360, 360),
        'aperture': _aperture_mode(op),
    }


def _depth_parameters(op):
    return {
        'focus': common.finite_number(op.get('focus', .75), 'focus', 0, 1),
        'depth_scale': common.finite_number(op.get('depth_scale', .35), 'depth_scale', .001, 1),
        'max_radius': common.finite_number(op.get('max_radius', 12), 'max_radius', 0, 32),
        'samples': common.finite_integer(op.get('samples', 24), 'samples', 4, 64),
        'rotation': common.finite_number(op.get('rotation', 0), 'rotation', -360, 360),
        'depth_tolerance': common.finite_number(
            op.get('depth_tolerance', .025), 'depth_tolerance', .001, 1),
        'aperture': _aperture_mode(op),
    }


def _premultiplied64(data):
    source = data.astype(np.float64)
    source[..., :3] *= source[..., 3:4]
    return source


def _sample_premul64(source, x, y):
    """Gather premultiplied RGBA with common.py's exact bilinear convention."""
    h, w = source.shape[:2]
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    result = np.zeros((*np.broadcast_shapes(x.shape, y.shape), 4), dtype=np.float64)
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        xi, yi = x0 + dx, y0 + dy
        valid = (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h)
        weight = (1 - np.abs(x - xi)) * (1 - np.abs(y - yi)) * valid
        result += source[np.clip(yi, 0, h - 1), np.clip(xi, 0, w - 1)] * weight[..., None]
    return result


def _sample_integer_premul64(source, x, y):
    """Gather integer-centered cell samples with transparent outside RGBA."""
    h, w = source.shape[:2]
    valid = (x >= 0) & (x < w) & (y >= 0) & (y < h)
    return (source[np.clip(y, 0, h - 1), np.clip(x, 0, w - 1)] *
            valid[..., None])


def _straight32(rgb_sum, alpha_sum, denominator):
    """Normalize premultiplied float64 sums, unpremultiply, clip and emit float32."""
    denominator = np.asarray(denominator, dtype=np.float64)
    alpha = alpha_sum / denominator
    premul = rgb_sum / denominator[..., None]
    rgb = np.zeros_like(premul)
    np.divide(premul, alpha[..., None], out=rgb, where=alpha[..., None] > 0)
    rgb[alpha == 0] = 0
    return np.concatenate((np.clip(rgb, 0, 1), np.clip(alpha[..., None], 0, 1)), axis=-1).astype(np.float32)


def _tile_grid(width, top, bottom):
    yy, xx = np.mgrid[top:bottom, :width].astype(np.float64)
    return xx, yy


def lens(data, op, root):
    """Convolve with a sampled or approved quadratic circular aperture.

    Work is O(H*W*(2*samples+1)) for sampled compatibility or O(H*W*T) with
    T <= 4225 for finite quadratic cells. Outside weights remain global and
    transparent, including at alpha boundaries.
    """
    del root
    common.validate_rgba(data)
    parameters = _lens_parameters(op)
    radius = parameters['radius']
    if radius == 0:
        return data.copy()
    if parameters['aperture'] == 'quadratic':
        return aperture.filter_aperture(data, radius)
    source = _premultiplied64(data)
    h, w = data.shape[:2]
    result = np.empty_like(data)
    offsets = _aperture(parameters['samples'], parameters['rotation'])
    denominator = float(len(offsets))
    for top in range(0, h, _ROW_TILE):
        bottom = min(top + _ROW_TILE, h)
        xx, yy = _tile_grid(w, top, bottom)
        rgb_sum = np.zeros((*xx.shape, 3), dtype=np.float64)
        alpha_sum = np.zeros(xx.shape, dtype=np.float64)
        for dx, dy in offsets:
            sampled = _sample_premul64(source, xx - radius * dx, yy - radius * dy)
            rgb_sum += sampled[..., :3]
            alpha_sum += sampled[..., 3]
        result[top:bottom] = _straight32(rgb_sum, alpha_sum, denominator)
    return result


def _depth_map(op, root, width, height):
    value = op.get('depth')
    if not isinstance(value, str) or not value:
        raise ValueError('depth must be a nonempty relative PNG path')
    try:
        relative = Path(value)
        if relative.is_absolute():
            raise ValueError('depth must be a nonempty relative PNG path')
        path = Path(root) / relative
    except (TypeError, ValueError, OSError) as exc:
        raise ValueError('depth must be a nonempty relative PNG path') from exc
    raw = common.load_data_png(path, (width, height), 'depth')
    # Recover the authored codes before float32 division can affect focal
    # equality. Code 140 is compared to Python focus=140/255 exactly in
    # float64; there is deliberately no approximate-focus epsilon.
    codes = np.rint(raw.astype(np.float64) * 255).astype(np.uint8)
    return codes.astype(np.float64) / 255.0


def _depth_taps(parameters, max_radius):
    """Return sample offsets and their fixed aperture weights.

    Sampled mode is the unchanged golden-angle compatibility path. Quadratic
    mode uses approved area-cell centers and scales the normalized kernel by
    its center, preserving relative continuous weights while keeping the
    required depth center geometry weight exactly one.
    """
    if parameters['aperture'] == 'sampled':
        return [(max_radius * dx, max_radius * dy, 1.0)
                for dx, dy in _aperture(parameters['samples'], parameters['rotation'])[1:]]
    kernel = aperture.aperture_kernel(max_radius)
    extent = kernel.shape[0] // 2
    center_weight = kernel[extent, extent]
    taps = []
    for row, dy in enumerate(range(-extent, extent + 1)):
        for column, dx in enumerate(range(-extent, extent + 1)):
            if dx == dy == 0:
                continue
            weight = kernel[row, column] / center_weight
            if weight > 0:
                taps.append((float(dx), float(dy), float(weight)))
    return taps


def depth(data, op, root):
    """Apply normalized depth-conditioned scatter-as-gather bokeh.

    Depth is sampled with nearest ``floor(coordinate+0.5)`` and clamped at the
    map boundary; RGBA outside remains transparent.  The method cannot recover
    occluded content or model a physical lens, disocclusion or transparent
    optics, and one-pixel depth discontinuities may retain screen-space spill.
    """
    common.validate_rgba(data)
    parameters = _depth_parameters(op)
    h, w = data.shape[:2]
    # Loading and validating the authored map is required even for an identity
    # radius: an identity operation must not make a malformed auxiliary valid.
    z = _depth_map(op, root, w, h)
    max_radius = parameters['max_radius']
    if max_radius == 0:
        return data.copy()

    focus = parameters['focus']
    scale = parameters['depth_scale']
    tolerance = parameters['depth_tolerance']
    output_radius = max_radius * np.clip(np.abs(z - focus) / scale, 0, 1)
    source = _premultiplied64(data)
    result = np.empty_like(data)
    offsets = _depth_taps(parameters, max_radius)
    quadratic = parameters['aperture'] == 'quadratic'
    for top in range(0, h, _ROW_TILE):
        bottom = min(top + _ROW_TILE, h)
        r_o = output_radius[top:bottom]
        if np.all(r_o == 0):
            result[top:bottom] = data[top:bottom]
            continue
        xx, yy = _tile_grid(w, top, bottom)
        rgb_sum = source[top:bottom, :, :3].copy()
        alpha_sum = source[top:bottom, :, 3].copy()
        denominator = np.ones(xx.shape, dtype=np.float64)
        z_o = z[top:bottom]
        sharp_output = r_o < 1
        for dx, dy, aperture_weight in offsets:
            sample_x = xx - dx
            sample_y = yy - dy
            if quadratic:
                nearest_x = sample_x.astype(np.int64)
                nearest_y = sample_y.astype(np.int64)
                sampled = _sample_integer_premul64(source, nearest_x, nearest_y)
                nearest_x = np.clip(nearest_x, 0, w - 1)
                nearest_y = np.clip(nearest_y, 0, h - 1)
            else:
                sampled = _sample_premul64(source, sample_x, sample_y)
                nearest_x = np.clip(np.floor(sample_x + .5).astype(np.int64), 0, w - 1)
                nearest_y = np.clip(np.floor(sample_y + .5).astype(np.int64), 0, h - 1)
            z_s = z[nearest_y, nearest_x]
            source_radius = max_radius * np.clip(np.abs(z_s - focus) / scale, 0, 1)
            distance = math.hypot(dx, dy)
            weight = aperture_weight * common.smoothstep(-.75, .75, source_radius - distance)
            if np.any(sharp_output):
                depth_guard = 1 - common.smoothstep(
                    tolerance, 2 * tolerance, np.abs(z_s - z_o))
                weight *= np.where(sharp_output, depth_guard, 1)
            rgb_sum += sampled[..., :3] * weight[..., None]
            alpha_sum += sampled[..., 3] * weight
            # This includes nonzero geometric weights whose RGBA was outside.
            denominator += weight
        changed = _straight32(rgb_sum, alpha_sum, denominator)
        # The focal plane is source-center identity, including hidden RGB and
        # alpha, rather than a round trip through premultiplication.
        identity = r_o == 0
        changed[identity] = data[top:bottom][identity]
        result[top:bottom] = changed
    return result


OPERATIONS = {LENS: lens, DEPTH: depth}
