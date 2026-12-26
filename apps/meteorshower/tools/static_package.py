# SPDX-License-Identifier: AGPL-3.0-only
"""Write package v1, from leaf data to workers, documents and the final entry."""

from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from meteor_project import APP, ROOT

WORKERS = {'meteor/meteor-worker.js': 'vendor/meteor-flight.wasm',
           'sky/panorama-worker.js': 'vendor/panorama.wasm'}
CREDITS = ('credits.html', 'credits.zh-CN.html')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode('ascii')


def digest(data):
    return sha256(data).hexdigest()


def extension(name):
    suffix = Path(name).suffix
    if suffix in ('', '.md', '.utf8'):
        return 'txt'
    if suffix not in ('.js', '.wasm', '.json', '.webp', '.bin', '.svg', '.png', '.zip', '.ttf', '.txt', '.css'):
        raise ValueError(f'No serving profile for {name}')
    return suffix[1:]


class References(HTMLParser):
    """Resolve only real tag attributes, leaving inline scripts and legal texts intact."""

    def __init__(self, assets, group=(), source_url=None):
        super().__init__(convert_charrefs=False)
        self.assets = assets
        self.group = group
        self.source_url = source_url
        self.dependencies = set()
        self.edits = []

    def resolve(self, value):
        if not value or value.startswith(('#', 'https://')):
            return value
        url = urlsplit(value)
        if url.query:
            raise ValueError(f'Unexpected query in {value}')
        name = url.path
        if name == './':
            return '../../../' if self.group else './'
        if name == 'source.html' and self.source_url:
            return self.source_url
        if url.netloc or url.scheme or (name not in self.group and name not in self.assets):
            raise ValueError(f'Unknown resource {value}')
        self.dependencies.add(name)
        if name in self.group:
            return value
        key = self.assets[name]['key']
        return ('../../../' if self.group else '') + key + ('#' + url.fragment if url.fragment else '')

    def handle_starttag(self, tag, attrs):
        raw = self.get_starttag_text()
        updated = raw
        for attr, value in attrs:
            if attr not in ('src', 'href'):
                continue
            resolved = self.resolve(value)
            if value == resolved:
                continue
            token = f'{attr}="{escape(value, quote=True)}"'
            if updated.count(token) != 1:
                raise ValueError(f'Expected unambiguous quoted {attr} in {tag}')
            updated = updated.replace(token, f'{attr}="{escape(resolved, quote=True)}"')
        if updated != raw:
            line, col = self.getpos()
            self.edits.append((line, col, raw, updated))

    def render(self, text):
        self.feed(text)
        self.close()
        lines = text.split('\n')
        offsets = [0]
        for line in lines:
            offsets.append(offsets[-1] + len(line) + 1)
        for line, col, raw, updated in reversed(self.edits):
            start = offsets[line-1] + col
            if not text.startswith(raw, start):
                raise ValueError('Invalid template position')
            text = text[:start] + updated + text[start+len(raw):]
        return text


class Package:
    def __init__(self, directory, *, portable=False):
        self.public = directory if portable else directory / 'public'
        self.public.mkdir(parents=True, exist_ok=portable)
        self.files = {}

    def put(self, name, data, dependencies=(), key=None):
        checksum = digest(data)
        if key is None:
            key = f'o/v1/{checksum}.{extension(name)}'
        path = self.public / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        self.files[name] = dict(key=key, size=len(data), sha256=checksum, requires=sorted(dependencies))

    def documents(self, pages, source_url):
        rendered = {}
        for name, text in pages.items():
            refs = References(self.files, pages, source_url)
            rendered[name] = (refs.render(text).encode(), refs.dependencies)
        group = digest(canonical({k: digest(data) for k, (data, _) in rendered.items()}))
        for name, (data, dependencies) in rendered.items():
            self.put(name, data, dependencies, f'd/v1/{group}/{name}')

    def finish(self, entry, revision):
        # A single release-local lookup for dynamic users. Workers bind their
        # own WASM at bundle time. All static head links still preload directly.
        dynamic = {name: row['key'] for name, row in self.files.items()
                   if name in WORKERS or name in CREDITS or name.endswith(('.webp', '.bin', '.ttf', '.json'))}
        refs = References(self.files)
        entry = refs.render(entry)
        stamp = digest(entry.encode() + canonical(dynamic))[:12]
        data = canonical(dict(id=stamp, files=dynamic)).decode().replace('<', r'\u003c')
        html = entry.replace('{{assetMap}}', f'<script type="application/json" id="asset-map">{data}</script>')
        if html == entry or '?v=' in html:
            raise ValueError('Missing resource map or unpinned reference')
        # Keep source materials and descriptive metadata in the release closure
        # even if the viewer never requests them during a typical observation.
        support = {name for name in self.files if name.endswith(('properties', '.utf8'))}
        self.put('index.html', html.encode(), refs.dependencies | dynamic.keys() | support, 'index.html')
        if revision is None:
            return
        source = dict(repository=f'local/{APP.target}', commit=revision,
                      rights=digest((ROOT / 'ASSETS.md').read_bytes()))
        manifest = canonical(dict(version=1, target=APP.target, source=source, files=self.files, roots={}))
        (self.public.parent / 'inventory.json').write_bytes(manifest)
        return digest(manifest)
