"""Small helpers to write the diagram pages: text measurement (Arial metrics),
wrapping, boxes in the shared style, and orthogonal connectors."""
from html import escape

# Arial / Helvetica advance widths per 1000 em (regular, bold).
_R = {' ': 278, '!': 278, '"': 355, '#': 556, '$': 556, '%': 889, '&': 667, "'": 191, '(': 333, ')': 333,
      '*': 389, '+': 584, ',': 278, '-': 333, '.': 278, '/': 278, ':': 278, ';': 278, '<': 584, '=': 584,
      '>': 584, '?': 556, '@': 1015, '[': 278, ']': 278, '_': 556, '\u2019': 222, '\u2018': 222,
      '\u201c': 333, '\u201d': 333, '\u2013': 556, '\u2014': 1000, '\u2192': 1000, '\u2194': 1000, '\u00a7': 556,
      '\u00b7': 278, '\u2264': 549, '\u2265': 549}
_UP = dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ', [667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611]))
_LOW = dict(zip('abcdefghijklmnopqrstuvwxyz', [556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500]))
_LOWB = dict(zip('abcdefghijklmnopqrstuvwxyz', [556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611, 611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500]))
_UPB = dict(_UP, **{'J': 556, 'K': 722, 'L': 611, 'Y': 667})


def measure(text, size, bold=False):
    total = 0
    for ch in text:
        if ch.isdigit():
            w = 556
        elif ch in _LOW:
            w = (_LOWB if bold else _LOW)[ch]
        elif ch in _UP:
            w = (_UPB if bold else _UP)[ch]
        else:
            w = _R.get(ch, 556)
            if bold and ch in '"\'':
                w = 474 if ch == '"' else 238
        total += w
    return total * size / 1000


def wrap(text, width, size, bold=False):
    """Greedy wrap; an explicit '\n' forces a break."""
    out = []
    for para in text.split('\n'):
        line = ''
        for word in para.split(' '):
            trial = word if not line else line + ' ' + word
            if measure(trial, size, bold) <= width:
                line = trial
            else:
                if line:
                    out.append(line)
                line = word
        out.append(line)
    return out


def t(x, y, s, size, bold=False, cls=None, anchor=None):
    a = f' class="{cls}"' if cls else ''
    a += f' x="{fmt(x)}" y="{fmt(y)}" font-size="{size}"'
    if bold:
        a += ' font-weight="700"'
    if anchor:
        a += f' text-anchor="{anchor}"'
    return f'<text{a}>{escape(s, quote=False)}</text>'


def tlines(x, y, lines, size, lh, bold=False, cls=None):
    if len(lines) == 1:
        return t(x, y, lines[0], size, bold, cls)
    a = f' class="{cls}"' if cls else ''
    a += f' x="{fmt(x)}" y="{fmt(y)}" font-size="{size}"'
    if bold:
        a += ' font-weight="700"'
    spans = ''.join(f'<tspan x="{fmt(x)}" y="{fmt(y + i * lh)}">{escape(l, quote=False)}</tspan>' for i, l in enumerate(lines))
    return f'<text{a}>{spans}</text>'


def fmt(v):
    v = round(v, 2)
    return str(int(v)) if v == int(v) else str(v)


def ortho(points, r=8):
    """Path through axis-aligned points with rounded corners."""
    d = f'M {fmt(points[0][0])} {fmt(points[0][1])}'
    for i in range(1, len(points)):
        x, y = points[i]
        if i < len(points) - 1:
            px, py = points[i - 1]
            nx, ny = points[i + 1]
            # stop r before the corner, curve through it
            dx1 = (x > px) - (x < px); dy1 = (y > py) - (y < py)
            dx2 = (nx > x) - (nx < x); dy2 = (ny > y) - (ny < y)
            ax, ay = x - dx1 * r, y - dy1 * r
            bx, by = x + dx2 * r, y + dy2 * r
            d += (f' H {fmt(ax)}' if dy1 == 0 else f' V {fmt(ay)}')
            d += f' Q {fmt(x)} {fmt(y)} {fmt(bx)} {fmt(by)}'
        else:
            px, py = points[i - 1]
            d += (f' H {fmt(x)}' if py == y else f' V {fmt(y)}')
    return d


