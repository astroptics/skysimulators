#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only

"""Check documentation, bundled assets, packaging, JavaScript and native models."""

import base64
import hashlib
import json
from html import unescape
from importlib import import_module
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zlib
from urllib.parse import urlsplit

import annual_peaks
import branding
import browser_checks
import build_record
import check_docs
import notices
from check_cli import check_parser
from meteor_project import APP, ROOT
from star_catalog import ROW, STARS, catalog_rows, pack_catalog


def run(*command):
    subprocess.run(command, cwd=ROOT, check=True)


def check_engine_scope():
    engine = ROOT / 'engine'
    modules = {p.stem for p in (engine / 'src/modules').glob('*.c')}
    assert modules == {'atmosphere', 'constellations', 'labels', 'landscape',
                       'milkyway', 'movements', 'planets', 'stars'}
    ini = (engine / 'data/planets.ini').read_text()
    assert re.findall(r'^\[(\w+)\]', ini, re.M) == [
        'sun', 'mercury', 'venus', 'earth', 'mars', 'jupiter',
        'saturn', 'uranus', 'neptune', 'moon']
    for sky in (engine / 'apps/test-skydata', ROOT / 'site/skydata'):
        assert {p.name for p in (sky / 'surveys/sso').iterdir()} == {'moon'}
    assert {p.name for p in (engine / 'data/textures').iterdir()} == {'earth_shadow.png'}


def check_star_catalog():
    source = ROOT / 'engine/apps/test-skydata/stars'
    installed = ROOT / 'site/skydata/stars.bin'
    groups = catalog_rows(source)
    packed = installed.read_bytes()
    assert packed[:4] == b'HIP2' and zlib.decompress(packed[4:]) == zlib.decompress(pack_catalog(groups)[4:])
    culture = Path('skycultures/western')
    for name in ('index.json', 'description.md'):
        assert (source.parent / culture / name).read_bytes() == (installed.parent / culture / name).read_bytes()
    western = json.loads((installed.parent / culture / 'index.json').read_text())
    figures = western['constellations']
    assert len(figures) == len({c['iau'] for c in figures}) == 88
    assert set(western) == {'constellations'}
    names = (ROOT / 'site/sky/constellation-names.js').read_text()
    assert {f['name'] for f in figures} == set(re.findall(r'"([^"]+)": "', names))
    edges = {}
    for figure in figures:
        assert set(figure) == {'iau', 'name', 'lines', 'parallels'}
        assert 1 <= len(figure['lines']) <= 32 and all(len(line) == 2 for line in figure['lines'])
        assert 1 <= len(figure['parallels']) <= 32
        for arc in figure['parallels']:
            edges.setdefault(tuple(arc), set()).add(figure['iau'])
    assert len(edges) == 392 and all(len(pair) == 2 for pair in edges.values())
    # Test every RA interval, including the wrap. Crossing each parallel
    # must transfer the ray from exactly one guide to exactly one other.
    for ra in {x for a, b, _ in edges for x in (a, b)}:
        owner = {'UMi'}
        crossings = [(dec, pair) for (a, b, dec), pair in edges.items()
                     if (ra - a) % 86400 < (b - a) % 86400]
        for _, pair in sorted(crossings, reverse=True):
            owner ^= pair
            assert len(owner) == 1
        assert owner == {'Oct'}
    with tempfile.TemporaryDirectory() as temp:
        binary = str(Path(temp) / 'hip')
        run('cc', '-Iengine/src', 'tools/check-hip.c', 'engine/src/hip.c', '-lz', '-o', binary)
        decoded = subprocess.check_output([binary, installed])
        assert decoded == b''.join(ROW.pack(*row) for group in groups for row in group)
    ids = {row[0] for group in groups for row in group}
    assert len(ids) == STARS
    assert all(hip in ids for c in figures for line in c['lines'] for hip in line)
    assert 'CC BY-SA 4.0' in (installed.parent / culture / 'description.md').read_text()


