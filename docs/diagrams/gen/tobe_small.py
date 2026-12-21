"""The To-Be slide cut (1600 wide, text at least 18) and the BRD overview (1200 wide, text at least 17)."""
from svglib import *


def arrow(out, prefix, pts, cls='conn', ai=False, ident=None):
    i = f' id="{ident}"' if ident else ''
    m = 'arrow-ai' if ai else 'arrow'
    out.append(f'<path{i} class="{cls}" d="{ortho(pts)}" marker-end="url(#{prefix}-{m})"/>')


def legend(out, prefix, x0, y, size, items, gap=26):
    """items: list of (swatch, text); swatch one of code, ai, person, approve, wait, aiout, pill, circle."""
    x = x0
    h = size + 9
    for sw, text in items:
        top = y - size * 0.8 - 3
        if sw == 'code':
            w = measure('Code', size, True) + 24
            out.append(f'<rect class="box-code" x="{fmt(x)}" y="{fmt(top)}" width="{fmt(w)}" height="{h}" rx="2"/>' + t(x + w / 2, y, 'Code', size, True, anchor='middle'))
        elif sw == 'ai':
            w = measure('AI', size, True) + 40
            out.append(f'<rect class="box-ai" x="{fmt(x)}" y="{fmt(top)}" width="{fmt(w)}" height="{h}" rx="6"/><rect class="ai-stripe" x="{fmt(x + 4)}" y="{fmt(top + 4)}" width="4" height="{h - 8}" rx="2"/>' + t(x + w / 2 + 2, y, 'AI', size, True, anchor='middle'))
        elif sw == 'person':
            w = measure('Person', size, True) + 24
            out.append(f'<rect class="box-person" x="{fmt(x)}" y="{fmt(top)}" width="{fmt(w)}" height="{h}" rx="6"/>' + t(x + w / 2, y, 'Person', size, True, anchor='middle'))
        elif sw == 'approve':
            w = measure('Approves', size, True) + 24
            out.append(f'<rect class="box-approve" x="{fmt(x)}" y="{fmt(top)}" width="{fmt(w)}" height="{h}" rx="6"/><rect class="approve-inner" x="{fmt(x + 3)}" y="{fmt(top + 3)}" width="{fmt(w - 6)}" height="{h - 6}" rx="4"/>' + t(x + w / 2, y, 'Approves', size, True, anchor='middle'))
        elif sw == 'wait':
            w = 44
            out.append(f'<path class="conn conn-wait no-check" d="M {fmt(x)} {fmt(y - size * 0.32)} H {fmt(x + w)}" marker-end="url(#{prefix}-arrow)"/>')
        elif sw == 'aiout':
            w = 44
            out.append(f'<path class="conn conn-ai no-check" d="M {fmt(x)} {fmt(y - size * 0.32)} H {fmt(x + w)}" marker-end="url(#{prefix}-arrow-ai)"/>')
        elif sw == 'pill':
            w = pill_w('#n', size)
            out.append(pills_svg(x + w, top, ['#n'], size, h))
        elif sw == 'num':
            w = h
            out.append(f'<rect class="num" x="{fmt(x)}" y="{fmt(top)}" width="{h}" height="{h}" rx="3"/>' + t(x + h / 2, y, '6', size, True, 'on-dark', 'middle'))
        x += w + 10
        out.append(t(x, y, text, size))
        x += measure(text, size) + gap
    return x


