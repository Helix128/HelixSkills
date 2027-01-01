"""Version 1 structure-preserving local artistic stylization.

The operation combines complete-iteration OKLab bilateral smoothing, soft
lightness-only quantization and contours measured from the original visible
linear-sRGB source. It is neither a neural style transfer nor a promise of
photographic or structural identity.
"""
from __future__ import annotations

import numpy as np

from . import common

PAINT = 'flagship.stylize.paint'

# Only two complete OKLab images are retained. Neighborhood temporaries are
# limited to this many output rows, independently of radius or iteration count.
_ROW_TILE = 16


def _parameters(op):
    """Validate every numeric field before allocating image-sized work arrays."""
    return {
        'radius': common.finite_integer(op.get('radius', 2), 'radius', 0, 6),
        'spatial_sigma': common.finite_number(
            op.get('spatial_sigma', 1.4), 'spatial_sigma', .1, 6),
        'range_sigma': common.finite_number(
            op.get('range_sigma', .08), 'range_sigma', .005, .5),
        'iterations': common.finite_integer(op.get('iterations', 2), 'iterations', 1, 4),
        'levels': common.finite_integer(op.get('levels', 6), 'levels', 2, 64),
        'quantize': common.finite_number(op.get('quantize', .75), 'quantize', 0, 1),
        'edge_amount': common.finite_number(op.get('edge_amount', .35), 'edge_amount', 0, 1),
        'edge_threshold': common.finite_number(
            op.get('edge_threshold', .08), 'edge_threshold', 0, 1),
        'edge_softness': common.finite_number(
            op.get('edge_softness', .06), 'edge_softness', .001, .5),
    }


def _reflect_indices(indices, size):
    """Reflect integer indexes without repeating the outermost source sample.

    For a four-sample axis, the extension is ``2,1 | 0,1,2,3 | 2,1``.
    A singleton axis always maps to its sole valid sample.
    """
    if size == 1:
        return np.zeros_like(indices, dtype=np.int64)
    period = 2 * size - 2
    folded = np.asarray(indices, dtype=np.int64) % period
    return np.where(folded < size, folded, period - folded)


def _bilateral(lab, alpha, parameters):
    """Smooth OKLab from complete previous iterations, in deterministic order.

    ``lab`` is the current complete OKLab source and ``alpha`` remains the
    original coverage throughout. Fully transparent neighbors receive exactly
    zero weight and are explicitly zeroed before accumulation. A visible
    center always has nonzero weight; an invisible center is restored by the
    public operation and is allowed to have a zero denominator.
    """
    previous = np.asarray(lab, dtype=np.float32).copy()
    radius = parameters['radius']
    if radius == 0:
        return previous

    h, w = alpha.shape
    next_lab = np.empty_like(previous)
    spatial_sigma = parameters['spatial_sigma']
    range_sigma = parameters['range_sigma']
    spatial_denominator = 2 * spatial_sigma * spatial_sigma
    range_denominator = 2 * range_sigma * range_sigma
    base_x = np.arange(w, dtype=np.int64)

    for _ in range(parameters['iterations']):
        for top in range(0, h, _ROW_TILE):
            bottom = min(top + _ROW_TILE, h)
            center = previous[top:bottom].astype(np.float64)
            weighted_sum = np.zeros((bottom - top, w, 3), dtype=np.float64)
            weight_sum = np.zeros((bottom - top, w), dtype=np.float64)
            for dy in range(-radius, radius + 1):
                ys = _reflect_indices(np.arange(top, bottom, dtype=np.int64) + dy, h)
                for dx in range(-radius, radius + 1):
                    xs = _reflect_indices(base_x + dx, w)
                    neighbor = previous[ys[:, None], xs[None, :]].astype(np.float64)
                    neighbor_alpha = alpha[ys[:, None], xs[None, :]].astype(np.float64)
                    visible = neighbor_alpha > 0
                    delta = neighbor - center
                    distance2 = np.sum(delta * delta, axis=-1)
                    exponent = (-(dx * dx + dy * dy) / spatial_denominator -
                                distance2 / range_denominator)
                    weight = np.exp(exponent) * neighbor_alpha
                    weight[~visible] = 0
                    # Do not let reflected hidden RGB enter even a zero-weight
                    # accumulation expression; visible samples alone contribute.
                    visible_lab = np.where(visible[..., None], neighbor, 0)
                    weighted_sum += visible_lab * weight[..., None]
                    weight_sum += weight
            tile = np.zeros_like(weighted_sum)
            np.divide(weighted_sum, weight_sum[..., None], out=tile,
                      where=weight_sum[..., None] > 0)
            next_lab[top:bottom] = tile.astype(np.float32)
        previous, next_lab = next_lab, previous
    return previous


