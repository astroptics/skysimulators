// SPDX-License-Identifier: AGPL-3.0-only
import assert from 'node:assert/strict';

// The release and source viewers must agree even if an animation advances
// between frames. Sample the exact instant on a disposable observer.
export async function checkReference({ openView, evaluate }) {
  await openView(300, 550, 'en', 'leonids-2001&utc=2001-11-18T20%3A24%3A46.506Z'
    + '&az=161.543346&alt=63.646964&fov=120&lat=26.5&lon=128&elevation=0'
    + '&zhr=0&r=2.1&panorama=high-tatras', { diagnostics: false });
  const { view, direction } = await evaluate(`(() => {
    const o = engine.observer.clone();
    const sun = engine.getObj('NAME Sun');
    try {
      o.utc = engine.date2MJD(new Date('2001-11-18T20:24:46.506Z'));
      engine._observer_update(o.v, false);
      const xyz = engine.convertFrame(o, 'ICRF', 'OBSERVED_GEOM', sun.getInfo('radec', o)).slice(0, 3);
      const degrees = 180 / Math.PI;
      return {
        view: [o.latitude, o.longitude, o.yaw, o.pitch, engine.core.fov].map(x => x * degrees).concat(o.elevation),
        direction: xyz.map(x => x / Math.hypot(...xyz)),
      };
    } finally {
      sun.destroy();
      o.destroy();
    }
  })()`);
  const expected = [26.5, 128, 161.543346, 63.646964, 120, 0];
  assert(expected.every((x, i) => Math.abs(view[i] - x) < 1e-6), JSON.stringify(view));
  const solar = [-0.2086525029, 0.9222331592, -0.3254998205];
  assert(Math.hypot(...solar.map((x, i) => x - direction[i])) < 1e-7, JSON.stringify(direction));
}