def slide(prefix='tbs'):
    W, LX, LW = 1600, 40, 100
    P = dict(body=18, title=18, tag=18, lh=22, tlh=22, chip=26, pad=10)
    out, svgs = [], []
    out.append(t(40, 44, 'To-Be: where the AI acts and where people approve', 28, True))
    x0, gaps = 156, [16, 30, 16, 26, 26, 26, 16]
    w = (1548 - x0 - sum(gaps)) / 8
    cols, x = [], x0
    for i in range(8):
        cols.append((x, w)); x += w + (gaps[i] if i < 7 else 0)
    boxes = {
        'c1': ('C', 0, 'code', None, 'Forecast,', 'then match both ways: order to money and back', ()),
        'p1': ('P', 0, 'decide', None, 'Confirms', 'the order suggested for a credit', ()),
        'w2': ('C', 1, 'wait', None, 'Not yet due:', 'by holder, aged; no action', ()),
        'c3': ('C', 2, 'code', None, 'Rule engine', 'finds the cause; a checker guards the AI', ()),
        'a3': ('A', 2, 'ai', None, 'Investigates', 'each exception', ()),
        'p3': ('P', 2, 'decide', None, 'Decides', 'where evidence conflicts', ()),
        'c4': ('C', 3, 'code', None, 'Rule engine', 'sets the action; customer money first', ()),
        'a4': ('A', 3, 'ai', None, 'Explains', 'the case in plain language; checked', ()),
        'p5': ('P', 4, 'approve', None, 'Approves,', 'or returns it with a reason, back to drafting', ()),
        'c5': ('C', 4, 'code', None, 'Approvals', 'checked; pack exported, REVIA sends nothing', ()),
        'p6': ('P', 5, 'person', None, 'Marks it sent', 'after acting outside REVIA', ()),
        'c6': ('C', 5, 'code', None, 'Follows', 'each case; days open shown', ()),
        'p7': ('P', 6, 'approve', None, 'Or closes it', 'with a reason (an approver)', ()),
        'c7': ('C', 6, 'code', None, 'Closes', 'on a bank credit or four settled legs', ()),
        'c8': ('C', 7, 'code', None, 'Period revenue', 'view; not a tax return', ()),
    }
    top = 68
    B, bot = band(out, svgs, prefix, top, [('P', 'Person', None), ('C', 'Code', None), ('A', 'AI', None)], cols, boxes, P, False, LX, LW, W, 20, 18, pad=10)
    yf = B['c1'].y + 34
    a = lambda pts, **k: arrow(out, prefix, pts, **k)
    a([(B['c1'].x + 40, B['c1'].y), (B['c1'].x + 40, B['p1'].b + 1)], ident=f'{prefix}-e2')
    a([(B['c1'].r - 40, B['p1'].b), (B['c1'].r - 40, B['c1'].y - 1)], ident=f'{prefix}-e3')
    a([(B['c1'].r, yf), (B['w2'].x - 1, yf)], cls='conn conn-wait', ident=f'{prefix}-e4')
    yr = B['a3'].cy
    xb = B['c3'].x - 15
    a([(B['c1'].cx, B['c1'].b), (B['c1'].cx, yr), (B['a3'].x - 1, yr)], ident=f'{prefix}-e5')
    a([(B['w2'].cx, B['w2'].b), (B['w2'].cx, yr - 1)], ident=f'{prefix}-e6')
    a([(xb, yr), (xb, B['c3'].b - 30), (B['c3'].x - 1, B['c3'].b - 30)], ident=f'{prefix}-e7')
    out.append(t(B['c1'].cx + 10, yr + 24, 'Exception', 18))
    out.append(t(B['w2'].cx - 8, yr - 10, 'Grace ends', 18, anchor='end'))
    a([(B['a3'].cx, B['a3'].y), (B['a3'].cx, B['c3'].b + 1)], cls='conn conn-ai', ai=True, ident=f'{prefix}-e8')
    a([(B['c3'].cx, B['c3'].y), (B['c3'].cx, B['p3'].b + 1)], ident=f'{prefix}-e9')
    a([(B['c3'].r, yf), (B['c4'].x - 1, yf)], ident=f'{prefix}-e10')
    a([(B['c4'].cx, B['c4'].b), (B['c4'].cx, B['a4'].y - 1)], ident=f'{prefix}-e11a')
    xg = (B['a4'].r + B['p5'].x) / 2
    a([(B['a4'].r, B['a4'].cy), (xg, B['a4'].cy), (xg, B['p5'].cy), (B['p5'].x - 1, B['p5'].cy)], cls='conn conn-ai', ai=True, ident=f'{prefix}-e11')
    a([(B['p5'].cx, B['p5'].b), (B['p5'].cx, B['c5'].y - 1)], ident=f'{prefix}-e12')
    xg = (B['c5'].r + B['p6'].x) / 2
    a([(B['c5'].r, B['c5'].b - 30), (xg, B['c5'].b - 30), (xg, B['p6'].cy), (B['p6'].x - 1, B['p6'].cy)], ident=f'{prefix}-e13')
    a([(B['p6'].cx, B['p6'].b), (B['p6'].cx, B['c6'].y - 1)], ident=f'{prefix}-e14')
    a([(B['c6'].r, yf), (B['c7'].x - 1, yf)], ident=f'{prefix}-e15')
    xg = (B['c6'].r + B['p7'].x) / 2
    a([(B['c6'].r, B['c6'].y + 14), (xg, B['c6'].y + 14), (xg, B['p7'].cy), (B['p7'].x - 1, B['p7'].cy)], ident=f'{prefix}-e16')
    a([(B['p7'].cx, B['p7'].b), (B['p7'].cx, B['c7'].y - 1)], ident=f'{prefix}-e17')
    a([(B['c7'].r, yf), (B['c8'].x - 1, yf)], ident=f'{prefix}-e18')
    y = bot + 34
    out.append(tlines(40, y, ['Every step writes an audit event. Channel advice, the owner\u2019s consent and the bank\u2019s view: BRD \u00a73.2, BP-02 to BP-04.'], 18, 22, cls='label'))
    yl = y + 20
    out.append(f'<line class="hair" x1="40" y1="{yl}" x2="1560" y2="{yl}"/>')
    r1, r2 = yl + 32, yl + 62
    out.append(t(40, r1, 'Legend', 18, True, 'label'))
    legend(out, prefix, 136, r1, 18, [('code', 'Rule engine, checker'), ('ai', 'The AI acts here'), ('person', 'A person\u2019s step'), ('approve', 'A person approves or decides')])
    legend(out, prefix, 136, r2, 18, [('wait', 'Wait: no action'), ('aiout', 'AI output, checked')])
    out.append(t(1560, r2, 'Source: BRD v1.5 \u00a73.2', 18, cls='label', anchor='end'))
    return '\n  '.join(out + svgs), r2 + 14


