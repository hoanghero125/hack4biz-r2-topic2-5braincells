// Makes the PDF and the PNG of the two BPMN drawings from their SVG files, which gen/bpmn.py writes.
// The PDF is one page of the drawing's own size, with vector lines, real text and embedded fonts.
// It needs the front end's packages (npm run setup) and Playwright's Chromium. Usage: node docs/diagrams/gen/bpmn.mjs
import { createRequire } from 'node:module';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const folder = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const { chromium } = createRequire(path.resolve(folder, '..', '..', 'frontend', 'package.json'))('@playwright/test');
const SCALE = 1.32; // PNG pixels per drawing unit

const browser = await chromium.launch();
for (const [name, title] of [['REVIA-BPMN-as-is', 'REVIA: business flow, As-Is'], ['REVIA-BPMN-to-be', 'REVIA: business flow, To-Be']]) {
  const svg = (await readFile(path.join(folder, `${name}.svg`), 'utf8')).replace(/^<\?xml[^>]*>\s*/, '');
  const [, , width, height] = svg.match(/viewBox="([^"]+)"/)[1].split(' ').map(Number);
  const page = await browser.newPage({ deviceScaleFactor: SCALE, viewport: { width, height } });
  await page.setContent(`<!doctype html><html lang="en"><head><meta charset="utf-8"><title>${title}</title><style>
    @page { size: ${width}px ${height}px; margin: 0; } body { margin: 0; } svg { display: block; }</style></head><body>${svg}</body></html>`);
  await page.pdf({ path: path.join(folder, `${name}.pdf`), preferCSSPageSize: true, printBackground: true });
  await page.screenshot({ path: path.join(folder, `${name}.png`) });
  await page.close();
  console.log(`wrote ${name}.pdf ${name}.png`);
}
await browser.close();
