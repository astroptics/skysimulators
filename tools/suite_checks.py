"""Run suite checks from one installation. App commands retain their own working directory."""

import argparse
import re
import shutil
import subprocess
import sys

from suite_routes import SUITE, select

HOME = select('home')
METEOR = select('meteorshower')


def python(root, *args):
    subprocess.run([sys.executable, '-B', *args], cwd=root, check=True)


def pinned_compiler():
    if not (compiler := shutil.which('emcc')):
        return False
    version = subprocess.check_output([compiler, '--version'], text=True).splitlines()
    return version and re.search(r'\b4\.0\.22\b', version[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--full', action='store_true', help='rebuild native code and run browser checks')
    mode.add_argument('--native', action='store_true', help='only regenerate the native artifacts')
    args = parser.parse_args()
    if not __debug__:
        parser.error('Disable Python optimization for checks.')
    if (args.native or args.full) and not pinned_compiler():
        command = 'build:native' if args.native else 'test:full'
        parser.error(f'npm run {command} needs Emscripten 4.0.22. Activate that SDK on PATH.')
    if args.native:
        python(METEOR.root, 'tools/build-engine.py')
        return
    if not (SUITE / 'node_modules/.bin/esbuild').is_file():
        parser.error('Run npm ci at the suite root before testing.')
    if not shutil.which('cc'):
        parser.error('npm test requires a C compiler (cc) and zlib development files.')
    python(SUITE, 'tools/check_guides.py')
    python(SUITE, 'tools/check_identity.py')
    for root in (SUITE, HOME.root):
        python(root, SUITE / 'tools/run_tests.py')
    subprocess.run(['node', '--check', 'home/header.js'], cwd=HOME.root, check=True)
    flags = ('--rebuild', '--browser') if args.full else ()
    python(METEOR.root, 'tools/check.py', *flags)
    if args.full:
        python(SUITE, 'tools/check_mounts.py')


if __name__ == '__main__':
    main()
