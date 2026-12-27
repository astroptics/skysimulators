"""Exercise coordination independently of host filesystem notification timing."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest
from unittest.mock import patch

from dev_refresh import RETRY
from suite import Development, HOME


class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.live = Development('/', None)
        self.changes = self.live.changes
        self.live.cache[HOME] = (b'old', 'a' * 32, {}, None)
        self.path = '__refresh/home/' + 'a' * 32

    def test_simultaneous_tabs_and_late_request(self):
        start = Barrier(4)

        def check():
            start.wait(timeout=5)
            return self.live.get(self.path)

        with (patch('suite.signature', return_value=b'new') as scan,
              patch('suite.build_app', return_value={}) as build,
              ThreadPoolExecutor(3) as pool):
            checks = [pool.submit(check) for _ in range(3)]
            start.wait(timeout=5)
            self.changes.notify('home')
            versions = [task.result()[2] for task in checks]
            self.assertNotEqual(versions[0], b'a' * 32)
            self.assertEqual(versions, [self.live.get(self.path)[2]] * 3)
            scan.assert_called_once()
            build.assert_called_once()

    def test_coalescing_scopes_and_missed_events(self):
        with self.changes.signal, patch('dev_refresh.monotonic', return_value=5) as clock:
            self.changes.checked('home')
            self.changes.checked('meteorshower')
            other = self.changes.deadlines['meteorshower']
            for _ in range(3):
                self.changes.notify('home')
            self.assertEqual(self.changes.deadlines, {'meteorshower': other})
            self.assertTrue(self.changes.wait('home', lambda: False))
            clock.return_value = other
            self.assertTrue(self.changes.wait('meteorshower', lambda: False))
            self.changes.notify('*')
            self.assertFalse(self.changes.deadlines)

    def test_watcher_exit_and_restart(self):
        self.changes.listen(iter(()))
        self.assertEqual(self.changes.interval, RETRY)
        self.assertEqual(Development('/', None).get(self.path)[2], b'restart')
        self.assertIsNone(Development('/', 'meteorshower').get(self.path))
        self.assertIsNone(self.live.get('__refresh/home/invalid'))
        self.assertIsNone(self.live.get('__refresh/home'))
