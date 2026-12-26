"""Check the suite and landing page guides independently from each entry point."""

import re

from suite_routes import APPS, SUITE


def check(root, *, apps=False):
    pages = {*root.glob('*.md'), *(root / 'docs').rglob('*.md')}
    entries = {app.root / name for app in APPS.values()
               for name in ('README.md', 'AGENTS.md')} if apps else set()
    links = {}
    for page in pages:
        links[page] = set()
        for link in re.findall(r'\]\(([^)]+)\)', page.read_text()):
            if link.startswith('https://'):
                continue
            path, _, anchor = link.partition('#')
            target = (page.parent / path).resolve() if path else page
            if not target.is_relative_to(SUITE) or not target.is_file():
                raise SystemExit(f'{page}: broken local link {link}')
            if target in pages or target in entries:
                links[page].add(target)
            if anchor:
                headings = re.findall(r'^#+ (.+)$', target.read_text(), re.M)
                if anchor not in {re.sub(r'[^\w -]', '', h.lower()).replace(' ', '-') for h in headings}:
                    raise SystemExit(f'{page}: missing heading {link}')

    for entry in ('README.md', 'AGENTS.md'):
        reached = set()
        pending = {root / entry}
        while pending:
            page = pending.pop()
            reached.add(page)
            pending.update(links.get(page, set()) - reached)
        missing = (pages | entries) - reached
        if missing:
            raise SystemExit(f'Unreachable from {root / entry}: {missing}')
    print(f'Checked {len(pages)} guides in {root.name} from both entry points.')


if __name__ == '__main__':
    check(SUITE, apps=True)
    check(APPS['home'].root)
