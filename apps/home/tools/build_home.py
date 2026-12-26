"""Build the standalone bilingual homepage from reviewed, local inputs."""

import argparse
from html import escape
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from home_project import APP, ROOT, SUITE, routes
from check_identity import FAMILY, SVG, check_svg, require, reviewed, reviews

HOME = ROOT / 'home'
ORIGIN = 'https://skysimulators.com/'
LANGUAGES = ('en', 'zh-CN')
ET.register_namespace('', SVG[1:-1])


def check_copy(data, *extra):
    require(isinstance(data, dict) and set(data) == {*LANGUAGES, *extra}
            and all(isinstance(value, str) and value.strip() for value in data.values()),
            f'expected nonempty text for {", ".join((*LANGUAGES, *extra))}')


def localize(tag, texts, css=''):
    classes = 'copy ' + css if css else 'copy'
    return ''.join(f'<{tag} class="{classes}" lang="{lang}">{escape(texts[lang])}</{tag}>'
                   for lang in LANGUAGES)


def artwork(data, prefix):
    """Keep paint, wordmark and glyph references local to each drawing."""
    root = ET.fromstring(data)
    for node in root.iter():
        if 'id' in node.attrib:
            node.set('id', prefix + node.get('id'))
        if 'href' in node.attrib:
            node.set('href', '#' + prefix + node.get('href')[1:])
        for attr in ('fill', 'stroke', 'mask', 'stop-color'):
            if node.get(attr, '').startswith('url(#'):
                node.set(attr, node.get(attr).replace('url(#', 'url(#' + prefix))
    return root


def brand(folder, locks, *, short=False):
    info, files = reviewed(folder, locks)
    mark = artwork(files['mark.svg'], folder.name + '-icon-')
    mark.attrib.update({'class': 'mark', 'aria-hidden': 'true'})
    lettering = files['wordmarks.svg']
    if short:
        # Short names belong to the launcher. Never crop an app's full wordmark.
        label = HOME / 'labels' / f'{folder.name}.svg'
        require(label.is_file() and label.resolve() == label, f'missing local label for {folder.name}')
        lettering = label.read_bytes()
        check_svg(lettering)
    words = artwork(lettering, folder.name + '-type-')
    parts = [ET.tostring(mark, encoding='unicode'),
             '<svg width="0" height="0" class="definitions" aria-hidden="true">'
             + ET.tostring(words, encoding='unicode') + '</svg>',
             '<span class="pair">', localize('span', info, 'sr')]
    for lang, suffix in zip(LANGUAGES, ('en', 'zh')):
        name = f'{folder.name}-type-wordmark-{suffix}'
        symbol = words.find(f'{SVG}symbol[@id="{name}"]')
        _, _, width, height = symbol.get('viewBox').split()
        parts.append(f'<svg class="word copy" lang="{lang}" aria-hidden="true" '
                     f'viewBox="0 0 {width} {height}"><use href="#{name}"/></svg>')
    parts.append('</span>')
    return info, '\n'.join(parts)


def introduction(item, info, heading, app):
    label = localize('span', {'en': 'Open simulator', 'zh-CN': '进入模拟器'})
    return f"""<article style="--accent:{info['accent']}">
      <h2 id="app-name">{heading}</h2>
      <div class="pair description">{localize('p', item)}</div>
      <a href="{app.relative}" class="launch" aria-labelledby="action app-name">
        <span class="pair" id="action">{label}</span>
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M4 12h15m-6-6 6 6-6 6" stroke="currentColor" stroke-width="2"
                stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </a>
    </article>"""


