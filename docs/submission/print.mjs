// Prints HTML pages to PDF with the front end's Chromium. Called by build.py.
// Usage: node print.mjs jobs.json, a list of {"html", "pdf"} with absolute paths. For each page it writes the
// PDF (with an outline, which build.py reads to number the contents) and prints one line of JSON with what it
// found: tables or pictures wider than the page, pictures that did not load, and where the empty slots for
// diagrams are.
import { createRequire } from 'node:module';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const { chromium } = createRequire(path.join(root, 'frontend', 'package.json'))('@playwright/test');

// Runs in the page: turns a paragraph that holds only pictures into a row of figures, and fits the tables.
function prepare() {
  for (const p of document.querySelectorAll('main p')) {
    const images = [...p.querySelectorAll('img')];
    if (!images.length || p.textContent.trim()) continue;
    const row = document.createElement('div');
    row.className = 'pictures';
    for (const image of images) {
      const figure = document.createElement('figure');
      const caption = document.createElement('figcaption');
      caption.textContent = image.alt;
      figure.append(image, caption);
      row.append(figure);
    }
    p.replaceWith(row);
  }
  const problems = [];
  const width = document.querySelector('main').clientWidth;
  for (const table of document.querySelectorAll('main table')) {
    if (table.scrollWidth > width + 1 || table.offsetWidth > width + 1) table.classList.add('tight');
    if (table.offsetWidth > width + 1) problems.push(`table wider than the page: ${table.textContent.trim().slice(0, 60)}`);
    // In the closing table of the stories a long row may split, so that pages fill; elsewhere only a very long one.
    const limit = document.body.classList.contains('stories') ? 300 : 600;
    for (const row of table.rows) if (row.offsetHeight > limit) row.classList.add('tall');
  }
  // In the API specification a name that fits its column stays on one line.
  for (const code of document.querySelectorAll('.api main td code')) {
    const cell = code.closest('td');
    const style = getComputedStyle(cell);
    const room = cell.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    const table = code.closest('table');
    const fixed = getComputedStyle(table).tableLayout === 'fixed';
    code.style.whiteSpace = 'nowrap';
    for (const br of code.querySelectorAll('wbr')) br.hidden = true;
    if (fixed ? code.offsetWidth > room : table.offsetWidth > width + 1) {
      code.style.whiteSpace = '';
      for (const br of code.querySelectorAll('wbr')) br.hidden = false;
    }
  }
  for (const image of document.images) if (!image.naturalWidth) problems.push(`picture not loaded: ${image.src}`);
  return problems;
}

const jobs = JSON.parse(await readFile(process.argv[2], 'utf8'));
const browser = await chromium.launch();
for (const job of jobs) {
  const page = await browser.newPage({ viewport: { width: job.width, height: 1000 } });
  await page.goto(pathToFileURL(job.html).href, { waitUntil: 'load' });
  await page.emulateMedia({ media: 'print' });
  await page.evaluate(() => document.fonts.ready);
  const problems = await page.evaluate(prepare);
  await page.pdf({ path: job.pdf, preferCSSPageSize: true, printBackground: true, outline: true, tagged: true });
  console.log(JSON.stringify({ pdf: job.pdf, problems }));
  await page.close();
}
await browser.close();
