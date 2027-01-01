"""Deterministic finite-support aperture filtering in linear RGBA.

This module is a pure numerical helper.  It is deliberately not connected to
an operation registry or the canonical version 1 bokeh recipe; that sampled
recipe remains a compatibility path for its consumer.

Raster samples have integer centers and y grows downward.  Kernel pixel
(dx, dy) represents the unit square [dx-.5, dx+.5] x [dy-.5, dy+.5].
Outside-image contributions are transparent black with their global kernel
weight retained, so coverage can decrease at boundaries.  No compositor mask
is interpreted here.
"""
from __future__ import annotations

import math

import numpy as np

from . import common

MAX_APERTURE_RADIUS = 32.0
_QUADRATURE_ORDER = 48
_ROW_TILE = 64

__all__ = ["MAX_APERTURE_RADIUS", "aperture_kernel", "filter_aperture"]


def aperture_kernel(radius):
    """Return normalized float64 quadratic-aperture weights for ``radius``.

    For radius R > 0, the continuous radial density is
    ``max(1 - (x*x + y*y)/(R*R), 0)``.  48-point Gauss-Legendre quadrature
    on each axis estimates its integral over every intersecting integer-
    centered unit pixel cell.  The complete kernel is normalized exactly once.

    Radius zero is an exact 1x1 identity kernel.  If R is too small for any
    fixed quadrature point to fall inside its support, the result is also a
    1x1 kernel: sub-quadrature coverage cannot be reconstructed on this raster.
    This fallback is deterministic and does not claim subpixel accuracy.
    """
    radius = common.finite_number(
        radius, "aperture radius", 0, MAX_APERTURE_RADIUS)
    if radius == 0:
        return np.ones((1, 1), dtype=np.float64)

    extent = int(math.ceil(radius))
    nodes, quadrature_weights = np.polynomial.legendre.leggauss(
        _QUADRATURE_ORDER)
    # The nearest tensor-product node to (0,0) is on the inner diagonal.
    # Avoid both hopeless cell loops and overflow in coordinate division for
    # subnormal positive radii. The total==0 check below remains defensive.
    closest_diagonal = abs(nodes[_QUADRATURE_ORDER // 2 - 1]) / math.sqrt(2)
    if radius <= closest_diagonal:
        return np.ones((1, 1), dtype=np.float64)
    nodes = nodes * 0.5
    weights = np.zeros((2 * extent + 1, 2 * extent + 1),
                       dtype=np.float64)
    for row, dy in enumerate(range(-extent, extent + 1)):
        y_squared = ((dy + nodes) / radius) ** 2
        for column, dx in enumerate(range(-extent, extent + 1)):
            x_squared = ((dx + nodes) / radius) ** 2
            density = np.maximum(
                1.0 - x_squared[:, None] - y_squared[None, :], 0.0)
            # Mapping [-1, 1]^2 to a unit pixel cell adds a Jacobian of 1/4.
            weights[row, column] = (
                quadrature_weights @ density @ quadrature_weights) * 0.25

    total = math.fsum(weights.ravel())
    if total == 0:
        return np.ones((1, 1), dtype=np.float64)
    weights /= total
    return weights


def _gather_tile(source, kernel, width, top, bottom):
    """Convolve premultiplied float64 source with transparent-zero padding."""
    height = source.shape[0]
    tile_height = bottom - top
    radius_y, radius_x = kernel.shape[0] // 2, kernel.shape[1] // 2
    padded = np.zeros((tile_height + 2 * radius_y,
                       width + 2 * radius_x, 4), dtype=np.float64)
    copy_top = max(0, top - radius_y)
    copy_bottom = min(height, bottom + radius_y)
    pad_top = copy_top - (top - radius_y)
    padded[pad_top:pad_top + copy_bottom - copy_top,
           radius_x:radius_x + width] = source[copy_top:copy_bottom]

    result = np.zeros((tile_height, width, 4), dtype=np.float64)
    for row, dy in enumerate(range(-radius_y, radius_y + 1)):
        y_start = radius_y - dy
        for column, dx in enumerate(range(-radius_x, radius_x + 1)):
            weight = kernel[row, column]
            if weight == 0:
                continue
            x_start = radius_x - dx
            result += weight * padded[
                y_start:y_start + tile_height, x_start:x_start + width]
    return result


def filter_aperture(data, radius):
    """Filter straight finite float32 linear RGBA and return the same shape.

    RGB and alpha are accumulated in premultiplied float64 using the fixed
    global kernel sum.  Straight RGB is restored only where output alpha is
    positive; fully transparent output has zero RGB.  The input is never
    mutated, and radius zero returns an independent bit-exact copy.

    This is an image-space radial filter, not a measured camera PSF, an
    alias-free reconstruction, or an occlusion-aware depth-of-field model.
    Protected pixels remain the compositor's responsibility.
    """
    common.validate_rgba(data)
    radius = common.finite_number(
        radius, "aperture radius", 0, MAX_APERTURE_RADIUS)
    if radius == 0:
        return data.copy()

    kernel = aperture_kernel(radius)
    source = data.astype(np.float64)
    source[..., :3] *= source[..., 3:4]
    height, width = data.shape[:2]
    result = np.empty(data.shape, dtype=np.float32)
    for top in range(0, height, _ROW_TILE):
        bottom = min(top + _ROW_TILE, height)
        filtered = _gather_tile(source, kernel, width, top, bottom)
        alpha = filtered[..., 3]
        rgb = np.zeros_like(filtered[..., :3])
        np.divide(filtered[..., :3], alpha[..., None], out=rgb,
                  where=alpha[..., None] > 0)
        rgb[alpha == 0] = 0
        straight = np.concatenate(
            (np.clip(rgb, 0, 1), np.clip(alpha[..., None], 0, 1)), axis=-1)
        result[top:bottom] = straight.astype(np.float32)
    return result
