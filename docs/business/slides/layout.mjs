// Reads the laid-out slides in src/ with Chromium and writes, for each slide, the boxes, text runs,
// pictures, table cells and chart marks that build_editable.py turns into native PowerPoint
// objects. It also rasterises the SVG logos to PNG (PowerPoint pictures) and writes the speaker
// notes with the same rule as render.mjs.
//
// Called by build_editable.py; it needs the front end's packages (npm run setup) and Playwright's
// Chromium. Set DECK_FRONTEND to another front-end folder if this checkout has no node_modules.
// Usage: node layout.mjs <output folder>

import { createRequire } from 'node:module';
import { existsSync } from 'node:fs';
import { mkdir, readdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const folder = path.dirname(fileURLToPath(import.meta.url));
const repository = path.resolve(folder, '..', '..', '..');
const frontEnd = process.env.DECK_FRONTEND ?? path.join(repository, 'frontend');
if (!existsSync(path.join(frontEnd, 'node_modules'))) {
  console.error(`No node_modules in ${frontEnd}: run npm run setup, or set DECK_FRONTEND.`);
  process.exit(1);
}
const { chromium } = createRequire(path.join(frontEnd, 'package.json'))('@playwright/test');

const out = path.resolve(process.argv[2] ?? path.join(repository, 'out', 'slides-editable'));
await mkdir(out, { recursive: true });
const src = path.join(folder, 'src');
const slides = (await readdir(src)).filter((n) => /^slide-\d\d\.html$/.test(n)).sort();

// Runs in the page: turns ::before and ::after boxes into real elements so they can be measured.
function materialisePseudo() {
  const style = document.createElement('style');
  style.textContent = '.x-np::before, .x-np::after { content: none !important; }';
  const made = [];
  for (const e of document.querySelectorAll('.slide, .slide *')) {
    for (const which of ['::before', '::after']) {
      const cs = getComputedStyle(e, which);
      if (cs.content === 'none' || cs.content === 'normal' || cs.display === 'none') continue;
      made.push([e, which, [...cs].map((p) => `${p}:${cs.getPropertyValue(p)}`).join(';')]);
    }
  }
  for (const [e, which, css] of made) {
    const s = document.createElement('span');
    s.className = 'x-pseudo';
    s.style.cssText = css;
    s.dataset.pseudo = which;
    if (which === '::before') e.prepend(s); else e.append(s);
    e.classList.add('x-np');
  }
  document.head.append(style);
}

// Runs in the page: the slide as a tree of boxes, texts, pictures, tables and chart marks.
function extract() {
  const slide = document.querySelector('.slide');
  const origin = slide.getBoundingClientRect();
  const R = (r) => [r.left - origin.left, r.top - origin.top, r.width, r.height];
  const px = (v) => parseFloat(v) || 0;
  const visible = (c) => c && c !== 'transparent' && !/rgba\([^)]*,\s*0\)$/.test(c);
  const BLOCKY = /^(block|flex|grid|list-item|table|flow-root)/;

  function colours(s) { return s.match(/rgba?\([^)]*\)/g) || []; }

  function gradient(bg) {
    if (bg.startsWith('linear-gradient')) {
      const m = bg.match(/linear-gradient\((-?[\d.]+)deg/);
      return { kind: 'linear', angle: m ? parseFloat(m[1]) : 180, stops: colours(bg) };
    }
    return null;
  }

  function radials(bg, r) {
    const found = [];
    for (const part of bg.split(/(?=radial-gradient\()/)) {
      if (!part.startsWith('radial-gradient')) continue;
      const cs = colours(part);
      const sized = part.match(/radial-gradient\(([\d.]+)px ([\d.]+)px at (-?[\d.]+)% (-?[\d.]+)%/);
      const end = part.match(/\)\s*([\d.]+)%\)/);
      const reach = end ? parseFloat(end[1]) / 100 : 1;
      if (sized) {
        const [rx, ry] = [parseFloat(sized[1]) * reach, parseFloat(sized[2]) * reach];
        const cx = r[0] + (r[2] * parseFloat(sized[3])) / 100;
        const cy = r[1] + (r[3] * parseFloat(sized[4])) / 100;
        found.push({ rect: [cx - rx, cy - ry, 2 * rx, 2 * ry], stops: [cs[0], cs[cs.length - 1]] });
      } else {
        found.push({ rect: r, stops: [cs[0], cs[cs.length - 1]] });
      }
    }
    return found;
  }

  function boxStyle(e, cs, r) {
    if (px(cs.opacity) === 0 || (cs.filter && cs.filter.includes('blur'))) return null;
    const sides = ['Top', 'Right', 'Bottom', 'Left'].map((s) => ({
      w: cs[`border${s}Style`] === 'none' ? 0 : px(cs[`border${s}Width`]),
      c: cs[`border${s}Color`],
    }));
    const fill = visible(cs.backgroundColor) ? cs.backgroundColor : null;
    const grad = gradient(cs.backgroundImage);
    const rad = cs.backgroundImage.startsWith('radial-gradient') ? radials(cs.backgroundImage, r) : [];
    const anyBorder = sides.some((s) => s.w > 0 && visible(s.c));
    if (!fill && !grad && !anyBorder && !rad.length) return null;
    const box = { fill, grad, radial: rad, sides, radius: px(cs.borderTopLeftRadius), opacity: px(cs.opacity) };
    const t = cs.transform;
    if (t && t !== 'none') {
      const [a, b, c] = t.match(/matrix\(([^)]*)\)/)[1].split(',').map(Number);
      if (Math.abs(b) > 1e-6) {
        box.rotate = (Math.atan2(b, a) * 180) / Math.PI;
        box.size = [e.offsetWidth, e.offsetHeight];
      } else if (Math.abs(c) > 1e-6) box.skew = c; // tan of the skew angle
    }
    const clip = cs.clipPath.match(/^polygon\(([\d.]+)px 0px/);
    if (clip) box.slant = parseFloat(clip[1]);
    return box;
  }

  function runStyle(el) {
    const cs = getComputedStyle(el);
    return {
      color: cs.color,
      size: px(cs.fontSize),
      weight: parseInt(cs.fontWeight, 10),
      italic: cs.fontStyle === 'italic',
      spacing: cs.letterSpacing === 'normal' ? 0 : px(cs.letterSpacing),
      upper: cs.textTransform === 'uppercase',
    };
  }

  function isBoxy(el) {
    if (el.nodeType !== 1) return false;
    if (['IMG', 'svg', 'TABLE'].includes(el.tagName)) return true;
    const cs = getComputedStyle(el);
    return !!boxStyle(el, cs, R(el.getBoundingClientRect()));
  }

  // Inline content of a block: text nodes and inline elements, or all children of a flex row
  // that has text of its own (an h2 with its number).
  function inlineish(node, parent) {
    if (node.nodeType === 3) return true;
    if (node.nodeType !== 1 || node.tagName === 'BR') return node.nodeType === 1;
    const cs = getComputedStyle(node);
    if (cs.position === 'absolute' || cs.display === 'none') return false;
    if (isBoxy(node) || node.querySelector('img, svg, table') || [...node.querySelectorAll('*')].some(isBoxy)) return false;
    if (cs.display.startsWith('inline')) return ![...node.querySelectorAll('*')].some((k) => BLOCKY.test(getComputedStyle(k).display) && k.textContent.trim());
    const pcs = getComputedStyle(parent);
    const flexRowWithText = pcs.display.includes('flex') && pcs.flexDirection === 'row' && [...parent.childNodes].some((k) => k.nodeType === 3 && k.textContent.trim());
    return flexRowWithText && ![...node.querySelectorAll('*')].some((k) => isBoxy(k));
  }

  // The runs of a list of inline nodes, white space collapsed as the browser does.
  function runs(nodes, parent) {
    const list = [];
    const gap = px(getComputedStyle(parent).columnGap);
    const flexy = getComputedStyle(parent).display.includes('flex');
    const visit = (n, owner) => {
      if (n.nodeType === 3) {
        const t = n.textContent.replace(/\s+/g, ' ');
        if (t) list.push({ text: t, ...runStyle(owner) });
      } else if (n.nodeType === 1 && n.tagName === 'BR') list.push({ text: '\n', ...runStyle(owner) });
      else if (n.nodeType === 1 && getComputedStyle(n).position !== 'absolute') {
        // a margin before an inline piece (the unit after a big figure, "185 hours") reads as a space too
        if (px(getComputedStyle(n).marginLeft) >= 4 && n.textContent.trim()) list.push({ text: ' ', ...runStyle(n) });
        for (const k of n.childNodes) visit(k, n);
        // a margin after an inline piece (a stage's number) reads as a space
        if (px(getComputedStyle(n).marginRight) >= 4 && n.textContent.trim()) list.push({ text: ' ', ...runStyle(n) });
      }
    };
    nodes.forEach((n, i) => {
      if (flexy && i > 0 && gap && n.textContent.trim()) list.push({ text: ' ', ...runStyle(parent), gap });
      visit(n, n.nodeType === 1 ? n : parent);
    });
    // trim the paragraph's ends and doubled spaces between runs
    let joined = '';
    for (const r of list) {
      if (r.text === '\n') { joined = ''; continue; }
      if (joined.endsWith(' ') || joined === '') r.text = r.text.replace(/^ /, '');
      joined += r.text;
    }
    for (let i = list.length - 1; i >= 0; i--) {
      list[i].text = list[i].text.replace(/ $/, '');
      if (list[i].text) break;
    }
    return list.filter((r) => r.text);
  }

  function para(nodes, parent, rect) {
    const cs = getComputedStyle(parent);
    const lh = cs.lineHeight === 'normal' ? px(cs.fontSize) * 1.2 : px(cs.lineHeight);
    // the widest line the browser set: balanced and pretty wrapping make lines shorter than the box
    let lines = [];
    if (nodes.length) {
      const range = document.createRange();
      range.setStartBefore(nodes[0]); range.setEndAfter(nodes[nodes.length - 1]);
      lines = [...range.getClientRects()].filter((q) => q.width > 0);
    }
    const used = lines.length ? Math.max(...lines.map((q) => q.right)) - origin.left - rect[0] : rect[2];
    const panel = parent.closest('.panel');
    const limit = panel ? contentRect(panel)[0] + contentRect(panel)[2] : null; // the panel's right padding edge
    return {
      type: 'text', rect, used, limit,
      align: cs.textAlign,
      lineHeight: lh,
      nowrap: cs.whiteSpace === 'nowrap' || rect[3] < lh * 1.6,
      runs: runs(nodes, parent),
    };
  }

  function contentRect(e) {
    const cs = getComputedStyle(e);
    const r = R(e.getBoundingClientRect());
    const l = px(cs.paddingLeft) + px(cs.borderLeftWidth), t = px(cs.paddingTop) + px(cs.borderTopWidth);
    const rr = px(cs.paddingRight) + px(cs.borderRightWidth), b = px(cs.paddingBottom) + px(cs.borderBottomWidth);
    return [r[0] + l, r[1] + t, r[2] - l - rr, r[3] - t - b];
  }

  function svgItems(svg) {
    const items = [];
    const chart = svg.classList.contains('chart');
    for (const k of svg.querySelectorAll('path, line, rect, circle, text')) {
      const cs = getComputedStyle(k);
      const r = R(k.getBoundingClientRect());
      if (k.tagName === 'text') {
        const anchor = k.getAttribute('text-anchor') || 'start';
        items.push({
          type: 'text', rect: r, align: { start: 'left', middle: 'center', end: 'right' }[anchor], nowrap: true,
          lineHeight: px(cs.fontSize) * 1.25,
          runs: [{ text: k.textContent, color: cs.fill, size: px(cs.fontSize), weight: parseInt(cs.fontWeight, 10), italic: false, spacing: 0, upper: false }],
        });
      } else if (k.tagName === 'line') {
        const m = k.getScreenCTM();
        const p = (x, y) => { const q = new DOMPoint(x, y).matrixTransform(m); return [q.x - origin.left, q.y - origin.top]; };
        items.push({ type: 'line', points: [p(+k.getAttribute('x1'), +k.getAttribute('y1')), p(+k.getAttribute('x2'), +k.getAttribute('y2'))], color: cs.stroke, width: px(cs.strokeWidth), dash: cs.strokeDasharray !== 'none' });
      } else if (cs.fill !== 'none' && (chart || k.tagName !== 'path')) {
        items.push({ type: 'box', rect: r, fill: cs.fill, sides: [], radius: k.tagName === 'circle' ? 999 : 0 });
      } else if (k.tagName === 'path') {
        const m = k.getScreenCTM();
        const nums = k.getAttribute('d').match(/[MLHV]|-?[\d.]+/g);
        let cmd, x = 0, y = 0, cur = null; const subs = [];
        for (let i = 0; i < nums.length;) {
          if (/[MLHV]/.test(nums[i])) cmd = nums[i++];
          if (cmd === 'M') { x = +nums[i++]; y = +nums[i++]; cur = [[x, y]]; subs.push(cur); cmd = 'L'; continue; }
          if (cmd === 'L') { x = +nums[i++]; y = +nums[i++]; }
          else if (cmd === 'H') x = +nums[i++];
          else if (cmd === 'V') y = +nums[i++];
          cur.push([x, y]);
        }
        for (const s of subs) {
          items.push({ type: 'poly', points: s.map(([a, b]) => { const q = new DOMPoint(a, b).matrixTransform(m); return [q.x - origin.left, q.y - origin.top]; }), color: cs.stroke === 'currentcolor' ? cs.color : cs.stroke, width: px(cs.strokeWidth) });
        }
      }
    }
    return items;
  }

  function table(t) {
    const rows = [...t.rows].map((tr) => ({
      h: tr.getBoundingClientRect().height,
      cells: [...tr.cells].map((c) => {
        const cs = getComputedStyle(c);
        return {
          w: c.getBoundingClientRect().width,
          pad: [px(cs.paddingLeft), px(cs.paddingTop), px(cs.paddingRight), px(cs.paddingBottom)],
          borders: Object.fromEntries(['Top', 'Right', 'Bottom', 'Left'].map((side) => [side[0], cs[`border${side}Style`] === 'none' ? null : { w: px(cs[`border${side}Width`]), c: cs[`border${side}Color`] }])),
          fill: visible(cs.backgroundColor) ? cs.backgroundColor : null,
          ...para([...c.childNodes], c, R(c.getBoundingClientRect())),
        };
      }),
    }));
    // an outline drawn round a row
    const outlines = [...t.rows].filter((tr) => getComputedStyle(tr).outlineStyle !== 'none').map((tr) => {
      const cs = getComputedStyle(tr);
      const w = px(cs.outlineWidth), off = px(cs.outlineOffset);
      const [x, y, ww, hh] = R(tr.getBoundingClientRect());
      const m = off + w / 2;
      return { type: 'box', rect: [x - m, y - m, ww + 2 * m, hh + 2 * m], fill: null, sides: Array(4).fill({ w, c: cs.outlineColor }), radius: 0, pad: [0, 0, 0, 0] };
    });
    const tableItem = { type: 'table', rect: R(t.getBoundingClientRect()), rows };
    return outlines.length ? { type: 'group', name: 'table', items: [tableItem, ...outlines] } : tableItem;
  }

  function name(e) {
    const c = typeof e.className === 'string' ? e.className.replace('x-np', '').trim().split(/\s+/)[0] : '';
    const h = e.querySelector?.(':scope > h2, :scope > h1');
    return [c || e.tagName.toLowerCase(), h ? h.textContent.trim().slice(0, 40) : ''].filter(Boolean).join(': ');
  }

  // The radius of each corner (top-left, top-right, bottom-right, bottom-left) of a rect that sits in
  // the corner of a rounded, overflow-hidden ancestor: the browser clips it there, PowerPoint does not.
  function clipCorners(e, r) {
    const a = e.parentElement?.closest('.screen');
    if (!a) return null;
    const cs = getComputedStyle(a);
    const bw = px(cs.borderTopWidth), rad = Math.max(0, px(cs.borderTopLeftRadius) - bw);
    if (cs.overflow !== 'hidden' || !rad) return null;
    const [ax, ay, aw, ah] = R(a.getBoundingClientRect());
    const [x0, y0, x1, y1] = [ax + bw, ay + bw, ax + aw - bw, ay + ah - bw];
    const near = (u, v) => Math.abs(u - v) < 2; // an image may stop a pixel short of the frame
    const c = [near(r[0], x0) && near(r[1], y0), near(r[0] + r[2], x1) && near(r[1], y0), near(r[0] + r[2], x1) && near(r[1] + r[3], y1), near(r[0], x0) && near(r[1] + r[3], y1)];
    return c.some(Boolean) ? c.map((on) => (on ? rad : 0)) : null;
  }

  function walk(e) {
    const cs = getComputedStyle(e);
    if (cs.display === 'none' || cs.visibility === 'hidden') return [];
    const r = R(e.getBoundingClientRect());
    if (e.tagName === 'IMG') {
      const bw = cs.borderTopStyle === 'none' ? 0 : px(cs.borderTopWidth), rad = px(cs.borderTopLeftRadius);
      const inner = [r[0] + bw, r[1] + bw, r[2] - 2 * bw, r[3] - 2 * bw];
      const corners = rad ? Array(4).fill(Math.max(0, rad - bw)) : clipCorners(e, inner);
      const pic = { type: 'img', rect: inner, src: e.currentSrc, alt: e.alt, name: name(e), corners };
      if (!bw) return [pic];
      // the picture's own rounded border, drawn as an outline shape over the rounded picture
      return [pic, { type: 'box', rect: r, fill: null, grad: null, radial: [], sides: Array(4).fill({ w: bw, c: cs.borderTopColor }), radius: rad, pad: [0, 0, 0, 0] }];
    }
    if (e.tagName === 'svg') return [{ type: 'group', name: e.id ? `chart ${e.id}` : 'arrow', items: svgItems(e) }];
    if (e.tagName === 'TABLE') return [table(e)];
    const own = [];
    const box = e === slide ? null : boxStyle(e, cs, r);
    if (box) {
      if (box.radial.length && !box.fill && !box.grad) box.radial.forEach((g) => own.push({ type: 'glow', ...g }));
      else own.push({ type: 'box', rect: r, ...box, corners: clipCorners(e, r), pad: [px(cs.paddingLeft) + box.sides[3].w, px(cs.paddingTop) + box.sides[0].w, px(cs.paddingRight) + box.sides[1].w, px(cs.paddingBottom) + box.sides[2].w] });
    }
    const kids = [];
    let group = [];
    const flush = () => {
      if (!group.some((n) => n.textContent.trim())) { group = []; return; }
      let rect;
      if (group.length === [...e.childNodes].filter((n) => n.nodeType !== 1 || getComputedStyle(n).position !== 'absolute').length) rect = contentRect(e);
      else { const range = document.createRange(); range.setStartBefore(group[0]); range.setEndAfter(group[group.length - 1]); rect = R(range.getBoundingClientRect()); }
      kids.push(para(group, e, rect));
      group = [];
    };
    for (const n of e.childNodes) {
      if (n.nodeType === 8) continue;
      if (n.nodeType === 1 && ['SCRIPT', 'STYLE'].includes(n.tagName)) continue;
      if (inlineish(n, e)) group.push(n);
      else { flush(); if (n.nodeType === 1) kids.push(...walk(n)); }
    }
    flush();
    // A box whose content is one column of text carries that text itself.
    if (box && own.length === 1 && own[0].type === 'box' && kids.length && kids.every((k) => k.type === 'text')) {
      const inner = contentRect(e);
      const stacked = kids.every((k, i) => Math.abs(k.rect[0] - inner[0]) < 3 && Math.abs(k.rect[2] - inner[2]) < 3 && (i === 0 || k.rect[1] >= kids[i - 1].rect[1] + kids[i - 1].rect[3] - 2));
      if (stacked && !box.rotate) {
        // a heading's box is taller than its line (its number is larger); PowerPoint spaces by the line alone
        const spare = (k) => Math.max(0, k.rect[3] - Math.max(1, Math.round(k.rect[3] / k.lineHeight)) * k.lineHeight);
        own[0].paras = kids.map((k, i) => ({ ...k, before: i === 0 ? k.rect[1] - inner[1] : k.rect[1] - (kids[i - 1].rect[1] + kids[i - 1].rect[3]) + spare(kids[i - 1]) }));
        return own;
      }
    }
    const items = own.concat(kids);
    const grouped = box || ['LI', 'FIGURE', 'HEADER', 'FOOTER'].includes(e.tagName) || e.classList.contains('banner');
    if (items.length > 1 && grouped) return [{ type: 'group', name: name(e), items }];
    return items;
  }

  const bg = getComputedStyle(slide);
  const items = [];
  radials(bg.backgroundImage, [0, 0, origin.width, origin.height]).forEach((g) => items.push({ type: 'glow', ...g, name: 'background glow' }));
  items.push(...walk(slide));
  return { ground: bg.backgroundColor, items, title: document.title };
}

