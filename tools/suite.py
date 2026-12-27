"""Local Sky Simulators commands. Only serve bytes emitted by a registered app."""

import argparse
from contextlib import nullcontext
from hashlib import sha256
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import signal
from urllib.parse import urlsplit
from uuid import uuid4

from check_identity import FAMILY, reviews
from dev_refresh import Changes, SCRIPT
from suite_build import HOME, OUTPUT, TYPES, build, build_app, catalogue, read_output
from suite_routes import APPS, HOME_ASSETS, MENU, select, validate_base, validate_origin

ERRORS = (ValueError, OSError, TypeError, KeyError, IndexError)


def signature(app):
    """Watch the selected app and only the shared identities it consumes."""
    names = [app.identity]
    if app == HOME:
        names.extend(a.identity for a in catalogue())
    locks = reviews(FAMILY)
    records = [locks.get(name) for name in names]
    for folder in [app.root, *(FAMILY / name for name in names)]:
        if folder.resolve() != folder or not folder.is_dir():
            raise ValueError(f'Invalid source folder {folder}')
        for path in sorted(folder.rglob('*')):
            if path.is_symlink():
                raise ValueError(f'Unexpected source link {path}')
            if path.is_file() and '__pycache__' not in path.parts:
                info = path.stat()
                records.append((str(path), info.st_mtime_ns, info.st_ctime_ns, info.st_size, info.st_ino))
    return sha256(repr(records).encode()).digest()


class Development:
    def __init__(self, base, scope):
        self.base, self.scope = base, scope
        self.cache = {}
        self.changes = Changes()

    def app_for(self, key):
        if self.scope:
            app = select(self.scope)
            return app if key.startswith(app.relative) else None
        first = key.partition('/')[0]
        if first in ('index.html', MENU, HOME_ASSETS):
            return HOME
        app = APPS.get(first)
        if app and app != HOME and (app in self.cache or app in catalogue()):
            return app
        return None

    def refresh(self, app, generation=None):
        with self.changes.signal:
            if generation is not None:
                if app not in self.cache:
                    return None
                if not self.changes.wait(app.slug, lambda: self.cache[app][1] != generation):
                    return self.cache[app]
            self.changes.checked(app.slug)
            try:
                if not self.scope and app != HOME and app not in catalogue():
                    raise ValueError(f'{app.slug} is no longer listed. Use --app {app.slug} to develop it.')
                state = signature(app)
            except ERRORS as exc:
                return self.failure(app, None, exc)
            if app not in self.cache or state != self.cache[app][0]:
                try:
                    files = build_app(app, self.base)
                except ERRORS as exc:
                    return self.failure(app, state, exc)
                self.cache[app] = (state, uuid4().hex, files, None)
            return self.cache[app]

    def failure(self, app, state, exc):
        last = self.cache.get(app)
        if last and last[0] == state and last[3] == str(exc):
            return last
        print(exc, flush=True)
        self.cache[app] = (state, uuid4().hex, {}, str(exc))
        return self.cache[app]

    def get(self, key):
        if key.startswith('__refresh/'):
            slug, _, generation = key.removeprefix('__refresh/').partition('/')
            if not re.fullmatch('[0-9a-f]{32}', generation) or (self.scope and slug != self.scope):
                return None
            record = self.refresh(select(slug), generation)
            return 200, 'text/plain', record[1].encode() if record else b'restart'
        app = self.app_for(key)
        if app is None:
            return None
        if key.endswith('.html') or key == MENU or app not in self.cache:
            self.refresh(app)
        _, version, files, error = self.cache[app]
        if key.endswith('.html'):
            script = SCRIPT.replace('ENDPOINT', self.base + '__refresh/' + app.slug)
            script = script.replace('GENERATION', version).encode()
            if error and key == app.relative + 'index.html':
                return 503, TYPES['.html'], b'<pre>' + escape(error).encode() + b'</pre>' + script
            if key in files:
                return 200, TYPES['.html'], files[key].replace(b'</head>', script + b'</head>', 1)
        if key in files:
            return 200, TYPES[Path(key).suffix], files[key]
        return None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            self.respond()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except ERRORS as exc:
            self.send_error(400, explain=str(exc))

    def respond(self):
        url = urlsplit(self.path)
        base = self.server.base
        path = url.path
        if (url.scheme or url.netloc or not re.fullmatch(r'/[A-Za-z0-9._~/-]*', path)
                or '//' in path or {'.', '..'}.intersection(path.split('/'))):
            return self.send_error(404)
        directory = path + '/'
        if directory == base or (directory.startswith(base) and directory[len(base):-1] in APPS
                                 and self.server.get_file(directory[len(base):] + 'index.html')):
            self.send_response(308)
            self.send_header('Location', path + '/' + ('?' + url.query if url.query else ''))
            self.end_headers()
            return
        if not path.startswith(base):
            return self.send_error(404)
        key = path[len(base):] + ('index.html' if path.endswith('/') else '')
        result = self.server.get_file(key)
        if not result:
            return self.send_error(404)
        status, mime, data = result
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        if self.command == 'GET':
            self.wfile.write(data)


class Server(ThreadingHTTPServer):
    request_queue_size = 128


def serve(mode, port, base, scope):
    if mode == 'preview':
        base, scope, files = read_output(OUTPUT)
        watcher = nullcontext()

        def get_file(key):
            if key in files:
                return 200, TYPES[Path(key).suffix], files[key]
    else:
        live = Development(base, scope)
        get_file = live.get
        watcher = live.changes.watch(scope)
    try:
        server = Server(('127.0.0.1', port), Handler)
    except OSError as error:
        raise ValueError(f'Cannot use port {port}. Try --port 0. {error}') from error
    with server, watcher:
        server.base = base
        server.get_file = get_file
        mount = select(scope or 'home').mount(base)
        print(f'{mode} ({scope or "suite"}) http://127.0.0.1:{server.server_port}{mount}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            # npm can forward the same terminal interrupt during child cleanup.
            signal.signal(signal.SIGINT, signal.SIG_IGN)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_subparsers(dest='mode', required=True)
    for mode in ('dev', 'build', 'preview'):
        command = modes.add_parser(mode, allow_abbrev=False)
        if mode != 'preview':
            command.add_argument('--app')
            command.add_argument('--base', default='/')
        if mode == 'build':
            command.add_argument('--origin', default='')
            command.add_argument('--source-url', default='')
        else:
            command.add_argument('--port', type=int, default=0)
    args = parser.parse_args()
    try:
        if args.mode != 'preview':
            validate_base(args.base)
            if args.app is not None:
                select(args.app)
        if args.mode == 'build':
            build(args.base, args.app, validate_origin(args.origin), args.source_url)
        else:
            if not 0 <= args.port <= 65535:
                parser.error('Choose a port between 0 and 65535.')
            serve(args.mode, args.port, getattr(args, 'base', None), getattr(args, 'app', None))
    except ERRORS as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
