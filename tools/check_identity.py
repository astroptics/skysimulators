"""Verify reviewed identity/v1 inputs and optionally render an offline review sheet."""

import argparse
import base64
import hashlib
from html import escape
import json
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET

from suite_routes import APPS, SUITE

FAMILY = SUITE / 'packages/identity'
FILES = ('identity.json', 'mark.svg', 'favicon.svg', 'touch.png', 'wordmarks.svg')
SVG = '{http://www.w3.org/2000/svg}'
ELEMENTS = {'svg', 'defs', 'g', 'linearGradient', 'radialGradient', 'stop', 'mask',
            'path', 'circle', 'ellipse', 'rect', 'line', 'polygon', 'polyline', 'symbol', 'use'}
ATTRIBUTES = set('viewBox width height id transform opacity fill stroke stroke-width fill-rule '
                 'gradientUnits x y x1 x2 y1 y2 offset stop-color stop-opacity r cx cy d '
                 'mask href points rx ry stroke-linecap stroke-linejoin'.split())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_svg(data, size=None):
    """Limit artwork to outlined vectors and local paint or symbol references."""
    require(b'<!' not in data and b'<?' not in data, 'unexpected SVG declaration')
    root = ET.fromstring(data)
    if size:
        require(root.tag == SVG + 'svg' and root.get('viewBox') == '0 0 128 128'
                and root.get('width') == root.get('height') == str(size), f'expected {size}px artwork')
    else:
        require(root.tag == SVG + 'defs', 'expected outlined wordmarks')
    ids, refs = set(), set()
    for node in root.iter():
        require(node.tag.startswith(SVG) and node.tag[len(SVG):] in ELEMENTS, f'unexpected {node.tag}')
        require(not (node.text or '').strip() and not (node.tail or '').strip(), 'unexpected SVG text')
        for name, value in node.items():
            require(name in ATTRIBUTES, f'unexpected {name}')
            if name == 'id':
                require(re.fullmatch('[A-Za-z][A-Za-z0-9_-]*', value) and value not in ids, f'invalid ID {value}')
                ids.add(value)
            if name == 'href':
                require(value.startswith('#'), 'external reference')
                refs.add(value[1:])
            if name in ('fill', 'stroke', 'mask', 'stop-color'):
                match = re.fullmatch(r'url\(#([\w-]+)\)', value)
                if match:
                    refs.add(match[1])
                else:
                    require(re.fullmatch('none|#(?:[a-fA-F0-9]{3}|[a-fA-F0-9]{6})', value), f'invalid paint {value}')
    require(refs <= ids, f'unresolved artwork references {refs - ids}')
    require(any(e.tag in (SVG + 'path', SVG + 'circle', SVG + 'rect', SVG + 'polygon') for e in root.iter()),
            'empty artwork')
    if size:
        require(ids == refs, 'unused definitions in mark')
    else:
        for lang in ('en', 'zh'):
            symbol = root.find(f'{SVG}symbol[@id="wordmark-{lang}"]')
            require(symbol is not None and len(symbol), f'missing {lang} lettering')
            _, _, w, h = map(float, symbol.get('viewBox', '').split())
            require(w > 0 and h > 0, 'invalid wordmark dimensions')


def luminance(color):
    rgb = [c / 255 for c in bytes.fromhex(color[1:])]
    linear = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in rgb]
    return sum(c * k for c, k in zip(linear, (.2126, .7152, .0722)))


def unique_keys(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), 'duplicate identity key')
    return obj


def reviews(family):
    path = family / 'review.json'
    require(path.resolve() == path and path.is_file(), 'expected a local review.json')
    locks = json.loads(path.read_bytes(), object_pairs_hook=unique_keys)
    require(isinstance(locks, dict), 'expected review digests by identity')
    return locks


def reviewed(folder, locks):
    info, files, digest = read_identity(folder)
    require(locks.get(folder.name) == digest, f'{folder.name} needs identity review')
    return info, files


