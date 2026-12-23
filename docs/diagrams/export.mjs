// Writes the SVG and PNG files of every diagram in this folder.
//
// Each diagram's source is an HTML page in this folder. On those pages:
//   - every <svg data-file="NAME"> becomes NAME.svg and NAME.png;
//   - a <div data-whole="NAME"> that holds several of those drawings also becomes
//     NAME.svg and NAME.png, with its drawings stacked as the page shows them;
//   - a drawing that also has data-pdf="NAME" becomes NAME.pdf as well: one A4
//     landscape page, the drawing fitted inside 8 mm margins.
//
// The SVG files get a width and a height, and every colour is written into plain
// attributes, so they show the same in a browser, an office program or an image
// viewer. To change a colour, edit the palette block at the top of the page's
// <style>, then run this script again.
//
// The PNG files are rendered at twice the drawing's size, 3200 pixels wide.
//
// It needs the front end's packages (npm run setup) and Playwright's Chromium.
// Run it from the repository root:  node docs/diagrams/export.mjs

import { createRequire } from 'node:module';
import { readdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const folder = path.dirname(fileURLToPath(import.meta.url));
const repository = path.resolve(folder, '..', '..');
// Playwright comes from the front end's declared development dependency.
const requireFromFrontEnd = createRequire(path.join(repository, 'frontend', 'package.json'));
const { chromium } = requireFromFrontEnd('@playwright/test');

const SCALE = 2; // PNG pixels per drawing unit
const PAGE = [297, 210]; // A4 landscape, in millimetres
const MARGIN = 8; // PDF page margin, in millimetres
const GAP = 48; // space between stacked drawings, in drawing units; matches .stack in the pages

// Runs inside the browser. Returns one drawing as standalone SVG text, with the
// colours the page's stylesheet gives each shape written into attributes.
// `prefix` is added to every id, so several drawings can share one file.
// With `offsetY` set, the drawing is returned as a group moved down by that much,
// ready to be stacked inside a larger drawing.
function standaloneSvg(svg, { prefix = '', offsetY = null } = {}) {
  const painted = ['fill', 'stroke', 'stroke-width', 'stroke-dasharray', 'opacity', 'fill-opacity', 'stroke-opacity'];
  const shapes = 'rect, circle, ellipse, line, polyline, polygon, path, text, tspan';
  const box = svg.viewBox.baseVal;
  const copy = svg.cloneNode(true);
  const originals = [svg, ...svg.querySelectorAll('*')];
  const copies = [copy, ...copy.querySelectorAll('*')];
  originals.forEach((original, i) => {
    const target = copies[i];
    // A run of text that continues a line gets its measured position, because
    // several programs that read SVG files place it on top of the line's start.
    if (original.tagName === 'tspan' && !original.hasAttribute('x') && original.getNumberOfChars() > 0) {
      const start = original.getStartPositionOfChar(0);
      target.setAttribute('x', start.x.toFixed(2));
      target.setAttribute('y', start.y.toFixed(2));
    }
    // A background given as a percentage becomes the drawing's own size.
    if (original.tagName === 'rect' && original.getAttribute('width') === '100%') {
      target.setAttribute('width', String(box.width));
      target.setAttribute('height', String(box.height));
    }
    if (original.matches(shapes)) {
      const style = getComputedStyle(original);
      for (const name of painted) {
        const value = style.getPropertyValue(name).replace(/px/g, '').trim();
        if (!value) continue;
        if (name.endsWith('opacity') && value === '1') continue;
        if (name === 'stroke-dasharray' && value === 'none') continue;
        target.setAttribute(name, value);
      }
    }
    target.removeAttribute('class');
    target.removeAttribute('style');
    target.removeAttribute('data-file');
    target.removeAttribute('data-pdf');
    if (prefix) {
      if (target.id) target.id = prefix + target.id;
      for (const attribute of [...target.attributes]) {
        if (attribute.value.includes('url(#')) target.setAttribute(attribute.name, attribute.value.replaceAll('url(#', 'url(#' + prefix));
      }
      const labelledBy = target.getAttribute('aria-labelledby');
      if (labelledBy) target.setAttribute('aria-labelledby', labelledBy.split(/\s+/).map((id) => prefix + id).join(' '));
    }
  });
  // Arrowheads: draw each one as a plain shape at the end of its line, because
  // several programs that read SVG files ignore <marker>.
  originals.forEach((original, i) => {
    const reference = original.getAttribute('marker-end');
    if (!reference) return;
    const marker = svg.querySelector('#' + CSS.escape(reference.match(/url\(#([^)]+)\)/)[1]));
    const length = original.getTotalLength();
    const end = original.getPointAtLength(length);
    const before = original.getPointAtLength(Math.max(0, length - 1));
    const angle = Math.atan2(end.y - before.y, end.x - before.x);
    const refX = Number(marker.getAttribute('refX'));
    const refY = Number(marker.getAttribute('refY'));
    // Turn a point of the marker's own drawing into a point of the line's drawing.
    const place = ([x, y]) => {
      const dx = x - refX;
      const dy = y - refY;
      return [end.x + dx * Math.cos(angle) - dy * Math.sin(angle), end.y + dx * Math.sin(angle) + dy * Math.cos(angle)];
    };
    for (const shape of [...marker.children].reverse()) {
      const head = shape.cloneNode(false);
      const style = getComputedStyle(shape);
      for (const name of ['fill', 'stroke', 'stroke-width']) head.setAttribute(name, style.getPropertyValue(name).replace(/px/g, '').trim());
      head.removeAttribute('class');
      const numbers = shape.getAttribute('points').trim().split(/[\s,]+/).map(Number);
      const points = [];
      for (let k = 0; k < numbers.length; k += 2) points.push(place([numbers[k], numbers[k + 1]]).map((v) => v.toFixed(2)).join(','));
      head.setAttribute('points', points.join(' '));
      copies[i].after(head);
    }
    copies[i].removeAttribute('marker-end');
  });
  copy.querySelectorAll('marker').forEach((element) => element.remove());
  copy.querySelectorAll('style').forEach((element) => element.remove());
  copy.setAttribute('width', String(box.width));
  copy.setAttribute('height', String(box.height));
  if (offsetY === null) return new XMLSerializer().serializeToString(copy);
  // As a group: the same contents, moved down, without an <svg> of their own.
  const group = document.createElementNS('http://www.w3.org/2000/svg', 'g');
  group.setAttribute('transform', `translate(0,${offsetY})`);
  for (const name of ['font-family', 'role', 'aria-labelledby']) {
    if (copy.hasAttribute(name)) group.setAttribute(name, copy.getAttribute(name));
  }
  group.append(...copy.childNodes);
  return new XMLSerializer().serializeToString(group);
}

const xmlHeader = '<?xml version="1.0" encoding="UTF-8"?>\n';

// Prints one drawing on one landscape page, as large as the margins allow, centred.
async function writePdf(browser, svgText, file) {
  const [pageWidth, pageHeight] = PAGE;
  const page = await browser.newPage();
  const html = `<!DOCTYPE html><html><head><meta charset="UTF-8"><style>
    @page { size: A4 landscape; margin: 0; }
    html, body { margin: 0; background: #f8f7f4; }
    body { width: ${pageWidth}mm; height: ${pageHeight}mm; display: flex; align-items: center; justify-content: center; }
    svg { display: block; }
  </style></head><body>${svgText}</body></html>`;
  await page.setContent(html, { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  // Fit by the side that binds: the drawing keeps its proportions.
  await page.evaluate(([w, h]) => {
    const svg = document.querySelector('svg');
    const box = svg.viewBox.baseVal;
    const scale = Math.min(w / box.width, h / box.height);
    svg.setAttribute('width', box.width * scale + 'mm');
    svg.setAttribute('height', box.height * scale + 'mm');
  }, [pageWidth - 2 * MARGIN, pageHeight - 2 * MARGIN]);
  await page.pdf({ path: file, width: `${pageWidth}mm`, height: `${pageHeight}mm`, printBackground: true, margin: { top: 0, right: 0, bottom: 0, left: 0 } });
  await page.close();
  console.log('wrote', path.basename(file));
}

const pages = (await readdir(folder)).filter((name) => name.endsWith('.html')).sort();
const browser = await chromium.launch();
try {
  for (const name of pages) {
    const page = await browser.newPage({ deviceScaleFactor: SCALE, viewport: { width: 1800, height: 1200 } });
    await page.goto(pathToFileURL(path.join(folder, name)).href, { waitUntil: 'load' });
    await page.evaluate(() => document.fonts.ready);
    // Show every drawing at one CSS pixel per drawing unit, and let nothing clip it.
    await page.evaluate(() => {
      for (const svg of document.querySelectorAll('svg[data-file]')) {
        const box = svg.viewBox.baseVal;
        for (const [axis, size] of [['width', box.width], ['height', box.height]])
          for (const p of ['', 'min-', 'max-']) svg.style.setProperty(p + axis, size + 'px', 'important');
      }
      for (const element of document.querySelectorAll('body, body *:not(svg):not(svg *)')) element.style.setProperty('overflow', 'visible', 'important');
    });

    for (const drawing of await page.locator('svg[data-file]').all()) {
      const file = await drawing.getAttribute('data-file');
      await writeFile(path.join(folder, file + '.svg'), xmlHeader + (await drawing.evaluate(standaloneSvg, {})));
      await drawing.screenshot({ path: path.join(folder, file + '.png') });
      console.log('wrote', file + '.svg', file + '.png');
      const pdf = await drawing.getAttribute('data-pdf');
      if (pdf) await writePdf(browser, await drawing.evaluate(standaloneSvg, {}), path.join(folder, pdf + '.pdf'));
    }

    for (const whole of await page.locator('[data-whole]').all()) {
      const file = await whole.getAttribute('data-whole');
      const drawings = await whole.locator('svg[data-file]').all();
      const parts = [];
      let width = 0;
      let height = 0;
      for (const [i, drawing] of drawings.entries()) {
        const [w, h] = await drawing.evaluate((svg) => [svg.viewBox.baseVal.width, svg.viewBox.baseVal.height]);
        if (i > 0) height += GAP;
        parts.push(await drawing.evaluate(standaloneSvg, { prefix: `p${i + 1}-`, offsetY: height }));
        height += h;
        width = Math.max(width, w);
      }
      const ground = await whole.evaluate((element) => getComputedStyle(element).backgroundColor);
      const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">` +
        `<rect width="${width}" height="${height}" fill="${ground}"/>${parts.join('')}</svg>`;
      await writeFile(path.join(folder, file + '.svg'), xmlHeader + svg);
      await whole.screenshot({ path: path.join(folder, file + '.png') });
      console.log('wrote', file + '.svg', file + '.png');
    }
    await page.close();
  }
} finally {
  await browser.close();
}