def listing(items, locks, base):
    require(isinstance(items, list) and items, 'expected an ordered simulator list')
    for item in items:
        check_copy(item, 'slug')
    apps = routes.listed(item['slug'] for item in items)
    menu = []
    links = []
    for item, app in zip(items, apps):
        info, label = brand(FAMILY / app.identity, locks, short=len(items) > 1)
        menu.append(dict(slug=app.slug, url=app.mount(base), **{lang: info[lang] for lang in LANGUAGES}))
        if len(items) == 1:
            return introduction(item, info, label, app), menu
        links.append(f'<li><a href="{app.relative}" style="--accent:{info["accent"]}">{label}</a></li>')
    html = (f'<ul class="launcher" role="list" data-count="{len(items)}">\n'
            + '\n'.join(links) + '\n</ul>')
    return html, menu


def about_content(sections):
    """Render the ordered, bilingual sections as plain text in the page."""
    require(isinstance(sections, list) and sections, 'expected About sections')
    blocks = []
    for section in sections:
        require(isinstance(section, dict) and section.keys() <= {'heading', 'paragraphs'},
                'unexpected About section fields')
        if 'heading' in section:
            check_copy(section['heading'])
            blocks.append(f'<h3>{localize("span", section["heading"])}</h3>')
        paragraphs = section.get('paragraphs')
        require(isinstance(paragraphs, list) and paragraphs, 'expected About paragraphs')
        for paragraph in paragraphs:
            check_copy(paragraph)
            blocks.append(f'<p>{localize("span", paragraph)}</p>')
    return '\n'.join(blocks)


def filing_footer(number):
    if number is None:
        return ''
    require(isinstance(number, str) and number.strip(), 'expected a verified filing number or null')
    return (f'<footer><a href="https://beian.miit.gov.cn/" lang="zh-CN">'
            f'{escape(number)}</a></footer>')


def assets():
    parent = FAMILY / APP.identity
    return {'preview.png': HOME / 'preview.png', 'favicon.svg': parent / 'favicon.svg',
            'touch.png': parent / 'touch.png'}


def documents(catalogue, paths, *, base='/', origin=ORIGIN):
    """Generate both navigation surfaces from the same ordered, reviewed records."""
    locks = reviews(FAMILY)
    require(isinstance(catalogue, dict) and set(catalogue) == {'description', 'simulators', 'filing'},
            'expected description, simulators and filing')
    descriptions = catalogue['description']
    check_copy(descriptions)
    parent, heading = brand(FAMILY / APP.identity, locks)
    launcher, menu = listing(catalogue['simulators'], locks, base)
    parts = {Path(name).stem: routes.HOME_ASSETS + '/' + key for name, key in paths.items()}
    parts.update(
        origin=origin.rstrip('/') + base, accent=parent['accent'],
        title=escape(parent['en']), zhTitle=escape(parent['zh-CN']),
        description=escape(descriptions['en']), zhDescription=escape(descriptions['zh-CN']),
        style=(HOME / 'home.css').read_text(), header=(HOME / 'header.js').read_text(),
        about=about_content(json.loads((HOME / 'about.json').read_text())),
        brand=heading, listing=launcher, footer=filing_footer(catalogue['filing']) if origin == ORIGIN and base == '/' else '',
    )
    template = (HOME / 'index.html').read_text()
    if not origin:
        # A portable preview has no public canonical URL or social image host.
        template = re.sub(r'^  <(?:link rel="canonical"|meta (?:property="og:|name="twitter:)).*\n',
                          '', template, flags=re.M)
    html = re.sub(r'{{(\w+)}}', lambda match: parts[match[1]], template)
    return html, dict(version=1, simulators=menu)


def render(catalogue):
    return documents(catalogue, {name: name for name in assets()})[0]


def build(output):
    require(not output.resolve().is_relative_to(SUITE), 'build outside this checkout')
    html, _ = documents(json.loads((HOME / 'catalogue.json').read_text()),
                        {name: name for name in assets()}, origin='')
    output.mkdir()
    (output / routes.HOME_ASSETS).mkdir()
    for name, path in assets().items():
        (output / routes.HOME_ASSETS / name).write_bytes(path.read_bytes())
    (output / 'index.html').write_text(html, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new directory outside the checkout')
    args = parser.parse_args()
    build(args.output)