def read_identity(folder):
    require(folder.absolute() == folder.resolve() and {p.name for p in folder.iterdir()} == set(FILES),
            f'{folder.name} must contain exactly the five identity files')
    files = {}
    for name in FILES:
        path = folder / name
        require(path.is_file() and not path.is_symlink(), f'missing local {name}')
        files[name] = path.read_bytes()
    info = json.loads(files['identity.json'], object_pairs_hook=unique_keys)
    require(isinstance(info, dict) and set(info) == {'en', 'zh-CN', 'accent'}
            and all(isinstance(s, str) and s.strip() for s in info.values()), 'expected names and accent')
    accent = info['accent']
    require(re.fullmatch('#[0-9A-F]{6}', accent), 'expected uppercase #RRGGBB')
    require((luminance(accent) + .05) / (luminance('#101416') + .05) >= 4.5, 'insufficient dark UI contrast')
    check_svg(files['mark.svg'], 128)
    check_svg(files['favicon.svg'], 16)
    check_svg(files['wordmarks.svg'])
    png = files['touch.png']
    require(png.startswith(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' + struct.pack('>II', 180, 180))
            and png.endswith(b'IEND\xaeB\x60\x82'), 'expected 180px touch PNG')
    digest = hashlib.sha256(b''.join(hashlib.sha256(files[k]).digest() for k in FILES)).hexdigest()
    return info, files, digest


def image(data, mime='svg+xml'):
    return f'data:image/{mime};base64,' + base64.b64encode(data).decode()


def lettering(data, lang):
    # Embed each specimen in its own image so identical SVG fragment IDs cannot collide.
    symbol = ET.fromstring(data).find(f'{SVG}symbol[@id="wordmark-{lang}"]')
    # The symbol applies its own origin. The outer viewport must start at zero.
    _, _, width, height = symbol.get('viewBox').split()
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">' + data.decode()
           + f'<use href="#wordmark-{lang}"/></svg>')
    return image(svg.encode())


def specimen(label, info, files):
    mark = image(files['mark.svg'])
    icon = image(files['favicon.svg'])
    touch = image(files['touch.png'], 'png')
    names = ''.join(f'<span lang="{lang}">{escape(info[lang])}</span>' for lang in ('en', 'zh-CN'))
    words = ''.join(f'<img lang="{lang}" class="word" alt="" src="{lettering(files["wordmarks.svg"], key)}">'
                    for lang, key in [('en', 'en'), ('zh-CN', 'zh')])
    return f"""<article style="--accent:{info['accent']}">
      <div class="sample"><img class="master" src="{mark}" alt="" width="128" height="128">
        <div><small>{escape(label)}</small><h2>{names}</h2><code>{info['accent']}</code></div>
      </div>
      <div class="header"><img class="logo" src="{mark}" alt="">{words}</div>
      <div class="tabs"><small>16 · 32</small><img src="{icon}" alt="" width="16" height="16">
        <img src="{icon}" alt="" width="32" height="32"></div>
      <div class="touch"><img src="{touch}" width="180" height="180" alt=""></div>
    </article>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', action='append', type=Path, default=[], help='additional private directory')
    parser.add_argument('--proof', type=Path, help='write self-contained HTML outside this checkout')
    args = parser.parse_args()
    locks = reviews(FAMILY)
    approved = [FAMILY / app.identity for app in APPS.values()]
    require(set(locks) == {p.name for p in approved}
            and set(FAMILY.iterdir()) == {*approved, FAMILY / 'review.json'},
            'review inventory mismatch')
    cards = []
    for folder in approved + [path.resolve() for path in args.study]:
        info, files, digest = read_identity(folder)
        print(folder.name, info['accent'], digest)
        if folder in approved:
            require(digest == locks[folder.name], f'{folder.name} differs from review.json')
        if args.proof:
            cards.append(specimen('Reference' if folder in approved else 'Study', info, files))
    if args.proof:
        require(args.proof.suffix == '.html' and not args.proof.resolve().is_relative_to(SUITE)
                and (not args.proof.exists() or args.proof.stat().st_nlink == 1),
                'choose an HTML output outside the checkout')
        template = Path(__file__).with_name('identity.html').read_text()
        args.proof.write_text(template.replace('<!-- specimens -->', '\n'.join(cards)))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ET.ParseError, ValueError) as error:
        raise SystemExit(str(error)) from error
