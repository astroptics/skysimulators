# SPDX-License-Identifier: AGPL-3.0-only
"""Locate shared build tools from this app in any working directory."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT.parents[1]
sys.path.insert(0, str(SUITE / 'tools'))

import check_identity as identity
import suite_routes as routes

APP = routes.select('meteorshower')
if APP.root != ROOT:
    raise ValueError(f'Unexpected app directory {ROOT}')
