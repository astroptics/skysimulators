"""Test portable composition and error handling without an ops checkout."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import suite_build as site
from suite_routes import validate_origin
from suite import Development


class Portable(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.output = Path(tmp.name) / 'build'
        override = patch.object(site, 'OUTPUT', self.output)
        override.start()
        self.addCleanup(override.stop)

    def test_license_copies(self):
        root = site.SUITE
        license_text = (root / 'LICENSE').read_bytes()
        for path in ('LICENSE', 'site/LICENSE'):
            self.assertEqual((root / 'apps/meteorshower' / path).read_bytes(), license_text)

    def test_host_and_scope(self):
        for bad in ('//site', 'https://a/', 'file:///tmp', 'https://a:0', 'https://a:90000',
                    'https://a/path', 'https://x@a', 'http://.', 'https://a?x', 'https://a#x'):
            with self.subTest(bad), self.assertRaises(ValueError):
                validate_origin(bad)
        host = validate_origin('https://example.org:8000')
        for prefix in ('/', '/skysimulators/', '/labs/sky-1/'):
            site.build(prefix, 'home', host, '')
            base, scope, files = site.read_output(self.output)
            self.assertEqual((base, scope), (prefix, 'home'))
            menu = files[site.MENU]
            self.assertEqual(files[f'site/o/v1/{sha256(menu).hexdigest()}.json'], menu)
            self.assertEqual([item['url'] for item in json.loads(menu)['simulators']],
                             [app.mount(base) for app in site.catalogue()])
            self.assertIn(f'href="{host}{base}"', files['index.html'].decode())
            self.assertIn(f'content="{host}{base}site/', files['index.html'].decode())
            self.assertFalse(any(k.startswith('meteorshower/') for k in files))

    def test_replacement(self):
        site.build('/', None, '', '')
        first = site.read_output(self.output)[2]
        self.assertIn('meteorshower/index.html', first)
        self.assertNotIn(b'canonical', first['index.html'])
        self.assertNotIn(b'beian.miit.gov.cn', first['index.html'])
        for path, body in first.items():
            self.assertNotIn('inventory.json', path)
            if path.endswith('.html'):
                self.assertNotIn(b'__refresh/', body)
        site.build('/', None, '', '')
        self.assertEqual(first, site.read_output(self.output)[2])
        with patch.object(site, 'build_app', side_effect=ValueError('broken edit')):
            with self.assertRaisesRegex(ValueError, 'broken edit'):
                site.build('/', None, '', '')
        with self.assertRaises(ValueError):
            site.read_output(self.output)
        self.assertEqual(site.tree(self.output / 'public'), first)
        site.build('/next/', 'meteorshower', '', '')
        self.assertEqual({k: v for k, v in first.items() if k.startswith('meteorshower/')},
                         site.read_output(self.output)[2])
        (self.output / 'public/meteorshower/index.html').unlink()
        with self.assertRaises(ValueError):
            site.read_output(self.output)

    def test_ownership_and_metadata(self):
        with self.assertRaises(ValueError):
            site.read_output(self.output)
        site.build('/', 'home', '', '')
        extra = self.output / 'notes'
        extra.write_text('personal work')
        with self.assertRaises(ValueError):
            site.build('/', 'home', '', '')
        self.assertEqual(extra.read_text(), 'personal work')
        extra.unlink()
        meta = self.output / 'build.json'
        meta.write_text(json.dumps(dict(json.loads(meta.read_text()), base='/other/')))
        with self.assertRaises(ValueError):
            site.read_output(self.output)

    def test_lazy_and_retry(self):
        live = Development('/', None)
        with patch('suite.build_app', wraps=site.build_app) as render:
            self.assertIsNone(live.get('invented/index.html'))
            self.assertEqual(live.get('index.html')[0], 200)
            self.assertEqual(live.get(site.MENU)[0], 200)
            self.assertEqual(render.call_count, 1)
            with patch('suite.signature', return_value=b'changed'):
                render.side_effect = ValueError('broken setup')
                self.assertEqual(live.get('index.html')[0], 503)
                self.assertIn(b'broken setup', live.get('index.html')[2])
            render.side_effect = None
            self.assertEqual(live.get('index.html')[0], 200)
            self.assertEqual(render.call_count, 3)
        self.assertIsNone(Development('/', 'home').get('meteorshower/index.html'))
        self.assertIsNone(Development('/', 'meteorshower').get('index.html'))
