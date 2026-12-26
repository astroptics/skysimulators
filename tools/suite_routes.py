"""One local build registry. Only the home catalogue controls public listing."""

from dataclasses import dataclass
from pathlib import Path
import re
from urllib.parse import urlsplit

SUITE = Path(__file__).resolve().parents[1]
HOME_ASSETS = 'site'
MENU = 'simulators.v1.json'
PARENT = 'sky-simulators'
RESERVED = {'home', 'website', HOME_ASSETS, PARENT}


def validate_base(base):
    if base != '/' and (not re.fullmatch(r'/(?:[A-Za-z0-9._~-]+/)+', base)
                        or {'.', '..'}.intersection(base.split('/'))):
        raise ValueError(f'Invalid base path {base!r}')
    return base


def validate_origin(origin):
    if origin:
        url = urlsplit(origin)
        if (not re.fullmatch(r'https?://[A-Za-z0-9.-]+(?::[0-9]+)?', origin)
                or not url.hostname or url.port == 0
                or any(not label or label.startswith('-') or label.endswith('-')
                       for label in url.hostname.split('.'))):
            raise ValueError('Expected an HTTP(S) origin without a path, query or credentials.')
    return origin


@dataclass(frozen=True)
class App:
    slug: str
    builder: str

    @property
    def root(self):
        return SUITE / 'apps' / self.slug

    @property
    def identity(self):
        return PARENT if self.slug == 'home' else self.slug

    @property
    def target(self):
        return 'website' if self.slug == 'home' else self.slug

    @property
    def relative(self):
        return '' if self.slug == 'home' else self.slug + '/'

    def mount(self, base='/'):
        return validate_base(base) + self.relative


def register(*simulators):
    apps = {'home': App('home', 'tools/package_site.py')}
    for app in simulators:
        if (app.slug in RESERVED or app.slug in apps
                or not re.fullmatch('[a-z][a-z0-9]*(?:-[a-z0-9]+)*', app.slug)):
            raise ValueError(f'Invalid or duplicate simulator slug {app.slug!r}')
        apps[app.slug] = app
    return apps


APPS = register(App('meteorshower', 'tools/package-site.py'))


def select(slug):
    if slug not in APPS:
        raise ValueError(f'Unknown app {slug!r}. Choose from {", ".join(APPS)}.')
    return APPS[slug]


def listed(slugs):
    """Validate a catalogue without changing registration or inferring publication."""
    result = []
    seen = set()
    for slug in slugs:
        if slug == 'home' or slug in seen:
            raise ValueError(f'Invalid or duplicate listing {slug!r}')
        result.append(select(slug))
        seen.add(slug)
    return result
