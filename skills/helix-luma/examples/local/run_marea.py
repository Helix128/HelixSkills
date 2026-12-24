"""Render the Marea grade, editable poster and optional exposure comparison."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from marea_art import sources

HERE = Path(__file__).resolve().parent
CLI = HERE.parents[1] / 'scripts' / 'luma.py'


def render(root, name, output, *options):
    command = [sys.executable, '-B', str(CLI), 'render', str(root / f'marea-{name}.json'),
               str(root / output), *options]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def pixels(path):
    with Image.open(path) as image:
        return np.asarray(image.convert('RGBA'), dtype=np.int16)


def comparison(root):
    panel = Image.new('RGB', (1220, 452), '#f4edd8')
    draw = ImageDraw.Draw(panel)
    font = ImageFont.load_default(size=22)
    for x, label, filename in (
        (16, 'ORIGINAL', 'marea-source.png'),
        (616, 'COLOR SELECTIVO', 'marea-preview.png'),
    ):
        draw.text((x + 4, 8), label, font=font, fill='#10203d')
        with Image.open(root / filename) as image:
            panel.paste(image.resize((588, 392), Image.Resampling.LANCZOS), (x, 48))
    panel.save(root / 'comparison.png')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new output directory')
    parser.add_argument('--gpu', action='store_true', help='also test the optional WGSL operation')
    args = parser.parse_args()
    args.output.mkdir()
    root = args.output.resolve()
    sources(root)
    for name in ('edit', 'poster', 'gain'):
        shutil.copyfile(HERE / f'marea-{name}.json', root / f'marea-{name}.json')
    results = [
        render(root, 'edit', 'marea-edited.png', '--backend', 'cpu'),
        render(root, 'edit', 'marea-preview.png', '--backend', 'cpu', '--preview', '600'),
        render(root, 'poster', 'marea-poster.png', '--backend', 'cpu'),
        render(root, 'poster', 'poster.png', '--backend', 'cpu', '--preview', '750'),
        render(root, 'gain', 'marea-gain-cpu.png', '--backend', 'cpu'),
    ]
    comparison(root)
    if args.gpu:
        report = render(root, 'gain', 'marea-gain-device.png', '--backend', 'gpu')
        delta = np.abs(pixels(root / 'marea-gain-device.png') - pixels(root / 'marea-gain-cpu.png'))
        report['max_rgba8_delta'] = int(delta.max())
        if report['max_rgba8_delta'] > 1 or delta[..., 3].any():
            raise ValueError('device export exceeds Marea exposure tolerance')
        results.append(report)
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
