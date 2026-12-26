"""Run one component in its own process so imports stay local to that component."""

import unittest

if __name__ == '__main__':
    tests = unittest.defaultTestLoader.discover('tools')
    if not tests.countTestCases():
        raise SystemExit('No component tests found')
    raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful())
