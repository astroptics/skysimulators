"""Exercise the shared identities from the suite checkout, including failed reviews."""

import base64
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from check_identity import FAMILY, SUITE, lettering, read_identity, reviews


class IdentityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.study = self.root / 'sample'
        shutil.copytree(FAMILY / 'sky-simulators', self.study)

    def test_ambiguous_inputs(self):
        review = self.root / 'review.json'
        review.write_text('{"sample":"a","sample":"b"}')
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            reviews(self.root)
        alias = self.root / 'alias'
        alias.symlink_to(self.study, target_is_directory=True)
        with self.assertRaises(ValueError):
            read_identity(alias)
        path = self.study / 'mark.svg'
        path.unlink()
        path.symlink_to(FAMILY / 'sky-simulators/mark.svg')
        with self.assertRaisesRegex(ValueError, 'missing local'):
            read_identity(self.study)

    def test_outside_study(self):
        metadata = self.study / 'identity.json'
        metadata.write_text(json.dumps({'en': 'Example & Sky', 'zh-CN': '示例', 'accent': '#CEDFEF'}))
        target = self.root / 'board.html'
        subprocess.run([sys.executable, '-B', SUITE / 'tools/check_identity.py',
                        '--study', self.study, '--proof', target], cwd=self.root, check=True)
        html = target.read_text()
        self.assertIn('Example &amp; Sky', html)
        self.assertIn('示例', html)
        self.assertEqual(html.count('<small>Study</small>'), 1)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn('<script', html)
        self.assertNotIn('src="http', html)
        self.assertNotIn('sample', json.loads((FAMILY / 'review.json').read_text()))

    def test_wordmark_origin_is_applied_only_once(self):
        data = (b'<defs xmlns="http://www.w3.org/2000/svg">'
                b'<symbol id="wordmark-en" viewBox="40 370 6940 830"/></defs>')
        svg = base64.b64decode(lettering(data, 'en').split(',')[1])
        self.assertIn(b'viewBox="0 0 6940 830"', svg.split(b'>', 1)[0])
        self.assertIn(data, svg)

    def test_unreviewed_files(self):
        (self.study / 'private.txt').touch()
        with self.assertRaisesRegex(ValueError, 'five identity files'):
            read_identity(self.study)

    def test_artwork_drift(self):
        for name, before, after in [
                ('identity.json', b'#DCE4F0', b'#181818'),
                ('mark.svg', b'0 0 128 128', b'0 0 128 127'),
                ('mark.svg', b'</svg>', b'<script/></svg>'),
                ('mark.svg', b'</svg>', b'<path fill="url(https://example.invalid)"/></svg>'),
                ('favicon.svg', b'</svg>', b'<path fill="url(#missing)"/></svg>'),
                ('wordmarks.svg', b'wordmark-zh', b'wordmark-en'),
                ('touch.png', b'IHDR', b'XXXX')]:
            with self.subTest(name=name, after=after):
                original = (FAMILY / 'sky-simulators' / name).read_bytes()
                self.assertIn(before, original)
                (self.study / name).write_bytes(original.replace(before, after, 1))
                with self.assertRaises(ValueError):
                    read_identity(self.study)
                (self.study / name).write_bytes(original)

    def test_changed_but_valid_accent_requires_review(self):
        _, _, digest = read_identity(self.study)
        path = self.study / 'identity.json'
        path.write_text(path.read_text().replace('#DCE4F0', '#DCE4EF'))
        self.assertNotEqual(read_identity(self.study)[2], digest)