def check_notices(output, source_url, paths):
    """Check the delivered texts and links independently of site stamping."""
    def asset(name):
        return output / paths[name]

    directory = asset('notices.html').parent
    page = asset('notices.html').read_text(encoding='utf-8')
    texts = [unescape(text) for text in re.findall(r'<pre>(.*?)</pre>', page, re.S)]
    expected = [p.read_text(encoding='utf-8') for pattern in notices.DOCUMENTS for p in ROOT.glob(pattern)]
    assert sorted(texts) == sorted(expected), 'Notice text missing or altered in package'
    assert '<script' not in page
    modified = page.partition('id="modifications"')[2].partition('</p>')[0]
    dates = re.findall(r'<time datetime="(\d{4}-\d{2}-\d{2})">\1</time>', modified)
    assert len(dates) == 2 and dates[0] <= dates[1], 'Missing or invalid modification period'
    # Keep the shipped version labels in step with the selected upstream headers.
    vendors = ROOT / 'engine/ext_src'
    webp = (vendors / 'webp/src/dec/vp8i_dec.h').read_text(encoding='utf-8')
    parts = re.findall(r'^#define DEC_(?:MAJ|MIN|REV)_VERSION (\d+)$', webp, re.M)
    assert len(parts) == 3 and f'>libwebp {".".join(parts)}</a>' in page
    zlib_header = (vendors / 'zlib/zlib.h').read_text(encoding='utf-8')
    version = re.search(r'^#define ZLIB_VERSION "([^"]+)"', zlib_header, re.M)
    assert version and f'>zlib {version[1]}</a>' in page
    assert asset('LICENSE').read_bytes() == (ROOT / 'LICENSE').read_bytes()
    for marker in ('10.6084/m9.figshare.4290866.v1', 'CC BY-NC 3.0 IGO', 'CC BY-SA 4.0',
                   'HEALPix', '2007 Fabien Chereau'):
        assert marker in page, marker
    assert 'CDS/VizieR' in page and 'Wikidata:Licensing' in page
    assert '10.26093/cds/vizier.35800067' in page
    for doi in ('xvudnb9b', 'gr6w4b5g', 'vgssnyfg', 'f6rvvnev'):
        assert f'10.25039/CIE.DS.{doi}' in page
    for name in ('credits.html', 'credits.zh-CN.html', 'notices.html'):
        html = asset(name).read_text(encoding='utf-8')
        assert re.findall(r'data-source-link href="([^"]+)"', html) == [source_url], name
        if name != 'notices.html':
            software = html.partition('id="software"')[2].partition('<h2')[0]
            assert 'data-notices-link href="notices.html"' in software, name
            assert 'href="notices.html#modifications"' in software, name
            assert 'data-source-link' in software and f'href="../../../{paths["LICENSE"]}"' in software, name
        for href in re.findall(r'href="([^"]+)"', html):
            url = urlsplit(href)
            if url.scheme:
                continue
            target = directory / (url.path or name)
            assert target.resolve().is_relative_to(output.resolve()) and target.exists(), (name, href)
            if url.fragment:
                assert f'id="{url.fragment}"' in target.read_text(encoding='utf-8'), (name, href)
    # Minification must retain data terms in every bundle using the spectrum.
    for name in ('app.js', 'meteor/meteor-worker.js'):
        script = asset(name).read_text(encoding='utf-8')
        assert 'CC BY-SA 4.0' in script and all('CIE.DS.' + doi in script for doi in ('xvudnb9b', 'gr6w4b5g')), name
    for name, checksum in notices.IMAGE_SOURCES.items():
        assert f'href="../../../{paths[name]}"' in page
        assert hashlib.sha256(asset(name).read_bytes()).hexdigest() == checksum


def checkout_revision():
    return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()


