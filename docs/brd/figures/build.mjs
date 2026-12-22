// Draws the charts of the BRD's appendices as PNG files in this folder.
// The figures come from docs/generated/ (figures.md, agent-eval.md), docs/business/financial-model.md and, for the
// VPBank comparisons, the channel verdicts of the frozen rule run; the source of each is beside it below.
// Needs the front end's packages (npm run setup) and Playwright's Chromium.
// The text is in Segoe UI, the font of the BRD, when Windows' font folder can be read; otherwise in the next font found.
// Run from the repository root:  node docs/brd/figures/build.mjs
import { createRequire } from 'node:module';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const folder = path.dirname(fileURLToPath(import.meta.url));
const { chromium } = createRequire(path.resolve(folder, '../../../frontend/package.json'))('@playwright/test');

const INK = '#14201A', MUTED = '#5B6B61', LINE = '#D5DDD7', PANEL = '#F3F7F1';
const DEEP = '#024A3F', GREEN = '#23784B', MID = '#5FA37E', SOFT = '#9BC2AB', GREY = '#A9B3AC', AMBER = '#F0A12E';
const W = 1000;
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
const text = (x, y, s, o = {}) => `<text x="${x}" y="${y}" font-size="${o.size ?? 19}" fill="${o.fill ?? INK}" font-weight="${o.weight ?? 400}" text-anchor="${o.anchor ?? 'start'}">${esc(s)}</text>`;
const lines = (x, y, rows, o = {}) => rows.map((r, i) => text(x, y + i * (o.lead ?? 24), r, o)).join('');
const title = (s) => text(0, 24, s, { size: 22, weight: 600 });
// a horizontal bar from x0 to x1: square at the baseline x0, rounded at the data end x1
const bar = (x0, x1, y, h, fill) => {
  const r = Math.min(4, Math.abs(x1 - x0) / 2), d = Math.sign(x1 - x0) || 1;
  return `<path fill="${fill}" d="M${x0},${y}H${x1 - d * r}Q${x1},${y} ${x1},${y + r}V${y + h - r}Q${x1},${y + h} ${x1 - d * r},${y + h}H${x0}Z"/>`;
};
const fmt = (n) => n.toLocaleString('en-US');

const figures = {};

// docs/generated/figures.md: orders by status and kind
{
  const rows = [['Matched', 1813, SOFT], ['Not yet due: no action', 220, SOFT], ['Exception: loss', 181, GREEN], ['Exception: bookkeeping issue', 156, GREEN], ['Exception: excess', 30, GREEN]];
  const x0 = 290, x1 = 900, top = 78, step = 40;
  let s = title('75.5% of orders match; 367 need a person');
  s += `<rect x="0" y="42" width="14" height="14" rx="3" fill="${SOFT}"/>` + text(22, 55, 'Nothing to do', { size: 17, fill: MUTED });
  s += `<rect x="150" y="42" width="14" height="14" rx="3" fill="${GREEN}"/>` + text(172, 55, 'Exception, 367 orders', { size: 17, fill: MUTED });
  rows.forEach(([name, n, c], i) => {
    const y = top + i * step, x = x0 + (x1 - x0) * n / 1813;
    s += text(x0 - 14, y + 17, name, { anchor: 'end' }) + bar(x0, x, y, 22, c) + text(x + 10, y + 17, fmt(n), { weight: 600 });
  });
  s += `<line x1="${x0}" x2="${x0}" y1="${top - 6}" y2="${top + step * rows.length - 10}" stroke="${MUTED}"/>`;
  figures['orders-by-result'] = [s, top + step * rows.length];
}

// docs/generated/figures.md: money owed to merchants and its labels
{
  const rows = [
    ['By contract', 43483557, DEEP, 'What each order should have paid, less what arrived'],
    ['Projected', 10560034, GREEN, 'Payments a provider is holding, dated as if they were not held'],
    ['Waiting for a person', 7419000, MID, '8 payments that two orders claim'],
    ['By convention or assumption', 1107128, GREY, 'Cash shortages of a day (1,022,000) and an assumed card rail (85,128)'],
  ];
  const total = rows.reduce((a, r) => a + r[1], 0);
  let s = title('VND 62,569,719 owed; 69% of it rests on the contract alone'), x = 0;
  rows.forEach(([, n, c], i) => {
    const w = (W - 6) * n / total, first = i === 0, last = i === rows.length - 1;
    s += `<rect x="${x}" y="46" width="${w}" height="34" rx="${first || last ? 4 : 0}" fill="${c}"/>`;
    if (first) s += text(x + w / 2, 69, '69%', { fill: '#fff', weight: 600, anchor: 'middle' });
    x += w + 2;
  });
  rows.forEach(([name, n, c, note], i) => {
    const y = 116 + i * 32;
    s += `<rect x="0" y="${y - 14}" width="16" height="16" rx="3" fill="${c}"/>` + text(26, y, name, { weight: 600 });
    s += text(420, y, fmt(n), { anchor: 'end' }) + text(440, y, note, { size: 17, fill: MUTED });
  });
  figures['money-owed'] = [s, 116 + rows.length * 32 - 14];
}

