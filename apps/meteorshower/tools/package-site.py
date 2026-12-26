#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Generate the viewer and notices for development or a static deployment."""

import argparse
import base64
from html import escape
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import build_record
import notices
from meteor_project import ROOT, SUITE
from branding import Branding, ENTRY
from checkout import clean_revision
from static_package import WORKERS, Package


SITE = ROOT / 'site'
BUNDLE_ENTRIES = ('app.js', 'meteor/meteor-worker.js', 'sky/panorama-worker.js')
# Keep the data requests on the same critical path as the WASM download.
SKY_TABLES = ('skydata/stars.bin', 'skydata/galactic-light.bin')
INDEX_ASSETS = {
    'src': ('vendor/stellarium-web-engine.js', 'app.js'),
    'href': ('vendor/stellarium-web-engine.wasm', *SKY_TABLES,
             'styles/base.css',
             *(f'styles/{path.name}' for path in sorted((SITE / 'styles').glob('*.css'))
               if path.name != 'base.css')),
}


def site_files(generated):
    """Resolve logical names once. Never use an old preview as a build input."""
    files = {SITE / name: data for name, data in generated.items()}
    for path in SITE.rglob('*'):
        if path in files or (path.parent == SITE and path.name in ('index.html', 'notices.html')):
            continue
        if path.is_symlink():
            raise ValueError(f'Unexpected link under site: {path}')
        if path.relative_to(SITE).parts[0] != ENTRY.name and path.is_file():
            files[path] = None
    return files


def content(files, path):
    data = files[path]
    return path.read_bytes() if data is None else data


def is_module(path):
    return path.suffix == '.js' and path.parent != SITE / 'vendor'


def check_assets(files):
    """Review non-code additions before they can enter a release."""
    expected = notices.reviewed_assets() | {f'vendor/{name}' for name in build_record.OUTPUTS}
    actual = {p.relative_to(SITE).as_posix() for p in files
              if not is_module(p) and not (p.parent == SITE / 'styles' and p.suffix == '.css')}
    if expected != actual:
        raise ValueError(f'Unreviewed assets: {sorted(actual - expected)}. '
                         f'Missing assets: {sorted(expected - actual)}')


def check_modules(inputs, files):
    """Walk esbuild's resolved imports, including side effects and dynamic imports."""
    modules = {p.relative_to(SITE).as_posix() for p in files if is_module(p)}
    visited = set()
    active = []

    def visit(source):
        if source in active:
            cycle = active[active.index(source):] + [source]
            raise ValueError('Circular app import: ' + ' -> '.join(cycle))
        if source in visited:
            return
        if source not in modules or source not in inputs:
            raise ValueError(f'Unexpected app module: {source}')
        active.append(source)
        for dependency in inputs[source]['imports']:
            target = dependency['path']
            if dependency.get('external'):
                if source == 'meteor/meteor-fragments.js' and target == 'node:fs/promises':
                    continue
                raise ValueError(f'Unexpected external import: {source} -> {target}')
            if target.startswith('ui/') and not source.startswith('ui/') and source != 'app.js':
                raise ValueError(f'Only the app entry point may connect the UI to the model: {source} -> {target}')
            visit(target)
        active.pop()
        visited.add(source)

    for entry in BUNDLE_ENTRIES:
        visit(entry)
    if unused := modules - visited:
        raise ValueError(f'Unreferenced app modules: {sorted(unused)}')


def logo_symbol(brand):
    """Share one inline master between the splash and header. Tabs use their own SVG."""
    svg = brand.files['mark.svg'].decode().strip()
    tag, body = svg.split('>', 1)
    view_box = re.search(r'viewBox="[^"]+"', tag)
    if not tag.startswith('<svg ') or not view_box or not body.endswith('</svg>'):
        raise ValueError('Expected mark.svg with a viewBox')
    return f'<symbol id="brand-icon" {view_box[0]}>{body.removesuffix("</svg>")}</symbol>'


def integrity(path):
    digest = hashlib.sha384((SITE / path).read_bytes()).digest()
    return 'sha384-' + base64.b64encode(digest).decode('ascii')


def render_index(brand, *, packaged=False):
    font = 'fonts/NotoSansSC-sky.ttf'
    parts = {
        'assetMap': '{{assetMap}}' if packaged else '',
        'skyFont': f'<meta id="sky-font" data-path="{font}" content="{integrity(font)}">',
        'skyTables': '\n  '.join(f'<link rel="preload" as="fetch" href="{escape(path)}" crossorigin>'
                                  for path in SKY_TABLES),
        'base': brand.css,
        'gestureStyles': (ENTRY / 'gestures.css').read_text(encoding='utf-8'),
        'splash': (ENTRY / 'startup.css').read_text(encoding='utf-8'),
        'gestures': (ENTRY / 'gestures.js').read_text(encoding='utf-8'),
        'startup': (ENTRY / 'startup.js').read_text(encoding='utf-8'),
        'logo': logo_symbol(brand),
        'wordmarks': brand.files['wordmarks.svg'].decode(),
    }
    template = brand.template('index.html')
    html = re.sub(r'{{(\w+)}}', lambda match: parts.pop(match[1]).strip(), template)
    if parts:
        raise ValueError(f'Missing entry placeholders for {", ".join(parts)}')
    # A successful short HTTP 200 may still be syntactically valid CSS.
    return re.sub(r'as="style" href="(styles/[^"]+)"',
                  lambda m: f'{m[0]} integrity="{integrity(m[1])}"', html)