def verify_package(directory, source_url):
    """Validate this exact handoff against the checkout, including lazy assets."""
    site = ROOT / 'site'
    assert not directory.is_symlink() and not any(p.is_symlink() for p in directory.rglob('*'))
    assert {p.name for p in directory.iterdir()} == {'inventory.json', 'public'}
    output = directory / 'public'
    manifest = json.loads((directory / 'inventory.json').read_bytes())
    rows = manifest['files']
    assert manifest['version'] == 1 and manifest['target'] == APP.target
    assert manifest['source'] == dict(repository=f'local/{APP.target}', commit=checkout_revision(),
                                      rights=hashlib.sha256((ROOT / 'ASSETS.md').read_bytes()).hexdigest())
    paths = {name: row['key'] for name, row in rows.items()}
    bundles = {'app.js', 'meteor/meteor-worker.js', 'sky/panorama-worker.js'}
    expected = notices.reviewed_assets() | bundles | {'index.html', 'notices.html'}
    expected.update('vendor/' + name for name in build_record.OUTPUTS)
    generated = branding.Branding().assets()
    expected.add('styles/base.css')
    if source_url:
        expected.remove('source.html')
    expected.update('styles/' + sheet.name for sheet in (site / 'styles').glob('*.css'))
    assert set(paths) == expected, expected ^ set(paths)
    actual = {p.relative_to(output).as_posix() for p in output.rglob('*') if p.is_file()}
    assert actual == set(paths.values()) and paths['index.html'] == 'index.html'
    html = (output / 'index.html').read_text()
    group = {k: rows[k]['sha256'] for k in rows if k.endswith('.html') and k != 'index.html'}
    group_id = hashlib.sha256(json.dumps(group, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    asset_map = json.loads(re.search(r'id="asset-map">([^<]+)</script>', html)[1])['files']
    assert asset_map == {n: key for n, key in paths.items() if n.endswith(
        ('.bin', '.webp', '.json', '.ttf', 'worker.js')) or n.startswith('credits.')}
    for name, key in paths.items():
        data = (output / key).read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        assert sha == rows[name]['sha256'] and len(data) == rows[name]['size'], name
        if name in group:
            assert key == f'd/v1/{group_id}/{name}'
        elif name != 'index.html':
            suffix = Path(name).suffix
            if suffix in ('.md', '.utf8', ''):
                suffix = '.txt'
            assert key == f'o/v1/{sha}{suffix}', name
            if name not in bundles:
                assert (generated[name] if name in generated else (site / name).read_bytes()) == data, name
        if name.endswith(('.ttf', '.css')) and name != 'styles/base.css':
            assert 'sha384-' + base64.b64encode(hashlib.sha384(data).digest()).decode() in html
    for worker, kernel in [('meteor/meteor-worker.js', 'meteor-flight'), ('sky/panorama-worker.js', 'panorama')]:
        filename = Path(paths[f'vendor/{kernel}.wasm']).name
        assert './' + filename in (output / paths[worker]).read_text()
    wasm = (output / paths['vendor/stellarium-web-engine.wasm']).read_bytes()
    for name in ('skydata/stars.bin', 'skydata/galactic-light.bin', 'vendor/stellarium-web-engine.wasm'):
        assert html.count(f'as="fetch" href="{paths[name]}" crossorigin') == 1
    for name in paths:
        if name.endswith(('stars.bin', 'galactic-light.bin', 'coverage.bin')):
            data = (output / paths[name]).read_bytes()
            assert len(data) > 12 and data[12:] not in wasm
    assert '?v=' not in html
    branding.check_package(output, paths)
    check_notices(output, source_url or 'source.html', paths)
    return paths


def check_package(browser):
    packager = import_module('package-site')
    revision = checkout_revision()
    source_url = 'https://example.invalid/simulator/tree/' + revision
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for name, url in [('local', None), ('release', source_url)]:
            output = root / name
            # Local checks also run on uncommitted edits. The release CLI separately
            # requires a clean checkout before recording a source revision.
            packager.package(output, url, revision)
            paths = verify_package(output, url)
        mounted = root / 'mounted'
        source = mounted / 'source'
        browser_checks.prepare_source(source)
        for name, data in branding.Branding().assets().items():
            actual = (source / name).read_bytes()
            if name.endswith('.html'):
                actual = re.sub(rb'\?v=[0-9a-f]{12}(?=")', b'', actual)
            assert actual == data, name
        if browser:
            browser_checks.run_checks(mounted, root / 'release', browser, source_url, paths)


def main():
    parser = check_parser()
    args = parser.parse_args()
    if not __debug__:
        parser.error('Checks require Python assertions. Disable optimization.')
    build_record.verify_build()
    if args.rebuild:
        native = [build_record.RECORD, *(ROOT / 'site/vendor' / name for name in build_record.OUTPUTS)]
        previous = {path: path.read_bytes() for path in native}
        with tempfile.TemporaryDirectory() as build:
            run(sys.executable, 'tools/build-engine.py', '--work-dir', build)
        changed = [path.name for path in native if path.read_bytes() != previous[path]]
        if changed:
            parser.error(f'Rebuild changed {changed}. Review outputs of npm run build:native before retrying.')
        print('Clean rebuild reproduced the native build record and all four outputs.', flush=True)
    check_docs.check()
    assert annual_peaks.generate() == annual_peaks.TABLE.read_bytes(), 'Run python3 tools/annual_peaks.py'
    check_package(args.browser)
    check_engine_scope()
    check_star_catalog()
    for script in sorted((ROOT / 'site').rglob('*.js')):
        if script.parent.name != 'vendor':
            run('node', '--check', str(script))
    for script in sorted((ROOT / 'tools').rglob('*.mjs')):
        run('node', '--check', str(script))
    run('node', 'tools/check-physics.mjs')
    run('node', 'tools/check-afterglows.mjs')
    run('node', 'tools/check-spectrum.mjs')
    run('node', 'tools/check-flight-populations.mjs')
    run('node', 'tools/check-flight-morphology.mjs')
    run('node', 'tools/check-showers.mjs')
    run('node', 'tools/check-annual.mjs')
    run('node', 'tools/check-field-view.mjs')
    run('node', 'tools/check-galaxy.mjs')
    run('node', 'tools/check-render-detail.mjs')
    run('node', 'tools/check-stream.mjs')
    run('node', 'tools/check-shower-camera.mjs')
    run('node', 'tools/check-session.mjs')
    sky = ['skybrightness.c', 'scattering.c', 'night_sky.c', 'celestial.c', 'galactic.c', 'algos/refraction.c']
    with tempfile.TemporaryDirectory() as temp:
        moon = str(Path(temp) / 'moon')
        run('cc', '-Iengine/src', '-Iengine/ext_src/erfa', 'tools/check-moon.c',
            'engine/ext_src/erfa/erfa.c', 'engine/ext_src/erfa/moon98.c', '-lm', '-o', moon)
        run(moon)
        frames = str(Path(temp) / 'frames')
        run('cc', '-Iengine/src', '-Iengine/ext_src/erfa', '-Iengine/ext_src/uthash',
            '-Iengine/ext_src/json', '-include', 'engine/src/log.h', 'tools/check-frames.c',
            'engine/src/algos/utctt.c', 'engine/src/algos/deltat.c',
            'engine/ext_src/erfa/erfa.c', '-lm', '-o', frames)
        run(frames)
        for name, sources in (
            ('gestures', ['utils/gesture.c']),
            ('refraction', ['algos/refraction.c']),
            ('terrain', ['terrain.c']),
            ('meter', ['tonemapper.c']),
            ('illumination', ['meteor_illumination.c']),
            ('airglow', sky),
            ('skyglow', sky),
            ('celestial', sky),
            ('stellar-contrast', sky + ['visibility.c', 'skycolor.c', 'sky_dome.c']),
        ):
            binary = str(Path(temp) / name)
            run('cc', '-Iengine/src', f'tools/check-{name}.c',
                *(f'engine/src/{src}' for src in sources), '-lm', '-o', binary)
            if name == 'stellar-contrast':
                reference = subprocess.check_output([binary], cwd=ROOT, text=True)
                run('node', 'tools/check-appearance.mjs', *reference.split())
            else:
                run(binary)


if __name__ == '__main__':
    main()
