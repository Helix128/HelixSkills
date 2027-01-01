#!/usr/bin/env python3
# CC0-1.0 dedication: HelixSkills contributors waive all copyright and related rights in this original calibration fixture, to the extent permitted by law.
"""Add the a-priori, no-clipping GRA-01 statistical calibration branch.

The photographic 18%-linear source and its legitimate signed-noise clipping stay
unchanged. Only this separate calibration supplies the literal T201 population.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import generate as fixture

SEED = 401
SIZE = [256, 256]


def delivery_pair(root):
    images = [fixture.display(root / name) for name in
              ('calibration-input.png', 'calibration-output.png')]
    result = Image.new('RGB', (sum(image.width for image in images) + 16,
                               max(image.height for image in images) + 28), (13, 17, 23))
    draw = ImageDraw.Draw(result)
    x = 0
    for label, image in zip(('a-priori neutral mid-gray calibration', 'same seed/grain; no clipped samples'), images):
        draw.text((x + 5, 7), label, fill=(235, 239, 244))
        result.paste(image, (x, 28))
        x += image.width + 16
    result.save(root / 'review/calibration-delivery.png')


def generate(root):
    root.mkdir(parents=True, exist_ok=True)
    (root / 'review').mkdir(exist_ok=True)
    # Encoded 8-bit sRGB quantizes this nominal 0.5-linear control nearby; the
    # source-defined [0.25,0.75] class includes the decoded value. It leaves
    # generous headroom for the normative amount=.08, sigma=.8, seed=401 draw.
    pixels = fixture.linear_rgba(np.full((256, 256, 3), .5, dtype=np.float64))
    fixture.save_rgba(root / 'calibration-input.png', pixels)
    operation = fixture.grain(SEED, amount=.08, sigma=.8, chroma=0, highlight_protection=.65)
    spec = fixture.recipe(SIZE, 'calibration-input.png', [operation])
    event = fixture.render(root, 'calibration-recipe.json', spec, 'calibration-output.png')
    events_path = root / 'render-events.json'
    events = json.loads(events_path.read_text(encoding='utf-8'))
    events = [item for item in events if item['command'] != event['command']]
    events.append(event)
    fixture.save_json(events_path, events)
    delivery_pair(root)

    manifest_path = root / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    manifest['source_sha256']['calibration-input.png'] = fixture.sha256(root / 'calibration-input.png')
    manifest['evidence'].update({
        'calibration_recipe': 'calibration-recipe.json',
        'calibration_output': 'calibration-output.png',
        'calibration_delivery_size': 'review/calibration-delivery.png',
    })
    manifest['calibration'] = {
        'input': 'calibration-input.png',
        'recipe': 'calibration-recipe.json',
        'output': 'calibration-output.png',
        'generator': {
            'entry': '../calibrate_gra01.py',
            'command': 'python -B calibrate_gra01.py --out GRA-01',
            'algorithm_version': 1,
            'sha256': fixture.sha256(HERE / 'calibrate_gra01.py'),
            'license_permission': 'CC0-1.0 dedication in calibrate_gra01.py header',
        },
        'mid_gray_definition': {
            'type': 'opaque-neutral-linear-sRGB',
            'neutrality': 'source R=G=B exactly',
            'linear_luminance_range': [.25, .75],
            'alpha': 1,
            'selection': 'computed from source only, a priori; never from noisy output',
        },
        'bounds_xyxy': [0, 0, 256, 256],
        'sample_count': 256 * 256,
        'population_rule': 'use every source-defined calibration sample for both mean and RMS; output-unclipped must be the identical population',
        'predicted_sigma': 'sqrt(mean((amount*protection)**2)) over that same population',
        'expected': {
            'lower_clips': 0,
            'upper_clips': 0,
            'sha256': fixture.sha256(root / 'calibration-output.png'),
        },
        'photographic_artifact_control': 'original input.png/output.png and legitimate 18%-linear clipping remain unchanged and are not removed from visual/numeric tests',
    }
    fixture.save_json(manifest_path, manifest)
    print(json.dumps({'fixture': 'GRA-01-calibration', 'output': str(root / 'calibration-output.png'),
                      'sha256': fixture.sha256(root / 'calibration-output.png'),
                      'population': 256 * 256, 'selection': 'source-defined-a-priori'}))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=HERE / 'GRA-01')
    args = parser.parse_args(argv)
    generate(args.out.resolve())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
