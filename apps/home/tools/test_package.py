"""Website-side reproducibility, navigation and identity checks."""

import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from home_project import identity
import package_site as site
from test_home import Page


class PackageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name).resolve() / 'bundle'
        self.revision = 'a' * 40
        revision = patch.object(site, 'clean_revision', return_value=self.revision)
        revision.start()
        self.addCleanup(revision.stop)
        self.release = site.package(self.path, build=True)
        self.doc = json.loads((self.path / 'inventory.json').read_bytes())
        self.index = self.path / 'public' / site.ENTRY

    def test_inventory(self):
        second = self.path.parent / 'again'
        self.assertEqual(site.package(second, build=True), self.release)
        self.assertEqual(site.package(self.path, build=False), self.release)
        self.assertEqual(self.doc['source']['commit'], self.revision)
        self.assertEqual(self.release, site.digest(site.canonical(self.doc)))
        rows = self.doc['files']
        names = {'preview.png', 'favicon.svg', 'touch.png', site.MENU}
        self.assertEqual(set(rows), names | {site.ENTRY})
        self.assertEqual(rows[site.ENTRY]['requires'], sorted(names))
        for name in names:
            row = rows[name]
            data = (self.path / 'public' / row['key']).read_bytes()
            self.assertEqual(row['key'], f'o/v1/{site.digest(data)}{Path(name).suffix}')
            self.assertEqual(row['size'], len(data))
            if name != site.MENU:
                self.assertIn('site/' + row['key'], self.index.read_text())
        menu = json.loads((self.path / 'public' / rows[site.MENU]['key']).read_bytes())
        self.assertEqual(menu['version'], 1)
        self.assertEqual([r['url'] for r in menu['simulators']],
                         ['/' + a['href'] for a in Page(self.index.read_text()).tags('a')
                          if not a['href'].startswith('https:')])
        self.assertNotIn(site.MENU, self.index.read_text())
        for record in menu['simulators']:
            info, _, _ = identity.read_identity(identity.FAMILY / record['slug'])
            self.assertEqual(record, dict(slug=record['slug'], url='/' + record['slug'] + '/',
                                          en=info['en'], **{'zh-CN': info['zh-CN']}))

    def test_package_is_closed(self):
        with self.assertRaises(FileExistsError):
            site.package(self.path, build=True)
        with self.assertRaises(ValueError):
            site.package(site.ROOT / 'public', build=True)
        with self.assertRaisesRegex(ValueError, 'outside'):
            site.package(site.SUITE / 'apps/other', build=False)
        alias = self.path.parent / 'alias'
        alias.symlink_to(site.SUITE, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'outside'):
            site.package(alias / 'public', build=False)
        extra = self.path / 'study'
        extra.mkdir()
        with self.assertRaises(ValueError):
            site.package(self.path, build=False)
        extra.rmdir()
        original = self.index.read_bytes()
        self.index.write_bytes(b'?' + original[1:])
        with self.assertRaises(ValueError):
            site.package(self.path, build=False)
        self.index.unlink()
        with self.assertRaises(ValueError):
            site.package(self.path, build=False)
        self.index.symlink_to(self.path / 'inventory.json')
        with self.assertRaises(ValueError):
            site.package(self.path, build=False)

    def test_identity_review_is_explicit(self):
        family = shutil.copytree(identity.FAMILY, self.path.parent / 'family')
        path = family / 'meteorshower/identity.json'
        path.write_bytes(path.read_bytes() + b'\n')
        with (patch.object(site.build_home, 'FAMILY', family),
              self.assertRaisesRegex(ValueError, 'identity review')):
            site.payload(self.revision)
        self.assertEqual(site.package(self.path, build=False), self.release)
