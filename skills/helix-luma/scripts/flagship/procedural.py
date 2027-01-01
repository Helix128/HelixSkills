"""Version 1 analytic procedural SDF, stream-flow and noise fields.

The input establishes the oriented, cropped layer dimensions only. Every
operation synthesizes straight linear-sRGB RGBA; no source RGB or alpha is
sampled. Analytic coordinates use area centers, with Y increasing downwards.
"""
from __future__ import annotations

import math

import numpy as np

from . import common

SDF = 'flagship.procedural.sdf'
FLOW = 'flagship.procedural.flow'
NOISE = 'flagship.procedural.noise'
# Bound every sub-sample scalar-field evaluation independently of pixel_samples.
FLOW_AA_MAX_WORK_PIXELS = 65536


def _pair(value, name, minimum=None, maximum=None, exclusive=False):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f'invalid {name}')
    lower = None if exclusive else minimum
    result = np.array([
        common.finite_number(value[0], f'{name}[0]', lower, maximum),
        common.finite_number(value[1], f'{name}[1]', lower, maximum),
    ], dtype=np.float64)
    if exclusive and np.any(result <= minimum):
        raise ValueError(f'invalid {name}')
    return result


def _validate_sdf(op):
    source = op.get('primitives')
    if not isinstance(source, list) or not 1 <= len(source) <= 16:
        raise ValueError('primitives must contain 1 to 16 objects')
    primitives = []
    for index, primitive in enumerate(source):
        if not isinstance(primitive, dict) or primitive.get('type') not in ('circle', 'box'):
            raise ValueError(f'invalid primitives[{index}]')
        kind = primitive['type']
        center = _pair(primitive.get('center'), f'primitives[{index}].center')
        item = {'type': kind, 'center': center}
        if kind == 'circle':
            item['radius'] = common.finite_number(
                primitive.get('radius'), f'primitives[{index}].radius', 0, 4)
            if item['radius'] <= 0:
                raise ValueError(f'invalid primitives[{index}].radius')
        else:
            item['half_size'] = _pair(
                primitive.get('half_size'), f'primitives[{index}].half_size',
                0, 4, exclusive=True)
            item['angle'] = common.finite_number(
                primitive.get('angle', 0), f'primitives[{index}].angle', -360, 360)
        primitives.append(item)
    combine = op.get('combine', 'union')
    if combine not in ('union', 'intersection', 'smooth_union'):
        raise ValueError('invalid combine')
    parameters = {
        'primitives': primitives,
        'combine': combine,
        'smoothness': common.finite_number(
            op.get('smoothness', 0.08), 'smoothness', 0.0001, 0.5),
        'edge_width': common.finite_number(op.get('edge_width', 1.5), 'edge_width', 0, 64),
        'antialias': common.finite_number(op.get('antialias', 1), 'antialias', 0.25, 4),
        'band_width': common.finite_number(op.get('band_width', 0.6), 'band_width', 0.05, 16),
        'band_opacity': common.finite_number(op.get('band_opacity', 0.35), 'band_opacity', 0, 1),
    }
    spacing = common.finite_number(op.get('band_spacing', 0), 'band_spacing')
    if spacing != 0 and not 0.25 <= spacing <= 256:
        raise ValueError('invalid band_spacing')
    parameters['band_spacing'] = spacing
    for key, default in (
        ('fill_color', '#f2c14eff'), ('background_color', '#102a3300'),
        ('edge_color', '#102a33ff'), ('band_color', '#f7e8b0ff'),
    ):
        parameters[key] = common.parse_color(op.get(key, default), key, alpha=True)
    return parameters


