"""Build or verify a deterministic, standalone website handoff from a clean checkout."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import build_home
from home_project import APP, ROOT, SUITE
from check_identity import require
from suite_routes import HOME_ASSETS, MENU, validate_base, validate_origin
from checkout import clean_revision

ENTRY = 'index.html'


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def digest(body):
    return sha256(body).hexdigest()


def payload(revision, *, base='/', origin=build_home.ORIGIN):
    """Only these inputs produce public files. No directory copy or runtime lookup."""
    files = {}
    rows = {}

    def add(name, body, requires=()):
        checksum = digest(body)
        key = ENTRY if name == ENTRY else f'o/v1/{checksum}{Path(name).suffix}'
        rows[name] = dict(key=key, sha256=checksum, size=len(body), requires=sorted(requires))
        files['public/' + key] = body
        return key

    paths = {name: add(name, path.read_bytes()) for name, path in build_home.assets().items()}
    catalogue = json.loads((build_home.HOME / 'catalogue.json').read_text())
    html, menu = build_home.documents(catalogue, paths, base=base, origin=origin)
    data = canonical(menu)
    require(len(data) <= 65536, 'navigation data exceeds 64 KiB')
    add(MENU, data)
    add(ENTRY, html.encode(), tuple(rows))
    if revision is None:
        # Portable builds have no release record. Mount the exact menu twice.
        public = {MENU: data}
        for row in rows.values():
            key = row['key']
            public[key if key == ENTRY else HOME_ASSETS + '/' + key] = files['public/' + key]
        return public
    source = dict(repository=f'local/{APP.target}', commit=revision,
                  rights=digest((ROOT / 'ASSETS.md').read_bytes()))
    files['inventory.json'] = canonical(dict(version=1, target=APP.target, source=source,
                                             files=rows, roots={}))
    return files


def verify(directory, expected):
    """Walk only expected directories and never follow a symlink in the handoff."""
    directories = {parent for name in expected for parent in Path(name).parents}
    seen = set()

    def visit(path):
        name = path.relative_to(directory)
        require(not path.is_symlink(), f'unexpected symbolic link {name}')
        if name in directories:
            require(path.is_dir(), f'expected directory {name}')
            for child in path.iterdir():
                visit(child)
            return
        key = name.as_posix()
        require(key in expected and path.is_file() and path.stat().st_nlink == 1,
                f'unexpected or linked file {name}')
        require(path.stat().st_size == len(expected[key]) and path.read_bytes() == expected[key],
                f'content mismatch {name}')
        seen.add(key)

    visit(directory)
    require(expected.keys() == seen, f'missing files {sorted(expected.keys() - seen)}')


def package(directory, *, build):
    require(not directory.resolve().is_relative_to(SUITE), 'use a directory outside this checkout')
    revision = clean_revision()
    files = payload(revision)
    if build:
        directory.mkdir()
        for name, body in files.items():
            path = directory / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as stream:
                stream.write(body)
    verify(directory, files)
    require(clean_revision() == revision, 'source changed during packaging')
    return digest(files['inventory.json'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['build', 'verify', 'portable'])
    parser.add_argument('directory', type=Path)
    parser.add_argument('--base', default='/')
    parser.add_argument('--origin', default='')
    args = parser.parse_args()
    try:
        if args.action == 'portable':
            require(not args.directory.resolve().is_relative_to(SUITE), 'build outside this checkout')
            files = payload(None, base=validate_base(args.base), origin=validate_origin(args.origin))
            args.directory.mkdir()
            for name, data in files.items():
                path = args.directory / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        elif args.base != '/' or args.origin:
            parser.error('Only portable builds take a base or origin.')
        else:
            print(package(args.directory, build=args.action == 'build'))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from error
