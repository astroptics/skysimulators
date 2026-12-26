"""Run the public commands and a plain static host with the same generated files."""

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler
import json
import os
import socket
import time
from pathlib import Path
import shutil
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import build_opener, ProxyHandler
from urllib.error import HTTPError
from urllib.parse import urlsplit

from suite_routes import MENU, SUITE, select

METEOR = select('meteorshower')
sys.path.insert(0, str(METEOR.root / 'tools'))
from browser_checks import browser_site, PreviewServer


@contextmanager
def command(root, *args):
    with subprocess.Popen(['npm', 'run', '--silent', *args], cwd=root, text=True,
                          start_new_session=True, stdout=subprocess.PIPE) as process:
        try:
            line = process.stdout.readline().strip()
            print(line, flush=True)
            assert 'http://127.0.0.1:' in line, line
            yield line.split()[-1]
        finally:
            if process.poll() is None:
                # Model Ctrl-C for the isolated terminal group. On Linux npm
                # can run the server behind an intermediate shell.
                try:
                    os.killpg(process.pid, signal.SIGINT)
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    raise
        port = urlsplit(line.split()[-1]).port
        for _ in range(40):
            with socket.socket() as probe:
                if probe.connect_ex(('127.0.0.1', port)) != 0:
                    break
            time.sleep(.05)
        else:
            raise AssertionError(f'Server still running on port {port}')


@contextmanager
def static(public, base):
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        mount = directory / base.strip('/')
        shutil.copytree(public, mount, dirs_exist_ok=True)

        class Quiet(SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass

        handler = partial(Quiet, directory=directory)
        with PreviewServer(('127.0.0.1', 0), handler) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield f'http://127.0.0.1:{server.server_port}{base}'
            finally:
                server.shutdown()
                thread.join()


def get(url, status=200):
    try:
        response = build_opener(ProxyHandler({})).open(url, timeout=12)
    except HTTPError as error:
        response = error
    with response:
        assert response.status == status, (url, response.status)
        return response.read()


def check(root, env, url, base, *, live=False):
    assert url.endswith(base)
    menu = json.loads(get(url + MENU))
    assert [r['url'] for r in menu['simulators']] == [METEOR.mount(base)]
    assert (b'__refresh/' in get(url)) == live
    for name in ('missing.wasm', 'inventory.json', 'build.json', '.git/config', 'meteorshower/tools/serve.py'):
        get(url + name, 404)
    if base != '/':
        get(url.removesuffix(base) + METEOR.mount(), 404)
    subprocess.run(['node', 'tools/check-navigation.mjs', url, METEOR.mount(base)],
                   cwd=root, env=env, timeout=150, check=True)


def check_edits(root, env, url):
    # Mutate only the disposable copy. Check live browser reload and repair.
    subprocess.run(['node', 'tools/check-refresh.mjs', url], cwd=root, env=dict(env, SKY_EDIT_FIXTURE=str(root)),
                   check=True, timeout=100)


def run(root):
    with TemporaryDirectory() as tmp, browser_site(Path(tmp)) as (_, env, _):
        for base in ('/', '/skysimulators/', '/labs/sky-1/'):
            with command(root, 'dev', '--', '--base', base) as url:
                check(root, env, url, base, live=True)
                if base == '/skysimulators/':
                    check_edits(root, env, url)
            subprocess.run(['npm', 'run', 'build', '--', '--base', base], cwd=root, check=True)
            with command(root, 'preview') as url:
                check(root, env, url, base)
            with static(root / '.sky-build/public', base) as url:
                check(root, env, url, base)


if __name__ == '__main__':
    # Isolate all outputs and edits, even if the contributor already has a build.
    with TemporaryDirectory() as parent:
        root = Path(parent).resolve() / 'fresh suite'
        shutil.copytree(SUITE, root, symlinks=True, ignore=shutil.ignore_patterns(
            '.git', 'node_modules', '.sky-build', '.sky-tmp-*', '__pycache__'))
        (root / 'node_modules').symlink_to(SUITE / 'node_modules', target_is_directory=True)
        run(root)
