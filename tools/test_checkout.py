"""Exercise release boundaries with disposable local Git data."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from checkout import clean_revision


class CheckoutTests(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            ['git', '-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid',
             '-c', 'commit.gpgsign=false', *args], cwd=self.root, text=True).strip()

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.git('init', '-q', '--template=')
        (self.root / 'package.json').write_text('{}')
        nested = self.root / 'nested'
        nested.mkdir()
        (nested / 'package.json').write_text('{}')
        self.git('add', '.')
        self.git('commit', '-qm', 'Fixture')

    def test_live_status(self):
        self.git('checkout', '-q', '--detach')
        head = self.git('rev-parse', 'HEAD')
        self.assertEqual(clean_revision(self.root), head)
        file = self.root / 'nested' / 'shared file'
        file.write_text('edit')
        with self.assertRaisesRegex(ValueError, 'clean suite'):
            clean_revision(self.root)
        self.git('add', '.')
        with self.assertRaisesRegex(ValueError, 'clean suite'):
            clean_revision(self.root)
        self.git('commit', '-qm', 'Edit')
        self.assertNotEqual(clean_revision(self.root), head)

    def test_nested_copy(self):
        with self.assertRaisesRegex(ValueError, 'Git root'):
            clean_revision(self.root / 'nested')

    def test_committed_link(self):
        (self.root / 'alias').symlink_to('package.json')
        self.git('add', '.')
        self.git('commit', '-qm', 'Link')
        with self.assertRaisesRegex(ValueError, 'link or submodule'):
            clean_revision(self.root)