class Box:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h

    @property
    def r(self):
        return self.x + self.w

    @property
    def b(self):
        return self.y + self.h

    @property
    def cx(self):
        return self.x + self.w / 2

    @property
    def cy(self):
        return self.y + self.h / 2


TAGS = {
    'code': ('tag-code', None, 'Code'),
    'ai': ('tag-ai', 'on-dark', 'AI'),
    'person': ('tag-person', None, 'Person'),
    'approve': ('tag-approve', 'on-dark', 'Person approves'),
    'decide': ('tag-approve', 'on-dark', 'Person decides'),
    'wait': ('tag-wait', None, 'Wait, no action'),
}


def pill_w(code, size):
    return measure(code, size, True) + 14


def pills_svg(x_right, y, codes, size, h):
    out, x = [], x_right
    for code in reversed(codes):
        w = pill_w(code, size)
        x -= w
        out.append(f'<rect class="pill" x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{h}" rx="{h / 2:g}"/>'
                   + t(x + w / 2, y + h / 2 + size * 0.36, code, size, True, anchor='middle'))
        x -= 4
    return ''.join(reversed(out))


def step_box(ident, kind, x, y, w, num, title, body, pills=(), h=None, P=None, tag=True, inline=False):
    """A step box in the shared style. Returns (svg, Box). P holds the type sizes.
    inline: no tag; the title sits beside the number, the pain marks at the right."""
    P = P or dict(body=15, title=16, tag=15, lh=19, tlh=20, chip=24, pad=12)
    pad, chip = P['pad'], P['chip']
    tx0 = max(pad, 16) if kind == 'ai' else pad   # keep text clear of the AI stripe
    inner = w - tx0 - pad
    parts = []
    top = pad
    if inline:
        tx = tx0
        if num:
            cw = max(chip, measure(str(num), P['tag'], True) + 10)
            parts.append(f'<rect class="num" x="{tx0}" y="{pad}" width="{fmt(cw)}" height="{chip}" rx="3"/>'
                         + t(tx0 + cw / 2, pad + chip / 2 + P['tag'] * 0.36, str(num), P['tag'], True, 'on-dark', 'middle'))
            tx = tx0 + cw + 8
        pw = 0
        if pills:
            pw = sum(pill_w(c, P['tag']) for c in pills) + 4 * (len(pills) - 1) + 8
            parts.append(pills_svg(w - pad, pad, pills, P['tag'], chip))
        tl = wrap(title, w - pad - tx - pw, P['title'], True)
        ty = pad + chip / 2 + P['title'] * 0.36
        parts.append(tlines(tx, ty, tl, P['title'], P['tlh'], True))
        last = ty + (len(tl) - 1) * P['tlh']
        if body:
            bl = wrap(body, inner, P['body'])
            by = max(last, pad + chip) + P['lh'] + 2
            parts.append(tlines(tx0, by, bl, P['body'], P['lh']))
            last = by + (len(bl) - 1) * P['lh']
        return _finish(ident, kind, x, y, w, h, parts, last + pad + 2)
    has_row = bool(num) or tag or pills
    if has_row:
        tx = tx0
        if num:
            cw = max(chip, measure(str(num), P['tag'], True) + 10)
            parts.append(f'<rect class="num" x="{tx0}" y="{pad}" width="{fmt(cw)}" height="{chip}" rx="3"/>'
                         + t(tx0 + cw / 2, pad + chip / 2 + P['tag'] * 0.36, str(num), P['tag'], True, 'on-dark', 'middle'))
            tx = tx0 + cw + 8
        if tag:
            cls, tcls, word = TAGS[kind]
            tw = measure(word, P['tag'], True) + 16
            parts.append(f'<rect class="{cls}" x="{fmt(tx)}" y="{pad}" width="{fmt(tw)}" height="{chip}" rx="3"/>'
                         + t(tx + 8, pad + chip / 2 + P['tag'] * 0.36, word, P['tag'], True, tcls))
            tx += tw
        if pills:
            pw = sum(pill_w(c, P['tag']) for c in pills) + 4 * (len(pills) - 1)
            assert w - pad - pw >= tx + 6, f'{ident}: pills collide with tag'
            parts.append(pills_svg(w - pad, pad, pills, P['tag'], chip))
        top = pad + chip
    tl = wrap(title, inner, P['title'], True)
    ty = top + (P['title'] + 6 if has_row else P['title'] + 2)
    parts.append(tlines(tx0, ty, tl, P['title'], P['tlh'], True))
    last = ty + (len(tl) - 1) * P['tlh']
    if body:
        bl = wrap(body, inner, P['body'])
        by = last + P['lh'] + 3
        parts.append(tlines(tx0, by, bl, P['body'], P['lh']))
        last = by + (len(bl) - 1) * P['lh']
    return _finish(ident, kind, x, y, w, h, parts, last + pad + 2)


