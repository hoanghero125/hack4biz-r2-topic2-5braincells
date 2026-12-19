// Draws the deck's charts as SVG from the figures written in each slide.
// Tones: 'main' is the series in focus, 'ctx' the series it is compared with, 'hl' the one value
// to notice, 'value' the value to merchants. On slides 9 and 10 a series keeps its colour: cost
// 'ctx', bank income 'main', value to merchants 'value'. Every bar carries its value as text, so
// no reading depends on colour alone.

const TONE = { main: '#3db878', ctx: '#8fa89b', hl: '#f0a12e', value: '#cfe6a6' };
const INK = '#f3f7ec';
const INK2 = '#d3e2d9';
const INK3 = '#9fbcae';
const NS = 'http://www.w3.org/2000/svg';

function el(name, attrs, text) {
  const node = document.createElementNS(NS, name);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text !== undefined) node.textContent = text;
  return node;
}

// A bar whose far end is rounded and whose base sits square on the axis.
function barPath(x, y, w, h, r, vertical) {
  r = Math.min(r, vertical ? w / 2 : h / 2, vertical ? h : w);
  if (vertical) {
    // grows upward from (x, y + h)
    return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
  }
  return `M${x},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h - r}Q${x + w},${y + h} ${x + w - r},${y + h}H${x}Z`;
}

// Horizontal bars, one row per item: label, bar, value.
// opts: { width, labelW, valueW, rowH, barH, max, rows: [{ label, value, text, tone, note }], ref }
window.drawHBars = function (selector, opts) {
  const svg = document.querySelector(selector);
  const { width, labelW, valueW = 170, rowH = 50, barH = 26, max, rows } = opts;
  const plotW = width - labelW - valueW;
  const height = rows.length * rowH + (opts.ref ? 34 : 4);
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  svg.setAttribute('width', width);
  svg.setAttribute('height', height);
  // The reference line is drawn first, so that the bars and their values sit over it.
  if (opts.ref) {
    const x = labelW + (opts.ref.value / max) * plotW;
    svg.append(el('line', { x1: x, x2: x, y1: 0, y2: rows.length * rowH + 4, stroke: INK, 'stroke-width': 2, 'stroke-dasharray': '6 5' }));
  }
  rows.forEach((row, i) => {
    const y = i * rowH + (rowH - barH) / 2;
    svg.append(el('text', { x: 0, y: y + barH / 2 + 7, fill: row.tone === 'hl' ? INK : INK2, 'font-size': 21, 'font-weight': row.tone === 'hl' ? 650 : 400 }, row.label));
    const w = Math.max(2, (row.value / max) * plotW);
    svg.append(el('path', { d: barPath(labelW, y, w, barH, 4, false), fill: TONE[row.tone || 'main'] }));
    // A halo in the panel's colour keeps a value readable where the reference line crosses it.
    svg.append(el('text', { x: labelW + w + 10, y: y + barH / 2 + 7, fill: row.tone === 'hl' ? TONE.hl : INK, 'font-size': 21, 'font-weight': 650, stroke: '#05332a', 'stroke-width': 7, 'paint-order': 'stroke' }, row.text));
  });
  svg.append(el('line', { x1: labelW, x2: labelW, y1: 0, y2: rows.length * rowH, stroke: 'rgba(243,247,236,0.35)', 'stroke-width': 1.5 }));
  if (opts.ref) {
    const x = labelW + (opts.ref.value / max) * plotW;
    svg.append(el('text', { x: Math.min(x, width - 4), y: rows.length * rowH + 28, fill: INK, 'font-size': 20, 'text-anchor': x > width - 260 ? 'end' : 'middle' }, opts.ref.label));
  }
};

// Vertical bars in groups, one group per scenario, with a line of text under each group.
// opts: { width, height, max, series: [{ key, name, tone }], groups: [{ name, under, values: { key: [value, text] } }] }
window.drawGroups = function (selector, opts) {
  const svg = document.querySelector(selector);
  const { width, height, max, series, groups } = opts;
  const top = 34;
  const bottom = 78;
  const plotH = height - top - bottom;
  const groupW = width / groups.length;
  const barW = opts.barW || 64;
  const gap = 12;
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  svg.setAttribute('width', width);
  svg.setAttribute('height', height);
  const baseY = top + plotH;
  groups.forEach((g, gi) => {
    const cx = gi * groupW + groupW / 2;
    const totalW = series.length * barW + (series.length - 1) * gap;
    series.forEach((s, si) => {
      const [value, text] = g.values[s.key];
      const h = Math.max(3, (value / max) * plotH);
      const x = cx - totalW / 2 + si * (barW + gap);
      const tone = g.hl && g.hl === s.key ? 'hl' : s.tone;
      svg.append(el('path', { d: barPath(x, baseY - h, barW, h, 4, true), fill: TONE[tone] }));
      svg.append(el('text', { x: x + barW / 2, y: baseY - h - 9, fill: tone === 'hl' ? TONE.hl : INK, 'font-size': 21, 'font-weight': 650, 'text-anchor': 'middle' }, text));
    });
    svg.append(el('text', { x: cx, y: baseY + 30, fill: INK, 'font-size': 22, 'font-weight': 700, 'text-anchor': 'middle' }, g.name));
    // underTone: 'hl' marks the figure to notice; 'strong' sets it in bold without colour.
    const underFill = g.underTone === 'hl' ? TONE.hl : g.underTone === 'strong' ? INK : INK2;
    if (g.under) svg.append(el('text', { x: cx, y: baseY + 60, fill: underFill, 'font-size': 21, 'font-weight': g.underTone ? 700 : 400, 'text-anchor': 'middle' }, g.under));
  });
  svg.append(el('line', { x1: 0, x2: width, y1: baseY, y2: baseY, stroke: 'rgba(243,247,236,0.35)', 'stroke-width': 1.5 }));
};

// A legend row: a swatch and a name per series.
window.legend = function (selector, items) {
  const box = document.querySelector(selector);
  box.innerHTML = items
    .map((it) => `<span style="display:inline-flex;align-items:center;gap:10px;margin-right:28px"><i style="width:18px;height:18px;border-radius:3px;background:${TONE[it.tone]};display:inline-block"></i>${it.name}</span>`)
    .join('');
};