def _sdf_distance(x, y, parameters):
    """Evaluate normalized list-ordered SDF on broadcast-compatible arrays."""
    x, y = np.broadcast_arrays(np.asarray(x, dtype=np.float64), np.asarray(y, dtype=np.float64))
    distances = []
    for primitive in parameters['primitives']:
        cx, cy = primitive['center']
        dx, dy = x - cx, y - cy
        if primitive['type'] == 'circle':
            distance = np.hypot(dx, dy) - primitive['radius']
        else:
            angle = math.radians(primitive['angle'])
            cosine, sine = math.cos(angle), math.sin(angle)
            local_x = cosine * dx + sine * dy
            local_y = -sine * dx + cosine * dy
            hx, hy = primitive['half_size']
            qx, qy = np.abs(local_x) - hx, np.abs(local_y) - hy
            distance = (np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) +
                        np.minimum(np.maximum(qx, qy), 0))
        distances.append(distance)
    result = distances[0]
    combine = parameters['combine']
    if combine == 'intersection':
        for distance in distances[1:]:
            result = np.maximum(result, distance)
    elif combine == 'smooth_union':
        smoothness = parameters['smoothness']
        for distance in distances[1:]:
            h = np.clip(0.5 + 0.5 * (distance - result) / smoothness, 0, 1)
            result = distance * (1 - h) + result * h - smoothness * h * (1 - h)
    else:
        for distance in distances[1:]:
            result = np.minimum(result, distance)
    return result


def _over(destination, source, coverage):
    """Composite straight linear RGBA through one source-alpha multiplication."""
    destination = np.asarray(destination, dtype=np.float64)
    source = np.asarray(source, dtype=np.float64)
    coverage = np.asarray(coverage, dtype=np.float64)[..., None]
    spatial = np.broadcast_shapes(destination.shape[:-1], source.shape[:-1], coverage.shape[:-1])
    shape = (*spatial, 4)
    destination = np.broadcast_to(destination, shape)
    source = np.broadcast_to(source, shape)
    coverage = np.broadcast_to(coverage, (*spatial, 1))
    source_alpha = coverage * source[..., 3:4]
    output_alpha = source_alpha + (1 - source_alpha) * destination[..., 3:4]
    premultiplied = (coverage * source[..., :3] * source[..., 3:4] +
                     (1 - source_alpha) * destination[..., :3] * destination[..., 3:4])
    output = np.zeros_like(premultiplied)
    np.divide(premultiplied, output_alpha, out=output, where=output_alpha > 0)
    return np.concatenate((output, output_alpha), axis=-1)


def sdf(data, op, root):
    """Replace the layer with an analytic SDF, bands and an antialiased outline."""
    del root
    common.validate_rgba(data)
    parameters = _validate_sdf(op)
    height, width = data.shape[:2]
    short_edge = min(width, height)
    x, y = common.pixel_area_centers((height, width))
    p_x = (x.astype(np.float64) - width / 2) / short_edge
    p_y = (y.astype(np.float64) - height / 2) / short_edge
    distance = _sdf_distance(p_x, p_y, parameters) * short_edge
    antialias = parameters['antialias']
    shape = np.clip(0.5 - distance / antialias, 0, 1)
    if parameters['edge_width'] == 0:
        outline = np.zeros(distance.shape, dtype=np.float64)
    else:
        outline = np.clip(0.5 - (np.abs(distance) - parameters['edge_width'] / 2) / antialias, 0, 1)
    if parameters['band_spacing'] == 0:
        band = np.zeros(distance.shape, dtype=np.float64)
    else:
        spacing = parameters['band_spacing']
        iso_distance = np.abs(np.sin(math.pi * distance / spacing)) * spacing / math.pi
        band = 1 - common.smoothstep(
            parameters['band_width'], parameters['band_width'] + antialias, iso_distance)
    result = np.broadcast_to(parameters['background_color'].astype(np.float64),
                             (height, width, 4)).copy()
    result = _over(result, parameters['fill_color'], shape)
    result = _over(result, parameters['band_color'],
                   band * shape * parameters['band_opacity'])
    result = _over(result, parameters['edge_color'], outline)
    return np.clip(result, 0, 1).astype(np.float32)


