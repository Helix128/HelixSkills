"""Generate the original Marea print sources. Coordinates are normalized."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def sources(root: Path):
    width, height = 1200, 800
    y, x = np.mgrid[:height, :width].astype(np.float32)
    x /= width
    y /= height
    rng = np.random.default_rng(102)
    grain = rng.normal(0, 2.1, x.shape)
    sky = 145 + 49 * y + 3 * np.sin(28 * y + 5 * x) + 2 * np.cos(50 * y - 2 * x)
    moon_distance = np.hypot((x - .716) * width / height, y - .268)
    moon = np.clip((.174 - moon_distance) * height + .5, 0, 1)
    sky += moon * (49 + 3 * np.cos(77 * x + 74 * y))
    depth = np.clip((y - .52) / .48, 0, 1)
    water = 112 - 61 * depth + 13 * np.sin(x * 7.5 + y * 8)
    foam = np.zeros_like(x)
    for index in range(26):
        level = .53 + .014 * index + .00018 * index ** 2
        twist = np.sin(2.65 * x + .11 * index) * (.001 + index * .0021)
        flank = .06 * np.exp(-((x - .30 - .015 * index) / .21) ** 2) * index / 26
        flutter = (.0008 + index * .00011) * np.sin(x * (74 + index) + index * 1.8)
        distance = np.abs(y - level - twist + flank + flutter)
        thickness = .0011 + .00011 * index + .0021 * np.maximum(0, np.sin(14 * x + index))
        crest = np.clip((thickness - distance) * height, 0, 1)
        foam = np.maximum(foam, crest * (.5 + .5 * np.maximum(0, np.sin(9 * x + index / 2))))
        water -= 12 * np.exp(-((distance - .006) / .004) ** 2) * crest
    foam *= np.clip(.38 + 1.7 * depth, 0, 1)
    water += foam * (67 + 60 * depth)
    texture = 1.3 * np.sin(360 * x + 353 * y + np.sin(60 * y))
    shade = np.where(y < .525, sky, water) + grain + texture
    rgb = np.stack([shade * .91, shade * .98, shade * 1.06], axis=-1)
    image = Image.fromarray(np.clip(np.rint(rgb), 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(image)
    draw.polygon([(0,427), (41,420), (83,406), (128,414), (180,436),
                  (254,447), (304,470), (157,485), (0,507)], fill='#435764')
    draw.line([(0,506), (157,484), (304,470)], fill='#8f9b9f', width=2)
    draw.polygon([(817,432), (837,381), (836,432)], fill='#f5ebd0')
    draw.polygon([(839,399), (851,433), (840,432)], fill='#e0d4b9')
    draw.line([(826,435), (856,435)], fill='#253e4b', width=3)
    image.save(root / 'marea-source.png')
    sail = Image.new('L', (width, height))
    sail_draw = ImageDraw.Draw(sail)
    sail_draw.polygon([(817,432), (837,381), (836,432)], fill=255)
    sail_draw.polygon([(839,399), (851,433), (840,432)], fill=255)
    sail_draw.line([(826,435), (856,435)], fill=255, width=3)
    sail_coverage = np.asarray(sail, dtype=np.float32) / 255
    selection = (1 - moon) * (1 - sail_coverage)
    sky_coverage = np.clip((.525 - y) * height + .5, 0, 1)
    for name, mask in [('sky', sky_coverage), ('water', 1 - sky_coverage)]:
        mask = Image.fromarray(np.rint(selection * mask * 255).astype(np.uint8))
        mask.save(root / f'marea-{name}-mask.png')
    crest_color = np.array([98, 222, 208], dtype=np.uint8)
    graphic = np.empty((height, width, 4), dtype=np.uint8)
    graphic[..., :3] = crest_color
    graphic[..., 3] = np.rint(foam * np.clip((y - .65) * 6, 0, .85) * 255).astype(np.uint8)
    Image.fromarray(graphic).save(root / 'marea-foam.png')


if __name__ == '__main__':
    sources(Path(__file__).resolve().parent)
