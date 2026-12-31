"""Version 1 cinematic grading and sequential OKLCh selective color."""
from __future__ import annotations

import numpy as np

from . import common

GRADE = 'flagship.color.grade'
SELECTIVE = 'flagship.color.selective'

_GRADE_DEFAULTS = {
    'ev': 0,
    'lift': (0, 0, 0),
    'gamma': (1, 1, 1),
    'gain': (1, 1, 1),
    'contrast': 1,
    'saturation': 1,
    'shadow_color': '#30405f',
    'highlight_color': '#f2d2a0',
    'split_amount': 0,
    'split_balance': 0,
}
_ROW_TILE = 256


def _vector(op, name, default, minimum, maximum):
    value = op.get(name, default)
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f'{name} must be exactly three numbers')
    return np.array([common.finite_number(channel, f'{name}[{index}]', minimum, maximum)
                     for index, channel in enumerate(value)], dtype=np.float64)


def _ink(op, name):
    value = common.parse_color(op.get(name, _GRADE_DEFAULTS[name]), name)
    luminance = float(common.luminance(value))
    if not np.isfinite(luminance) or luminance <= 0:
        raise ValueError(f'{name} must have nonzero luminance')
    return value.astype(np.float64), luminance


def _grade_parameters(op):
    parameters = {
        'ev': common.finite_number(op.get('ev', 0), 'ev', -8, 8),
        'lift': _vector(op, 'lift', _GRADE_DEFAULTS['lift'], -.25, .25),
        'gamma': _vector(op, 'gamma', _GRADE_DEFAULTS['gamma'], .2, 5),
        'gain': _vector(op, 'gain', _GRADE_DEFAULTS['gain'], 0, 4),
        'contrast': common.finite_number(op.get('contrast', 1), 'contrast', 0, 4),
        'saturation': common.finite_number(op.get('saturation', 1), 'saturation', 0, 4),
        'split_amount': common.finite_number(op.get('split_amount', 0), 'split_amount', 0, 1),
        'split_balance': common.finite_number(op.get('split_balance', 0), 'split_balance', -1, 1),
    }
    parameters['shadow_color'], parameters['shadow_luminance'] = _ink(op, 'shadow_color')
    parameters['highlight_color'], parameters['highlight_luminance'] = _ink(op, 'highlight_color')
    return parameters


def _default_grade(parameters):
    scalar = ('ev', 'contrast', 'saturation', 'split_amount', 'split_balance')
    if any(parameters[name] != _GRADE_DEFAULTS[name] for name in scalar):
        return False
    if any(not np.array_equal(parameters[name], _GRADE_DEFAULTS[name])
           for name in ('lift', 'gamma', 'gain')):
        return False
    defaults = (common.parse_color(_GRADE_DEFAULTS['shadow_color']),
                common.parse_color(_GRADE_DEFAULTS['highlight_color']))
    return (np.array_equal(parameters['shadow_color'], defaults[0].astype(np.float64)) and
            np.array_equal(parameters['highlight_color'], defaults[1].astype(np.float64)))


def grade(data, op, root):
    """Apply linear-light exposure, channel curves, contrast and split tone."""
    del root
    common.validate_rgba(data)
    parameters = _grade_parameters(op)
    # This path deliberately precedes every conversion or arithmetic operation
    # on image color. Explicit values equal to the defaults take the same path.
    if _default_grade(parameters):
        return data.copy()

    rgb = data[..., :3].astype(np.float64)
    x = rgb * (2.0 ** parameters['ev'])
    x = np.maximum(0, x * parameters['gain'] + parameters['lift'])
    x = np.power(x, 1.0 / parameters['gamma'])

    # Contrast has an explicit black anchor. In particular, contrast=0 maps
    # every nonzero sample to 0.18 rather than producing 0**0 at black.
    contrasted = np.zeros_like(x)
    np.power(x / .18, parameters['contrast'], out=contrasted, where=x > 0)
    x = .18 * contrasted

    shadow = parameters['shadow_color'] / parameters['shadow_luminance']
    highlight = parameters['highlight_color'] / parameters['highlight_luminance']
    y = np.clip(common.luminance(x).astype(np.float64) + parameters['split_balance'], 0, 1)
    t = common.smoothstep(0, 1, y)
    ink = ((1 - t)[..., None] * shadow + t[..., None] * highlight)
    x *= 1 + parameters['split_amount'] * (ink - 1)

    y = common.luminance(x).astype(np.float64)
    rgb = y[..., None] + parameters['saturation'] * (x - y[..., None])
    result = np.concatenate((np.clip(rgb, 0, 1), data[..., 3:4]), axis=-1).astype(np.float32)
    result[..., 3] = data[..., 3]
    result[data[..., 3] == 0] = data[data[..., 3] == 0]
    return result