def _finish(ident, kind, x, y, w, h, parts, need):
    if h is None:
        h = need
    assert need <= h + 0.5, f'{ident}: text needs {need}, box is {h}'
    shape = {
        'code': f'<rect class="node box-code" id="{ident}" width="{fmt(w)}" height="{fmt(h)}" rx="2"/>',
        'ai': f'<rect class="node box-ai" id="{ident}" width="{fmt(w)}" height="{fmt(h)}" rx="10"/>'
              f'<rect class="ai-stripe" x="4" y="12" width="4" height="{fmt(h - 24)}" rx="2"/>',
        'person': f'<rect class="node box-person" id="{ident}" width="{fmt(w)}" height="{fmt(h)}" rx="10"/>',
        'approve': f'<rect class="node box-approve" id="{ident}" width="{fmt(w)}" height="{fmt(h)}" rx="10"/>'
                   f'<rect class="approve-inner" x="4" y="4" width="{fmt(w - 8)}" height="{fmt(h - 8)}" rx="7"/>',
        'wait': f'<rect class="node box-wait" id="{ident}" width="{fmt(w)}" height="{fmt(h)}" rx="10"/>',
    }
    shape['decide'] = shape['approve']
    svg = f'<g transform="translate({fmt(x)},{fmt(y)})">\n    {shape[kind]}\n    ' + '\n    '.join(parts) + '\n  </g>'
    return svg, Box(x, y, w, h), need


def need_height(kind, w, num, title, body, pills=(), P=None, tag=True, inline=False):
    return step_box('x', kind, 0, 0, w, num, title, body, pills, None, P, tag, inline)[2]


def band(out, svgs, prefix, top, lanes, cols, boxes, P, tag, LX, LW, W, label_size, sub_size, pad=8, minh=None, inline=False):
    """Draw a band of lanes and its boxes.
    lanes: list of (key, name, sub); cols: list of (x, w);
    boxes: {key: (lane, col, kind, num, title, body, pills)}.
    Lane height = tallest box in it + 2 * pad. Boxes in one lane share a height."""
    heights = {}
    for key, (lane, col, kind, num, title, body, pills) in boxes.items():
        h = need_height(kind, cols[col][1], num, title, body, pills, P, tag, inline)
        heights[lane] = max(heights.get(lane, 0), h, (minh or {}).get(lane, 0))
    total = sum(heights[k] + 2 * pad for k, _, _ in lanes)
    out.append(f'<rect class="lane-head" x="{LX}" y="{fmt(top)}" width="{LW}" height="{fmt(total)}"/>')
    out.append(f'<rect class="frame-line" x="{LX}" y="{fmt(top)}" width="{W - 2 * LX}" height="{fmt(total)}"/>')
    y, ly, B = top, {}, {}
    for i, (k, name, sub) in enumerate(lanes):
        if i:
            out.append(f'<line class="divider" x1="{LX}" y1="{fmt(y)}" x2="{W - LX}" y2="{fmt(y)}"/>')
        out.append(t(LX + 10, y + label_size + 9, name, label_size, True))
        if sub:
            out.append(tlines(LX + 10, y + label_size + 9 + sub_size + 6, wrap(sub, LW - 16, sub_size), sub_size, sub_size + 3, cls='label'))
        ly[k] = y
        y += heights[k] + 2 * pad
    for key, (lane, col, kind, num, title, body, pills) in boxes.items():
        s, B[key], _ = step_box(f'{prefix}-{key}', kind, cols[col][0], ly[lane] + pad, cols[col][1], num, title, body, pills, heights[lane], P, tag, inline)
        svgs.append(s)
    return B, y
