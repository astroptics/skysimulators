// Run only in the disposable copy created by check_mounts.py.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync, existsSync, renameSync } from 'node:fs';
import { openViewerSession } from '../apps/meteorshower/tools/browser/session.mjs';

assert(!existsSync('.git') && process.env.SKY_EDIT_FIXTURE === process.cwd());
const session = await openViewerSession(new URL(process.argv[2]));
const { site, evaluate, waitFor, send, appReady } = session;
const saved = new Map();

function edit(name, update) {
  const original = readFileSync(name, 'utf8');
  if (!saved.has(name)) saved.set(name, original);
  writeFileSync(name, update(original));
}

try {
  await send('Page.enable');
  await send('Page.navigate', {url: site.href + '?local=1#home'});
  await waitFor('!!document.querySelector("#language")');
  edit('apps/home/home/index.html', text => text.replace('<body>', '<body data-test="template">'));
  await waitFor('document.body?.dataset.test === "template"');
  const style = 'apps/home/home/home.css';
  saved.set(style, readFileSync(style, 'utf8'));
  writeFileSync(style + '.tmp', saved.get(style) + '\n:root { --test-property: 902; }');
  renameSync(style + '.tmp', style);
  await waitFor('getComputedStyle(document.documentElement).getPropertyValue("--test-property").trim() === "902"');
  assert.equal(await evaluate('location.search + location.hash'), '?local=1#home');
  const template = 'apps/home/home/about.json';
  edit(template, () => '{');
  await waitFor('!!document.querySelector("pre")');
  writeFileSync(template, saved.get(template));
  await waitFor('!!document.querySelector("#language")');
  await send('Page.navigate', {url: new URL('meteorshower/?local=2#shower=leonids-2001', site).href});
  await waitFor(appReady);
  edit('apps/meteorshower/site/app.js', text => text + '\nwindow.reloadedApp = true;');
  await waitFor('window.reloadedApp === true');
  await waitFor(appReady);
  assert(await evaluate('location.search === "?local=2" && location.hash.includes("leonids-2001")'));
  // Breaking a shared identity must invalidate both consumers, even across tabs.
  const other = await openViewerSession(site);
  try {
    await other.send('Page.navigate', {url: site.href});
    await other.waitFor('!!document.querySelector("#language")');
    const icon = 'packages/identity/meteorshower/mark.svg';
    edit(icon, text => text + '\n');
    const failed = 'document.querySelector("pre")?.textContent.includes("identity review")';
    await Promise.all([waitFor(failed), other.waitFor(failed)]);
    // A background tab can reload HTML but Chrome may suspend animation
    // frames. Foreground the viewer before waiting for its first sky frame.
    await send('Page.bringToFront');
    writeFileSync(icon, saved.get(icon));
    await Promise.all([waitFor(appReady), other.waitFor('!!document.querySelector("#language")')]);
  } finally {
    await other.close();
  }
  console.log('Template, style, broken input, repair and viewer reload preserved routes.');
} finally {
  for (const [name, data] of saved) writeFileSync(name, data);
  await session.close();
}
