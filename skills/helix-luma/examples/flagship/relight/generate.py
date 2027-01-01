#!/usr/bin/env python3
# CC0-1.0 dedication: HelixSkills contributors waive all copyright and related rights in these original fixtures, to the extent permitted by law.
"""Generate REL-01/02/03 locally, render their real chains, and collect evidence."""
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
import tempfile
import time

import numpy as np
import PIL
from PIL import Image, ImageDraw, ImageFilter, ImageOps

HERE = Path(__file__).resolve().parent
SKILL = HERE.parents[2]
REPO = SKILL.parents[1]
SCRIPTS = SKILL / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import luma

CREATOR = 'HelixSkills contributors'
TITLES = {
    'REL-01': 'Warm pool with protected desk badge',
    'REL-02': 'Authored sphere and ribbed matte relief',
    'REL-03': 'Oriented matte paper bird with raw normals',
}
SEEDS = {'REL-01': 601, 'REL-02': 602, 'REL-03': 603}
SIZES = {'REL-01': [240, 160], 'REL-02': [256, 192], 'REL-03': [180, 120]}
VISUAL = {
    'REL-01': ['warm above-left pool preserves directional material grain',
               'protected high-contrast badge and object boundaries remain intact',
               'neutral identity control is visibly and numerically identical',
               'pool reads as gradual illumination rather than a translucent ellipse'],
    'REL-02': ['left/up and right/up branches produce coherent distinct matte relief',
               'sphere grain and rib albedo remain correlated and unsmoothed',
               'original albedo is shown independently beside both lights',
               'no invented cast shadow, reflection or physical-lighting claim'],
    'REL-03': ['wing-only shading respects the antialiased paper boundary',
               'fold direction stays coherent in oriented raster coordinates',
               'no magenta or dark fringe appears at transparent edges',
               'surface and pool stages retain a matte paper appearance'],
}
NUMERIC = {
    'REL-01': ['pool-center-neutral-gain-2e-6', 'outside-radii-exact',
               'zero-and-partial-mask-compositor-reference', 'neutral-control-byte-identity',
               'alpha-and-hidden-rgb-exact', 'edited-region-changes-badge-stays-exact'],
    'REL-02': ['analytic-flat-and-coded-flat-reference-2e-6',
               'two-directions-reverse-symmetric-luminance-sign',
               'eight-known-normal-code-ratios-2e-6', 'normalized-texture-correlation-over-0-98',
               'zero-mask-alpha-hidden-rgb-exact', 'zero-normal-and-zero-denominator-rejected'],
    'REL-03': ['exif6-srgb-backing-oriented-180x120', 'untagged-unprofiled-normal-codes-exact',
               'eight-known-normal-code-ratios-2e-6', 'wing-mask-and-alpha-hidden-rgb-exact',
               'invalid-tagged-and-wrong-size-cli2-no-output', 'source-sha-and-no-overwrite'],
}


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_rgba(path, array):
    Image.fromarray(np.asarray(array, dtype=np.uint8), 'RGBA').save(path)


def operation(name, **parameters):
    return {'op': name, 'version': 1, **parameters}


def recipe(size, layers):
    return {'version': 1, 'size': size, 'layers': layers}


def image_layer(path, operations=None):
    layer = {'type': 'image', 'path': path}
    if operations is not None:
        layer['operations'] = operations
    return layer


def canonical_command(recipe_path, output_path):
    try:
        recipe_name = recipe_path.resolve().relative_to(REPO).as_posix()
        output_name = output_path.resolve().relative_to(REPO).as_posix()
    except ValueError:
        recipe_name, output_name = str(recipe_path), str(output_path)
    return f'python -B skills/helix-luma/scripts/luma.py render {recipe_name} {output_name} --backend cpu'


def render(root, recipe_name, output_name, fresh=True):
    """Run the literal local CPU CLI; fresh generation never overwrites silently."""
    recipe_path = root / recipe_name
    output = root / output_name
    if fresh and output.exists():
        output.unlink()
    argv = [sys.executable, '-B', str(SCRIPTS/'luma.py'), 'render',
            str(recipe_path), str(output), '--backend', 'cpu']
    start = time.perf_counter()
    completed = subprocess.run(argv, text=True, capture_output=True)
    elapsed = time.perf_counter() - start
    if completed.returncode:
        raise RuntimeError(f'render failed ({completed.returncode}): {completed.stderr}')
    return {
        'recipe': recipe_name, 'output': output_name,
        'command': canonical_command(recipe_path, output),
        'argv': argv, 'backend': 'cpu', 'seconds': elapsed,
        'stdout': json.loads(completed.stdout), 'stderr': completed.stderr,
        'output_sha256': sha256(output), 'status': 0,
    }