// the frozen rule run: channel verdicts, each comparison counted under the first reason that applies
{
  const rows = [
    ['Compared: VPBank dearer', 45, GREEN], ['Compared: VPBank cheaper', 2, GREEN],
    ['Too few orders (under 5)', 132, GREY], ['Not a direct match for the service used', 54, GREY],
    ['A VPBank term is an assumption', 39, GREY], ['Not every order could be priced', 23, GREY],
  ];
  const x0 = 390, x1 = 900, top = 78, step = 38;
  let s = title('47 of 295 comparisons could be ranked');
  s += `<rect x="0" y="42" width="14" height="14" rx="3" fill="${GREEN}"/>` + text(22, 55, 'Ranked, 47', { size: 17, fill: MUTED });
  s += `<rect x="150" y="42" width="14" height="14" rx="3" fill="${GREY}"/>` + text(172, 55, 'Not ranked, 248', { size: 17, fill: MUTED });
  rows.forEach(([name, n, c], i) => {
    const y = top + i * step, x = x0 + (x1 - x0) * n / 132;
    s += text(x0 - 14, y + 17, name, { anchor: 'end' }) + bar(x0, x, y, 22, c) + text(x + 10, y + 17, n, { weight: 600 });
  });
  s += `<line x1="${x0}" x2="${x0}" y1="${top - 6}" y2="${top + step * rows.length - 8}" stroke="${MUTED}"/>`;
  figures['vpbank-ranking'] = [s, top + step * rows.length];
}

// docs/business/financial-model.md, section "Sensitivity"
{
  const base = 3.3;
  const rows = [
    ['No QR fee in year 1', 2.0], ['Merchant revenue 20% lower', -0.4], ['Money stays 10 days, not 22.8', -2.5],
    ['No QR fee in any year', -5.0], ['Half the merchants act on the advice', -6.0], ['No margin on balances', -7.0],
  ];
  const lo = -8, hi = 4, xa = 350, xb = 970, X = (v) => xa + (xb - xa) * (v - lo) / (hi - lo), top = 84, step = 40;
  let s = title('Five of the six changes shown take the base case below zero');
  const bottom = top + step * rows.length;
  for (const v of [-8, -4, 0, 4]) s += `<line x1="${X(v)}" x2="${X(v)}" y1="${top - 14}" y2="${bottom}" stroke="${v === 0 ? MUTED : LINE}"/>` + text(X(v), bottom + 24, v < 0 ? `−${-v}` : v > 0 ? `+${v}` : 0, { size: 17, fill: MUTED, anchor: 'middle' });
  rows.forEach(([name, v], i) => {
    const y = top + i * step;
    s += text(xa - 14, y + 17, name, { anchor: 'end' }) + bar(X(base), X(v), y, 22, v < 0 ? AMBER : GREEN);
    s += text(X(v) - 10, y + 17, v < 0 ? `−${(-v).toFixed(1)}` : `+${v.toFixed(1)}`, { weight: 600, anchor: 'end' });
  });
  s += `<line x1="${X(base)}" x2="${X(base)}" y1="${top - 14}" y2="${bottom}" stroke="${MUTED}" stroke-width="1.5" stroke-dasharray="6 4"/>`;
  s += text(X(base), top - 22, 'Base +3.3', { size: 17, fill: MUTED, anchor: 'middle' });
  s += text(0, bottom + 24, 'NPV over three years, VND bn', { size: 17, fill: MUTED });
  figures['npv-sensitivity'] = [s, bottom + 32];
}

