"""Routes are explicit build capabilities. Home decides which ones visitors see."""

import unittest
from unittest.mock import patch

import suite_routes as routes


class RouteTests(unittest.TestCase):
    def test_registered_inputs(self):
        for app in routes.APPS.values():
            path = app.root / app.builder
            self.assertTrue(path.is_file() and path.resolve() == path, path)
            self.assertTrue(path.is_relative_to(app.root))
        self.assertEqual(routes.select('home').target, 'website')
        with self.assertRaises(ValueError):
            routes.select('website')

    def test_invalid_or_duplicate(self):
        for slug in ('', 'home', 'website', 'site', 'sky-simulators', 'a/b', '..',
                     'À', '-bad', 'Upper', '1x', 'bad%2f', 'two--parts', 'trailing-'):
            with self.subTest(slug=slug), self.assertRaises(ValueError):
                routes.register(routes.App(slug, 'tools/package.py'))
        meteor = routes.select('meteorshower')
        with self.assertRaises(ValueError):
            routes.register(meteor, meteor)
        with self.assertRaises(ValueError):
            routes.listed(['home'])

    def test_unlisted_build(self):
        demo = routes.App('test-2', 'tools/package.py')
        meteor = routes.select('meteorshower')
        with patch.dict(routes.APPS, routes.register(meteor, demo)):
            self.assertEqual(routes.select('test-2'), demo)
            self.assertEqual(routes.listed(['meteorshower']), [meteor])
            self.assertEqual(routes.listed(['test-2', 'meteorshower']), [demo, meteor])

    def test_base_is_raw_and_applied_once(self):
        for base in ('/', '/skysimulators/', '/labs/sky-1/', '/A_B.~/'):
            self.assertEqual(routes.select('home').mount(base), base)
            self.assertEqual(routes.select('meteorshower').mount(base), base + 'meteorshower/')
        for base in ('', '//', '/x//y/', '/./', '/a/../', 'x/', '/x', '/a b/', '/天空/',
                     '/x?/', '/x#/', '/%2e/', '/%2F/', '/a\\b/', 'https://example.invalid/'):
            with self.subTest(base=base), self.assertRaises(ValueError):
                routes.select('home').mount(base)
