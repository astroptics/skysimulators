"""Compose independent, portable app outputs. Only the release CLIs emit handoffs."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from suite_routes import HOME_ASSETS, MENU, SUITE, listed, select, validate_base

OUTPUT = SUITE / '.sky-build'
HOME = select('home')
TYPES = {
    '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json',
    '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png', '.webp': 'image/webp',
    '.bin': 'application/octet-stream', '.ttf': 'font/ttf', '.txt': 'text/plain; charset=utf-8',
    '.zip': 'application/zip', '.wasm': 'application/wasm',
}


def catalogue():
    items = json.loads((HOME.root / 'home/catalogue.json').read_bytes())['simulators']
    if not isinstance(items, list) or not items:
        raise ValueError('Expected a nonempty catalogue')
    return listed(item['slug'] for item in items)


def tree(directory):
    """Only regular public files can cross an app boundary or enter preview."""
    files = {}
    for path in directory.rglob('*'):
        if path.is_symlink():
            raise ValueError(f'Linked output {path}')
        if path.is_dir():
            continue
        if not path.is_file() or path.stat().st_nlink != 1 or path.suffix not in TYPES:
            raise ValueError(f'Unexpected output {path}')
        files[path.relative_to(directory).as_posix()] = path.read_bytes()
    return files


def build_app(app, base, origin='', source=''):
    # A process per rebuild keeps app imports and mutable builder state isolated.
    if app == HOME:
        options = ['portable', 'public', '--base', base, '--origin', origin]
    else:
        options = ['--portable', 'public']
        if source:
            options.extend(['--source-url', source])
    with TemporaryDirectory() as tmp:
        command = [sys.executable, '-B', app.root / app.builder, *options]
        result = subprocess.run(command, cwd=tmp, text=True, stderr=subprocess.PIPE)
        if result.returncode:
            raise ValueError(f'{app.slug} build failed\n{result.stderr.strip()}')
        files = tree(Path(tmp) / 'public')
    if 'index.html' not in files:
        raise ValueError(f'Missing entry for {app.slug}')
    if app == HOME:
        if any(k not in ('index.html', MENU) and not k.startswith(HOME_ASSETS + '/') for k in files):
            raise ValueError('Unexpected home route')
        menu = files[MENU]
        key = f'{HOME_ASSETS}/o/v1/{sha256(menu).hexdigest()}.json'
        if files.get(key) != menu:
            raise ValueError('Different menu bytes')
        rows = json.loads(menu)['simulators']
        if [row['url'] for row in rows] != [a.mount(base) for a in catalogue()]:
            raise ValueError('Unexpected menu routes')
    return {app.relative + name: body for name, body in files.items()}


def fingerprint(base, scope, files):
    payload = [base, scope, {key: sha256(body).hexdigest() for key, body in files.items()}]
    return sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def read_output(root, *, replacing=False):
    error = 'Missing, modified or incomplete .sky-build. Run npm run build in a clean output directory.'
    if root.is_symlink() or not root.is_dir():
        raise ValueError(error)
    names = {path.name for path in root.iterdir()}
    if replacing and 'failed' in names and (root / 'failed').is_file() and not (root / 'failed').is_symlink():
        names.remove('failed')
    if names != {'build.json', 'public'} or any(p.is_symlink() for p in root.iterdir()):
        raise ValueError(error)
    if not (root / 'build.json').is_file() or not (root / 'public').is_dir():
        raise ValueError(error)
    meta = json.loads((root / 'build.json').read_bytes())
    if not isinstance(meta, dict) or meta.keys() != {'base', 'app', 'version', 'digest'}:
        raise ValueError(error)
    base, scope = validate_base(meta['base']), meta['app']
    files = tree(root / 'public')
    entry = select(scope).relative if scope else ''
    if (meta['version'] != 1 or entry + 'index.html' not in files
            or fingerprint(base, scope, files) != meta['digest']):
        raise ValueError(error)
    return base, scope, files


def build(base, scope, origin, source):
    validate_base(base)
    previous = OUTPUT.exists() or OUTPUT.is_symlink()
    if previous:
        read_output(OUTPUT, replacing=True)
        (OUTPUT / 'failed').touch()
    apps = [select(scope)] if scope else [HOME, *catalogue()]
    if source and apps == [HOME]:
        raise ValueError('--source-url requires a simulator')
    with TemporaryDirectory(dir=SUITE, prefix='.sky-tmp-') as tmp:
        folder = Path(tmp) / 'next'
        public = folder / 'public'
        files = {}
        for app in apps:
            for key, data in build_app(app, base, origin, source).items():
                path = public / key
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open('xb') as stream:
                    stream.write(data)
                files[key] = data
        meta = dict(version=1, base=base, app=scope, digest=fingerprint(base, scope, files))
        (folder / 'build.json').write_text(json.dumps(meta, sort_keys=True) + '\n')
        read_output(folder)
        backup = Path(tmp) / 'previous'
        if previous:
            read_output(OUTPUT, replacing=True)
            OUTPUT.rename(backup)
        try:
            folder.rename(OUTPUT)
        except OSError:
            if previous:
                backup.rename(OUTPUT)
            raise
    print(f'Built {scope or "suite"} at {OUTPUT / "public"} (base {base})')