const arrowDef = `<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" fill="${MUTED}"/></marker></defs>`;
const arrow = (d) => `<path d="${d}" fill="none" stroke="${MUTED}" stroke-width="1.6" marker-end="url(#a)"/>`;
const box = (x, y, w, h, head, rows, o = {}) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="8" fill="${o.fill ?? '#fff'}" stroke="${o.stroke ?? GREY}" stroke-width="1.4"/>`
  + text(x + 14, y + 27, head, { weight: 600, size: o.size ?? 18, fill: o.ink })
  + lines(x + 14, y + 50, rows, { size: 16, lead: 21, fill: o.ink ?? MUTED });

// docs/generated/agent-eval.md, section "Tiers", and the reasons for the rules' text
{
  let s = arrowDef;
  s += box(0, 60, 200, 100, '367 exceptions', ['asked once, without', "the rules' answer"]);
  s += box(262, 0, 300, 100, '227 answers usable', ['Claude Haiku 5.5: same cause as', 'the rules, accepted by the checker']);
  s += box(262, 128, 300, 121, '140 asked again', ['130 refused by the checker', '7 not in the required form', '3 with no opinion']);
  s += box(262, 292, 300, 100, 'Second answer', ['Claude Opus 5.5, still blind: the', 'same cause as the rules in all 140']);
  s += arrow('M200,96C232,96 230,50 260,50') + arrow('M200,124C232,124 230,188 260,188') + arrow('M412,249V290');
  const X = 690, w = 310;
  s += box(X, 0, w, 168, "333 show the agent's text", ['218 from the first answer', '115 from the second', '', 'All after the checker accepted them;', "every amount is the rules' own"], { fill: DEEP, ink: '#fff', stroke: DEEP });
  s += box(X, 224, w, 168, "34 keep the rules' text", ['9 first answers with a wording fault', '14 second answers with one', '11 second answers refused', '', 'The approver still gets a full case'], { fill: PANEL });
  s += arrow('M562,40H688') + text(625, 32, '218', { anchor: 'middle', weight: 600 });
  s += arrow('M562,72C640,72 610,262 688,262') + text(584, 94, '9', { weight: 600 });
  s += arrow('M562,320C652,320 640,140 688,140') + text(572, 308, '115', { weight: 600 });
  s += arrow('M562,356H688') + text(625, 348, '25', { anchor: 'middle', weight: 600 });
  figures['agent-path'] = [s, 394];
}

// section 3.2.2 of the BRD
{
  const lanes = [['Rules', 'code, no AI', 0, 156], ['AI agent', 'investigates, writes', 164, 118], ['People', 'decide, act', 290, 160]];
  let s = arrowDef;
  for (const [n, sub, y, h] of lanes) s += `<rect x="0" y="${y}" width="${W}" height="${h}" rx="6" fill="${n === 'AI agent' ? '#E3EFE7' : PANEL}"/>` + text(12, y + h / 2 - 3, n, { weight: 600 }) + lines(12, y + h / 2 + 18, sub.split(', ').length > 1 ? sub.split(', ') : [sub], { size: 15, lead: 18, fill: MUTED });
  const b = (x, y, w, h, rows, o = {}) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="7" fill="${o.fill ?? '#fff'}" stroke="${o.stroke ?? GREY}" stroke-width="1.4"/>` + rows.map((r, i) => text(x + w / 2, y + h / 2 + 6 - (rows.length - 1) * 10 + i * 20, r, { size: 16, anchor: 'middle', fill: o.ink ?? INK, weight: o.weight })).join('');
  s += b(140, 12, 142, 74, ['Net and date', 'per order; match', 'both ways']);
  s += b(140, 106, 142, 40, ['Not due: wait'], { stroke: LINE });
  s += b(312, 12, 142, 74, ['Exception:', 'cause and', 'amount at stake']);
  s += b(312, 182, 142, 82, ['Reads the', 'records, blind to', "the rules' cause"], { stroke: GREEN });
  s += b(484, 12, 142, 74, ['Checker: refuses', 'figures and facts', 'not in the records']);
  s += b(484, 182, 142, 82, ['Explains the', 'case and drafts', 'the letter'], { stroke: GREEN });
  s += b(656, 12, 142, 74, ['Action, amount,', 'owner, number', 'of approvers']);
  s += b(484, 320, 142, 58, ['Settle conflicting', 'evidence'], { fill: DEEP, ink: '#fff', stroke: DEEP });
  s += b(656, 320, 142, 58, ['Approve, or', 'return with reason'], { fill: DEEP, ink: '#fff', stroke: DEEP });
  s += b(656, 398, 142, 40, ['Send, mark sent'], { fill: DEEP, ink: '#fff', stroke: DEEP });
  s += b(844, 12, 142, 74, ['Follow to close:', 'credit, books,', 'four legs']);
  s += arrow('M211,86V104') + arrow('M282,49H310') + arrow('M383,86V180') + arrow('M454,223H482') + arrow('M555,182V88') + arrow('M626,49H654');
  s += arrow('M727,86V318') + arrow('M641,49V300H555V318') + arrow('M626,349H654') + arrow('M727,378V396') + arrow('M798,418H915V88');
  figures['who-acts'] = [s, 450];
}

const windowsFonts = '/mnt/c/Windows/Fonts';
const face = (file, weight) => existsSync(`${windowsFonts}/${file}`)
  ? `@font-face{font-family:"Segoe UI";font-weight:${weight};src:url(data:font/ttf;base64,${readFileSync(`${windowsFonts}/${file}`).toString('base64')})}` : '';
const fonts = `<style>${face('segoeui.ttf', 400)}${face('seguisb.ttf', 600)}</style>`;

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: W + 40, height: 700 }, deviceScaleFactor: 2 });
for (const [name, [svg, h]] of Object.entries(figures)) {
  await page.setContent(`${fonts}<body style="margin:0;background:#fff"><svg xmlns="http://www.w3.org/2000/svg" width="${W + 20}" height="${h + 16}" viewBox="-10 -8 ${W + 20} ${h + 16}" font-family="'Segoe UI', Arial, sans-serif">${svg}</svg></body>`);
  await page.evaluate(() => document.fonts.ready);
  await page.locator('svg').screenshot({ path: path.join(folder, `${name}.png`) });
  console.log(`${name}.png`);
}
await browser.close();
