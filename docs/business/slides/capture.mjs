// Retakes the screens of the product that the deck shows, as listed in images/manifest.json.
//
// It reads the running web app and changes nothing: it signs in as a demo user, opens a page
// and takes a picture. It never presses Approve, Reject or any consent control.
//
// Needs the web app and the API running on the organisers' data package (README.md, "Getting
// started"), the front end's packages (npm run setup) and Playwright's Chromium.
// Run from the repository root:  node docs/business/slides/capture.mjs [base URL]
// The base URL defaults to http://localhost:5173. Then rebuild the deck (README.md here).

import { createRequire } from 'node:module';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const folder = path.dirname(fileURLToPath(import.meta.url));
const repository = path.resolve(folder, '..', '..', '..');
const requireFromFrontEnd = createRequire(path.join(repository, 'frontend', 'package.json'));
const { chromium } = requireFromFrontEnd('@playwright/test');

const base = (process.argv[2] ?? 'http://localhost:5173').replace(/\/$/, '');
const images = path.join(folder, 'images');
const { shots } = JSON.parse(await readFile(path.join(images, 'manifest.json'), 'utf8'));

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });

async function signIn([business, role]) {
  await page.goto(`${base}/sign-in`, { waitUntil: 'networkidle' });
  const english = page.getByRole('button', { name: 'Switch to English' });
  if ((await english.getAttribute('aria-current')) !== 'true') await english.click();
  await page.locator('input[type=search]').fill(business);
  await page.locator('section', { hasText: business }).getByText(role, { exact: true }).click();
  await page.waitForURL(/\/merchants\//);
  await page.waitForLoadState('networkidle');
}

let signedInAs = '';
for (const shot of shots) {
  const user = shot.user.join(' ');
  if (user !== signedInAs) {
    await signIn(shot.user);
    signedInAs = user;
  }
  await page.goto(base + shot.path, { waitUntil: 'networkidle' });
  await page.waitForTimeout(1000);
  await page.screenshot({ path: path.join(images, shot.file), clip: shot.clip });
  console.log(`${shot.file}  slide ${shot.slide}  ${shot.path}`);
}
await browser.close();
