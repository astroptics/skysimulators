// Test the visitor path across apps without sharing runtime code.
import assert from 'node:assert/strict';
import { openViewerSession } from '../apps/meteorshower/tools/browser/session.mjs';

const session = await openViewerSession(new URL(process.argv[2]));
const { send, evaluate, waitFor, site } = session;
const mount = process.argv[3];

try {
  for (const domain of ['Page', 'Network', 'Runtime']) await send(domain + '.enable');
  await send('Page.navigate', { url: site.href });
  for (const [lang, width, height] of [['zh-CN', 300, 550], ['en', 300, 550],
                                      ['zh-CN', 600, 300], ['en', 600, 300]]) {
    await send('Emulation.setDeviceMetricsOverride', { width, height, mobile: true, deviceScaleFactor: 2 });
    await waitFor('document.readyState === "complete" && !!document.querySelector("#language")');
    if (await evaluate('document.documentElement.lang') !== lang) {
      await evaluate('document.querySelector("#language").click()');
    }
    const localized = `document.documentElement.lang === "${lang}"`;
    await waitFor(localized);
    assert(await evaluate("!performance.getEntriesByType('resource').some(x => x.name.includes('/meteorshower/'))"));
    await evaluate('document.querySelector("#open-about").click()');
    await waitFor('document.querySelector("#about").open');
    await evaluate('document.querySelector("#close-about").click()');
    const link = `document.querySelector('a[href="${mount.slice(site.pathname.length)}"]')`;
    assert.equal(await evaluate(`${link}.pathname`), mount);
    await evaluate(`${link}.click()`);
    await waitFor(session.appReady);
    assert.equal(await evaluate('location.pathname'), mount);
    assert(await evaluate(localized));
    await evaluate('history.back()');
    await waitFor(`location.pathname === "${site.pathname}" && !!document.querySelector("#language")`);
    assert(await evaluate(localized));
  }
  const deep = new URL(mount.slice(0, -1) + '?diagnostics=1&host=abc#shower=leonids-2001', site);
  await send('Page.navigate', { url: deep.href });
  await waitFor(session.appReady);
  await waitFor(`location.pathname === "${mount}" && location.search === "?diagnostics=1&host=abc"
    && location.hash.includes("leonids-2001")`);
  await evaluate('document.body.dataset.reloadTest = "before"');
  await send('Page.reload');
  await waitFor('document.body && !document.body.dataset.reloadTest');
  await waitFor(session.appReady);
  assert(await evaluate('location.hash.includes("leonids-2001")'));
  session.verifyResponses();
  assert.deepEqual(session.errors, []);
  console.log('Home → Meteor → Back retained English and Chinese at both minimum sizes.');
} finally {
  await session.close();
}
