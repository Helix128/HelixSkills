#!/usr/bin/env python3
"""Render version 1 local recipes. Colors at the file boundary are sRGB."""
import argparse
import io
import json
import math
import os
import struct
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageDraw, ImageFilter, ImageFont, ImageOps

_profile = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
# LittleCMS timestamps this synthetic profile; fix its header date for repeatable PNGs.
SRGB = _profile[:24] + struct.pack('>6H', 2000, 1, 1, 0, 0, 0) + _profile[36:]


def linear(rgb):
    return np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)


def encoded(rgb):
    rgb = np.clip(rgb, 0, 1)
    return np.where(rgb <= .0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - .055)


def load(path):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source)
        profile = source.info.get('icc_profile')
        if image.mode.startswith('I;16'):
            # Pillow's generic L conversion clips 16-bit samples at 255.
            pixels = np.asarray(image, dtype=np.uint32)
            transparent = image.info.get('transparency')
            alpha = Image.new('L', image.size, 255)
            if isinstance(transparent, int):
                alpha = Image.fromarray(np.where(pixels == transparent, 0, 255).astype(np.uint8))
            image = Image.fromarray(((pixels * 255 + 32767) // 65535).astype(np.uint8))
        elif image.mode in ('I', 'F'):
            raise ValueError(f'{image.mode} source requires an explicit tone mapping to 8-bit: {path}')
        else:
            alpha = image.convert('RGBA').getchannel('A')
        if profile:
            try:
                source_profile = ImageCms.ImageCmsProfile(io.BytesIO(profile))
                if image.mode in ('L', 'LA', '1'):
                    color = image.convert('L')
                elif image.mode in ('RGB', 'CMYK', 'LAB'):
                    color = image
                else:
                    color = image.convert('RGB')
                color = ImageCms.profileToProfile(color, source_profile, ImageCms.ImageCmsProfile(io.BytesIO(SRGB)), outputMode='RGB')
            except (OSError, ValueError, ImageCms.PyCMSError) as exc:
                raise ValueError(f'invalid or unsupported ICC profile: {path}') from exc
        else:
            color = image.convert('RGB')
        color.putalpha(alpha)
        data = np.asarray(color, dtype=np.float32) / 255
        data[..., :3] = linear(data[..., :3])
        return data


def png_image(data):
    data = np.clip(data, 0, 1).copy()
    data[..., :3] = encoded(data[..., :3])
    return Image.fromarray(np.rint(data * 255).astype(np.uint8), 'RGBA')


def premultiply(data):
    out = data.copy()
    out[..., :3] *= out[..., 3:4]
    return out


def straight(data):
    out = data.copy()
    np.divide(out[..., :3], out[..., 3:4], out=out[..., :3], where=out[..., 3:4] > 0)
    out[..., :3][out[..., 3] <= 0] = 0
    return out


def resize(data, size):
    p = premultiply(data)
    channels = [np.asarray(Image.fromarray(p[..., i], mode='F').resize(tuple(size), Image.Resampling.LANCZOS), dtype=np.float32) for i in range(4)]
    return straight(np.clip(np.stack(channels, axis=-1), 0, 1))


def rotate(data, angle):
    p = premultiply(data)
    channels = [np.asarray(Image.fromarray(p[..., i], mode='F').rotate(angle, resample=Image.Resampling.BICUBIC, expand=True), dtype=np.float32) for i in range(4)]
    return straight(np.clip(np.stack(channels, axis=-1), 0, 1))


def pair(value, name, positive=False):
    if not isinstance(value, (list, tuple)) or len(value) != 2 or any(isinstance(x, bool) or not isinstance(x, int) or (positive and x <= 0) for x in value):
        raise ValueError(f'{name} must be two {"positive " if positive else ""}integers')
    if positive and value[0] * value[1] > 100_000_000:
        raise ValueError(f'{name} exceeds pixel limit')
    return value


def number(value, name, minimum=None, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
        raise ValueError(f'invalid {name}')
    return value


def resource(root, value):
    if not isinstance(value, str) or not value:
        raise ValueError('resource path must be a nonempty string')
    return root / value


def color(value):
    from PIL import ImageColor
    try:
        return ImageColor.getcolor(value, 'RGBA') if isinstance(value, str) else tuple(value)
    except (ValueError, TypeError) as exc:
        raise ValueError('invalid color') from exc


def layer_image(layer, root):
    kind = layer.get('type')
    if kind in ('image', 'graphic'):
        return load(resource(root, layer.get('path')))
    if kind not in ('shape', 'text'):
        raise ValueError(f'unknown layer type: {kind}')
    size = pair(layer.get('size'), 'layer size', True)
    im = Image.new('RGBA', tuple(size))
    draw = ImageDraw.Draw(im)
    fill = color(layer.get('color', '#000000'))
    if kind == 'shape':
        shape = layer.get('shape', 'rectangle')
        if shape == 'rectangle':
            draw.rectangle((0, 0, size[0] - 1, size[1] - 1), fill=fill)
        elif shape == 'ellipse':
            draw.ellipse((0, 0, size[0] - 1, size[1] - 1), fill=fill)
        else:
            raise ValueError(f'unknown shape: {shape}')
    else:
        if not isinstance(layer.get('text'), str):
            raise ValueError('text must be a string')
        font_size = number(layer.get('font_size', 24), 'font_size', 1)
        if not isinstance(font_size, int):
            raise ValueError('font_size must be an integer')
        font = ImageFont.truetype(str(resource(root, layer['font'])), font_size) if 'font' in layer else ImageFont.load_default(size=font_size)
        draw.multiline_text((0, 0), layer['text'], font=font, fill=fill, align=layer.get('align', 'left'), spacing=number(layer.get('spacing', 4), 'spacing', 0))
    data = np.asarray(im, dtype=np.float32) / 255
    data[..., :3] = linear(data[..., :3])
    return data


def coverage(spec, root, size):
    if isinstance(spec, str):
        spec = {'path': spec}
    if not isinstance(spec, dict):
        raise ValueError('mask must be a path or object')
    if 'combine' in spec:
        mode = spec['combine']
        masks = spec.get('masks')
        if mode not in ('union', 'intersect', 'subtract') or not isinstance(masks, list) or len(masks) < 2:
            raise ValueError('mask combine needs a valid mode and at least two masks')
        mask = coverage(masks[0], root, size)
        if mode == 'subtract':
            removed = np.zeros_like(mask)
            for part in masks[1:]:
                removed = np.maximum(removed, coverage(part, root, size))
            mask = np.clip(mask - removed, 0, 1)
        else:
            operation = np.maximum if mode == 'union' else np.minimum
            for part in masks[1:]:
                mask = operation(mask, coverage(part, root, size))
    elif 'select' in spec:
        import selection
        pixels = load(resource(root, spec.get('source')))
        if pixels.shape[:2] != (size[1], size[0]):
            raise ValueError('selection dimensions must match layer')
        rgba = np.rint(np.concatenate((encoded(pixels[..., :3]), pixels[..., 3:4]), axis=2) * 255).astype(np.uint8)
        if spec['select'] == 'wand':
            mask = selection.wand(rgba, spec.get('seeds'), spec.get('tolerance'))
        elif spec['select'] == 'grabcut':
            foreground = coverage(spec['foreground'], root, size) if 'foreground' in spec else None
            background = coverage(spec['background'], root, size) if 'background' in spec else None
            mask = selection.grabcut(rgba, spec.get('bounds'), foreground, background)
        else:
            raise ValueError('unknown selection method')
    elif 'path' in spec:
        pixels = load(resource(root, spec['path']))
        if pixels.shape[:2] != (size[1], size[0]):
            raise ValueError('mask dimensions must match layer')
        mask = encoded(pixels[..., 0]) * pixels[..., 3]
    else:
        shape = spec.get('shape')
        if shape not in ('rectangle', 'ellipse', 'polygon'):
            raise ValueError('unknown mask shape')
        scale = 4
        image = Image.new('L', (size[0]*scale, size[1]*scale))
        draw = ImageDraw.Draw(image)
        if shape == 'polygon':
            points = spec.get('points')
            if not isinstance(points, list) or len(points) < 3:
                raise ValueError('polygon needs at least three points')
            coords = [tuple(v*scale for v in pair(point, 'mask point')) for point in points]
            draw.polygon(coords, fill=255)
        else:
            bounds = spec.get('bounds')
            if not isinstance(bounds, list) or len(bounds) != 4 or any(isinstance(v, bool) or not isinstance(v, int) for v in bounds) or bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
                raise ValueError('mask bounds must be [left, top, right, bottom]')
            box = tuple(v*scale for v in bounds)
            (draw.rectangle if shape == 'rectangle' else draw.ellipse)(box, fill=255)
        image = image.resize(tuple(size), Image.Resampling.LANCZOS)
        mask = np.asarray(image, dtype=np.float32) / 255
    feather = number(spec.get('feather', 0), 'mask feather', 0)
    if feather:
        mask = np.asarray(Image.fromarray(np.rint(mask*255).astype(np.uint8), mode='L').filter(ImageFilter.GaussianBlur(feather)), dtype=np.float32) / 255
    invert = spec.get('invert', False)
    if not isinstance(invert, bool):
        raise ValueError('mask invert must be boolean')
    return np.clip(1-mask if invert else mask, 0, 1)


def blend(dst, src, mode='normal', opacity=1):
    if mode not in ('normal', 'multiply', 'screen', 'overlay'):
        raise ValueError(f'unknown blend mode: {mode}')
    if opacity == 0:
        return dst.copy()
    a = src[..., 3:4] * opacity
    b = dst[..., 3:4]
    s, d = src[..., :3], dst[..., :3]
    mixed = {'normal': lambda: s, 'multiply': lambda: s*d, 'screen': lambda: s+d-s*d, 'overlay': lambda: np.where(d <= .5, 2*s*d, 1-2*(1-s)*(1-d))}[mode]()
    out_a = a + b * (1-a)
    premul = (1-a)*b*d + (1-b)*a*s + a*b*mixed
    rgb = np.divide(premul, out_a, out=np.zeros_like(premul), where=out_a > 0)
    out = np.concatenate((rgb, out_a), axis=-1)
    # Preserve hidden color when no other layer contributes.
    out = np.where((a == 0) & (b == 0), np.where(src[..., 3:4] == 0, src, dst), out)
    return out


def render(recipe, root, mode='auto'):
    if not isinstance(recipe, dict) or recipe.get('version') != 1:
        raise ValueError('recipe version must be 1')
    width, height = pair(recipe.get('size'), 'size', True)
    layers = recipe.get('layers')
    if not isinstance(layers, list):
        raise ValueError('layers must be a list')
    canvas = np.zeros((height, width, 4), dtype=np.float32)
    events = []
    for layer in layers:
        if not isinstance(layer, dict):
            raise ValueError('layer must be an object')
        data = layer_image(layer, root)
        if 'crop' in layer:
            crop = layer['crop']
            if not isinstance(crop, list) or len(crop) != 4 or any(isinstance(v, bool) or not isinstance(v, int) for v in crop):
                raise ValueError('crop must be [left, top, right, bottom] integers')
            x0, y0, x1, y1 = crop
            if not (0 <= x0 < x1 <= data.shape[1] and 0 <= y0 < y1 <= data.shape[0]):
                raise ValueError('crop is outside layer')
            data = data[y0:y1, x0:x1].copy()
        operations = layer.get('operations', [])
        if not isinstance(operations, list):
            raise ValueError('operations must be a list')
        for op in operations:
            if not isinstance(op, dict) or not isinstance(op.get('op'), str):
                raise ValueError('operation must have an op name')
            flagship_record = None
            if op['op'].startswith('flagship.'):
                from flagship import registry as flagship_registry
                flagship_record = flagship_registry.validate(op)
            mask = coverage(op['mask'], root, [data.shape[1], data.shape[0]]) if 'mask' in op else None
            original = data.copy()
            if op['op'] == 'exposure':
                ev = number(op.get('ev'), 'ev', -32, 32)
                def cpu(image, record):
                    result = image.copy()
                    result[..., :3] = np.clip(result[..., :3] * (2 ** record['ev']), 0, 1)
                    return result
            else:
                try:
                    import effects
                except ImportError as exc:
                    raise ValueError(f'unsupported operation: {op["op"]}') from exc
                def cpu(image, record):
                    return effects.apply(image, record, root)
            try:
                import backend
            except ImportError:
                if mode == 'gpu':
                    raise ValueError('GPU backend unavailable')
                changed = cpu(data, op)
                event = {'backend': 'cpu', 'reason': 'optional backend unavailable', 'op': op['op']}
            else:
                changed, event = backend.select(data, op, cpu, mode)
            if not isinstance(changed, np.ndarray) or changed.shape != data.shape or not np.isfinite(changed).all():
                raise ValueError('operation returned invalid image')
            if mask is not None:
                # Interpolate filtered results in premultiplied linear light, then restore protected pixels exactly.
                m = mask[..., None]
                data = straight(premultiply(changed)*m + premultiply(data)*(1-m))
                data[mask == 0] = original[mask == 0]
            else:
                data = changed
            if flagship_record is not None:
                event['algorithm_version'] = flagship_record['algorithm_version']
            events.append(event)
        if 'mask' in layer:
            data = data.copy()
            data[..., 3] *= coverage(layer['mask'], root, [data.shape[1], data.shape[0]])
        transform = layer.get('transform', {})
        if not isinstance(transform, dict):
            raise ValueError('transform must be an object')
        if 'scale' in transform:
            scale = number(transform['scale'], 'scale', 0.000001)
            new_size = [max(1, round(data.shape[1]*scale)), max(1, round(data.shape[0]*scale))]
            pair(new_size, 'scaled size', True)
            data = resize(data, new_size)
        if 'rotate' in transform:
            angle = number(transform['rotate'], 'rotate')
            radians = math.radians(angle % 360)
            rotated_size = [math.ceil(abs(data.shape[1]*math.cos(radians)) + abs(data.shape[0]*math.sin(radians))) + 2, math.ceil(abs(data.shape[1]*math.sin(radians)) + abs(data.shape[0]*math.cos(radians))) + 2]
            pair(rotated_size, 'rotated size', True)
            data = rotate(data, angle)
        x, y = pair(layer.get('position', [0, 0]), 'position')
        opacity = number(layer.get('opacity', 1), 'opacity', 0, 1)
        styles = layer.get('styles', [])
        if not isinstance(styles, list):
            raise ValueError('styles must be a list')
        above = []
        for style in styles:
            if not isinstance(style, dict):
                raise ValueError('layer style must be an object')
            if style.get('type') != 'shadow':
                try:
                    import effects
                    styled, offset, placement = effects.layer_style(data, style, root)
                except (ImportError, AttributeError) as exc:
                    raise ValueError('unknown layer style') from exc
                dx, dy = pair(offset, 'style offset')
                if not isinstance(styled, np.ndarray) or styled.ndim != 3 or styled.shape[2] != 4 or not np.isfinite(styled).all() or placement not in ('below', 'above'):
                    raise ValueError('invalid layer style result')
                if placement == 'above':
                    above.append((styled, x + dx, y + dy))
                    continue
                sx, sy = x + dx, y + dy
                ax, ay, bx, by = max(sx, 0), max(sy, 0), min(sx+styled.shape[1], width), min(sy+styled.shape[0], height)
                if bx > ax and by > ay:
                    canvas[ay:by, ax:bx] = blend(canvas[ay:by, ax:bx], styled[ay-sy:by-sy, ax-sx:bx-sx], opacity=opacity)
                continue
            dx, dy = pair(style.get('offset', [0, 0]), 'shadow offset')
            radius = number(style.get('blur', 0), 'shadow blur', 0)
            rgba = color(style.get('color', '#00000080'))
            if len(rgba) != 4:
                raise ValueError('shadow color must be RGBA')
            pad = math.ceil(radius * 3)
            pair([data.shape[1] + 2*pad, data.shape[0] + 2*pad], 'shadow size', True)
            source_alpha = Image.fromarray(np.rint(np.clip(data[..., 3], 0, 1)*255).astype(np.uint8), 'L')
            alpha_image = Image.new('L', (data.shape[1] + 2*pad, data.shape[0] + 2*pad))
            alpha_image.paste(source_alpha, (pad, pad))
            alpha = np.asarray(alpha_image.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32) / 255 * (rgba[3] / 255)
            shadow = np.empty((*alpha.shape, 4), dtype=np.float32)
            shadow[..., :3] = linear(np.asarray(rgba[:3], dtype=np.float32) / 255)
            shadow[..., 3] = alpha
            sx, sy = x + dx - pad, y + dy - pad
            ax, ay, bx, by = max(sx, 0), max(sy, 0), min(sx+shadow.shape[1], width), min(sy+shadow.shape[0], height)
            if bx > ax and by > ay:
                canvas[ay:by, ax:bx] = blend(canvas[ay:by, ax:bx], shadow[ay-sy:by-sy, ax-sx:bx-sx], opacity=opacity)
        blend_mode = layer.get('blend', 'normal')
        x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x+data.shape[1], width), min(y+data.shape[0], height)
        if x1 > x0 and y1 > y0:
            src = data[y0-y:y1-y, x0-x:x1-x]
            canvas[y0:y1, x0:x1] = blend(canvas[y0:y1, x0:x1], src, blend_mode, opacity)
        for styled, sx, sy in above:
            ax, ay, bx, by = max(sx, 0), max(sy, 0), min(sx+styled.shape[1], width), min(sy+styled.shape[0], height)
            if bx > ax and by > ay:
                canvas[ay:by, ax:bx] = blend(canvas[ay:by, ax:bx], styled[ay-sy:by-sy, ax-sx:bx-sx], opacity=opacity)
    return canvas, events


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    inspect = sub.add_parser('inspect')
    inspect.add_argument('input')
    mask_output = sub.add_parser('mask')
    mask_output.add_argument('recipe')
    mask_output.add_argument('output')
    output = sub.add_parser('render')
    output.add_argument('recipe')
    output.add_argument('output')
    output.add_argument('--preview', type=int)
    output.add_argument('--backend', choices=('auto', 'cpu', 'gpu'), default='auto')
    sub.add_parser('catalog', add_help=False)
    args, rest = parser.parse_known_args(argv)
    if args.command == 'catalog':
        try:
            import catalog
        except ImportError as exc:
            parser.error(f'catalog unavailable: {exc}')
        return catalog.main(rest)
    if rest:
        parser.error('unrecognized arguments: ' + ' '.join(rest))
    try:
        if args.command == 'inspect':
            with Image.open(args.input) as im:
                oriented = ImageOps.exif_transpose(im)
                print(json.dumps({'size': list(oriented.size), 'mode': im.mode, 'format': im.format, 'icc': bool(im.info.get('icc_profile')), 'orientation': im.getexif().get(274, 1)}))
            return 0
        path = Path(args.recipe)
        with path.open(encoding='utf-8') as f:
            recipe = json.load(f)
        if Path(args.output).suffix.lower() != '.png':
            raise ValueError('output must be a PNG file')
        if args.command == 'render' and args.preview is not None and args.preview <= 0:
            raise ValueError('preview must be positive')
        if args.command == 'mask':
            size = pair(recipe.get('size'), 'mask size', True)
            mask = coverage(recipe.get('mask'), path.resolve().parent, size)
            image = Image.fromarray(np.rint(mask * 255).astype(np.uint8))
            events = []
        else:
            data, events = render(recipe, path.resolve().parent, args.backend)
            image = None
        if args.command == 'render' and args.preview and max(data.shape[:2]) > args.preview:
            factor = args.preview / max(data.shape[:2])
            data = resize(data, [max(1, round(data.shape[1]*factor)), max(1, round(data.shape[0]*factor))])
        if image is None:
            image = png_image(data)
        # Link a complete neighboring temporary file without replacing existing paths.
        destination = Path(args.output)
        fd, temporary = tempfile.mkstemp(prefix='.luma-', suffix='.png', dir=destination.parent)
        try:
            with os.fdopen(fd, 'wb') as f:
                if args.command == 'mask':
                    image.save(f, format='PNG')
                else:
                    image.save(f, format='PNG', icc_profile=SRGB)
            os.link(temporary, destination)
        finally:
            os.unlink(temporary)
        print(json.dumps({'output': args.output, 'size': list(image.size), 'events': events}))
        return 0
    except (ValueError, OSError, TypeError, KeyError, json.JSONDecodeError) as exc:
        parser.exit(2, f'luma: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
