"""Development-only change notifications. File signatures remain authoritative."""

from contextlib import contextmanager
import subprocess
from threading import Condition, Thread
from time import monotonic

from suite_routes import APPS, SUITE

RECHECK = 6
RETRY = 0.85

SCRIPT = """<script>
(() => {
  const check = async () => {
    try {
      const response = await fetch('ENDPOINT/GENERATION', {cache:'no-store'});
      if (response.ok && await response.text() !== 'GENERATION') return location.reload();
      if (response.ok) return setTimeout(check, 50);
    } catch { /* Reconnect after a server restart. */ }
    setTimeout(check, 850);
  };
  check();
})();
</script>"""


class Changes:
    """Share one validation per app across tabs, including missed-event checks."""

    def __init__(self):
        self.signal = Condition()
        self.deadlines = {}
        self.interval = RECHECK

    def notify(self, slug):
        with self.signal:
            if slug == '*':
                self.deadlines.clear()
            else:
                self.deadlines.pop(slug, None)
            self.signal.notify_all()

    def wait(self, slug, stale):
        # Caller holds the condition through validation and cache replacement.
        # Bound requests even if a tab goes away without closing its socket.
        def due():
            return monotonic() >= self.deadlines.get(slug, 0)

        self.signal.wait_for(lambda: stale() or due(), timeout=1)
        return not stale() and due()

    def checked(self, slug):
        self.deadlines[slug] = monotonic() + self.interval
        self.signal.notify_all()

    def listen(self, stream):
        for line in stream:
            self.notify(line.strip())
        with self.signal:
            self.interval = RETRY
        self.notify('*')

    @contextmanager
    def watch(self, scope):
        apps = [scope] if scope else APPS
        folders = ['packages/identity', *('apps/' + slug for slug in apps)]
        with subprocess.Popen(['node', 'tools/watch-inputs.mjs', *folders], cwd=SUITE,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as process:
            listener = Thread(target=self.listen, args=(process.stdout,), daemon=True)
            listener.start()
            try:
                yield
            finally:
                process.stdin.close()
                if process.poll() is None:
                    process.terminate()
                process.wait()
                listener.join()