def _selectors(op):
    values = op.get('selectors')
    if not isinstance(values, list) or not 1 <= len(values) <= 8:
        raise ValueError('selectors must be a list containing 1 to 8 objects')
    result = []
    for index, value in enumerate(values):
        if not isinstance(value, dict) or 'center' not in value:
            raise ValueError(f'selectors[{index}] must be an object with center')
        prefix = f'selectors[{index}]'
        selector = {
            'center': common.finite_number(value['center'], f'{prefix}.center', 0, 360),
            'width': common.finite_number(value.get('width', 30), f'{prefix}.width', 0, 360),
            'feather': common.finite_number(value.get('feather', 15), f'{prefix}.feather', 0, 180),
            'hue_shift': common.finite_number(value.get('hue_shift', 0), f'{prefix}.hue_shift', -180, 180),
            'saturation': common.finite_number(value.get('saturation', 1), f'{prefix}.saturation', 0, 4),
            'lightness': common.finite_number(value.get('lightness', 0), f'{prefix}.lightness', -.5, .5),
        }
        if selector['center'] >= 360 or selector['width'] <= 0:
            raise ValueError(f'invalid {prefix} center or width')
        if selector['width'] + 2 * selector['feather'] > 360:
            raise ValueError(f'{prefix} width + 2*feather must not exceed 360')
        result.append(selector)
    return result


def _selector_weight(hue_degrees, selector):
    """Evaluate wrapped angular support and its optional cosine feather."""
    distance = np.abs(hue_degrees - selector['center'])
    distance = np.minimum(distance, 360 - distance)
    inner = selector['width'] / 2
    feather = selector['feather']
    if feather == 0:
        return (distance <= inner).astype(np.float64)
    weight = np.zeros(distance.shape, dtype=np.float64)
    weight[distance <= inner] = 1
    transition = (distance > inner) & (distance < inner + feather)
    phase = np.pi * (distance[transition] - inner) / feather
    weight[transition] = .5 + .5 * np.cos(phase)
    return weight


def _gamut_map(lab):
    """Use the frozen ten-step, fixed-lightness/hue OKLab chroma reduction."""
    return common.gamut_map_oklab(lab, steps=10)


def _selective_tile(rgb, selectors):
    lab = common.linear_srgb_to_oklab(rgb)
    for selector in selectors:
        # Recompute OKLCh from the preceding selector's actual OKLab result;
        # selector ordering is therefore part of algorithm version 1.
        lch = common.oklab_to_oklch(lab).astype(np.float64)
        weight = _selector_weight(np.degrees(lch[..., 2]), selector)
        lightness = np.clip(lch[..., 0] + weight * selector['lightness'], 0, 1)
        chroma = lch[..., 1] * ((1 - weight) + weight * selector['saturation'])
        hue = lch[..., 2] + np.radians(weight * selector['hue_shift'])
        lab = common.oklch_to_oklab(np.stack((lightness, chroma, hue), axis=-1))
    return np.clip(common.oklab_to_linear_srgb(_gamut_map(lab)), 0, 1)


def selective(data, op, root):
    """Apply one to eight sequential wrapped-hue selectors in OKLCh."""
    del root
    common.validate_rgba(data)
    selectors = _selectors(op)
    result = data.copy()
    # Fixed row tiles bound temporary selector storage without changing the
    # sample order or consuming any runtime-dependent random state.
    for top in range(0, data.shape[0], _ROW_TILE):
        bottom = min(top + _ROW_TILE, data.shape[0])
        result[top:bottom, :, :3] = _selective_tile(data[top:bottom, :, :3], selectors)
    result[..., 3] = data[..., 3]
    result[data[..., 3] == 0] = data[data[..., 3] == 0]
    return result


OPERATIONS = {GRADE: grade, SELECTIVE: selective}
