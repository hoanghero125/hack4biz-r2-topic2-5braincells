// Renders the slides in src/ with Chromium: a PNG and a one-page PDF per slide, and the text of
// each slide for the speaker notes. It also checks every slide and prints what it finds:
// text under 20 px, text or panels that run outside their box, panels over 120 words, and a
// screen of the product shown smaller than its own size (its text then falls under 14 px).
//
// Called by build_deck.py; it needs the front end's packages (npm run setup) and Playwright's
// Chromium. Usage: node render.mjs <output folder>

import { createRequire } from 'node:module';
import { mkdir, readdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const folder = path.dirname(fileURLToPath(import.meta.url));
const repository = path.resolve(folder, '..', '..', '..');
const requireFromFrontEnd = createRequire(path.join(repository, 'frontend', 'package.json'));
const { chromium } = requireFromFrontEnd('@playwright/test');

const out = path.resolve(process.argv[2] ?? path.join(repository, 'out', 'slides'));
await mkdir(out, { recursive: true });
const src = path.join(folder, 'src');
const slides = (await readdir(src)).filter((n) => /^slide-\d\d\.html$/.test(n)).sort();

// Runs in the page. Returns the problems found on the slide.
function check() {
  const problems = [];
  const slide = document.querySelector('.slide');
  const box = slide.getBoundingClientRect();
  const name = (e) => (e.id ? `#${e.id}` : e.className && typeof e.className === 'string' ? `.${e.className.split(' ')[0]}` : e.tagName.toLowerCase());
  for (const e of slide.querySelectorAll('*')) {
    if (e.closest('.screen') || e.tagName === 'svg' || e.closest('svg') && e.tagName !== 'text') continue;
    const own = [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    if (own) {
      const svg = e.closest('svg');
      const scale = svg ? Math.min(svg.getBoundingClientRect().width / svg.viewBox.baseVal.width, svg.getBoundingClientRect().height / svg.viewBox.baseVal.height) : 1;
      const size = Math.round(parseFloat(getComputedStyle(e).fontSize) * scale * 10) / 10;
      if (size < 19.5) problems.push(`text under 20 px (${size}px) in ${name(e)}: "${e.textContent.trim().slice(0, 40)}"`);
    }
    const r = e.getBoundingClientRect();
    if (r.width && (r.left < box.left - 1 || r.right > box.right + 1 || r.top < box.top - 1 || r.bottom > box.bottom + 1)) {
      problems.push(`outside the slide: ${name(e)}`);
    }
  }
  // A screen is taken at twice the pixel density; shown at less than half its pixels, the product's
  // 14 px text would be smaller than 14 px on the slide.
  for (const img of slide.querySelectorAll('.screen img, .card img')) {
    const r = img.getBoundingClientRect();
    const scale = Math.min(r.width / (img.naturalWidth / 2), r.height / (img.naturalHeight / 2));
    if (!img.naturalWidth || scale < 0.99) problems.push(`screen shown at ${Math.round(scale * 100)}% of its size: ${img.getAttribute('src')}`);
  }
  for (const p of slide.querySelectorAll('.panel, .banner > div, .claim, h1, td, th, .chip')) {
    // A display heading set tighter than its type size spills a little by design: check its width only.
    const tall = p.tagName !== 'H1' && p.scrollHeight > p.clientHeight + 2;
    if (tall || p.scrollWidth > p.clientWidth + 2) {
      problems.push(`content runs over its box: ${name(p)} "${p.textContent.trim().slice(0, 40)}"`);
    }
    const parent = p.parentElement.closest('.panel');
    if (parent) {
      const a = p.getBoundingClientRect();
      const b = parent.getBoundingClientRect();
      if (a.right > b.right + 1 || a.bottom > b.bottom + 1) problems.push(`outside its panel: ${name(p)}`);
    }
  }
  for (const p of slide.querySelectorAll('.panel')) {
    const words = p.innerText.split(/\s+/).filter(Boolean).length;
    if (words > 120) problems.push(`${words} words in panel "${p.querySelector('h2')?.textContent.trim()}"`);
  }
  for (const p of slide.querySelectorAll('.panel')) {
    const b = p.getBoundingClientRect();
    for (const c of p.querySelectorAll('*')) {
      const r = c.getBoundingClientRect();
      if (r.height && r.bottom > b.bottom - 4) {
        problems.push(`runs out of the bottom of panel "${p.querySelector('h2')?.textContent.trim()}": "${c.textContent.trim().slice(0, 30)}"`);
        break;
      }
    }
  }
  const board = slide.querySelector('.board');
  if (board) {
    const b = board.getBoundingClientRect();
    const blocks = [...board.querySelectorAll('.panel, .banner')];
    for (const c of blocks) {
      const r = c.getBoundingClientRect();
      if (r.bottom > b.bottom + 1) problems.push(`below the board: ${name(c)}`);
    }
    blocks.forEach((a, i) => blocks.slice(i + 1).forEach((c) => {
      if (a.contains(c) || c.contains(a)) return;
      const r = a.getBoundingClientRect();
      const s = c.getBoundingClientRect();
      if (r.left < s.right - 1 && s.left < r.right - 1 && r.top < s.bottom - 1 && s.top < r.bottom - 1) problems.push(`overlap: ${name(a)} and ${name(c)}`);
    }));
  }
  return problems;
}

// Runs in the page. The slide's words, for the speaker notes.
function words() {
  const slide = document.querySelector('.slide').cloneNode(true);
  slide.querySelector('.foot')?.remove();
  const lines = [];
  // Inline pieces such as a section number and its title are separate words.
  const text = (node) => [...node.childNodes].map((k) => (k.nodeType === 3 ? k.textContent : ` ${text(k)} `)).join('');
  const tidy = (t) => t.replace(/\s+/g, ' ').replace(/\s+([.,;:)%])/g, '$1').trim();
  const walk = (node) => {
    for (const c of node.children) {
      if (['SCRIPT', 'STYLE'].includes(c.tagName)) continue;
      if (c.tagName === 'IMG') { if (c.closest('.screen, .card')) lines.push(`[Screen: ${c.alt}]`); continue; }
      const block = ['H1', 'H2', 'P', 'LI', 'TR', 'DIV', 'FIGCAPTION'].includes(c.tagName) && ![...c.children].some((k) => ['P', 'DIV', 'UL', 'TABLE', 'H2', 'FIGURE', 'svg', 'ARTICLE', 'IMG'].includes(k.tagName));
      if (block) {
        const t = tidy(c.tagName === 'TR' ? [...c.children].map((td) => text(td).trim()).join(' | ') : text(c));
        if (t) lines.push(t);
      } else if (c.tagName === 'svg') {
        const t = [...c.querySelectorAll('text')].map((x) => x.textContent).join(' ');
        if (t.trim()) lines.push(`[Chart: ${t.replace(/\s+/g, ' ').trim()}]`);
      } else walk(c);
    }
  };
  walk(slide);
  return lines.join('\n');
}

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2 });
await page.emulateMedia({ media: 'screen' });
const notes = {};
let found = 0;
for (const file of slides) {
  const n = file.slice(6, 8);
  await page.goto(pathToFileURL(path.join(src, file)).href, { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(150);
  const problems = await page.evaluate(check);
  for (const p of problems) console.log(`slide ${n}: ${p}`);
  found += problems.length;
  notes[n] = await page.evaluate(words);
  await page.screenshot({ path: path.join(out, `slide-${n}.png`) });
  await page.pdf({ path: path.join(out, `slide-${n}.pdf`), width: '1920px', height: '1080px', printBackground: true, pageRanges: '1' });
  console.log(`slide ${n} rendered`);
}
await writeFile(path.join(out, 'notes.json'), JSON.stringify(notes, null, 2));
await browser.close();
console.log(found ? `CHECKS: ${found} problem(s) found` : 'CHECKS: no problem found');
