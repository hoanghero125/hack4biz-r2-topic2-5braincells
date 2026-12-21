// Layout check for a diagram page: smallest text, text outside its box, overlaps, connectors through boxes.
// Writes a 1x PNG of each drawing to outdir. Usage: node docs/diagrams/gen/check.mjs docs/diagrams/to-be-flow.html outdir
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const repository = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const require = createRequire(path.join(repository, 'frontend', 'package.json'));
const { chromium } = require('@playwright/test');
const [file, outdir] = process.argv.slice(2);
const browser = await chromium.launch();
const page = await browser.newPage({ deviceScaleFactor: 1, viewport: { width: 1800, height: 1200 } });
await page.goto(pathToFileURL(path.resolve(file)).href);
await page.evaluate(() => document.fonts.ready);
await page.evaluate(() => {
  for (const svg of document.querySelectorAll('svg[data-file]')) {
    const b = svg.viewBox.baseVal;
    svg.style.setProperty('width', b.width + 'px', 'important'); svg.style.setProperty('min-width', b.width + 'px', 'important');
    svg.style.setProperty('height', b.height + 'px', 'important');
  }
});
const report = await page.evaluate(() => {
  const res = {};
  for (const svg of document.querySelectorAll('svg[data-file]')) {
    const name = svg.dataset.file;
    const issues = [];
    const vb = svg.viewBox.baseVal;
    const toSvg = (el) => { // bbox in svg user units
      const r = el.getBBox(); const m = el.getCTM(); const s = svg.getCTM().inverse().multiply(m);
      return { x: r.x * s.a + s.e, y: r.y * s.d + s.f, w: r.width * s.a, h: r.height * s.d };
    };
    let minFont = 1e9;
    const texts = [...svg.querySelectorAll('text')].filter((t) => !t.closest('defs'));
    const tb = texts.map((t) => {
      const fs = parseFloat(t.getAttribute('font-size')); minFont = Math.min(minFont, fs);
      return { el: t, b: toSvg(t), s: t.textContent.slice(0, 40) };
    });
    const nodes = [...svg.querySelectorAll('.node, .card, .tab')].map((n) => ({ el: n, b: toSvg(n) }));
    const inside = (a, b, tol = 0) => a.x >= b.x - tol && a.y >= b.y - tol && a.x + a.w <= b.x + b.w + tol && a.y + a.h <= b.y + b.h + tol;
    const inter = (a, b, tol = 0.5) => a.x + tol < b.x + b.w && b.x + tol < a.x + a.w && a.y + tol < b.y + b.h && b.y + tol < a.y + a.h;
    for (const t of tb) {
      const g = t.el.closest('g[transform]');
      const own = g && g.querySelector(':scope > .node, :scope > .card');
      if (own && !inside(t.b, toSvg(own), 0)) issues.push(`text outside its box: "${t.s}"`);
      if (t.b.x < 0 || t.b.y < 0 || t.b.x + t.b.w > vb.width || t.b.y + t.b.h > vb.height) issues.push(`text outside canvas: "${t.s}"`);
      if (!own) for (const n of nodes) if (inter(t.b, n.b, 1) && !n.el.closest('g')?.contains(t.el)) issues.push(`free text over box: "${t.s}"`);
    }
    for (let i = 0; i < tb.length; i++) for (let j = i + 1; j < tb.length; j++) {
      const a = tb[i], b = tb[j];
      if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
      if (inter(a.b, b.b, 1.5)) issues.push(`texts overlap: "${a.s}" / "${b.s}"`);
    }
    // connectors
    const conns = [...svg.querySelectorAll('path.conn:not(.no-check)')];
    const samples = conns.map((p) => {
      const L = p.getTotalLength(); const pts = [];
      for (let d = 0; d <= L; d += 2) { const q = p.getPointAtLength(d); pts.push([q.x, q.y]); }
      return { id: p.id, pts };
    });
    for (const s of samples) {
      for (const n of nodes) {
        const b = n.b; const sh = 3;
        const hits = s.pts.filter(([x, y]) => x > b.x + sh && x < b.x + b.w - sh && y > b.y + sh && y < b.y + b.h - sh);
        if (hits.length) issues.push(`connector ${s.id} runs through box ${n.el.id || n.el.getAttribute('class')}`);
      }
      for (const t of tb) {
        const b = t.b;
        const hits = s.pts.filter(([x, y]) => x > b.x + 1 && x < b.x + b.w - 1 && y > b.y + 1 && y < b.y + b.h - 1);
        if (hits.length) issues.push(`connector ${s.id} crosses text "${t.s}"`);
      }
    }
    for (let i = 0; i < samples.length; i++) for (let j = i + 1; j < samples.length; j++) {
      const A = samples[i].pts, B = samples[j].pts;
      let close = 0;
      for (const [x, y] of A) if (B.some(([u, v]) => Math.abs(u - x) < 1.2 && Math.abs(v - y) < 1.2)) close++;
      if (close > 0) issues.push(`connectors ${samples[i].id} and ${samples[j].id} touch at ${close} samples`);
    }
    res[name] = { width: vb.width, height: vb.height, minFont, issues };
  }
  return res;
});
for (const svg of await page.locator('svg[data-file]').all()) {
  const f = await svg.getAttribute('data-file');
  await svg.screenshot({ path: path.join(outdir, f + '.png') });
}
console.log(JSON.stringify(report, null, 1));
await browser.close();