def inputs():
    build_record.verify_build()
    brand = Branding()
    generated = brand.assets()
    files = site_files(generated)
    check_assets(files)
    notice = notices.render(brand.template('notices.html'))
    return brand, generated, files, notice


def build_id(pages, files):
    digest = hashlib.sha256()
    for name, text in pages.items():
        digest.update(name.encode() + b'\0' + hashlib.sha256(text.encode()).digest())
    for path in sorted(files):
        name = path.relative_to(SITE).as_posix()
        digest.update(name.encode() + b'\0' + hashlib.sha256(content(files, path)).digest())
    return digest.hexdigest()[:12]


def stamp_html(text, version):
    for attribute, assets in INDEX_ASSETS.items():
        for asset in assets:
            pattern = rf'{attribute}="{re.escape(asset)}"'
            text = re.sub(pattern, f'{attribute}="{asset}?v={version}"', text)
    return text


def write_preview(directory):
    """Only generated paths are writable. Production never reads them back."""
    brand, generated, files, notice = inputs()
    pages = {'index.html': render_index(brand), 'notices.html': notice}
    version = build_id(pages, files)
    generated.update({name: text.encode() for name, text in pages.items()})
    directory = directory.resolve()
    for name, data in generated.items():
        path = directory / name
        if path.resolve() != path or path.is_symlink() or (path.exists() and path.stat().st_nlink != 1):
            raise ValueError(f'Unexpected link in preview output {name}')
        if name.endswith('.html'):
            data = stamp_html(data.decode(), version).encode()
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.is_file() or path.read_bytes() != data:
            path.write_bytes(data)
    return version


def bundle_modules(package, files):
    # Keep import.meta.url relative to the worker entry for its WASM file.
    # The native Node test loader is only reached for file: URLs.
    esbuild = SUITE / 'node_modules/.bin/esbuild'
    if not esbuild.is_file():
        raise SystemExit('Run npm ci from the suite root before packaging the viewer.')
    # Check the resolved graph before recording any bundle.
    with TemporaryDirectory() as temp:
        metadata = Path(temp) / 'graph.json'
        bundles = Path(temp) / 'bundles'
        defines = ['--define:import.meta.packaged=true']
        for tag, kernel in [('flight', 'meteor-flight'), ('panorama', 'panorama')]:
            filename = Path(package.files[f'vendor/{kernel}.wasm']['key']).name
            defines.append(f'--define:import.meta.{tag}Kernel={json.dumps("./" + filename)}')
        subprocess.run([esbuild, *defines, *BUNDLE_ENTRIES, '--bundle', '--minify', '--format=esm',
                        '--target=es2022', '--external:node:fs/promises', '--outbase=.', f'--outdir={bundles}',
                        f'--metafile={metadata}', '--legal-comments=inline',
                        '--banner:js=// Simulator code SPDX-License-Identifier: AGPL-3.0-only', '--log-level=warning'],
                       cwd=SITE, check=True)
        check_modules(json.loads(metadata.read_text(encoding='utf-8'))['inputs'], files)
        for entry in BUNDLE_ENTRIES:
            data = (bundles / entry).read_bytes()
            deps = [WORKERS[entry]] if entry in WORKERS else []
            package.put(entry, data, deps)


def package(destination, source_url, revision):
    brand, _, files, notice = inputs()
    result = Package(destination, portable=revision is None)
    pages = {'notices.html': notice}
    for path in sorted(files):
        name = path.relative_to(SITE).as_posix()
        if is_module(path) or (source_url and name == 'source.html'):
            continue
        data = content(files, path)
        if path.suffix == '.html':
            pages[name] = data.decode()
            continue
        if path.suffix == '.css' and re.search(r'url\s*\(|@import', data.decode(), re.I):
            raise ValueError(f'Unresolved CSS dependency in {name}')
        result.put(name, data)
    bundle_modules(result, files)
    result.documents(pages, source_url)
    return result.finish(render_index(brand, packaged=True), revision)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--stamp', action='store_true', help='Refresh ignored preview files from their templates')
    mode.add_argument('--portable', type=Path, help='Static site without a release handoff')
    mode.add_argument('--output', type=Path, help='Create a static release in an empty directory')
    parser.add_argument('--source-url', help='Exact corresponding source for a public deployment')
    args = parser.parse_args()
    if args.stamp:
        if args.source_url:
            parser.error('Source links apply only to packages.')
        print('Site build', write_preview(SITE))
    else:
        revision = clean_revision() if args.output or args.source_url else None
        if args.source_url:
            url = urlsplit(args.source_url)
            if (url.scheme != 'https' or not url.hostname or url.username is not None
                    or not re.fullmatch(r'https://[A-Za-z0-9.-]+(?:/[A-Za-z0-9_.-]+)+', args.source_url)
                    or any(part in ('.', '..') for part in url.path.split('/'))
                    or url.path.split('/')[-1] != revision):
                parser.error('Expected an HTTPS source link ending in the exact checkout revision.')
        output = (args.output or args.portable).resolve()
        if output.is_relative_to(SUITE) or (output.exists() and (not output.is_dir() or any(output.iterdir()))):
            parser.error('Choose an empty output directory outside the suite checkout.')
        digest = package(output, args.source_url, revision if args.output else None)
        if revision and clean_revision() != revision:
            parser.error('Source changed during packaging.')
        if args.output:
            print('Package', digest)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from error