def _quantize_lightness(lab, levels, amount):
    """Blend OKLab L toward its nearest level while retaining a and b exactly."""
    result = np.asarray(lab, dtype=np.float32).copy()
    lightness = result[..., 0].astype(np.float64)
    quantized = np.rint(lightness * (levels - 1)) / (levels - 1)
    result[..., 0] = ((1 - amount) * lightness + amount * quantized).astype(np.float32)
    return result


def _sobel_magnitude(data):
    """Return original-visible Rec.709 Sobel magnitude, with responses divided by 8.

    Reflection avoids inventing a frame around the canvas. Transparent RGB is
    replaced by zero before luminance and can never create or reinforce a
    hidden-color contour. Kernel signs follow the conventional right/down
    derivatives; only the magnitude is consumed by the operation.
    """
    visible = data[..., 3] > 0
    visible_rgb = np.where(visible[..., None], data[..., :3], 0)
    luminance = common.luminance(visible_rgb).astype(np.float64)
    h, w = luminance.shape
    gx = np.zeros((h, w), dtype=np.float64)
    gy = np.zeros((h, w), dtype=np.float64)
    base_x = np.arange(w, dtype=np.int64)
    kernel_x = ((-1, 0, 1), (-2, 0, 2), (-1, 0, 1))
    kernel_y = ((-1, -2, -1), (0, 0, 0), (1, 2, 1))
    for dy in (-1, 0, 1):
        ys = _reflect_indices(np.arange(h, dtype=np.int64) + dy, h)
        for dx in (-1, 0, 1):
            weight_x = kernel_x[dy + 1][dx + 1]
            weight_y = kernel_y[dy + 1][dx + 1]
            if weight_x == 0 and weight_y == 0:
                continue
            xs = _reflect_indices(base_x + dx, w)
            sample = luminance[ys[:, None], xs[None, :]]
            if weight_x:
                gx += sample * (weight_x / 8)
            if weight_y:
                gy += sample * (weight_y / 8)
    return np.hypot(gx, gy)


def _gamut_map(lab):
    """Use T401's frozen ten-step, fixed-lightness/hue chroma reduction."""
    values = np.asarray(lab, dtype=np.float32).copy()
    # Valid SDR input already satisfies this. Clipping numerical conversion
    # residue also keeps the frozen helper's documented precondition explicit.
    values[..., 0] = np.clip(values[..., 0], 0, 1)
    return common.gamut_map_oklab(values, steps=10)


def _lab_to_rgb(lab):
    return np.clip(common.oklab_to_linear_srgb(_gamut_map(lab)), 0, 1)


def paint(data, op, root):
    """Apply deterministic local bilateral/tonal/contour stylization."""
    del root
    common.validate_rgba(data)
    parameters = _parameters(op)
    if (parameters['radius'] == 0 and parameters['quantize'] == 0 and
            parameters['edge_amount'] == 0):
        # The sole pre-OKLab fast path: explicit values equal to these controls
        # take exactly the same route and never inspect or mutate source RGB.
        return data.copy()

    lab = common.linear_srgb_to_oklab(data[..., :3])
    smoothed = _bilateral(lab, data[..., 3], parameters)
    quantized = _quantize_lightness(smoothed, parameters['levels'], parameters['quantize'])
    edge_magnitude = (_sobel_magnitude(data) if parameters['edge_amount'] > 0 else None)
    result = data.copy()

    for top in range(0, data.shape[0], _ROW_TILE):
        bottom = min(top + _ROW_TILE, data.shape[0])
        rgb = _lab_to_rgb(quantized[top:bottom]).astype(np.float64)
        if edge_magnitude is not None:
            edge = common.smoothstep(
                parameters['edge_threshold'],
                parameters['edge_threshold'] + parameters['edge_softness'],
                edge_magnitude[top:bottom])
            rgb *= (1 - parameters['edge_amount'] * edge)[..., None]
        # Multiplying linear RGB can move a color out of gamut. Convert back to
        # OKLab and apply the same frozen chroma mapper before final SDR clip.
        rgb = _lab_to_rgb(common.linear_srgb_to_oklab(rgb))
        result[top:bottom, :, :3] = rgb.astype(np.float32)

    result[..., 3] = data[..., 3]
    result[data[..., 3] == 0] = data[data[..., 3] == 0]
    return result


OPERATIONS = {PAINT: paint}
