import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/helix-luma/scripts'
sys.path.insert(0, str(SCRIPTS))
import catalog
import luma


class CatalogTest(unittest.TestCase):
    def test_source_memberships_and_identity(self):
        entries = catalog.entries()
        rows = [json.dumps(m, ensure_ascii=False, sort_keys=True, separators=(',', ':')) for e in entries for m in e['memberships']]
        self.assertEqual(hashlib.sha256('\n'.join(sorted(rows)).encode()).hexdigest(), '9da0f175ce1f76f68c7c1dcbc522869f9e08d6e08f1375a6a04836389df39e98')
        self.assertEqual(len(rows), 446)
        self.assertEqual(len({e['id'] for e in entries}), 404)
        self.assertEqual(sum(e['kind'] == 'effect' for e in entries), 397)
        waves = [e for e in entries if e['editor'] == 'GIMP' and e['label'] == 'Waves']
        self.assertEqual(len(waves), 2)
        mono = [e for e in entries if e['editor'] == 'GIMP' and e['label'] == 'Mono Mixer']
        self.assertEqual(len(mono), 1)
        self.assertEqual(len(mono[0]['memberships']), 2)

    def test_every_recipe_renders_and_dependencies_are_actionable(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / 'input.png'
            Image.new('RGBA', (12, 12), (80, 120, 160, 180)).save(image)
            for e in catalog.entries():
                with self.subTest(id=e['id']):
                    if e['state'] in ('local', 'approximate'):
                        self.assertTrue(e.get('gap'))
                        data, _ = luma.render(catalog.recipe(e, image), Path(tmp), 'cpu')
                        self.assertEqual(data.shape, (12, 12, 4))
                    elif e['state'] == 'dependency':
                        self.assertIn(e['editor'], e['dependency'])
                        self.assertIn(e['memberships'][0]['source'], e['verification'])

    def test_external_routes_use_documentation_not_research_categories(self):
        entries = {e['id']: e for e in catalog.entries()}
        for e in entries.values():
            if e['state'] == 'dependency':
                for category in ('Recent features >', 'Additional render >', 'Rendering Filters >'):
                    self.assertNotIn(category, e['verification'])
                    self.assertNotIn(category, e['dependency'])
        flame = entries['Photoshop/Additional render/Flame']
        self.assertIn('Filter > Render > Flame', flame['verification'])
        fill = entries['Photoshop/Recent features/Generative Fill']
        self.assertIn('generative-ai-features-overview.html', fill['verification'])
        self.assertIn('internet', fill['verification'])
        depth = entries['GIMP/Combine Filters/Depth Merge']
        self.assertIn('depth maps', depth['verification'])
        playback = entries['GIMP/Animation Filters/Playback']
        self.assertIn('multilayer', playback['verification'])

    def test_cli_installed_catalog_and_recipe(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / 'input.png'
            Image.new('RGB', (8, 9), 'red').save(image)
            installed = Path(tmp) / 'installed'
            shutil.copytree(SCRIPTS, installed, ignore=shutil.ignore_patterns('__pycache__'))
            def cli(*args):
                return json.loads(subprocess.check_output([sys.executable, '-B', str(installed / 'luma.py'), 'catalog', *args], cwd=tmp))
            self.assertEqual(cli('counts')['memberships'], 446)
            self.assertTrue(cli('search', 'Transition'))
            record = cli('recipe', 'Photoshop/Layer Style/Stroke', str(image))
            self.assertEqual(record['size'], [8, 9])
            luma.render(record, Path(tmp), 'cpu')


if __name__ == '__main__':
    unittest.main()
