// Retakes the screens of the product that the deck shows, as listed in images/manifest.json.
//
// They show the organisers' data package, only the orders and the merchants the case names; no buyer data can appear,
// because the loader does not read it. The script checks which data the address serves before it takes a picture, and
// changes nothing: it signs in as a demo user, opens a page, opens a tab or a section where the manifest says so, and
// takes the clip. It never presses Approve, Return or any consent control.
//
// Needs the web app and the API running in engine mode over that data (README.md here, "Retake the screens"), the
// front end's packages (npm run setup) and Playwright's Chromium.
// Run from the repository root:  node docs/business/slides/capture.mjs <web app URL>

import { createRequire } from 'node:module';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const folder = path.dirname(fileURLToPath(import.meta.url));
const repository = path.resolve(folder, '..', '..', '..');
const requireFromFrontEnd = createRequire(path.join(repository, 'frontend', 'package.json'));
const { chromium } = requireFromFrontEnd('@playwright/test');

const base = process.argv[2]?.replace(/\/$/, '');
if (!base) throw new Error('give the web app URL, for example http://localhost:5173');
const images = path.join(folder, 'images');
const { shots } = JSON.parse(await readFile(path.join(images, 'manifest.json'), 'utf8'));

const browser = await chromium.launch();

const users = await (await fetch(`${base}/api/demo-users`)).json();
const merchants = new Set(users.data.map((u) => u.merchantId).filter(Boolean));
if (!merchants.has('MCH-018') || merchants.size !== 40) {
  await browser.close();
  throw new Error(`${base} does not serve the organisers' data; no screen is taken`);
}

for (const shot of shots) {
  const [width, height] = shot.viewport ?? [1440, 900];
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 2 });
  await page.goto(`${base}/`, { waitUntil: 'networkidle' });
  // The chooser has no language switch: the stored choice is set and the page reloaded.
  await page.evaluate(() => localStorage.setItem('revia.language', 'en'));
  await page.reload({ waitUntil: 'networkidle' });
  await page.getByRole('searchbox').fill(shot.user);
  // The list fades to the one matching account; click it once the others have gone.
  await page.waitForFunction(() => [...document.querySelectorAll('button')].filter((b) => /^Sign in: /.test(b.getAttribute('aria-label') ?? b.textContent ?? '')).length === 1);
  await page.getByRole('button', { name: /^Sign in: / }).click();
  // Signed in: the account button (it opens the menu with Settings and Sign out) is on the page.
  await page.locator('[data-nav-foot] button[aria-haspopup="menu"]').first().waitFor();
  await page.goto(base + shot.path, { waitUntil: 'networkidle' });
  if (shot.tab) await page.getByRole('tab', { name: shot.tab }).first().click();
  if (shot.open) await page.locator('summary', { hasText: shot.open.text }).nth(shot.open.nth ?? 0).click();
  await page.waitForLoadState('networkidle');
  await page.mouse.move(0, 0);
  await page.waitForTimeout(800);
  await page.screenshot({ path: path.join(images, shot.file), clip: shot.clip });
  console.log(`${shot.file}  slide ${shot.slide}  ${shot.user}  ${shot.path}`);
  await page.close();
}
await browser.close();
