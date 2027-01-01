#!/usr/bin/env python3
# CC0-1.0 dedication: HelixSkills contributors waive all copyright and related rights in these original fixtures, to the extent permitted by law.
"""Generate original STY-01/02/03 assets, literal CLI renders and review evidence."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np
import PIL
from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
SKILL = HERE.parents[2]
SCRIPTS = SKILL / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import luma

CREATOR = 'HelixSkills contributors'
SEEDS = {'STY-01': 701, 'STY-02': 702, 'STY-03': 703}
SIZES = {'STY-01': [256, 192], 'STY-02': [320, 224], 'STY-03': [180, 120]}
TITLES = {
    'STY-01': 'Botanical structure and tonal planes',
    'STY-02': 'Striped fabric, curved product and protected lettering',
    'STY-03': 'Profiled oriented toy cutout and hidden color',
}
VISUAL = {
    'STY-01': [
        'broad leaves and both radial flowers retain identity and the one-pixel veins remain legible',
        'broad tonal regions simplify without obvious stair-step bands or generic RGB posterization',
        'reinforced contours follow authored botanical forms rather than the low-contrast background gradient',
        'transparent hidden-color calibration remains exact and the result reads as local stylization, not neural detail synthesis',
    ],
    'STY-02': [
        'dense striped fabric simplifies measurably without oversized false contours or halftone dots',
        'curved product silhouette and authored specular-like painted marks remain coherent',
        'zero-mask original lettering is exact with no neighborhood spill',
        'simplification is inspected at native scale and at the actual CLI delivery preview',
    ],
    'STY-03': [
        'EXIF-oriented body curves remain smooth and the small protected eyes are completely unaltered',
        'lightness quantization avoids unintended facial bands and preserves the authored toy structure',
        'antialiased transparent edges show neither magenta nor dark fringes on light and dark review backings',
        'hidden magenta never contributes to visible color; this finite local pass invents no facial details',
    ],
}
NUMERIC = {
    'STY-01': [
        'bilateral-independent-scalar-weights-and-complete-iterations-2e-6',
        'quantization-level-neutral-roundtrip-2e-6-and-ab-retention',
        'authored-silhouette-gradient-shift-at-most-one-source-pixel',
        'alpha-hidden-rgb-exact-and-source-readonly', 'source-installed-repeat-png-byte-exact',
    ],
    'STY-02': [
        'mask-zero-glyphs-complete-previous-rgba-exact', 'textured-roi-meaningful-change',
        'wide-original-edge-control-bidirectional-f1-at-least-0.90-one-pixel-tolerance',
        'no-finite-rgb-palette-lightness-only-quantization', 'source-installed-repeat-png-byte-exact',
    ],
    'STY-03': [
        'exif-size-180x120-and-srgb-icc', 'layer-alpha-and-zero-mask-eyes-hidden-magenta-exact',
        'independent-transparent-hidden-rgb-exclusion-reference',
        'every-bound-wrong-mask-version-nan-inf-bool-exit-2-no-output',
        'source-installed-repeat-png-byte-exact-and-no-destination-overwrite',
    ],
}
PAINT = 'flagship.stylize.paint'


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def operation(name=PAINT, **parameters):
    return {'op': name, 'version': 1, **parameters}


def recipe(size, layers):
    return {'version': 1, 'size': size, 'layers': layers}


def image_layer(path, operations=None):
    layer = {'type': 'image', 'path': path}
    if operations is not None:
        layer['operations'] = operations
    return layer


def save_rgba(path, pixels):
    Image.fromarray(np.asarray(pixels, dtype=np.uint8), 'RGBA').save(path)


def render(root, recipe_name, output_name, preview=None):
    """Run the actual source CLI; no direct-array fixture output substitution."""
    destination = root / output_name
    if destination.exists():
        destination.unlink()
    command = [sys.executable, '-B', str(SCRIPTS / 'luma.py'), 'render',
               str(root / recipe_name), str(destination), '--backend', 'cpu']
    if preview is not None:
        command.extend(('--preview', str(preview)))
    completed = subprocess.run(command, check=True, text=True, capture_output=True)
    return {
        'recipe': recipe_name,
        'output': output_name,
        'backend_requested': 'cpu',
        'preview': preview,
        'argv': command,
        'repository_equivalent': ' '.join([
            'python', '-B', 'skills/helix-luma/scripts/luma.py', 'render',
            f'skills/helix-luma/examples/flagship/stylize/{root.name}/{recipe_name}',
            f'skills/helix-luma/examples/flagship/stylize/{root.name}/{output_name}',
            '--backend', 'cpu', *(() if preview is None else ('--preview', str(preview))),
        ]),
        'result': json.loads(completed.stdout),
        'stderr': completed.stderr,
        'sha256': sha256(destination),
    }


def write_render(root, recipe_name, spec, output_name, preview=None):
    save_json(root / recipe_name, spec)
    return render(root, recipe_name, output_name, preview)


def display(path, backing=(228, 226, 218)):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGBA')
    background = Image.new('RGBA', image.size, (*backing, 255))
    draw = ImageDraw.Draw(background)
    step = max(4, min(image.size) // 12)
    for y in range(0, image.height, step):
        for x in range(0, image.width, step):
            if (x // step + y // step) % 2:
                draw.rectangle((x, y, min(image.width - 1, x + step - 1),
                                min(image.height - 1, y + step - 1)), fill=(198, 202, 199, 255))
    return Image.alpha_composite(background, image).convert('RGB')


def contact_sheet(root, entries, output='review/contact-sheet.png'):
    tiles = []
    for label, filename in entries:
        image = display(root / filename)
        scale = min(3, max(1, 400 // image.width))
        if scale > 1:
            image = image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
        tile = Image.new('RGB', (420, image.height + 38), (20, 26, 29))
        tile.paste(image, ((420 - image.width) // 2, 28))
        ImageDraw.Draw(tile).text((9, 8), label, fill=(235, 239, 232))
        tiles.append(tile)
    row_height = max(tile.height for tile in tiles)
    rows = (len(tiles) + 1) // 2
    sheet = Image.new('RGB', (840, rows * row_height), (20, 26, 29))
    for index, tile in enumerate(tiles):
        sheet.paste(tile, ((index % 2) * 420, (index // 2) * row_height))
    target = root / output
    target.parent.mkdir(exist_ok=True)
    sheet.save(target)


def crop_three(root, filenames, box, output, scale=4, labels=('original', 'previous', 'result')):
    images = [display(root / filename).crop(box) for filename in filenames]
    images = [image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
              for image in images]
    gap = 12
    result = Image.new('RGB', (sum(image.width for image in images) + gap * (len(images) - 1),
                               max(image.height for image in images) + 28), (20, 26, 29))
    draw = ImageDraw.Draw(result)
    left = 0
    for label, image in zip(labels, images):
        draw.text((left + 6, 7), label, fill=(235, 239, 232))
        result.paste(image, (left, 28))
        left += image.width + gap
    target = root / output
    target.parent.mkdir(exist_ok=True)
    result.save(target)


def raster_mask(root, spec, size, name='mask.png'):
    values = luma.coverage(spec, root, size)
    Image.fromarray(np.rint(values * 255).astype(np.uint8), 'L').save(root / name)


def mask_overlay(root, source, mask):
    base = display(root / source).convert('RGBA')
    with Image.open(root / mask) as image:
        coverage = np.asarray(image.convert('L'), dtype=np.uint8)
    red = np.zeros((*coverage.shape, 4), dtype=np.uint8)
    red[..., 0] = 255
    red[..., 3] = (255 - coverage) // 3
    Image.alpha_composite(base, Image.fromarray(red, 'RGBA')).convert('RGB').save(root / 'review/mask-overlay.png')


def aa_polygon(size, points, scale=4):
    image = Image.new('L', (size[0] * scale, size[1] * scale), 0)
    coordinates = [(int(round(x * scale)), int(round(y * scale))) for x, y in points]
    ImageDraw.Draw(image).polygon(coordinates, fill=255)
    return np.asarray(image.resize(size, Image.Resampling.LANCZOS), dtype=np.float32) / 255


def aa_ellipse(size, box, scale=4):
    image = Image.new('L', (size[0] * scale, size[1] * scale), 0)
    ImageDraw.Draw(image).ellipse(tuple(int(round(value * scale)) for value in box), fill=255)
    return np.asarray(image.resize(size, Image.Resampling.LANCZOS), dtype=np.float32) / 255


def blend_region(base, coverage, colors):
    alpha = np.clip(coverage, 0, 1)[..., None]
    blended = base.astype(np.float64) * (1 - alpha) + np.asarray(colors, dtype=np.float64) * alpha
    return np.clip(np.rint(blended), 0, 255).astype(np.uint8)


def leaf_art(base, start, end, width, color0, color1, bend=0):
    """Paint a supersampled vector leaf silhouette with an analytic tonal field."""
    h, w = base.shape[:2]
    sx, sy = start
    ex, ey = end
    dx, dy = ex - sx, ey - sy
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    upper, lower = [], []
    for t in np.linspace(0, 1, 65):
        center_x = sx + dx * t + px * bend * math.sin(math.pi * t)
        center_y = sy + dy * t + py * bend * math.sin(math.pi * t)
        half = width * max(0, math.sin(math.pi * t)) ** .72 * (.88 + .12 * t)
        upper.append((center_x + px * half, center_y + py * half))
        lower.append((center_x - px * half, center_y - py * half))
    coverage = aa_polygon((w, h), upper + list(reversed(lower)))
    yy, xx = np.mgrid[:h, :w]
    rx, ry = xx - sx, yy - sy
    t = np.clip((rx * ux + ry * uy) / length, 0, 1)
    v = rx * px + ry * py - bend * np.sin(np.pi * t)
    phase = np.clip(.12 + .70 * t + .09 * np.sin(v / max(width, 1)), 0, 1)[..., None]
    colors = np.asarray(color0) * (1 - phase) + np.asarray(color1) * phase
    painted = blend_region(base, coverage, colors)
    return painted, coverage


def flower_art(base, center, radius, petals, color0, color1):
    h, w = base.shape[:2]
    cx, cy = center
    points = []
    for theta in np.linspace(0, 2 * math.pi, 241):
        r = radius * (.79 + .21 * math.cos(petals * theta))
        points.append((cx + r * math.cos(theta), cy + r * math.sin(theta)))
    coverage = aa_polygon((w, h), points)
    yy, xx = np.mgrid[:h, :w]
    radial = np.clip(np.hypot(xx - cx, yy - cy) / radius, 0, 1)
    phase = (.15 + .72 * radial)[..., None]
    colors = np.asarray(color0) * (1 - phase) + np.asarray(color1) * phase
    result = blend_region(base, coverage, colors)
    center_coverage = aa_ellipse((w, h), (cx - radius * .25, cy - radius * .25,
                                          cx + radius * .25, cy + radius * .25))
    center_color = np.zeros((h, w, 3), dtype=np.uint8) + [239, 194, 79]
    return blend_region(result, center_coverage, center_color)


def sty01(root):
    rng = np.random.Generator(np.random.PCG64(SEEDS['STY-01']))
    width, height = SIZES['STY-01']
    yy, xx = np.mgrid[:height, :width]
    phase = (xx / (width - 1) * .55 + yy / (height - 1) * .45)[..., None]
    base = np.array([207, 213, 196]) * (1 - phase) + np.array([164, 183, 172]) * phase
    base += rng.normal(0, .35, (height, width, 1))
    base = np.clip(np.rint(base), 0, 255).astype(np.uint8)
    specifications = [
        ((24, 161), (105, 28), 24, (37, 94, 68), (111, 162, 92), 7),
        ((76, 169), (169, 101), 27, (47, 104, 79), (137, 174, 105), -5),
        ((19, 104), (112, 76), 18, (55, 113, 78), (130, 171, 104), 4),
        ((139, 177), (232, 128), 21, (45, 92, 75), (109, 152, 100), -5),
    ]
    silhouette = np.zeros((height, width), dtype=np.float32)
    for specification in specifications:
        base, coverage = leaf_art(base, *specification)
        silhouette = np.maximum(silhouette, coverage)
    # Fine veins are painted once, at exactly one source pixel, before either
    # radial flower so flower silhouettes naturally occlude any crossed vein.
    veins = Image.fromarray(base, 'RGB')
    draw = ImageDraw.Draw(veins)
    for start, end, width_, _, _, bend in specifications:
        sx, sy = start
        ex, ey = end
        dx, dy = ex - sx, ey - sy
        length = math.hypot(dx, dy)
        px, py = -dy / length, dx / length
        midpoints = []
        for t in np.linspace(0, 1, 30):
            midpoints.append((sx + dx * t + px * bend * math.sin(math.pi * t),
                              sy + dy * t + py * bend * math.sin(math.pi * t)))
        draw.line(midpoints, fill=(185, 207, 133), width=1)
        for t in (.28, .43, .58, .72):
            cx = sx + dx * t + px * bend * math.sin(math.pi * t)
            cy = sy + dy * t + py * bend * math.sin(math.pi * t)
            half = width_ * math.sin(math.pi * t) ** .72 * .60
            for sign in (-1, 1):
                draw.line((cx, cy, cx + px * half * sign + dx / length * 5,
                           cy + py * half * sign + dy / length * 5), fill=(157, 193, 122), width=1)
    base = np.asarray(veins).copy()
    base = flower_art(base, (198, 49), 27, 7, (238, 183, 143), (175, 79, 100))
    base = flower_art(base, (61, 143), 21, 6, (225, 193, 151), (153, 96, 125))
    pixels = np.concatenate((base, np.full((height, width, 1), 255, dtype=np.uint8)), axis=-1)
    pixels[174:187, 239:253, :3] = [123, 45, 67]
    pixels[174:187, 239:253, 3] = 0
    save_rgba(root / 'input.png', pixels)
    Image.fromarray(np.rint(silhouette * 255).astype(np.uint8), 'L').save(root / 'structure-mask.png')
    # A concrete preparation stage makes previous.png the immediate input to
    # stylization, rather than relabeling the original as a previous result.
    preparation = operation('exposure', ev=.025)
    paint = operation(radius=2, spatial_sigma=1.4, range_sigma=.06, iterations=2,
                      levels=6, quantize=.65, edge_amount=.30,
                      edge_threshold=.08, edge_softness=.06)
    previous_spec = recipe(SIZES['STY-01'], [image_layer('input.png', [preparation])])
    primary_spec = recipe(SIZES['STY-01'], [image_layer('input.png', [preparation, paint])])
    edited_spec = copy.deepcopy(primary_spec)
    edited_spec['layers'][0]['operations'][1].update(
        levels=4, quantize=.82,
        mask={'shape': 'rectangle', 'bounds': [12, 18, 177, 179], 'feather': 1})
    events = [write_render(root, 'previous-recipe.json', previous_spec, 'previous.png'),
              write_render(root, 'recipe.json', primary_spec, 'output.png'),
              write_render(root, 'edit-recipe.json', edited_spec, 'edited.png')]
    # Delivery previews are produced by the same CLI, including its documented
    # post-operation resizing; operation radii remain native-layer pixels.
    events.append(render(root, 'previous-recipe.json', 'previous-delivery.png', preview=160))
    events.append(render(root, 'recipe.json', 'output-delivery.png', preview=160))
    save_json(root / 'render-events.json', events)
    contact_sheet(root, [('original procedural botanical source', 'input.png'),
                         ('previous / exposure preparation', 'previous.png'),
                         ('result / bilateral + L planes + original contours', 'output.png'),
                         ('edited / four levels + changed spatial mask', 'edited.png')])
    contact_sheet(root, [('previous / actual CLI delivery 160', 'previous-delivery.png'),
                         ('result / actual CLI delivery 160', 'output-delivery.png')],
                  'review/delivery-contact-sheet.png')
    crop_three(root, ('input.png', 'previous.png', 'output.png'), (12, 22, 134, 179),
               'review/critical-leaves-veins.png', 3)
    crop_three(root, ('input.png', 'previous.png', 'output.png'), (161, 15, 231, 81),
               'review/critical-radial-flower.png', 5)
    mask_overlay(root, 'input.png', 'structure-mask.png')
    save_json(root / 'structure.json', {
        'coordinate_system': 'oriented native source pixels; gradients compared on horizontal scanlines',
        'silhouette_probes': [
            {'id': 'leaf-left', 'y': 94, 'x0': 18, 'x1': 57, 'expected_boundary': 39},
            {'id': 'leaf-diagonal', 'y': 126, 'x0': 87, 'x1': 151, 'expected_boundary': 113},
            {'id': 'leaf-right', 'y': 150, 'x0': 173, 'x1': 216, 'expected_boundary': 195},
        ],
        'one_pixel_veins_authored': True,
        'max_allowed_gradient_shift': 1,
        'hidden_rgba_srgb': [123, 45, 67, 0],
        'hidden_box': [239, 174, 253, 187],
    })
    return {'input': 'input.png', 'sources': ['input.png', 'structure-mask.png'],
            'extra_evidence': {'structure': 'structure.json'}}


def wide_edge_control(root, paint):
    """Authored >2px contours for the fixture-local bidirectional F1 statistic."""
    width, height = 112, 80
    scale = 4
    image = Image.new('RGB', (width * scale, height * scale), (156, 158, 147))
    draw = ImageDraw.Draw(image)
    draw.rectangle((12 * scale, 10 * scale, 31 * scale, 69 * scale), fill=(36, 50, 54))
    draw.ellipse((46 * scale, 12 * scale, 91 * scale, 57 * scale), fill=(199, 181, 133))
    draw.ellipse((52 * scale, 18 * scale, 85 * scale, 51 * scale), fill=(156, 158, 147))
    draw.line((8 * scale, 72 * scale, 103 * scale, 7 * scale), fill=(68, 91, 94), width=5 * scale)
    image = image.resize((width, height), Image.Resampling.LANCZOS)
    image.convert('RGBA').save(root / 'edge-control-input.png')
    control_spec = recipe([width, height], [image_layer('edge-control-input.png', [paint])])
    save_json(root / 'edge-control-recipe.json', control_spec)
    event = render(root, 'edge-control-recipe.json', 'edge-control-output.png')
    save_json(root / 'edge-control.json', {
        'size': [width, height],
        'authored_minimum_stroke_width': 5,
        'source': 'edge-control-input.png',
        'result': 'edge-control-output.png',
        'recipe': 'edge-control-recipe.json',
        'edge_threshold': .05,
        'matching_tolerance_pixels': 1,
        'formula': 'F1=2TP/(2TP+FP+FN), with symmetric one-pixel matching',
        'scope': 'fixture-local statistic, not a universal structure-preservation guarantee',
        'event': event,
    })
    return event


def sty02(root):
    rng = np.random.Generator(np.random.PCG64(SEEDS['STY-02']))
    width, height = SIZES['STY-02']
    yy, xx = np.mgrid[:height, :width]
    warp = np.sin(2 * np.pi * (xx * .215 + yy * .055))
    weft = np.sin(2 * np.pi * (xx * .037 - yy * .285))
    grain = rng.normal(0, 1.1, (height, width))
    fabric = np.empty((height, width, 3), dtype=np.float64)
    fabric[..., 0] = 47 + 8 * warp + 3 * weft + grain
    fabric[..., 1] = 68 + 10 * warp + 4 * weft + grain
    fabric[..., 2] = 77 + 9 * warp + 5 * weft + grain
    base = np.clip(np.rint(fabric), 0, 255).astype(np.uint8)

    cx, cy, rx, ry = 136, 122, 79, 88
    contour = []
    for theta in np.linspace(0, 2 * math.pi, 181):
        c, s = math.cos(theta), math.sin(theta)
        taper = 1 - .12 * max(0, -s)
        contour.append((cx + rx * taper * math.copysign(abs(c) ** .84, c),
                        cy + ry * math.copysign(abs(s) ** .90, s)))
    body = aa_polygon((width, height), contour)
    lateral = np.clip((xx - (cx - rx)) / (2 * rx), 0, 1)
    vertical = np.clip(yy / height, 0, 1)
    shade = np.clip(.16 + .60 * lateral + .13 * vertical, 0, 1)[..., None]
    body_color = np.array([145, 75, 60]) * (1 - shade) + np.array([203, 124, 77]) * shade
    base = blend_region(base, body, body_color)
    # A curved handle and a five-pixel authored outer contour are actual source
    # structure, not contours synthesized later by the stylization operation.
    source = Image.fromarray(base, 'RGB')
    draw = ImageDraw.Draw(source)
    draw.arc((75, 13, 194, 116), 188, 348, fill=(51, 55, 51), width=8)
    draw.arc((84, 22, 185, 107), 190, 347, fill=(190, 119, 78), width=4)
    draw.line(contour + [contour[0]], fill=(55, 52, 47), width=5, joint='curve')
    # Painted specular-like marks: broad authored curves, not runtime reflections.
    draw.arc((72, 42, 159, 180), 105, 244, fill=(242, 197, 142), width=5)
    draw.arc((91, 52, 161, 155), 112, 210, fill=(249, 217, 165), width=2)
    draw.line((172, 78, 183, 100, 187, 124), fill=(237, 178, 119), width=4, joint='curve')
    # Crisp original lettering has its own exact zero-coverage compositor mask.
    panel = (210, 146, 309, 216)
    draw.rounded_rectangle(panel, radius=8, fill=(222, 209, 170), outline=(52, 68, 66), width=3)
    font_large = ImageFont.load_default(size=30)
    font_small = ImageFont.load_default(size=14)
    draw.text((224, 155), 'HEX', font=font_large, fill=(30, 52, 56))
    draw.text((225, 190), 'LOCAL / 07', font=font_small, fill=(40, 64, 65))
    save_rgba(root / 'input.png', np.asarray(source.convert('RGBA')))

    mask = np.full((height, width), 255, dtype=np.uint8)
    mask[146:217, 209:310] = 0
    Image.fromarray(mask, 'L').save(root / 'mask.png')
    edited_mask = mask.copy()
    edited_mask[:] = 255
    edited_mask[151:213, 216:306] = 0
    Image.fromarray(edited_mask, 'L').save(root / 'edit-mask.png')
    preparation = operation('exposure', ev=.015)
    paint = operation(radius=2, spatial_sigma=1.25, range_sigma=.045, iterations=2,
                      levels=10, quantize=.25, edge_amount=.28,
                      edge_threshold=.13, edge_softness=.05, mask='mask.png')
    previous_spec = recipe(SIZES['STY-02'], [image_layer('input.png', [preparation])])
    primary_spec = recipe(SIZES['STY-02'], [image_layer('input.png', [preparation, paint])])
    edited_spec = copy.deepcopy(primary_spec)
    edited_spec['layers'][0]['operations'][1].update(levels=5, quantize=.76, mask='edit-mask.png')
    events = [write_render(root, 'previous-recipe.json', previous_spec, 'previous.png'),
              write_render(root, 'recipe.json', primary_spec, 'output.png'),
              write_render(root, 'edit-recipe.json', edited_spec, 'edited.png')]
    events.append(render(root, 'previous-recipe.json', 'previous-delivery.png', preview=160))
    events.append(render(root, 'recipe.json', 'output-delivery.png', preview=160))
    events.append(wide_edge_control(root, {key: value for key, value in paint.items() if key != 'mask'}))
    save_json(root / 'render-events.json', events)
    contact_sheet(root, [('original / striped textile and authored product', 'input.png'),
                         ('previous / exposure preparation', 'previous.png'),
                         ('result / protected type + simplified fabric', 'output.png'),
                         ('edited / five levels + altered protection mask', 'edited.png')])
    contact_sheet(root, [('previous / actual CLI delivery 160', 'previous-delivery.png'),
                         ('result / actual CLI delivery 160', 'output-delivery.png')],
                  'review/delivery-contact-sheet.png')
    crop_three(root, ('input.png', 'previous.png', 'output.png'), (50, 35, 211, 213),
               'review/critical-product-painted-marks.png', 3)
    crop_three(root, ('input.png', 'previous.png', 'output.png'), (203, 140, 316, 221),
               'review/critical-protected-lettering.png', 5)
    mask_overlay(root, 'input.png', 'mask.png')
    save_json(root / 'regions.json', {
        'texture_roi': [8, 69, 48, 191],
        'glyph_zero_mask_roi': [209, 146, 310, 217],
        'painted_highlight_roi': [71, 43, 191, 181],
        'edge_control': 'edge-control.json',
        'interpretation': 'F1 applies only to the separately authored wide-edge control; it is not a universality claim',
    })
    return {'input': 'input.png',
            'sources': ['input.png', 'mask.png', 'edit-mask.png',
                        'edge-control-input.png', 'edge-control-output.png'],
            'extra_evidence': {'regions': 'regions.json', 'edge_control': 'edge-control.json',
                               'edge_control_recipe': 'edge-control-recipe.json',
                               'edge_control_output': 'edge-control-output.png'}}


def ellipse_masked_gradient(size, box, color0, color1):
    width, height = size
    coverage = aa_ellipse(size, box)
    yy, xx = np.mgrid[:height, :width]
    phase = np.clip(.12 + .57 * xx / max(1, width - 1) + .20 * yy / max(1, height - 1), 0, 1)[..., None]
    colors = np.asarray(color0) * (1 - phase) + np.asarray(color1) * phase
    rgba = np.concatenate((np.clip(np.rint(colors), 0, 255).astype(np.uint8),
                           np.rint(coverage[..., None] * 255).astype(np.uint8)), axis=-1)
    return Image.fromarray(rgba, 'RGBA')


def sty03(root):
    rng = np.random.Generator(np.random.PCG64(SEEDS['STY-03']))
    width, height = SIZES['STY-03']
    yy, xx = np.mgrid[:height, :width]
    backing = np.empty((height, width, 3), dtype=np.float64)
    value = 185 + 31 * yy / (height - 1) + 8 * np.sin(xx / 19)
    backing[..., 0] = value + 7
    backing[..., 1] = value + 3
    backing[..., 2] = value - 2
    backing += rng.normal(0, .25, (height, width, 1))
    set_image = Image.fromarray(np.clip(np.rint(backing), 0, 255).astype(np.uint8), 'RGB')
    draw = ImageDraw.Draw(set_image)
    for x in range(14, width, 30):
        draw.line((x, 94, x + 8, 113), fill=(123, 137, 132), width=1)
    draw.rectangle((5, 5, 24, 18), fill=(232, 231, 218))
    # Stored 120x180 + EXIF 6 becomes the normative oriented 180x120 layer.
    stored = set_image.transpose(Image.Transpose.ROTATE_90)
    exif = Image.Exif()
    exif[274] = 6
    stored.save(root / 'backing.jpg', quality=96, subsampling=0, icc_profile=luma.SRGB, exif=exif)

    toy = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    body = ellipse_masked_gradient((width, height), (32, 13, 148, 114),
                                   (47, 128, 116), (130, 177, 130))
    toy.alpha_composite(body)
    scale = 4
    details = Image.new('RGBA', (width * scale, height * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(details)
    def ellipse(box, fill):
        draw.ellipse(tuple(int(round(value * scale)) for value in box), fill=fill)
    ellipse((39, 5, 70, 35), (72, 143, 117, 255))
    ellipse((111, 5, 142, 35), (91, 156, 119, 255))
    ellipse((51, 47, 126, 105), (183, 190, 143, 255))
    ellipse((70, 48, 108, 72), (216, 202, 157, 255))
    # Eyes and glints are small authored semantic details protected by zero mask.
    ellipse((62, 36, 76, 52), (24, 39, 38, 255))
    ellipse((102, 36, 116, 52), (24, 39, 38, 255))
    ellipse((65, 38, 69, 42), (240, 238, 213, 255))
    ellipse((105, 38, 109, 42), (240, 238, 213, 255))
    ellipse((84, 51, 94, 58), (46, 55, 48, 255))
    draw.arc((80 * scale, 53 * scale, 99 * scale, 68 * scale), 18, 164,
             fill=(80, 83, 64, 255), width=scale)
    details = details.resize((width, height), Image.Resampling.LANCZOS)
    toy.alpha_composite(details)
    pixels = np.asarray(toy).copy()
    pixels[91:113, 3:25, :3] = [255, 0, 255]
    pixels[91:113, 3:25, 3] = 0
    save_rgba(root / 'cutout.png', pixels)

    body_mask = {'shape': 'ellipse', 'bounds': [31, 11, 150, 116], 'feather': 1.5}
    eye_left = {'shape': 'rectangle', 'bounds': [57, 32, 80, 57]}
    eye_right = {'shape': 'rectangle', 'bounds': [97, 32, 120, 57]}
    muzzle = {'shape': 'ellipse', 'bounds': [68, 46, 110, 74]}
    mask_spec = {'combine': 'subtract', 'masks': [body_mask, eye_left, eye_right, muzzle]}
    raster_mask(root, mask_spec, SIZES['STY-03'])
    edited_mask_spec = {'combine': 'subtract', 'masks': [
        {'shape': 'ellipse', 'bounds': [29, 9, 152, 118], 'feather': 1.5}, eye_left, eye_right, muzzle]}
    raster_mask(root, edited_mask_spec, SIZES['STY-03'], 'edit-mask.png')
    preparation = operation('exposure', ev=.015)
    paint_spec = dict(radius=2, spatial_sigma=1.4, range_sigma=.05, iterations=2,
                      levels=4, quantize=.80, edge_amount=.40,
                      edge_threshold=.08, edge_softness=.06)
    paint = operation(**paint_spec, mask=mask_spec)
    original_layers = [image_layer('backing.jpg'), image_layer('cutout.png')]
    previous_layers = [image_layer('backing.jpg'), image_layer('cutout.png', [preparation])]
    primary_layers = [image_layer('backing.jpg'), image_layer('cutout.png', [preparation, paint])]
    edited_layers = copy.deepcopy(primary_layers)
    edited_layers[1]['operations'][1].update(levels=5, quantize=.60, mask=edited_mask_spec)
    events = [write_render(root, 'original-recipe.json', recipe(SIZES['STY-03'], original_layers), 'original.png'),
              write_render(root, 'previous-recipe.json', recipe(SIZES['STY-03'], previous_layers), 'previous.png'),
              write_render(root, 'recipe.json', recipe(SIZES['STY-03'], primary_layers), 'output.png'),
              write_render(root, 'edit-recipe.json', recipe(SIZES['STY-03'], edited_layers), 'edited.png')]
    # Transparent-layer renders are evidence for exact alpha/hidden RGB and for
    # meaningful light/dark backing inspection, separate from the final backing.
    layer_previous = recipe(SIZES['STY-03'], [image_layer('cutout.png', [preparation])])
    layer_primary = recipe(SIZES['STY-03'], [image_layer('cutout.png', [preparation, paint])])
    events.append(write_render(root, 'cutout-previous-recipe.json', layer_previous, 'cutout-previous.png'))
    events.append(write_render(root, 'cutout-recipe.json', layer_primary, 'cutout-output.png'))
    events.append(render(root, 'previous-recipe.json', 'previous-delivery.png', preview=160))
    events.append(render(root, 'recipe.json', 'output-delivery.png', preview=160))
    save_json(root / 'render-events.json', events)
    contact_sheet(root, [('original / EXIF set + transparent toy', 'original.png'),
                         ('previous / exposure preparation', 'previous.png'),
                         ('result / feathered body + exact protected eyes', 'output.png'),
                         ('edited / five levels + altered feathered body mask', 'edited.png')])
    contact_sheet(root, [('previous / actual CLI delivery 160', 'previous-delivery.png'),
                         ('result / actual CLI delivery 160', 'output-delivery.png')],
                  'review/delivery-contact-sheet.png')
    crop_three(root, ('original.png', 'previous.png', 'output.png'), (28, 5, 153, 119),
               'review/critical-face-body.png', 4)
    crop_three(root, ('cutout-previous.png', 'cutout-previous.png', 'cutout-output.png'),
               (25, 3, 155, 120), 'review/critical-transparent-contours.png', 4,
               labels=('original aligned layer', 'previous', 'result'))
    mask_overlay(root, 'original.png', 'mask.png')
    backings = Image.new('RGB', (width * 2 + 24, height * 2 + 54), (20, 26, 29))
    backdraw = ImageDraw.Draw(backings)
    for row, (label, backing_color) in enumerate((('light backing', (239, 235, 219)),
                                                  ('dark backing', (24, 31, 36)))):
        for column, (stage, filename) in enumerate((('previous', 'cutout-previous.png'),
                                                    ('result', 'cutout-output.png'))):
            with Image.open(root / filename) as image:
                foreground = image.convert('RGBA')
            background = Image.new('RGBA', foreground.size, (*backing_color, 255))
            composite = Image.alpha_composite(background, foreground).convert('RGB')
            x, y = column * (width + 24), row * (height + 27) + 20
            backdraw.text((x + 5, y - 15), f'{label} / {stage}', fill=(235, 239, 232))
            backings.paste(composite, (x, y))
    backings.save(root / 'review/light-dark-backings.png')
    save_json(root / 'protection.json', {
        'eye_zero_boxes': [[61, 35, 78, 54], [101, 35, 118, 54]],
        'muzzle_zero_box': [76, 52, 102, 68],
        'hidden_box': [3, 91, 25, 113],
        'hidden_rgba_srgb': [255, 0, 255, 0],
        'mask': mask_spec,
        'backing_review': 'review/light-dark-backings.png',
        'transparent_previous': 'cutout-previous.png',
        'transparent_output': 'cutout-output.png',
    })
    return {'input': 'backing.jpg',
            'sources': ['backing.jpg', 'cutout.png', 'mask.png', 'edit-mask.png'],
            'original': 'original.png', 'original_recipe': 'original-recipe.json',
            'extra_evidence': {'protection': 'protection.json',
                               'transparent_previous_recipe': 'cutout-previous-recipe.json',
                               'transparent_previous': 'cutout-previous.png',
                               'transparent_recipe': 'cutout-recipe.json',
                               'transparent_output': 'cutout-output.png',
                               'light_dark_backings': 'review/light-dark-backings.png'}}


def manifest(fixture_id, root, details):
    payload = {
        'schema_version': 1,
        'id': fixture_id,
        'family': 'stylize',
        'title': TITLES[fixture_id],
        'origin': {
            'kind': 'original-procedural', 'creator': CREATOR,
            'description': TITLES[fixture_id] + '; newly authored vector/analytic regions, seeded materials, masks and set',
            'source_url': None,
        },
        'license_permission': {
            'spdx': 'CC0-1.0',
            'permission': "Authors' CC0 dedication in generate.py; no stock photograph, third-party artwork, model or network source",
            'evidence': '../generate.py license header',
        },
        'attribution': f'{CREATOR} — {TITLES[fixture_id]} (CC0-1.0)',
        'generator': {
            'entry': 'generate.py', 'variant': fixture_id,
            'command': f'python -B generate.py --fixture {fixture_id} --seed {SEEDS[fixture_id]} --out .',
            'dependencies': ['Pillow>=10.1', 'numpy>=1.24'],
            'algorithm_version': 1, 'sha256': sha256(HERE / 'generate.py'),
        },
        'seed': SEEDS[fixture_id],
        'input': details['input'], 'input_sha256': sha256(root / details['input']),
        'source_sha256': {name: sha256(root / name) for name in details['sources']},
        'previous': 'previous.png', 'recipe': 'recipe.json', 'output': 'output.png', 'alternatives': [],
        'runtime': {'python': platform.python_version(), 'pillow': PIL.__version__,
                    'numpy': np.__version__, 'platform': platform.platform()},
        'expected': {'size': SIZES[fixture_id], 'sha256': sha256(root / 'output.png'),
                     'numeric': NUMERIC[fixture_id], 'visual_evidence': VISUAL[fixture_id]},
        'evidence': {
            'contact_sheet': 'review/contact-sheet.png',
            'delivery_contact_sheet': 'review/delivery-contact-sheet.png',
            'native_crops': list(details.get('crops', {
                'STY-01': ['review/critical-leaves-veins.png', 'review/critical-radial-flower.png'],
                'STY-02': ['review/critical-product-painted-marks.png', 'review/critical-protected-lettering.png'],
                'STY-03': ['review/critical-face-body.png', 'review/critical-transparent-contours.png'],
            }[fixture_id])),
            'crop_boxes_native': {
                'STY-01': {'review/critical-leaves-veins.png': [12, 22, 134, 179],
                           'review/critical-radial-flower.png': [161, 15, 231, 81]},
                'STY-02': {'review/critical-product-painted-marks.png': [50, 35, 211, 213],
                           'review/critical-protected-lettering.png': [203, 140, 316, 221]},
                'STY-03': {'review/critical-face-body.png': [28, 5, 153, 119],
                           'review/critical-transparent-contours.png': [25, 3, 155, 120]},
            }[fixture_id],
            'mask_overlay': 'review/mask-overlay.png',
            'previous_recipe': 'previous-recipe.json',
            'previous_delivery': 'previous-delivery.png', 'delivery': 'output-delivery.png',
            'edited_recipe': 'edit-recipe.json', 'edited_output': 'edited.png',
            'events': 'render-events.json', **details.get('extra_evidence', {}),
        },
        'review': {
            'status': 'unreviewed', 'reviewer': None, 'date': None, 'notes': None,
            'required': VISUAL[fixture_id],
            'limitations': 'Implementation-worker self-review is not independent QA or acceptance; no editor parity, neural style or universal structure-identity claim.',
        },
        'performance': {
            'status': 'expensive-stress-opt-in-not-run-by-default',
            'complexity': 'O(HW*iterations*(2*radius+1)^2), two complete OKLab buffers plus 16-row neighborhood tiles',
            'opt_in': 'LUMA_STYLIZE_STRESS=1 python -B -m unittest tests.test_luma_flagship_stylize.StylizationStressTest -v',
            'strategy': '2 MP deterministic source at radius 6 and four iterations; report actual elapsed time and runtime only when explicitly requested; no universal speed guarantee',
        },
    }
    if 'original' in details:
        payload['evidence']['original'] = details['original']
        payload['evidence']['original_recipe'] = details['original_recipe']
    save_json(root / 'manifest.json', payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', choices=tuple(SEEDS), required=True)
    parser.add_argument('--seed', type=int)
    parser.add_argument('--out', type=Path, default=HERE)
    args = parser.parse_args()
    if args.seed is not None and args.seed != SEEDS[args.fixture]:
        raise SystemExit(f'{args.fixture} requires frozen seed {SEEDS[args.fixture]}')
    root = args.out / args.fixture
    root.mkdir(parents=True, exist_ok=True)
    details = {'STY-01': sty01, 'STY-02': sty02, 'STY-03': sty03}[args.fixture](root)
    manifest(args.fixture, root, details)
    print(json.dumps({'fixture': args.fixture, 'output': str(root / 'output.png'),
                      'sha256': sha256(root / 'output.png'), 'review': 'unreviewed'}))


if __name__ == '__main__':
    main()
