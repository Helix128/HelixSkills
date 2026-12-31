"""Version 1 local optical halation and bloom in linear premultiplied light."""
from __future__ import annotations

import numpy as np

from . import common

HALATION = 'flagship.optics.halation'
BLOOM = 'flagship.optics.bloom'


def _parameters(op, name):
    halation = name == HALATION
    parameters = {
        'threshold': common.finite_number(op.get('threshold', 0.65 if halation else 0.55), 'threshold', 0, 1),
        'knee': common.finite_number(op.get('knee', 0.20 if halation else 0.25), 'knee', 0, 1),
        'sigma': common.finite_number(op.get('sigma', 8 if halation else 6), 'sigma', 0, 32),
        'amount': common.finite_number(op.get('amount', 0.45 if halation else 0.35), 'amount', 0, 4),
        'source_chroma': common.finite_number(op.get('source_chroma', 0.25 if halation else 0.75), 'source_chroma', 0, 1),
    }
    if parameters['knee'] == 0:
        raise ValueError('invalid knee')
    if halation:
        tint = common.parse_color(op.get('tint', '#ff6030'), 'tint')
        tint_luminance = float(common.luminance(tint))
        if not np.isfinite(tint_luminance) or tint_luminance <= 0:
            raise ValueError('tint must have nonzero luminance')
        parameters['tint'] = tint
        parameters['tint_luminance'] = tint_luminance
    return parameters


def _apply(data, op, name):
    common.validate_rgba(data)
    parameters = _parameters(op, name)
    if parameters['amount'] == 0 or parameters['sigma'] == 0:
        return data.copy()

    rgb = data[..., :3]
    alpha = data[..., 3]
    weights = common.smoothstep(parameters['threshold'],
                                parameters['threshold'] + parameters['knee'],
                                common.luminance(rgb)).astype(np.float32)
    coverage = alpha * weights
    # The fourth channel is emission coverage G; RGB is premultiplied E.
    emission = np.concatenate((rgb * coverage[..., None], coverage[..., None]), axis=-1).astype(np.float32)
    small = common.separable_gaussian(emission, parameters['sigma'])
    large = common.separable_gaussian(emission, parameters['sigma'] * 2)
    filtered = (small.astype(np.float64) * (2 / 3) +
                large.astype(np.float64) * (1 / 3)).astype(np.float32)
    e, g = filtered[..., :3], filtered[..., 3]
    chroma = np.zeros_like(e)
    np.divide(e, g[..., None], out=chroma, where=g[..., None] >= 1e-8)
    blend = parameters['source_chroma']
    if name == HALATION:
        tint = parameters['tint'].astype(np.float64) / parameters['tint_luminance']
        multiplier = (1 - blend) + blend * np.clip(chroma, 0, 1)
        hue = tint * multiplier
    else:
        hue = (1 - blend) + blend * chroma
    light = parameters['amount'] * g[..., None].astype(np.float64) * hue
    light = np.clip(light, 0, 1)
    screened = 1 - (1 - rgb.astype(np.float64)) * (1 - light)
    result = np.concatenate((np.clip(screened, 0, 1), data[..., 3:4]), axis=-1).astype(np.float32)
    result[..., 3] = data[..., 3]
    result[data[..., 3] == 0] = data[data[..., 3] == 0]
    return result


def halation(data, op, root):
    """Apply normalized-tint, two-scale halation; ``root`` is unused."""
    del root
    return _apply(data, op, HALATION)


def bloom(data, op, root):
    """Apply source-chromatic, two-scale bloom; ``root`` is unused."""
    del root
    return _apply(data, op, BLOOM)


OPERATIONS = {HALATION: halation, BLOOM: bloom}
