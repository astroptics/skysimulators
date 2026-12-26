"""Verify the source record for a release of any app in the suite."""

from functools import cache
import re
import subprocess

from suite_routes import SUITE


def git(root, *args):
    return subprocess.check_output(['git', *args], cwd=root)


@cache
def check_tree(root, revision):
    """Only the committed tree is immutable. Recheck live status on every call."""
    # Limit paths to the suite but request names from the repository root.
    # A nested copy would return a prefixed path for the root manifest.
    listing = git(root, 'ls-tree', '-rz', '--full-name', revision, '--', '.')
    records = listing.split(b'\0')
    if not any(row.partition(b'\t')[2] == b'package.json' for row in records):
        raise ValueError('Expected the suite at the Git root')
    for record in records:
        if record and not record.startswith((b'100644 ', b'100755 ')):
            raise ValueError(f'Unexpected link or submodule in release inputs {record!r}')


def clean_revision(root=SUITE):
    records = git(root, 'status', '--porcelain=v2', '-z', '--branch', '--no-ahead-behind',
                  '--untracked-files=all', '--ignore-submodules=none').split(b'\0')
    if any(row and not row.startswith(b'# ') for row in records):
        raise ValueError('Release packages require a clean suite checkout')
    for row in records:
        if match := re.fullmatch(rb'# branch\.oid ([0-9a-f]{40})', row):
            revision = match[1].decode()
            break
    else:
        raise ValueError('Expected a committed suite revision')
    check_tree(root, revision)
    return revision