def overview(prefix='tbo'):
    W, LX, LW = 1200, 20, 84
    P = dict(body=17, title=17, tag=17, lh=21, tlh=21, chip=24, pad=9)
    out, svgs = [], []
    lanes = [('P', 'Person', None), ('C', 'Code', None), ('A', 'AI', None)]
    out.append(t(20, 34, 'To-Be: where the AI acts and where people approve', 22, True))
    out.append(t(1180, 34, 'Source: BRD v1.5 \u00a73.2, steps 1 to 13', 17, cls='label', anchor='end'))
    # band A: steps 1 to 7
    x0, gap = 116, 12
    wA = [176, 196, 196, 176, 238]
    cols, x = [], x0
    for w in wA:
        cols.append((x, w)); x += w + gap
    cols[4] = (cols[4][0] + 10, cols[4][1] - 10)
    boxes = {
        'c1': ('C', 0, 'code', '1\u20132', 'Data in', 'Expected amount and date', ()),
        'c3': ('C', 1, 'code', 3, 'Match both ways', 'Matched, not yet due or exception', ()),
        'p3': ('P', 1, 'decide', 3, 'Confirm the order', 'For a credit with no order', ()),
        'w4': ('C', 2, 'wait', 4, 'Not yet due', 'By holder, aged; no action', ()),
        'c5': ('C', 3, 'code', 5, 'Root cause', 'And exposure', ()),
        'c6': ('C', 4, 'code', 6, 'Checker', 'Rejects unsafe AI output', ()),
        'a6': ('A', 4, 'ai', 6, 'Investigate', 'Without the rule engine\u2019s answer', ()),
        'p7': ('P', 4, 'decide', 7, 'Conflicting evidence', 'A named person decides', ()),
    }
    B, bot = band(out, svgs, prefix, 50, lanes, cols, boxes, P, False, LX, LW, W, 18, 17, pad=8, inline=True)
    a = lambda pts, **k: arrow(out, prefix, pts, **k)
    yf = B['c1'].y + 21
    a([(B['c1'].r, yf), (B['c3'].x - 1, yf)], ident=f'{prefix}-e1')
    a([(B['c3'].x + 40, B['c3'].y), (B['c3'].x + 40, B['p3'].b + 1)], ident=f'{prefix}-e2')
    a([(B['c3'].r - 40, B['p3'].b), (B['c3'].r - 40, B['c3'].y - 1)], ident=f'{prefix}-e3')
    a([(B['c3'].r, yf), (B['w4'].x - 1, yf)], cls='conn conn-wait', ident=f'{prefix}-e4')
    yr = B['a6'].y + 21
    a([(B['c3'].cx, B['c3'].b), (B['c3'].cx, yr), (B['a6'].x - 1, yr)], ident=f'{prefix}-e5')
    a([(B['c5'].cx, yr), (B['c5'].cx, B['c5'].b + 1)], ident=f'{prefix}-e6')
    a([(B['w4'].cx, B['w4'].b), (B['w4'].cx, yr - 1)], ident=f'{prefix}-e7')
    out.append(t(B['c3'].cx + 8, yr - 8, 'Exception', 17))
    out.append(t(B['w4'].cx + 8, yr - 8, 'Grace ends', 17))
    a([(B['c5'].r, yf), (B['c6'].x - 1, yf)], ident=f'{prefix}-e8')
    a([(B['a6'].cx, B['a6'].y), (B['a6'].cx, B['c6'].b + 1)], cls='conn conn-ai', ai=True, ident=f'{prefix}-e9')
    a([(B['c6'].cx, B['c6'].y), (B['c6'].cx, B['p7'].b + 1)], ident=f'{prefix}-e10')
    ccx = 1180 - 16
    a([(B['c6'].r, yf), (ccx - 13, yf)], ident=f'{prefix}-e11')
    a([(B['p7'].r, B['p7'].cy), (ccx, B['p7'].cy), (ccx, yf - 13)], ident=f'{prefix}-e12')
    out.append(f'<circle class="chip node" id="{prefix}-toB" cx="{ccx}" cy="{fmt(yf)}" r="12"/>' + t(ccx, yf + 6, '8', 17, True, anchor='middle'))
    # band B: steps 8 to 13
    top = bot + 14
    x0, gap = 146, 12
    wB = [172, 140, 186, 160, 182, 134]
    cols, x = [], x0
    for w in wB:
        cols.append((x, w)); x += w + gap
    boxes = {
        'c8': ('C', 0, 'code', 8, 'Set the action', 'Customer money first', ()),
        'c9': ('C', 1, 'code', 9, 'Checker', 'Checks the AI\u2019s text', ()),
        'a9': ('A', 1, 'ai', 9, 'Explain', 'In plain language', ()),
        'p10': ('P', 2, 'approve', 10, 'Approve', 'Or return with a reason, to drafting', ()),
        'c10': ('C', 2, 'code', 10, 'Approvals checked', 'Two people above VND 1,000,000', ()),
        'c11': ('C', 3, 'code', 11, 'Export', 'REVIA sends nothing', ()),
        'p11': ('P', 3, 'person', 11, 'Mark as sent', 'Done outside REVIA', ()),
        'c12': ('C', 4, 'code', 12, 'Follow to close', 'States and days open', ()),
        'p12': ('P', 4, 'approve', 12, 'Close', 'With a written reason', ()),
        'c13': ('C', 5, 'code', 13, 'Period revenue', 'A view, not a tax return', ()),
    }
    B2, bot2 = band(out, svgs, prefix, top, lanes, cols, boxes, P, False, LX, LW, W, 18, 17, pad=8, inline=True)
    yf2 = B2['c8'].y + 21
    bcx = LX + LW + 18
    out.append(f'<circle class="chip node" id="{prefix}-fromA" cx="{bcx}" cy="{fmt(yf2)}" r="12"/>' + t(bcx, yf2 + 6, '8', 17, True, anchor='middle'))
    a([(bcx + 12, yf2), (B2['c8'].x - 1, yf2)], ident=f'{prefix}-f1')
    xg = (B2['c8'].r + B2['a9'].x) / 2
    a([(B2['c8'].r, B2['c8'].b - 20), (xg, B2['c8'].b - 20), (xg, B2['a9'].cy), (B2['a9'].x - 1, B2['a9'].cy)], ident=f'{prefix}-f2')
    a([(B2['a9'].cx, B2['a9'].y), (B2['a9'].cx, B2['c9'].b + 1)], cls='conn conn-ai', ai=True, ident=f'{prefix}-f3')
    xg = (B2['c9'].r + B2['p10'].x) / 2
    a([(B2['c9'].r, yf2), (xg, yf2), (xg, B2['p10'].cy), (B2['p10'].x - 1, B2['p10'].cy)], ident=f'{prefix}-f4')
    a([(B2['p10'].cx, B2['p10'].b), (B2['p10'].cx, B2['c10'].y - 1)], ident=f'{prefix}-f5')
    a([(B2['c10'].r, yf2), (B2['c11'].x - 1, yf2)], ident=f'{prefix}-f6')
    a([(B2['c11'].cx, B2['c11'].y), (B2['c11'].cx, B2['p11'].b + 1)], ident=f'{prefix}-f7')
    xg = (B2['p11'].r + B2['c12'].x) / 2
    a([(B2['p11'].r, B2['p11'].cy), (xg, B2['p11'].cy), (xg, yf2), (B2['c12'].x - 1, yf2)], ident=f'{prefix}-f8')
    a([(B2['p12'].cx, B2['p12'].b), (B2['p12'].cx, B2['c12'].y - 1)], ident=f'{prefix}-f9')
    a([(B2['c12'].r, yf2), (B2['c13'].x - 1, yf2)], ident=f'{prefix}-f10')
    # legend
    yl = bot2 + 14
    out.append(f'<line class="hair" x1="20" y1="{fmt(yl)}" x2="1180" y2="{fmt(yl)}"/>')
    r1, r2 = yl + 30, yl + 60
    legend(out, prefix, 20, r1, 17, [('code', 'Rule engine, checker'), ('ai', 'AI acts'), ('person', 'Person\u2019s step'), ('approve', 'Approves or decides')], gap=20)
    legend(out, prefix, 20, r2, 17, [('wait', 'Wait: no action'), ('aiout', 'AI output, checked'), ('num', 'BRD \u00a73.2 step')], gap=20)
    out.append(t(1180, r2, 'Every step is audited', 17, cls='label', anchor='end'))
    return '\n  '.join(out + svgs), r2 + 12
