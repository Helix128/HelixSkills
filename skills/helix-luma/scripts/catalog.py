#!/usr/bin/env python3
"""Search the editor catalog and generate Luma recipes.

Examples: luma.py catalog search blur; luma.py catalog counts;
          luma.py catalog recipe 'Photoshop/Filters/Gaussian Blur' input.png > recipe.json
Render the recipe with: luma.py render recipe.json output.png --backend cpu
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from PIL import Image, ImageOps


def entries():
    return json.loads(Path(__file__).with_name('catalog.json').read_text(encoding='utf-8'))['entries']


def recipe(entry, image):
    if entry['state'] not in ('local', 'approximate'):
        raise ValueError('this entry has no local recipe')
    image = Path(image).resolve(strict=True)
    with Image.open(image) as source:
        width, height = ImageOps.exif_transpose(source).size
    layer = {'type': 'image', 'path': str(image)}
    spec = entry['recipe']
    if 'operation' in spec:
        layer['operations'] = [spec['operation']]
    else:
        layer['styles'] = [spec['style']]
    return {'version': 1, 'size': [width, height], 'layers': [layer]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    search = sub.add_parser('search', help='search labels, routes, controls and sources')
    search.add_argument('query', nargs='?', default='')
    search.add_argument('--state', choices=['local', 'approximate', 'dependency', 'retired', 'navigation'])
    sub.add_parser('counts', help='count canonical entries by state and backend')
    generate = sub.add_parser('recipe', help='print a complete recipe to stdout')
    generate.add_argument('id', help='exact catalog ID from search')
    generate.add_argument('image', help='input image path')
    args = parser.parse_args(argv)
    catalog = entries()
    if args.command == 'search':
        query = args.query.casefold()
        result = [e for e in catalog if (not args.state or e['state'] == args.state) and query in json.dumps(e, ensure_ascii=False).casefold()]
    elif args.command == 'counts':
        result = {'entries': len(catalog), 'memberships': sum(len(e['memberships']) for e in catalog), 'states': dict(Counter(e['state'] for e in catalog)), 'backends': dict(Counter(e['backend'] for e in catalog))}
    else:
        match = next((e for e in catalog if e['id'] == args.id), None)
        if match is None:
            parser.error('unknown catalog ID')
        try:
            result = recipe(match, args.image)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
