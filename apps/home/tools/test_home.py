"""Offline checks for the website preview, independent of any simulator."""

from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import struct
import tempfile
import unittest
from unittest.mock import patch

import build_home as home


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.elements = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

    def tags(self, tag):
        return [attrs for name, attrs in self.elements if name == tag]


class HomeTests(unittest.TestCase):
    def setUp(self):
        self.catalogue = json.loads((home.HOME / 'catalogue.json').read_text())
        self.item = self.catalogue['simulators'][0]

    def test_build_is_standalone_and_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Path(tmp).resolve() / 'first', Path(tmp).resolve() / 'second'
            home.build(first)
            home.build(second)
            files = {str(p.relative_to(first)) for p in first.rglob('*') if p.is_file()}
            self.assertEqual(files, {'index.html', 'site/favicon.svg', 'site/touch.png', 'site/preview.png'})
            for name in files:
                self.assertEqual((first / name).read_bytes(), (second / name).read_bytes())
            for name in ('favicon.svg', 'touch.png'):
                self.assertEqual((first / 'site' / name).read_bytes(),
                                 (home.FAMILY / 'sky-simulators' / name).read_bytes())
            with self.assertRaises(FileExistsError):
                home.build(first)
            with self.assertRaises(ValueError):
                home.build(home.ROOT / 'public')

    def check_listing(self, items):
        html, menu = home.documents(dict(self.catalogue, simulators=items, filing=None),
                                    {name: name for name in home.assets()})
        self.assertEqual([r['slug'] for r in menu['simulators']], [item['slug'] for item in items])
        self.assertEqual([r['url'] for r in menu['simulators']], [f"/{item['slug']}/" for item in items])
        page = Page(html)
        self.assertNotIn('{{', html)
        self.assertNotIn('.webp', html)
        self.assertFalse(any('src' in attrs for _, attrs in page.elements))
        self.assertEqual(len(page.tags('h1')), 1)
        self.assertEqual([a['href'] for a in page.tags('a')], [item['slug'] + '/' for item in items])
        main = Page(html.split('<main>')[1].split('</main>')[0])
        if len(items) == 1:
            self.assertEqual(len(main.tags('h2')), 1)
            self.assertFalse(page.tags('ul'))
            self.assertIn('Open simulator', html)
            self.assertIn('进入模拟器', html)
        else:
            self.assertEqual(page.tags('ul')[0]['data-count'], str(len(items)))
            self.assertEqual(len(page.tags('li')), len(items))
            self.assertFalse(page.tags('article'))
            self.assertFalse(main.tags('p'))
            self.assertNotIn('Open simulator', html)
            self.assertNotIn('进入模拟器', html)
        ids = [a['id'] for _, a in page.elements if 'id' in a]
        self.assertEqual(len(ids), len(set(ids)))
        refs = set(re.findall(r'url\(#([\w-]+)\)', html))
        for use in page.tags('use'):
            self.assertTrue(use['href'].startswith('#'))
            refs.add(use['href'][1:])
        for _, attrs in page.elements:
            refs.update(attrs.get('aria-labelledby', '').split())
            refs.update(attrs.get('aria-controls', '').split())
        self.assertFalse(refs - set(ids))
        for slug in ['sky-simulators', *(item['slug'] for item in items)]:
            for suffix in ('en', 'zh'):
                self.assertIn(f'{slug}-type-wordmark-{suffix}', refs)

    def test_header_and_about(self):
        html = home.render(self.catalogue)
        page = Page(html)
        buttons = {b['id']: b for b in page.tags('button')}
        self.assertEqual(set(buttons), {'language', 'open-about', 'close-about'})
        for button in buttons.values():
            self.assertTrue(button['data-en'] and button['data-zh'])
        dialog, = page.tags('dialog')
        self.assertEqual(buttons['open-about']['aria-controls'], dialog['id'])
        self.assertEqual(buttons['open-about']['aria-haspopup'], 'dialog')
        self.assertIn('autofocus', buttons['close-about'])
        self.assertNotIn('open', dialog)
        self.assertTrue(any(h.get('id') == dialog['aria-labelledby'] for h in page.tags('h2')))
        content = json.loads((home.HOME / 'about.json').read_text())
        self.assertIn(home.about_content(content), html.split('<dialog')[1].split('</dialog>')[0])

    def test_about_sections_preserve_order_and_escape_text(self):
        intro = {'en': 'Overview', 'zh-CN': '概览'}
        heading = {'en': 'Science & data', 'zh-CN': '科学依据'}
        detail = {'en': '<script>1</script>', 'zh-CN': '大气'}
        html = home.about_content([{'paragraphs': [intro]},
                                   {'heading': heading, 'paragraphs': [detail, intro]}])
        self.assertEqual(re.findall(r'<(h3|p)>', html), ['p', 'h3', 'p', 'p'])
        for lang in home.LANGUAGES:
            self.assertEqual(html.count(f'lang="{lang}"'), 4)
        self.assertIn('Science &amp; data', html)
        self.assertIn('&lt;script&gt;1&lt;/script&gt;', html)
        self.assertIn('科学依据', html)

    def test_reject_incomplete_about_content(self):
        text = {'en': 'Sky', 'zh-CN': '天空'}
        for invalid in ([], {}, [None], [{}], [{'paragraphs': []}], [{'paragraphs': text}],
                        [{'paragraphs': [{'en': 'Sky'}]}], [{'paragraphs': [dict(text, en=' ')]}],
                        [{'paragraphs': [text], 'heading': {'zh-CN': '天空'}}],
                        [{'paragraphs': [text], 'unknown': text}]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                home.about_content(invalid)

    def test_catalogue_entries(self):
        items = self.catalogue['simulators']
        self.check_listing(items)
        for item in items:
            # Even a single launch entry needs a reviewed label for the next addition.
            label = home.HOME / 'labels' / (item['slug'] + '.svg')
            home.check_svg(label.read_bytes())
            self.check_listing([item])

    def test_add_reorder_and_withdraw_entries(self):
        # Only the temporary catalogue sees these duplicates of the reviewed artwork.
        original = home.render(dict(self.catalogue, simulators=[self.item]))
        with tempfile.TemporaryDirectory() as tmp:
            family = shutil.copytree(home.FAMILY, Path(tmp).resolve() / 'identity')
            source = shutil.copytree(home.HOME, Path(tmp).resolve() / 'home')
            locks = json.loads((family / 'review.json').read_text())
            labels = source / 'labels'
            items = [self.item]
            with (patch.object(home, 'FAMILY', family), patch.object(home, 'HOME', source),
                  patch.dict(home.routes.APPS)):
                for count in range(2, 10):
                    slug = f'sample-{count}'
                    home.routes.APPS[slug] = home.routes.App(slug, 'tools/package.py')
                    shutil.copytree(family / self.item['slug'], family / slug)
                    locks[slug] = locks[self.item['slug']]
                    (family / 'review.json').write_text(json.dumps(locks))
                    label = labels / (slug + '.svg')
                    shutil.copyfile(labels / (self.item['slug'] + '.svg'), label)
                    items.insert(0, dict(self.item, slug=slug))
                    with self.subTest(count=count):
                        self.check_listing(items)
                self.check_listing(list(reversed(items)))
                self.check_listing(items[::2])
                label.write_bytes(b'<svg><script/></svg>')
                with self.assertRaises(ValueError):
                    home.render(dict(self.catalogue, simulators=items))
                label.unlink()
                with self.assertRaisesRegex(ValueError, 'missing local label'):
                    home.render(dict(self.catalogue, simulators=items))
                self.assertEqual(original, home.render(dict(self.catalogue, simulators=[self.item])))

    def test_metadata_and_social_image(self):
        page = Page(home.render(self.catalogue))
        meta = {a.get('property', a.get('name')): a for a in page.tags('meta')}
        self.assertEqual([a['href'] for a in page.tags('link') if a['rel'] == 'canonical'],
                         [home.ORIGIN])
        self.assertEqual(meta['og:url']['content'], home.ORIGIN)
        self.assertEqual(meta['og:image']['content'], home.ORIGIN + 'site/preview.png')
        self.assertEqual(meta['twitter:card']['content'], 'summary_large_image')
        self.assertEqual(meta['description']['data-zh'], self.catalogue['description']['zh-CN'])
        image = (home.HOME / 'preview.png').read_bytes()
        self.assertEqual(struct.unpack('>II', image[16:24]), (1200, 630))
        self.assertEqual(meta['og:image:width']['content'], '1200')
        self.assertEqual(meta['og:image:height']['content'], '630')

    def test_nested_menu_and_relative_links(self):
        base = '/labs/sky-1/'
        html, menu = home.documents(self.catalogue, {n: n for n in home.assets()}, base=base)
        links = [a['href'] for a in Page(html).tags('a') if not a['href'].startswith('https:')]
        self.assertEqual([base + path for path in links], [row['url'] for row in menu['simulators']])
        self.assertIn(home.ORIGIN.rstrip('/') + base + 'site/preview.png', html)

    def test_reject_unregistered_even_with_valid_identity(self):
        with patch.dict(home.routes.APPS):
            del home.routes.APPS[self.item['slug']]
            with self.assertRaisesRegex(ValueError, 'Unknown app'):
                home.render(self.catalogue)

    def test_reject_ambiguous_or_unreviewed_listing(self):
        for items in ([], [self.item, self.item], [dict(self.item, en=' ')],
                      [{'slug': 'meteorshower', 'en': 'Missing translation'}]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                home.render(dict(self.catalogue, simulators=items))
        for slug in ('site', 'sky-simulators', '../outside', 'test-app', 'https://example.org'):
            with self.subTest(slug=slug), self.assertRaises(ValueError):
                home.render(dict(self.catalogue, simulators=[dict(self.item, slug=slug)]))
        with self.assertRaisesRegex(ValueError, 'identity review'):
            home.brand(home.FAMILY / 'sky-simulators', {'sky-simulators': 'stale'})

    def test_optional_filing_and_copy_are_plain_text(self):
        self.assertEqual(home.filing_footer(None), '')
        self.item['en'] = '<script>test</script>'
        html = home.render(dict(self.catalogue, simulators=[self.item], filing='示例 <1>'))
        self.assertIn('&lt;script&gt;test&lt;/script&gt;', html)
        self.assertIn('示例 &lt;1&gt;', html)
        self.assertEqual(Page(html).tags('a')[-1]['href'], 'https://beian.miit.gov.cn/')
        for invalid in (True, '', '  '):
            with self.assertRaises(ValueError):
                home.filing_footer(invalid)
