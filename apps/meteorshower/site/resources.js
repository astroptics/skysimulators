// SPDX-License-Identifier: AGPL-3.0-only
// Preview uses source paths. Bundling removes that branch and pins this
// document's complete set of delayed resources without another request.
const assets = import.meta.packaged ? JSON.parse(document.getElementById('asset-map').textContent) : null;
export const buildId = assets?.id ?? new URL(document.getElementById('viewer-module').src).searchParams.get('v');

export function siteResource(path) {
  const key = assets ? assets.files[path] : path;
  if (!key) throw Error('Unknown viewer resource: ' + path);
  const url = new URL(key, document.baseURI);
  if (!assets) url.searchParams.set('v', buildId);
  return url;
}

// Optional dialog data can be retried without reloading the viewer.
// Bound the whole transfer, including a stalled response body.
export async function loadDialogResource(path, format = 'json') {
  const response = await fetch(siteResource(path), { signal: AbortSignal.timeout(12_000) });
  if (!response.ok) throw Error(`${path} HTTP ${response.status}`);
  return response[format]();
}

// A deadline covers headers and the entire body. Owners start this only
// when a transfer gets a slot, never while queued behind other assets.
export async function readAsset(url, lifetime, { priority = 'auto', retry = false, integrity } = {}) {
  const controller = new AbortController();
  const abort = () => controller.abort();
  const timer = setTimeout(abort, 15_000);
  lifetime.addEventListener('abort', abort);
  try {
    const response = await fetch(url, {
      priority, integrity, signal: controller.signal, cache: retry ? 'reload' : 'default',
    });
    if (response.ok) return await response.arrayBuffer();
  } catch {
    // HTTP, transport and decode failures all leave a missing slot.
  } finally {
    lifetime.removeEventListener('abort', abort);
    clearTimeout(timer);
  }
  return null;
}

// Group retries by owner. One wake-up can repair several failed slots.
// After exhaustion only a new selection or a connection change restarts it.
export function recovery(retry) {
  const delays = [500, 1500];
  let attempt = 0;
  let timer;
  let active = false;
  function reset() {
    clearTimeout(timer);
    timer = undefined;
    attempt = 0;
    active = false;
    window.removeEventListener('online', resume);
  }
  function resume() {
    reset();
    retry();
  }
  return {
    reset, resume,
    get active() { return active; },
    get exhausted() { return attempt === delays.length && !timer; },
    schedule() {
      active = true;
      window.addEventListener('online', resume);
      if (timer || attempt === delays.length || !navigator.onLine) return;
      timer = setTimeout(() => {
        timer = undefined;
        if (navigator.onLine) retry();
      }, delays[attempt++]);
    },
  };
}