def write_render(root, recipe_name, spec, output_name):
    save_json(root/recipe_name, spec)
    return render(root, recipe_name, output_name)


def repeat_and_no_overwrite(root, recipe_name, output_name):
    expected = (root/output_name).read_bytes()
    with tempfile.TemporaryDirectory(prefix='helix-relight-repeat-') as directory:
        repeated = Path(directory)/'repeat.png'
        first = render(root, recipe_name, repeated)
        identical = repeated.read_bytes() == expected
        before = repeated.read_bytes()
        second = subprocess.run(first['argv'], text=True, capture_output=True)
        unchanged = second.returncode == 2 and repeated.read_bytes() == before
    if not identical or not unchanged:
        raise RuntimeError(f'repeat/no-overwrite gate failed for {recipe_name}')
    first.update({'output': str(repeated), 'temporary_output_removed': True,
                  'byte_identical_to_committed': identical,
                  'second_existing_output_status': second.returncode,
                  'second_existing_output_unchanged': unchanged,
                  'second_stderr': second.stderr.strip()})
    return first


def display_image(path, backing=(26, 30, 34)):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGBA')
    checker = Image.new('RGBA', image.size, (*backing, 255))
    draw = ImageDraw.Draw(checker)
    step = max(5, min(image.size)//14)
    for y in range(0, image.height, step):
        for x in range(0, image.width, step):
            if (x//step+y//step) % 2:
                alternate = tuple(min(255, channel+18) for channel in backing)
                draw.rectangle((x, y, min(image.width-1, x+step-1),
                                min(image.height-1, y+step-1)), fill=(*alternate, 255))
    return Image.alpha_composite(checker, image).convert('RGB')


def contact_sheet(root, entries, name, cell=(400, 285), columns=3):
    rows = math.ceil(len(entries)/columns)
    sheet = Image.new('RGB', (columns*cell[0], rows*cell[1]), (19, 23, 27))
    draw = ImageDraw.Draw(sheet)
    for index, (label, filename) in enumerate(entries):
        image = display_image(root/filename)
        image.thumbnail((cell[0]-20, cell[1]-38), Image.Resampling.LANCZOS)
        x = (index % columns)*cell[0]
        y = (index // columns)*cell[1]
        sheet.paste(image, (x+(cell[0]-image.width)//2, y+27))
        draw.text((x+10, y+9), label, fill=(232, 235, 235))
    sheet.save(root/name)


def crop_sheet(root, entries, box, name, scale=4):
    tiles = []
    for label, filename in entries:
        with Image.open(root/filename) as source:
            image = ImageOps.exif_transpose(source).convert('RGBA')
        image = display_crop(image, box).resize(
            ((box[2]-box[0])*scale, (box[3]-box[1])*scale), Image.Resampling.NEAREST)
        tile = Image.new('RGB', (image.width, image.height+24), (19, 23, 27))
        tile.paste(image, (0, 24))
        ImageDraw.Draw(tile).text((7, 7), label, fill=(235, 237, 237))
        tiles.append(tile)
    width = sum(tile.width for tile in tiles)+8*(len(tiles)-1)
    sheet = Image.new('RGB', (width, max(tile.height for tile in tiles)), (19, 23, 27))
    x = 0
    for tile in tiles:
        sheet.paste(tile, (x, 0))
        x += tile.width+8
    sheet.save(root/name)


def display_crop(image, box):
    crop = image.crop(box)
    background = Image.new('RGBA', crop.size, (26, 30, 34, 255))
    return Image.alpha_composite(background, crop).convert('RGB')


def mask_overlay(root, mask, size, source_name, output_name, protected=None):
    coverage = luma.coverage(mask, root, size)
    base = np.asarray(display_image(root/source_name), dtype=np.float32)
    tint = np.array([40, 205, 190], dtype=np.float32)
    result = base*(.58+.42*coverage[..., None]) + tint*(.16*coverage[..., None])
    if protected:
        x0, y0, x1, y1 = protected
        result[y0:y1, x0:x1] = base[y0:y1, x0:x1]*.55 + np.array([180, 45, 50])*.45
    Image.fromarray(np.clip(result, 0, 255).astype(np.uint8), 'RGB').save(root/output_name)


def add_visible_grain(array, seed, strength=3.0, directional=.0):
    rng = np.random.Generator(np.random.PCG64(seed))
    noise = rng.normal(0, strength, array.shape[:2]).astype(np.float32)
    if directional:
        yy, xx = np.mgrid[:array.shape[0], :array.shape[1]]
        noise += directional*(np.sin(xx*.71+yy*.113)+.45*np.sin(xx*1.71-yy*.049))
    visible = array[..., 3] > 0
    result = array.copy()
    values = result[..., :3].astype(np.float32)
    values[visible] += noise[visible, None]
    result[..., :3] = np.clip(values, 0, 255).astype(np.uint8)
    return result


def make_rel01(root):
    seed = SEEDS['REL-01']
    rng = np.random.Generator(np.random.PCG64(seed))
    yy, xx = np.mgrid[:160, :240]
    grain = (np.sin(xx*.17+yy*.043)*3.2 + np.sin(xx*.63-yy*.091)*1.6 +
             rng.normal(0, 1.3, (160, 240)))
    desk = np.empty((160, 240, 3), dtype=np.float32)
    for channel, base in enumerate((43, 55, 55)):
        desk[..., channel] = base + grain + xx*(.021+channel*.009) - yy*.018
    desk = Image.fromarray(np.clip(desk, 0, 255).astype(np.uint8), 'RGB')
    draw = ImageDraw.Draw(desk)
    for y in (24, 76, 132):
        draw.line((0, y, 239, y+7), fill=(48, 61, 60), width=1)
    desk.save(root/'desk.png')

    scale = 4
    product = Image.new('RGBA', (240*scale, 160*scale), (139, 119, 119, 0))
    d = ImageDraw.Draw(product)
    def polygon(points, fill):
        d.polygon([(int(x*scale), int(y*scale)) for x, y in points], fill=fill)
    def ellipse(box, fill, outline=None, width=1):
        d.ellipse(tuple(int(v*scale) for v in box), fill=fill, outline=outline, width=width*scale)
    def rectangle(box, fill, outline=None, width=1):
        d.rectangle(tuple(int(v*scale) for v in box), fill=fill, outline=outline, width=width*scale)
    def line(points, fill, width=1):
        d.line([(int(x*scale), int(y*scale)) for x, y in points], fill=fill, width=width*scale)

    # Authored matte product arrangement: notebook, bottle, tape and neutral tokens.
    polygon([(21, 87), (127, 69), (161, 127), (48, 147)], (199, 184, 151, 255))
    polygon([(27, 90), (125, 75), (151, 123), (50, 140)], (221, 207, 175, 255))
    for offset in (0, 10, 20, 30):
        line([(42, 98+offset*.48), (126-offset*.13, 86+offset*.48)], (169, 158, 137, 255))
    rectangle((69, 36, 104, 99), (171, 90, 62, 255))
    ellipse((69, 25, 104, 49), (202, 125, 82, 255))
    rectangle((77, 18, 96, 33), (110, 77, 63, 255))
    ellipse((77, 14, 96, 23), (142, 96, 72, 255))
    ellipse((69, 87, 104, 103), (147, 72, 51, 255))
    ellipse((139, 45, 204, 107), (78, 126, 123, 255))
    ellipse((150, 55, 193, 97), (138, 145, 134, 0))
    ellipse((150, 55, 193, 97), (114, 112, 105, 0))
    ellipse((134, 116, 158, 140), (154, 154, 150, 255))
    ellipse((162, 118, 186, 142), (207, 207, 198, 255))
    rectangle((181, 109, 229, 145), (18, 21, 24, 255))
    rectangle((184, 112, 226, 142), (222, 218, 192, 255))
    rectangle((187, 115, 223, 139), (22, 25, 28, 255))
    for x, height in ((190, 17), (194, 11), (198, 20), (203, 14), (209, 20), (214, 9), (218, 18)):
        rectangle((x, 117, x+1, 117+height), (229, 225, 203, 255))
    product = product.resize((240, 160), Image.Resampling.LANCZOS)
    pixels = np.asarray(product).copy()
    pixels[pixels[..., 3] == 0, :3] = [255, 0, 255]
    pixels = add_visible_grain(pixels, seed+1, 1.5, .8)
    save_rgba(root/'input.png', pixels)

    mask = {'combine': 'subtract', 'masks': [
        {'shape': 'ellipse', 'bounds': [-30, -48, 211, 157], 'feather': 1},
        {'shape': 'rectangle', 'bounds': [179, 107, 231, 147]},
    ]}
    pool = operation('flagship.relight.pool', center=[80, 45], radii=[128, 112],
                     falloff=1.45, ev=.65, light_color='#ffd29a', color_strength=.24, mask=mask)
    primary = recipe([240, 160], [image_layer('desk.png'), image_layer('input.png', [pool])])
    previous = recipe([240, 160], [image_layer('desk.png'), image_layer('input.png')])
    neutral = copy.deepcopy(primary)
    neutral['layers'][1]['operations'][0].update({'ev': 0, 'color_strength': 0,
                                                   'center': [-30, 190], 'radii': [.01, 100000]})
    edited = copy.deepcopy(primary)
    edited['layers'][1]['operations'][0].update({'ev': 1.15, 'center': [60, 42]})
    events = [
        write_render(root, 'previous-recipe.json', previous, 'previous.png'),
        write_render(root, 'recipe.json', primary, 'output.png'),
        write_render(root, 'neutral-recipe.json', neutral, 'neutral-control.png'),
        write_render(root, 'edit-recipe.json', edited, 'edited.png'),
    ]
    events.append(repeat_and_no_overwrite(root, 'recipe.json', 'output.png'))
    save_json(root/'render-events.json', events)
    mask_overlay(root, mask, [240, 160], 'previous.png', 'review/mask-overlay.png', (179, 107, 231, 147))
    contact_sheet(root, [
        ('original matte product albedo', 'input.png'), ('previous / unrelit desk arrangement', 'previous.png'),
        ('result / warm elliptical pool', 'output.png'), ('independent neutral identity control', 'neutral-control.png'),
        ('subtractive mask / red badge protected', 'review/mask-overlay.png'), ('edited ev + center', 'edited.png'),
    ], 'review/contact-sheet.png')
    crop_sheet(root, [('previous', 'previous.png'), ('result', 'output.png')],
               (52, 13, 117, 108), 'review/critical-product.png', 4)
    crop_sheet(root, [('previous', 'previous.png'), ('result', 'output.png')],
               (176, 103, 234, 151), 'review/critical-badge.png', 6)
    return [{
        'id': 'neutral-control', 'input': 'input.png', 'previous': 'previous.png',
        'recipe': 'neutral-recipe.json', 'output': 'neutral-control.png', 'alternative_branch': True,
        'review': {'status': 'unreviewed', 'reviewer': None, 'date': None, 'notes': None},
    }], mask


def write_normal_metadata(root):
    save_json(root/'normal-geometry.json', {
        'encoding': 'n=2*code/255-1; per-pixel normalization in renderer',
        'sphere': {'center': [72, 96], 'radius': 52,
                   'formula': 'nx=(x-72)/52; ny=(y-96)/52; nz=sqrt(max(0,1-nx*nx-ny*ny))'},
        'ribs': {'bounds': [140, 25, 238, 168], 'period': 12, 'amplitude': .72,
                 'formula': 'nx=.72*sin(2*pi*(x-140)/12); ny=0; nz=sqrt(1-nx*nx)'},
        'background': [0, 0, 1],
        'symmetric_probe_coordinates': [[46, 96], [98, 96], [46, 70], [98, 70]],
        'note': 'Original analytic raster geometry; encoded normal 128 is +1/255, never an exact zero convention.',
    })


def make_rel02(root):
    seed = SEEDS['REL-02']
    rng = np.random.Generator(np.random.PCG64(seed))
    yy, xx = np.mgrid[:192, :256]
    x = xx.astype(np.float64)
    y = yy.astype(np.float64)
    albedo = np.zeros((192, 256, 4), dtype=np.uint8)
    texture = rng.normal(0, 2.0, (192, 256))
    for channel, base in enumerate((35, 43, 47)):
        albedo[..., channel] = np.clip(base+texture+yy*.018, 0, 255).astype(np.uint8)
    albedo[..., 3] = 255

    # Rounded transparent card boundary has explicit hidden magenta, not an IBL backdrop.
    card = Image.new('L', (256*3, 192*3), 0)
    ImageDraw.Draw(card).rounded_rectangle((2*3, 2*3, 253*3, 189*3), radius=8*3, fill=255)
    alpha = np.asarray(card.resize((256, 192), Image.Resampling.LANCZOS))
    albedo[..., 3] = alpha
    normals = np.zeros((192, 256, 3), dtype=np.float64)
    normals[..., 2] = 1

    dx = (x-72)/52
    dy = (y-96)/52
    q = dx*dx+dy*dy
    sphere_alpha = np.clip((1-np.sqrt(q))*52+.5, 0, 1)
    sphere = q <= 1+1/52
    sphere_nz = np.sqrt(np.maximum(0, 1-q))
    normals[..., 0][sphere] = dx[sphere]
    normals[..., 1][sphere] = dy[sphere]
    normals[..., 2][sphere] = sphere_nz[sphere]
    sphere_noise = rng.normal(0, 3.1, (192, 256)) + 1.3*np.sin(x*.93+y*.17)
    sphere_color = np.stack((196+sphere_noise, 137+sphere_noise*.8, 83+sphere_noise*.45), axis=-1)
    albedo[..., :3] = np.rint(albedo[..., :3]*(1-sphere_alpha[..., None]) +
                              np.clip(sphere_color, 0, 255)*sphere_alpha[..., None]).astype(np.uint8)

    panel = (xx >= 140) & (xx <= 238) & (yy >= 25) & (yy <= 168)
    phase = 2*math.pi*(x-140)/12
    nx = .72*np.sin(phase)
    panel_nz = np.sqrt(1-nx*nx)
    normals[..., 0][panel] = nx[panel]
    normals[..., 1][panel] = 0
    normals[..., 2][panel] = panel_nz[panel]
    ribs = 8*np.cos(phase)+2.4*np.sin(phase*3)
    panel_noise = rng.normal(0, 1.7, (192, 256))
    panel_color = np.stack((101+ribs*.35+panel_noise, 139+ribs+panel_noise,
                            134+ribs*.8+panel_noise), axis=-1)
    # Antialias only the two vertical panel boundaries; it remains albedo, not baked lighting.
    panel_alpha = np.clip(np.minimum(x-139, 239-x), 0, 1)*np.clip(np.minimum(y-24, 169-y), 0, 1)
    panel_alpha = np.clip(panel_alpha, 0, 1)
    albedo[..., :3] = np.rint(albedo[..., :3]*(1-panel_alpha[..., None]) +
                              np.clip(panel_color, 0, 255)*panel_alpha[..., None]).astype(np.uint8)
    albedo[..., 3] = np.maximum(albedo[..., 3], np.rint(np.maximum(sphere_alpha, panel_alpha)*255).astype(np.uint8))
    albedo[alpha == 0] = [255, 0, 255, 0]
    save_rgba(root/'input.png', albedo)
    codes = np.rint((normals+1)*255/2).astype(np.uint8)
    Image.fromarray(codes, 'RGB').save(root/'normals.png')
    write_normal_metadata(root)

    mask = {'combine': 'union', 'masks': [
        {'shape': 'ellipse', 'bounds': [19, 43, 124, 148]},
        {'shape': 'rectangle', 'bounds': [139, 24, 239, 169]},
    ]}
    left = operation('flagship.relight.surface', normals='normals.png', direction=[-.65, -.45, .75],
                     ambient=.24, diffuse=.76, ev=0, color_strength=0, mask=mask)
    right = copy.deepcopy(left)
    right['direction'] = [.65, -.45, .75]
    primary = recipe([256, 192], [image_layer('input.png', [left])])
    alternative = recipe([256, 192], [image_layer('input.png', [right])])
    previous = recipe([256, 192], [image_layer('input.png')])
    edited = copy.deepcopy(primary)
    edited['layers'][0]['operations'][0]['direction'] = [-.35, .45, .9]
    events = [
        write_render(root, 'previous-recipe.json', previous, 'previous.png'),
        write_render(root, 'recipe.json', primary, 'output.png'),
        write_render(root, 'right-up-recipe.json', alternative, 'right-up.png'),
        write_render(root, 'edit-recipe.json', edited, 'edited.png'),
    ]
    events.append(repeat_and_no_overwrite(root, 'recipe.json', 'output.png'))
    save_json(root/'render-events.json', events)
    mask_overlay(root, mask, [256, 192], 'previous.png', 'review/mask-overlay.png')
    contact_sheet(root, [
        ('original unlit albedo / same previous for both', 'input.png'),
        ('primary / left-up relative matte light', 'output.png'),
        ('independent right-up light', 'right-up.png'),
        ('authored non-color normals (display only)', 'normals.png'),
        ('operation mask / calibration outside protected', 'review/mask-overlay.png'),
        ('edited light direction', 'edited.png'),
    ], 'review/contact-sheet.png')
    crop_sheet(root, [('albedo left/right sides', 'input.png')], (26, 50, 119, 141),
               'review/albedo-left-right.png', 4)
    crop_sheet(root, [('left-up only', 'output.png')], (26, 50, 119, 141),
               'review/left-up-sphere.png', 4)
    crop_sheet(root, [('right-up only', 'right-up.png')], (26, 50, 119, 141),
               'review/right-up-sphere.png', 4)
    crop_sheet(root, [('albedo ribs', 'input.png'), ('left-up ribs', 'output.png'),
                      ('right-up ribs', 'right-up.png')], (139, 35, 240, 148),
               'review/critical-ribs.png', 3)
    return [{
        'id': 'right-up', 'input': 'input.png', 'previous': 'previous.png',
        'recipe': 'right-up-recipe.json', 'output': 'right-up.png', 'alternative_branch': True,
        'review': {'status': 'unreviewed', 'reviewer': None, 'date': None, 'notes': None},
    }], mask


def oriented_jpeg(path, oriented):
    raw = oriented.transpose(Image.Transpose.ROTATE_90)
    exif = raw.getexif()
    exif[274] = 6
    raw.save(path, format='JPEG', quality=96, subsampling=0, exif=exif, icc_profile=luma.SRGB)


def make_rel03(root):
    seed = SEEDS['REL-03']
    rng = np.random.Generator(np.random.PCG64(seed))
    yy, xx = np.mgrid[:120, :180]
    backing = np.empty((120, 180, 3), dtype=np.float32)
    fibers = rng.normal(0, 1.0, (120, 180)) + np.sin(xx*.43+yy*.07)*.8
    for channel, base in enumerate((45, 54, 62)):
        backing[..., channel] = base + fibers + yy*.03 + xx*.012
    backing_image = Image.fromarray(np.clip(backing, 0, 255).astype(np.uint8), 'RGB')
    bd = ImageDraw.Draw(backing_image)
    for y in (17, 99):
        bd.line((0, y, 179, y+3), fill=(49, 59, 67), width=1)
    oriented_jpeg(root/'backing.jpg', backing_image)

    scale = 4
    bird = Image.new('RGBA', (180*scale, 120*scale), (182, 174, 157, 0))
    d = ImageDraw.Draw(bird)
    def poly(points, color):
        d.polygon([(round(x*scale), round(y*scale)) for x, y in points], fill=(*color, 255))
    # Folded matte paper bird: separate albedo facets, no specular or cast shadow.
    poly([(18, 68), (72, 18), (87, 61), (59, 93)], (222, 215, 193))  # left wing
    poly([(87, 61), (145, 27), (124, 92), (61, 93)], (194, 203, 190))  # right wing
    poly([(59, 93), (87, 61), (124, 92), (95, 103)], (229, 218, 190))  # body
    poly([(87, 61), (105, 43), (133, 49), (112, 60)], (211, 216, 200))  # neck/head
    poly([(132, 48), (153, 53), (132, 56)], (174, 113, 76))  # matte beak
    poly([(61, 92), (41, 110), (77, 100)], (185, 192, 178))  # tail
    # Subtle crease lines are material marks, not generated shadows.
    d.line([(72*scale, 18*scale), (87*scale, 61*scale), (59*scale, 93*scale)],
           fill=(176, 171, 155, 255), width=scale)
    d.line([(87*scale, 61*scale), (124*scale, 92*scale)],
           fill=(158, 169, 158, 255), width=scale)
    bird = bird.resize((180, 120), Image.Resampling.LANCZOS)
    pixels = np.asarray(bird).copy()
    pixels[pixels[..., 3] == 0, :3] = [255, 0, 255]
    pixels = add_visible_grain(pixels, seed+1, .8, .35)
    save_rgba(root/'cutout.png', pixels)

    normals = np.zeros((120, 180, 3), dtype=np.float64)
    normals[:] = [0, 0, 1]
    regions = [
        ([(18, 68), (72, 18), (87, 61), (59, 93)], [-.28, .13, .95]),
        ([(87, 61), (145, 27), (124, 92), (61, 93)], [.24, -.08, .97]),
        ([(59, 93), (87, 61), (124, 92), (95, 103)], [0, -.22, .98]),
        ([(87, 61), (105, 43), (133, 49), (112, 60)], [.12, -.28, .95]),
    ]
    for points, vector in regions:
        region = Image.new('L', (180, 120), 0)
        ImageDraw.Draw(region).polygon(points, fill=255)
        vector = np.asarray(vector, dtype=np.float64)
        vector /= np.linalg.norm(vector)
        normals[np.asarray(region) > 0] = vector
    codes = np.rint((normals+1)*255/2).astype(np.uint8)
    Image.fromarray(codes, 'RGB').save(root/'normals.png')
    save_json(root/'normal-geometry.json', {
        'encoding': 'untagged 8-bit RGB; n=2*code/255-1; normalized per sample',
        'coordinate_space': 'oriented 180x120 receiver raster; no EXIF vector rotation or ICC conversion',
        'regions': [{'polygon': points, 'analytic_direction': vector} for points, vector in regions],
        'background': [0, 0, 1], 'icc_profile': None, 'alpha': False,
    })

    wing_mask = {'shape': 'polygon', 'points': [[16, 69], [72, 16], [90, 61], [59, 96]], 'feather': 1.4}
    surface = operation('flagship.relight.surface', normals='normals.png', direction=[-.35, -.45, .82],
                        ambient=.35, diffuse=.65, ev=.03, light_color='#c8dcff',
                        color_strength=.18, mask=wing_mask)
    pool = operation('flagship.relight.pool', center=[75, 42], radii=[95, 68], falloff=2,
                     ev=.25, light_color='#fff0d6', color_strength=.08)
    previous = recipe([180, 120], [image_layer('backing.jpg'), image_layer('cutout.png')])
    surface_only = recipe([180, 120], [image_layer('backing.jpg'), image_layer('cutout.png', [surface])])
    primary = recipe([180, 120], [image_layer('backing.jpg'), image_layer('cutout.png', [surface, pool])])
    edited = copy.deepcopy(primary)
    edited['layers'][1]['operations'][0]['direction'] = [.25, -.45, .9]
    events = [
        write_render(root, 'previous-recipe.json', previous, 'previous.png'),
        write_render(root, 'surface-recipe.json', surface_only, 'surface-stage.png'),
        write_render(root, 'recipe.json', primary, 'output.png'),
        write_render(root, 'edit-recipe.json', edited, 'edited.png'),
    ]
    events.append(repeat_and_no_overwrite(root, 'recipe.json', 'output.png'))
    save_json(root/'render-events.json', events)
    mask_overlay(root, wing_mask, [180, 120], 'previous.png', 'review/mask-overlay.png')
    contact_sheet(root, [
        ('original paper-bird albedo / hidden magenta', 'cutout.png'),
        ('EXIF-6 sRGB backing / oriented view', 'backing.jpg'),
        ('previous / original backing + cutout', 'previous.png'),
        ('stage 1 / cool wing surface only', 'surface-stage.png'),
        ('result / surface then separate low pool', 'output.png'),
        ('raw aligned normals (display only)', 'normals.png'),
        ('wing-only feathered mask', 'review/mask-overlay.png'),
        ('edited fold-light direction; pool unchanged', 'edited.png'),
    ], 'review/contact-sheet.png', columns=3)
    crop_sheet(root, [('previous', 'previous.png'), ('surface', 'surface-stage.png'),
                      ('final', 'output.png')], (12, 12, 99, 102),
               'review/critical-wing.png', 4)
    crop_sheet(root, [('previous', 'previous.png'), ('result', 'output.png')],
               (96, 32, 159, 105), 'review/critical-fold.png', 4)
    return [], wing_mask


def runtime():
    return {'python': platform.python_version(), 'pillow': PIL.__version__,
            'numpy': np.__version__, 'platform': platform.platform()}


def manifest(root, fixture_id, alternatives, mask):
    primary_output = root/'output.png'
    expected = {'size': SIZES[fixture_id], 'sha256': sha256(primary_output),
                'numeric': NUMERIC[fixture_id], 'visual_evidence': VISUAL[fixture_id]}
    for alternative in alternatives:
        alternative['expected'] = {
            'size': SIZES[fixture_id], 'sha256': sha256(root/alternative['output']),
            'numeric': NUMERIC[fixture_id], 'visual_evidence': VISUAL[fixture_id],
        }
        alternative['review']['render_command'] = canonical_command(
            root/alternative['recipe'], root/alternative['output'])
        alternative['review']['limitations'] = 'Implementation-worker review only; no independent QA.'
    input_name = {'REL-01': 'input.png', 'REL-02': 'input.png', 'REL-03': 'cutout.png'}[fixture_id]
    auxiliary = {
        'REL-01': {'desk': 'desk.png'},
        'REL-02': {'normals': 'normals.png', 'normal_geometry': 'normal-geometry.json'},
        'REL-03': {'backing': 'backing.jpg', 'normals': 'normals.png',
                   'normal_geometry': 'normal-geometry.json', 'surface_stage': 'surface-stage.png'},
    }[fixture_id]
    crops = {
        'REL-01': ['review/critical-product.png', 'review/critical-badge.png'],
        'REL-02': ['review/albedo-left-right.png', 'review/left-up-sphere.png',
                   'review/right-up-sphere.png', 'review/critical-ribs.png'],
        'REL-03': ['review/critical-wing.png', 'review/critical-fold.png'],
    }[fixture_id]
    value = {
        'schema_version': 1, 'id': fixture_id, 'family': 'relight', 'title': TITLES[fixture_id],
        'origin': {'kind': 'original-procedural', 'creator': CREATOR,
                   'description': TITLES[fixture_id]+'; all raster content and geometry generated locally without downloads',
                   'source_url': None},
        'license_permission': {'spdx': 'CC0-1.0', 'permission': 'Dedicated by the generator author header',
                               'evidence': 'generate.py license header'},
        'attribution': f'{CREATOR} — {TITLES[fixture_id]} (CC0-1.0)',
        'generator': {'entry': '../generate.py', 'variant': fixture_id,
                      'command': f'python -B generate.py --fixture {fixture_id} --seed {SEEDS[fixture_id]} --out .',
                      'dependencies': ['Pillow>=10.1', 'numpy>=1.24'], 'algorithm_version': 1,
                      'sha256': sha256(HERE/'generate.py')},
        'dependency_lock': runtime(), 'seed': SEEDS[fixture_id], 'input': input_name,
        'input_sha256': sha256(root/input_name),
        'auxiliary_inputs': {key: {'path': path, 'sha256': sha256(root/path)}
                             for key, path in auxiliary.items()},
        'previous': 'previous.png', 'recipe': 'recipe.json', 'output': 'output.png',
        'alternatives': alternatives, 'runtime': runtime(), 'expected': expected,
        'operation_metadata': {
            'mask': mask, 'matte_approximation': True,
            'physical_light_transport': False, 'downloaded_assets': 0,
            'normal_maps': 1 if fixture_id != 'REL-01' else 0,
            'normal_map_profile_default': None if fixture_id != 'REL-01' else 'not-applicable',
            'normal_map_alpha_default': False if fixture_id != 'REL-01' else 'not-applicable',
        },
        'evidence': {'contact_sheet': 'review/contact-sheet.png', 'native_crops': crops,
                     'mask_overlay': 'review/mask-overlay.png', 'previous_recipe': 'previous-recipe.json',
                     'edited_recipe': 'edit-recipe.json', 'edited_output': 'edited.png',
                     'events': 'render-events.json'},
        'review': {'status': 'unreviewed', 'reviewer': None, 'date': None, 'notes': None},
    }
    save_json(root/'manifest.json', value)


def generate(fixture_id, out):
    root = out if out.name == fixture_id else out/fixture_id
    root.mkdir(parents=True, exist_ok=True)
    (root/'review').mkdir(exist_ok=True)
    alternatives, mask = {'REL-01': make_rel01, 'REL-02': make_rel02, 'REL-03': make_rel03}[fixture_id](root)
    manifest(root, fixture_id, alternatives, mask)
    print(json.dumps({'fixture': fixture_id, 'output': str(root/'output.png'),
                      'sha256': sha256(root/'output.png'), 'review': 'unreviewed'}))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', choices=tuple(TITLES))
    parser.add_argument('--seed', type=int)
    parser.add_argument('--out', type=Path, default=HERE)
    args = parser.parse_args(argv)
    for fixture_id in ([args.fixture] if args.fixture else list(TITLES)):
        if args.seed is not None and args.seed != SEEDS[fixture_id]:
            parser.error(f'{fixture_id} requires normative seed {SEEDS[fixture_id]}')
        generate(fixture_id, args.out.resolve())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