def _validate_flow(op):
    pixel_samples = common.finite_integer(op.get('pixel_samples', 1), 'pixel_samples', 1, 8)
    if pixel_samples not in (1, 2, 4, 8):
        raise ValueError('invalid pixel_samples')
    return {
        'pixel_samples': pixel_samples,
        'waves': common.finite_integer(op.get('waves', 5), 'waves', 1, 8),
        'frequency': common.finite_integer(op.get('frequency', 4), 'frequency', 1, 16),
        'contours': common.finite_integer(op.get('contours', 24), 'contours', 1, 128),
        'phase': common.finite_number(op.get('phase', 0), 'phase', 0, 1),
        'line_width': common.finite_number(op.get('line_width', 0.08), 'line_width', 0.005, 0.5),
        'softness': common.finite_number(op.get('softness', 0.04), 'softness', 0.001, 0.5),
        'background_color': common.parse_color(
            op.get('background_color', '#102a33ff'), 'background_color', alpha=True),
        'line_color': common.parse_color(op.get('line_color', '#f2c14eff'), 'line_color', alpha=True),
        'seed': common.validate_seed(op.get('seed', 0)),
    }


def _wave_bank(parameters):
    """Return the bounded, explicitly normalized hash-driven wave bank."""
    waves, frequency = parameters['waves'], parameters['frequency']
    bank = []
    for index in range(waves):
        theta = 2 * math.pi * float(common.hash2(index, 0, parameters['seed']))
        cosine, sine = math.cos(theta), math.sin(theta)
        kx = max(1, round(frequency * abs(cosine))) * (1 if cosine >= 0 else -1)
        ky = max(1, round(frequency * abs(sine))) * (1 if sine >= 0 else -1)
        if (kx, ky) == (0, 0):
            kx, ky = 1, 0
        phase = 2 * math.pi * (float(common.hash2(index, 1, parameters['seed'])) +
                               parameters['phase'])
        bank.append((kx, ky, 1 / (index + 1), phase))
    return bank


def _flow_field(u, v, parameters, derivatives=False):
    """Evaluate psi and optionally velocity and its perpendicular gradient."""
    u, v = np.broadcast_arrays(np.asarray(u, dtype=np.float64), np.asarray(v, dtype=np.float64))
    psi = np.zeros(u.shape, dtype=np.float64)
    gradient_u = np.zeros_like(psi)
    gradient_v = np.zeros_like(psi)
    amplitude_sum = 0.0
    bank = parameters['bank'] if 'bank' in parameters else _wave_bank(parameters)
    for kx, ky, amplitude, phase in bank:
        argument = 2 * math.pi * (kx * u + ky * v) + phase
        psi += amplitude * np.sin(argument)
        if derivatives:
            cosine = amplitude * np.cos(argument)
            gradient_u += cosine * (2 * math.pi * kx)
            gradient_v += cosine * (2 * math.pi * ky)
        amplitude_sum += amplitude
    psi /= amplitude_sum
    if not derivatives:
        return psi
    gradient_u /= amplitude_sum
    gradient_v /= amplitude_sum
    return psi, (gradient_v, -gradient_u), (gradient_u, gradient_v)


def _flow_canonical(shape, parameters):
    """Unchanged original area-center path; default byte identity is intentional."""
    height, width = shape
    x, y = common.pixel_area_centers((height, width))
    psi = _flow_field(x.astype(np.float64) / width,
                      y.astype(np.float64) / height, parameters)
    line = 1 - common.smoothstep(
        parameters['line_width'], parameters['line_width'] + parameters['softness'],
        np.abs(np.sin(math.pi * parameters['contours'] * psi)))
    background = np.broadcast_to(parameters['background_color'].astype(np.float64),
                                 (height, width, 4)).copy()
    result = _over(background, parameters['line_color'], line)
    return np.clip(result, 0, 1).astype(np.float32)


