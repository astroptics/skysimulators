#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Verify a trusted local handoff against the clean source revision and in Chrome."""

import argparse
from pathlib import Path
import sys
import tempfile

import browser_checks
from check import ROOT, run, verify_package


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--source-url', required=True)
    args = parser.parse_args()
    if not __debug__:
        parser.error('Checks require Python assertions.')
    with tempfile.TemporaryDirectory() as temp:
        expected = Path(temp) / 'rebuilt'
        run(sys.executable, 'tools/package-site.py', '--output', expected, '--source-url', args.source_url)
        paths = verify_package(args.directory, args.source_url)
        assert (args.directory / 'inventory.json').read_bytes() == (expected / 'inventory.json').read_bytes(), \
            'Inventory differs from a clean build'
        browser_checks.run_checks(Path(temp) / 'mounted', args.directory, 'release', args.source_url, paths)


if __name__ == '__main__':
    main()