// Runs in the page. The slide's words, for the speaker notes: the same rule as render.mjs.
function words() {
  const slide = document.querySelector('.slide').cloneNode(true);
  slide.querySelector('.foot')?.remove();
  const lines = [];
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
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
await page.emulateMedia({ media: 'screen' });
const result = { slides: {}, logos: {} };
const svgs = new Set();
for (const file of slides) {
  const n = file.slice(6, 8);
  await page.goto(pathToFileURL(path.join(src, file)).href, { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(150);
  const notes = await page.evaluate(words);
  await page.evaluate(materialisePseudo);
  const data = await page.evaluate(extract);
  data.notes = notes;
  result.slides[n] = data;
  const collect = (list) => list.forEach((i) => { if (i.type === 'img' && i.src.endsWith('.svg')) svgs.add(i.src); if (i.items) collect(i.items); });
  collect(data.items);
  console.log(`slide ${n} read`);
}
// The logos are SVG; PowerPoint pictures here are PNG, drawn at three times the slide's size.
const shot = await browser.newPage({ deviceScaleFactor: 3 });
for (const url of svgs) {
  await shot.goto(url);
  const box = await shot.evaluate(() => {
    const s = document.documentElement;
    const v = s.viewBox.baseVal;
    const h = 440, w = v && v.width ? (h * v.width) / v.height : 440;
    s.setAttribute('width', w); s.setAttribute('height', h);
    return { x: 0, y: 0, width: w, height: h };
  });
  await shot.setViewportSize({ width: Math.ceil(box.width), height: Math.ceil(box.height) });
  const target = path.join(out, `${path.basename(new URL(url).pathname, '.svg')}.png`);
  await shot.screenshot({ path: target, omitBackground: true, clip: box });
  result.logos[url] = target;
}
await writeFile(path.join(out, 'layout.json'), JSON.stringify(result, null, 1));
await browser.close();
console.log('layout written');