def _flow_supersampled(shape, parameters):
    """Average regular within-pixel samples in premultiplied linear RGBA.

    Every sample evaluates the canonical psi/line/source-over equations. The
    scalar-field lattice is row-major in (sample-Y, sample-X) order and tiled
    so no N-by-N full-layer temporary is allocated.
    """
    height, width = shape
    samples = parameters['pixel_samples']
    tile_width = min(width, FLOW_AA_MAX_WORK_PIXELS)
    tile_height = max(1, min(height, FLOW_AA_MAX_WORK_PIXELS // tile_width))
    output = np.zeros((height, width, 4), dtype=np.float64)
    sample_count = samples * samples
    for top in range(0, height, tile_height):
        bottom = min(height, top + tile_height)
        for left in range(0, width, tile_width):
            right = min(width, left + tile_width)
            yy = np.arange(top, bottom, dtype=np.float64)[:, None]
            xx = np.arange(left, right, dtype=np.float64)[None, :]
            accumulator = np.zeros((bottom-top, right-left, 4), dtype=np.float64)
            for offset_y in range(samples):
                for offset_x in range(samples):
                    u = (xx + (offset_x + 0.5) / samples) / width
                    v = (yy + (offset_y + 0.5) / samples) / height
                    psi = _flow_field(u, v, parameters)
                    line = 1 - common.smoothstep(
                        parameters['line_width'], parameters['line_width'] + parameters['softness'],
                        np.abs(np.sin(math.pi * parameters['contours'] * psi)))
                    rgba = _over(parameters['background_color'], parameters['line_color'], line)
                    accumulator[..., :3] += rgba[..., :3] * rgba[..., 3:4]
                    accumulator[..., 3] += rgba[..., 3]
            accumulator /= sample_count
            rgb = np.zeros_like(accumulator[..., :3])
            alpha = accumulator[..., 3:4]
            np.divide(accumulator[..., :3], alpha, out=rgb, where=alpha > 0)
            output[top:bottom, left:right, :3] = rgb
            output[top:bottom, left:right, 3:4] = alpha
    return np.clip(output, 0, 1).astype(np.float32)


def flow(data, op, root):
    """Evaluate canonical streamlines with opt-in regular subpixel antialiasing."""
    del root
    common.validate_rgba(data)
    parameters = _validate_flow(op)
    # Validate and construct the complete bounded wave bank before image arrays.
    parameters['bank'] = _wave_bank(parameters)
    if parameters['pixel_samples'] == 1:
        return _flow_canonical(data.shape[:2], parameters)
    return _flow_supersampled(data.shape[:2], parameters)


def _validate_noise(op):
    kind = op.get('kind', 'fbm')
    if kind not in ('fbm', 'worley'):
        raise ValueError('invalid kind')
    stops_source = op.get('stops', [[0, '#102a33ff'], [1, '#f2c14eff']])
    if not isinstance(stops_source, list) or not 2 <= len(stops_source) <= 8:
        raise ValueError('stops must contain 2 to 8 pairs')
    positions, colors = [], []
    for index, stop in enumerate(stops_source):
        if not isinstance(stop, (list, tuple)) or len(stop) != 2:
            raise ValueError(f'invalid stops[{index}]')
        position = common.finite_number(stop[0], f'stops[{index}].position', 0, 1)
        if positions and position <= positions[-1]:
            raise ValueError('stop positions must strictly increase')
        positions.append(position)
        colors.append(common.parse_color(stop[1], f'stops[{index}].color', alpha=True))
    threshold = op.get('alpha_threshold')
    if threshold is not None:
        threshold = common.finite_number(threshold, 'alpha_threshold', 0, 1)
    return {
        'kind': kind,
        'scale': common.finite_number(op.get('scale', 8), 'scale', 0.25, 128),
        'octaves': common.finite_integer(op.get('octaves', 4), 'octaves', 1, 6),
        'lacunarity': common.finite_number(op.get('lacunarity', 2), 'lacunarity', 1.5, 3),
        'gain': common.finite_number(op.get('gain', 0.5), 'gain', 0.1, 0.9),
        'contrast': common.finite_number(op.get('contrast', 1), 'contrast', 0, 4),
        'positions': positions,
        'colors': np.asarray(colors, dtype=np.float64),
        'alpha_threshold': threshold,
        'alpha_softness': common.finite_number(
            op.get('alpha_softness', 0.02), 'alpha_softness', 0.0001, 1),
        'seed': common.validate_seed(op.get('seed', 0)),
    }


def _worley(x, y, seed):
    """Evaluate row-major nearest-feature F1 over the surrounding nine cells."""
    x, y = np.broadcast_arrays(np.asarray(x, dtype=np.float64), np.asarray(y, dtype=np.float64))
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    nearest = np.full(x.shape, np.inf, dtype=np.float64)
    for offset_y in (-1, 0, 1):
        for offset_x in (-1, 0, 1):
            ix, iy = x0 + offset_x, y0 + offset_y
            feature_x = ix + common.hash2(ix, iy, seed ^ 0x9e3779b9).astype(np.float64)
            feature_y = iy + common.hash2(ix, iy, seed ^ 0x85ebca6b).astype(np.float64)
            distance = np.hypot(x - feature_x, y - feature_y)
            # A strict comparison retains the first cell on nearest-point ties.
            nearest = np.where(distance < nearest, distance, nearest)
    return np.clip(nearest / math.sqrt(2), 0, 1).astype(np.float32)


def _palette(value, positions, colors):
    """Interpolate straight linear RGBA through premultiplied palette stops."""
    values = np.asarray(value, dtype=np.float64)
    positions = np.asarray(positions, dtype=np.float64)
    colors = np.asarray(colors, dtype=np.float64)
    premultiplied = colors.copy()
    premultiplied[:, :3] *= premultiplied[:, 3:4]
    flattened = values.ravel()
    interpolated = np.empty((flattened.size, 4), dtype=np.float64)
    # np.interp clamps to the first/last premultiplied stop without extrapolation.
    for channel in range(4):
        interpolated[:, channel] = np.interp(flattened, positions, premultiplied[:, channel])
    alpha = interpolated[:, 3:4]
    rgb = np.zeros_like(interpolated[:, :3])
    np.divide(interpolated[:, :3], alpha, out=rgb, where=alpha > 0)
    return np.concatenate((rgb, alpha), axis=-1).reshape((*values.shape, 4))


def noise(data, op, root):
    """Replace the layer with value-noise fBm or nine-neighbor Worley color."""
    del root
    common.validate_rgba(data)
    parameters = _validate_noise(op)
    height, width = data.shape[:2]
    short_edge = min(width, height)
    x, y = common.pixel_area_centers((height, width))
    x = x.astype(np.float64) / short_edge * parameters['scale']
    y = y.astype(np.float64) / short_edge * parameters['scale']
    if parameters['kind'] == 'worley':
        field = _worley(x, y, parameters['seed']).astype(np.float64)
    else:
        field = common.fbm(x, y, seed=parameters['seed'], octaves=parameters['octaves'],
                           lacunarity=parameters['lacunarity'], gain=parameters['gain']).astype(np.float64)
    value = np.clip(0.5 + parameters['contrast'] * (field - 0.5), 0, 1)
    palette = _palette(value, parameters['positions'], parameters['colors'])
    if parameters['alpha_threshold'] is None:
        gate = np.ones(value.shape, dtype=np.float64)
    else:
        softness = parameters['alpha_softness']
        gate = common.smoothstep(parameters['alpha_threshold'] - softness / 2,
                                 parameters['alpha_threshold'] + softness / 2, value)
    palette[..., 3] *= gate
    palette[..., :3][palette[..., 3] == 0] = 0
    return np.clip(palette, 0, 1).astype(np.float32)


OPERATIONS = {SDF: sdf, FLOW: flow, NOISE: noise}
