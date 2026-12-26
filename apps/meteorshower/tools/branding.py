# SPDX-License-Identifier: AGPL-3.0-only
"""Render Meteor's local templates from a single approved identity/v1 snapshot."""

from html import escape
import re

from meteor_project import APP, ROOT, identity

ENTRY = ROOT / 'site/entry'
TOUCH = 'icons/meteor-shower-180.png'
FAVICON = 'icons/meteor-shower.svg'
DOCUMENTS = ('credits.html', 'credits.zh-CN.html', 'source.html')


def base_css(accent):
    css = (ENTRY / 'base.css').read_text(encoding='utf-8')
    rgb = ', '.join(map(str, bytes.fromhex(accent[1:])))
    # Reuse the palette token only while its scientific roles share the brand color.
    value = 'var(--mint-rgb)' if f'--mint-rgb: {rgb};' in css else rgb
    if css.count('{{accentRGB}}') != 1:
        raise ValueError('Expected one brand accent in entry/base.css')
    return css.replace('{{accentRGB}}', value)


class Branding:
    def __init__(self):
        family = identity.FAMILY
        self.info, self.files = identity.reviewed(family / APP.identity, identity.reviews(family))
        self.css = base_css(self.info['accent'])

    def template(self, name):
        text = (ENTRY / name).read_text(encoding='utf-8')
        return text.replace('{{title}}', escape(self.info['en'])).replace(
            '{{zhTitle}}', escape(self.info['zh-CN']))

    def assets(self):
        return {
            TOUCH: self.files['touch.png'],
            FAVICON: self.files['favicon.svg'],
            'styles/base.css': self.css.encode(),
            **{name: self.template(name).encode() for name in DOCUMENTS},
        }


def check_package(output, paths):
    brand = Branding()
    html = (output / 'index.html').read_text()
    assert html.count('id="brand-icon"') == 1 and html.count('href="#brand-icon"') == 2
    assert brand.files['mark.svg'].decode().split('>', 1)[1].split('</svg>')[0] in html
    assert brand.files['wordmarks.svg'].decode().strip() in html
    assert brand.css.strip() in html and '{{accentRGB}}' not in html
    for lang in ('en', 'zh-CN'):
        assert escape(brand.info[lang]) in html
    for identifier in re.findall(r'id="([^"]+)"', brand.files['mark.svg'].decode()):
        assert html.count(f'id="{identifier}"') == 1
    touch = paths[TOUCH]
    assert f'rel="apple-touch-icon" sizes="180x180" href="{touch}"' in html
    favicon = paths[FAVICON]
    for name, key in paths.items():
        if name.endswith('.html'):
            page = output / key
            href = re.search(r'<link rel="icon" type="image/svg\+xml" [^>]*href="([^"]+)"', page.read_text())
            assert href and (page.parent / href[1]).resolve() == (output / favicon).resolve(), name
