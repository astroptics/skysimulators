# SPDX-License-Identifier: AGPL-3.0-only
"""Run the existing DevTools checks against isolated, loopback-only test sites."""

from contextlib import contextmanager
from functools import partial
import os
from pathlib import Path
from shutil import copytree, which
import subprocess
import tempfile
import threading
import time
from urllib.parse import urlsplit

from meteor_project import APP
from serve import SITE, PreviewHandler, PreviewServer


class TestHandler(PreviewHandler):
    def log_message(self, *args):
        pass

    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            pass  # The lifecycle suite navigates away during transfers.

    def log_request(self, code='-', size='-'):
        # Worker fetches live outside the page's DevTools network session.
        if code == 200:
            self.server.loaded.add(urlsplit(self.path).path)


def chrome_port(process, profile):
    active = profile / 'DevToolsActivePort'
    for _ in range(150):
        if process.poll() is not None:
            break
        if active.exists():
            lines = active.read_text().splitlines()
            if len(lines) >= 2:
                return lines[0]
        time.sleep(0.1)
    raise SystemExit('Chrome did not open its debugging port. Check CHROME_BIN and browser permissions.')


def prepare_source(source):
    from importlib import import_module
    preview = import_module('package-site')
    copytree(SITE, source, ignore=lambda folder, names: [
        name for name in names if (Path(folder) / name).is_symlink()])
    preview.write_preview(source)


@contextmanager
def browser_site(directory):
    """Share an isolated loopback site and browser across integration checks."""
    candidates = ('google-chrome', 'chromium', 'chromium-browser',
                  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    if os.environ.get('CHROME_BIN'):
        candidates = (os.environ['CHROME_BIN'],)
    chrome = next(filter(None, map(which, candidates)), None)
    if not chrome:
        raise SystemExit('Set CHROME_BIN to a Chrome or Chromium executable with WebGL 2.')
    handler = partial(TestHandler, directory=directory)
    with tempfile.TemporaryDirectory() as temp, PreviewServer(('127.0.0.1', 0), handler) as server:
        server.loaded = set()
        base = f'http://127.0.0.1:{server.server_port}/'
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        args = [chrome, '--headless=new', '--no-first-run', '--no-default-browser-check',
                '--disable-background-networking', '--disable-component-update',
                '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
                '--disable-background-timer-throttling', '--disable-renderer-backgrounding',
                '--remote-debugging-port=0', f'--user-data-dir={temp}', 'about:blank']
        if os.environ.get('CHROME_SWIFTSHADER') == '1':
            # GPU-less runners still need a real WebGL 2 context for the packaged viewer.
            args[1:1] = ['--use-gl=angle', '--use-angle=swiftshader']
        with subprocess.Popen(args, stderr=subprocess.DEVNULL) as process:
            thread.start()
            try:
                port = chrome_port(process, Path(temp))
                yield base, dict(os.environ, CHROME_DEBUG_PORT=port), server.loaded
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                server.shutdown()
                thread.join()


def run_checks(directory, release, browser, source_url, paths):
    suites = ('release', 'webgl', 'ui') if browser == 'all' else (browser,)
    copytree(release / 'public', directory / APP.relative)
    with browser_site(directory) as (base, env, loaded):
        for suite in suites:
            mount = APP.relative if suite == 'release' else 'source/'
            print(f'Running {suite} on {base}{mount}', flush=True)
            name = 'browser' if suite == 'ui' else suite
            command = ['node', Path(__file__).with_name(f'check-{name}.mjs'), base + mount]
            if suite == 'release':
                command.append(source_url)
            subprocess.run(command, env=env, timeout=600, check=True)
            if suite == 'release':
                for name in ('app.js', 'meteor/meteor-worker.js', 'sky/panorama-worker.js',
                             'vendor/meteor-flight.wasm', 'vendor/panorama.wasm',
                             'vendor/stellarium-web-engine.wasm'):
                    assert '/' + mount + paths[name] in loaded, f'Packaged viewer missed {name}'
