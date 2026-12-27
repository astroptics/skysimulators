// Batch editor saves. The server verifies inputs before rebuilding.
import { watch } from 'node:fs';

const changed = new Set();
let timer;
function notify(scope) {
  changed.add(scope);
  timer ??= setTimeout(() => {
    for (const key of changed) console.log(key);
    changed.clear();
    timer = undefined;
  }, 40);
}

for (const folder of process.argv.slice(2)) {
  const watcher = watch(folder, { recursive: true }, (_, filename) => {
    if (filename?.split('/').includes('__pycache__')) return;
    // A catalogue change can withdraw or restore a simulator route.
    const shared = folder === 'packages/identity' ||
      (folder === 'apps/home' && (!filename || filename === 'home/catalogue.json'));
    notify(shared ? '*' : folder.slice('apps/'.length));
  });
  watcher.on('error', () => process.exit(1));
}
// Close the gap between a first request and watch registration.
notify('*');
process.stdin.on('end', () => process.exit());
process.stdin.resume();
