"""Writes docs/diagrams/as-is-flow.html (the full As-Is and its slide cut). Usage: python3 make_asis.py [out.html]"""
import os
import sys
from svglib import *
from html import escape
from page import page, svg, GENERATED

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'as-is-flow.html')

# (number, name, tab, steps [(step, text, pains)], system, difficulty)
STAGES = [
    (1, 'Sell and collect', None,
     [(1, 'Customer places the order and chooses how to pay', ()),
      (2, 'Cashier or sales staff records the order and its payment status in the POS', ('#3',))],
     'POS, sales software (KiotViet, Sapo), marketplaces, gateways, e-wallets, carriers',
     'Each channel has its own records, order reference and payout schedule. A personal transfer carries no order reference; the bank sees the money, not the order'),
    (2, 'Daily close', None,
     [(3, 'Cashier or sales staff counts the cash, for cash and COD', ()),
      (4, 'Owner checks the bank alerts, for transfer, card and e-wallet', ()),
      (5, 'Owner reviews the day\u2019s receipts and flags discrepancies', ('#2',))],
     'Cash drawer; banking app',
     'Only cash and instant transfers can be checked the same day. COD money stays with the carrier, remitted on its own schedule, from three times a week to monthly [N46]'),
    (3, 'Reconcile', 'Hours lost',
     [(6, 'Bookkeeper matches orders, payouts and bank statements in Excel', ('#3', '#4'))],
     'Excel; partners\u2019 reports; bank statement; accounting software',
     'Payouts arrive as lump sums net of fees, without order detail; references differ between systems; fee terms change over time'),
    (4, 'Detect differences', 'Money found late',
     [(7, 'Bookkeeper decides whether there is a discrepancy; if not, confirms the result', ('#2',))],
     'Excel',
     'Found late, if at all. Money not yet due is taken for money lost; money that never comes leaves no bank line'),
    (5, 'Find the cause', 'Hours lost',
     [(8, 'Bookkeeper verifies the cause with the partner', ('#4',))],
     'Phone, messaging apps, e-mail',
     'Slow, manual, dependent on who remembers what. A partner\u2019s overcharge and an outdated book rate look alike, so the wrong party may be chased'),
    (6, 'Remediate', None,
     [(9, 'Bookkeeper prepares or revises a claim, refund or correction', ('#4', '#5')),
      (10, 'Owner approves by e-mail or chat, or sends it back', ('#2', '#4', '#5')),
      (11, 'Bookkeeper submits the claim or applies the change', ('#4', '#5'))],
     'E-mail, chat, partner portals, accounting software',
     'Nothing says what comes first, so customers\u2019 money waits. Evidence gathered by hand; a small claim costs what it recovers; no record of who decided'),
    (7, 'Track and close', 'Money not recovered',
     [(12, 'Bookkeeper follows up until the case is resolved, then closes it', ('#2', '#4', '#5'))],
     'Excel, e-mail',
     'Cases are closed before the money is recovered; a reversal is closed with legs still open'),
    (8, 'Report and tax', None,
     [(13, 'Bookkeeper prepares the tax revenue declaration', ('#1',)),
      (14, 'Owner confirms and submits the declaration', ('#1',))],
     'Accounting software; tax portal',
     'Gross revenue is rebuilt from net money by hand, with owner top-ups mixed in'),
]


def card(prefix, st, x, y, w, h, S):
    """S: sizes dict. Returns (svg, need)."""
    num, name, tab, steps, system, diff = st
    p = []
    pad = 16
    if tab:
        tw = measure(tab, S['tab'], True) + 24
        p.append(f'<rect class="tab" x="0" y="-{S["tabh"]}" width="{fmt(tw)}" height="{S["tabh"]}" rx="3"/>'
                 + t(12, -S['tabh'] / 2 + S['tab'] * 0.36, tab, S['tab'], True, 'on-dark'))
    cls = 'node card card-mark' if tab else 'node card'
    p.append(f'<rect class="{cls}" id="{prefix}-s{num}" width="{fmt(w)}" height="{fmt(h)}" rx="10"/>')
    p.append(f'<rect class="num" x="{pad}" y="16" width="32" height="32" rx="4"/>' + t(pad + 16, 38, str(num), 18, True, 'on-dark', 'middle'))
    p.append(t(60, 39, name, 18, True))
    p.append(f'<line class="divider" x1="{pad}" y1="62" x2="{fmt(w - pad)}" y2="62"/>')
    y0 = 62 + S['gap'] + S['body'] + 4
    chipw = measure('14', S['body'], True) + 10
    for n, text, pains in steps:
        pw = sum(pill_w(c, S['pill']) for c in pains) + 4 * max(0, len(pains) - 1)
        tw = w - pad - (pad + chipw + 8) - (pw + 8 if pains else 0)
        lines = wrap(text, tw, S['body'])
        p.append(f'<rect class="num" x="{pad}" y="{fmt(y0 - S["body"] * 0.8 - 2)}" width="{fmt(chipw)}" height="{S["body"] + 6}" rx="3"/>'
                 + t(pad + chipw / 2, y0, str(n), S['body'], True, 'on-dark', 'middle'))
        p.append(tlines(pad + chipw + 8, y0, lines, S['body'], S['lh']))
        if pains:
            p.append(pills_svg(w - pad, y0 - S['body'] * 0.8 - 2, list(pains), S['pill'], S['body'] + 6))
        y0 += len(lines) * S['lh'] + 6
    for label, text in (('System', system), ('Difficulty', diff)):
        y0 += S['gap'] - 6 + S['lab'] - S['lh'] + 4
        p.append(t(pad, y0 + S['lh'] - 4, label, S['lab'], True, 'label'))
        y0 += S['lh'] - 4 + S['lh']
        lines = wrap(text, w - 2 * pad, S['body'])
        p.append(tlines(pad, y0, lines, S['body'], S['lh']))
        y0 += (len(lines) - 1) * S['lh']
    need = y0 + 16
    return f'<g transform="translate({fmt(x)},{fmt(y)})">\n    ' + '\n    '.join(p) + '\n  </g>', need


def asis(prefix, S, W=1600, slide=False):
    out = []
    out.append(t(40, 44, 'As-Is: the merchant\u2019s order-to-cash journey today', 24 if not slide else 28, True))
    out.append(t(1560, 44, 'Source: BRD v1.5 \u00a71.5, \u00a73.1; Case Appendix C; [N46] GHTK, 14 Oct 2025', 15, cls='label', anchor='end'))
    out.append(t(40, 72, 'The eight stages of Case Appendix C as worked today, with the steps of the BRD\u2019s As-Is step table and the pain each step suffers.', 16, cls='label'))
    gapx = 32
    cw = (1520 - 3 * gapx) / 4
    xs = [40 + i * (cw + gapx) for i in range(4)]
    h1 = max(card(prefix, st, 0, 0, cw, 10, S)[1] for st in STAGES[:4])
    h2 = max(card(prefix, st, 0, 0, cw, 10, S)[1] for st in STAGES[4:])
    y1 = 100 + S['tabh']
    y2 = y1 + h1 + 36 + S['tabh']
    cards = []
    for i, st in enumerate(STAGES):
        x = xs[i % 4]
        y, h = (y1, h1) if i < 4 else (y2, h2)
        cards.append(card(prefix, st, x, y, cw, h, S)[0])
    for i in range(3):
        for r, y in enumerate((y1, y2)):
            yy = y + 33
            out.append(f'<path id="{prefix}-c{i + 1 + 4 * r}{i + 2 + 4 * r}" class="conn" d="M {fmt(xs[i] + cw)} {yy} H {fmt(xs[i + 1] - 1)}" marker-end="url(#{prefix}-arrow)"/>')
    ym = y1 + h1 + 18
    out.append(f'<path id="{prefix}-c45" class="conn" d="{ortho([(xs[3] + cw / 2, y1 + h1), (xs[3] + cw / 2, ym), (xs[0] + cw / 2, ym), (xs[0] + cw / 2, y2 - 1)])}" marker-end="url(#{prefix}-arrow)"/>')
    yb = y2 + h2
    yn = yb + 30
    out.append(t(40, yn, 'Step numbers follow the As-Is step table in BRD \u00a73.1 and the business analyst\u2019s BPMN diagram. Choosing collection channels is not a stage of Appendix C and is not drawn.', 15, cls='label'))
    yl = yn + 16
    out.append(f'<line class="hair" x1="40" y1="{fmt(yl)}" x2="1560" y2="{fmt(yl)}"/>')
    r1, r2 = yl + 28, yl + 54
    L = [t(40, r1, 'Legend', 15, True, 'label')]
    x = 120
    L.append(f'<rect class="card" x="{x}" y="{r1 - 17}" width="76" height="24" rx="6"/>' + t(x + 38, r1, 'Stage', 15, True, anchor='middle'))
    L.append(t(x + 86, r1, 'Stage of Case Appendix C, as worked today', 15)); x += 86 + measure('Stage of Case Appendix C, as worked today', 15) + 32
    L.append(f'<rect class="tab" x="{fmt(x)}" y="{r1 - 17}" width="76" height="24" rx="3"/>' + t(x + 38, r1, 'Lost', 15, True, 'on-dark', 'middle'))
    L.append(t(x + 86, r1, 'Hours or money lost, or money found late, at this stage', 15)); x += 86 + measure('Hours or money lost, or money found late, at this stage', 15) + 32
    L.append(f'<path class="conn no-check" d="M {fmt(x)} {r1 - 5} H {fmt(x + 40)}" marker-end="url(#{prefix}-arrow)"/>')
    L.append(t(x + 52, r1, 'Next stage', 15))
    x = 120
    cwid = measure('6', 15, True) + 10
    L.append(f'<rect class="num" x="{x}" y="{r2 - 14}" width="{fmt(cwid)}" height="21" rx="3"/>' + t(x + cwid / 2, r2, '6', 15, True, 'on-dark', 'middle'))
    L.append(t(x + cwid + 10, r2, 'Step of the As-Is step table', 15)); x += cwid + 10 + measure('Step of the As-Is step table', 15) + 32
    L.append(pills_svg(x + pill_w('#n', 15), r2 - 14, ['#n'], 15, 21))
    L.append(t(x + pill_w('#n', 15) + 10, r2, 'Pain the step suffers (BRD \u00a71.5): #1 Period close, #2 Money not yet paid, #3 Order matching, #4 Deductions, #5 Reversals', 15))
    return '\n  '.join(out + cards + L), r2 + 14


S = dict(body=15, lab=15, lh=19, pill=15, gap=14, tab=15, tabh=28)
body, H = asis('ai', S)
full = svg('as-is-flow', 'ai', H, 'As-Is: the merchant\u2019s order-to-cash journey today',
           'The eight stages of Case Appendix C as worked today, each with the steps of the BRD\u2019s As-Is step table (steps 1 to 14), the system used and the difficulty. '
           'Each step where money or hours are lost carries the code of the pain it suffers: #1 period close, #2 money not yet paid, #3 order matching, #4 deductions, #5 reversals. '
           'Hours are lost at stages 3 and 5, money is found late at stage 4 and not recovered at stage 7.',
           body, pdf='REVIA-business-flow-as-is')
print('H', H)


SLIDE = [
    (1, 'Sell and collect', None, 'cashier or sales staff; customers pay', 'record orders; money lands in several places', 'each channel keeps its own records; a transfer carries no order', ('#3',)),
    (2, 'Daily close', None, 'cashier or sales staff; owner', 'count cash, check bank alerts, flag discrepancies', 'only cash and instant transfers are checked the same day; COD comes on the carrier\u2019s schedule', ('#2',)),
    (3, 'Reconcile', 'Hours lost', 'bookkeeper', 'match orders, payouts and the bank statement in Excel', 'lump sums net of fees, no order detail; references differ; fees change', ('#3', '#4')),
    (4, 'Detect differences', 'Money found late', 'bookkeeper', 'decide whether there is a discrepancy', 'found late, if at all; money not yet due is taken for money lost', ('#2',)),
    (5, 'Find the cause', 'Hours lost', 'bookkeeper', 'verify the cause with the partner', 'slow and manual; an overcharge and an outdated book rate look alike', ('#4',)),
    (6, 'Remediate', None, 'bookkeeper prepares; owner approves in chat', 'claims, refunds, corrections', 'nothing sets what comes first; customers\u2019 money waits; evidence by hand', ('#2', '#4', '#5')),
    (7, 'Track and close', 'Money not recovered', 'bookkeeper', 'follow up and close cases', 'closed before the money is recovered; reversals closed with legs open', ('#2', '#4', '#5')),
    (8, 'Report and tax', None, 'bookkeeper; owner', 'prepare and submit the tax declaration', 'gross revenue rebuilt from net money by hand, owner top-ups mixed in', ('#1',)),
]


def labelled(x, y, label, text, width, size, lh):
    """'Label: text' wrapped, the label bold. Returns (svg, lines)."""
    lw = measure(label + ' ', size, True)
    words = text.split(' ')
    lines, line, avail = [], '', width - lw
    for wd in words:
        trial = wd if not line else line + ' ' + wd
        if measure(trial, size) <= avail:
            line = trial
        else:
            lines.append(line); line = wd; avail = width
    lines.append(line)
    spans = f'<tspan x="{fmt(x)}" y="{fmt(y)}" font-weight="700">{escape(label)}</tspan><tspan> {escape(lines[0])}</tspan>'
    for i, l in enumerate(lines[1:], 1):
        spans += f'<tspan x="{fmt(x)}" y="{fmt(y + i * lh)}">{escape(l)}</tspan>'
    return f'<text x="{fmt(x)}" y="{fmt(y)}" font-size="{size}">{spans}</text>', len(lines)


def slide_card(prefix, st, x, y, w, h):
    num, name, tab, who, what, diff, pains = st
    p = []
    if tab:
        tw = measure(tab, 18, True) + 24
        p.append(f'<rect class="tab" x="0" y="-34" width="{fmt(tw)}" height="34" rx="3"/>' + t(12, -11, tab, 18, True, 'on-dark'))
    cls = 'node card card-mark' if tab else 'node card'
    p.append(f'<rect class="{cls}" id="{prefix}-s{num}" width="{fmt(w)}" height="{fmt(h)}" rx="10"/>')
    p.append(f'<rect class="num" x="12" y="12" width="36" height="36" rx="4"/>' + t(30, 37, str(num), 20, True, 'on-dark', 'middle'))
    p.append(t(60, 38, name, 22, True))
    yy = 76
    for label, text in (('Who:', who), ('What:', what), ('Difficulty:', diff)):
        s, n = labelled(12, yy, label, text, w - 24, 18, 23)
        p.append(s); yy += n * 23 + 5
    need = yy - 18 + 26 + 12
    py = max(h - 38, yy - 18)
    p.append(pills_svg(12 + sum(pill_w(c, 18) for c in pains) + 4 * (len(pains) - 1), py, list(pains), 18, 26))
    return f'<g transform="translate({fmt(x)},{fmt(y)})">\n    ' + '\n    '.join(p) + '\n  </g>', need


def asis_slide(prefix):
    out = [t(40, 44, 'As-Is: the merchant\u2019s order-to-cash journey today', 28, True)]
    gapx = 28
    cw = (1520 - 3 * gapx) / 4
    xs = [40 + i * (cw + gapx) for i in range(4)]
    h = max(slide_card(prefix, st, 0, 0, cw, 10)[1] for st in SLIDE)
    y1 = 70 + 34
    y2 = y1 + h + 30 + 34
    cards = [slide_card(prefix, st, xs[i % 4], y1 if i < 4 else y2, cw, h)[0] for i, st in enumerate(SLIDE)]
    for i in range(3):
        for r, y in enumerate((y1, y2)):
            out.append(f'<path id="{prefix}-c{i + 1 + 4 * r}{i + 2 + 4 * r}" class="conn" d="M {fmt(xs[i] + cw)} {y + 30} H {fmt(xs[i + 1] - 1)}" marker-end="url(#{prefix}-arrow)"/>')
    ym = y1 + h + 15
    out.append(f'<path id="{prefix}-c45" class="conn" d="{ortho([(xs[3] + cw / 2, y1 + h), (xs[3] + cw / 2, ym), (xs[0] + cw / 2, ym), (xs[0] + cw / 2, y2 - 1)])}" marker-end="url(#{prefix}-arrow)"/>')
    yl = y2 + h + 20
    out.append(f'<line class="hair" x1="40" y1="{fmt(yl)}" x2="1560" y2="{fmt(yl)}"/>')
    r1, r2 = yl + 32, yl + 64
    L = [t(40, r1, 'Legend', 18, True, 'label')]
    x = 136
    L.append(f'<rect class="card" x="{x}" y="{r1 - 20}" width="88" height="28" rx="6"/>' + t(x + 44, r1, 'Stage', 18, True, anchor='middle'))
    L.append(t(x + 100, r1, 'Stage, as worked today', 18)); x += 100 + measure('Stage, as worked today', 18) + 32
    L.append(f'<rect class="tab" x="{fmt(x)}" y="{r1 - 20}" width="88" height="28" rx="3"/>' + t(x + 44, r1, 'Lost', 18, True, 'on-dark', 'middle'))
    L.append(t(x + 100, r1, 'Hours or money lost, or money found late', 18)); x += 100 + measure('Hours or money lost, or money found late', 18) + 32
    L.append(f'<path class="conn no-check" d="M {fmt(x)} {r1 - 6} H {fmt(x + 44)}" marker-end="url(#{prefix}-arrow)"/>')
    L.append(t(x + 56, r1, 'Next stage', 18))
    x = 136
    L.append(pills_svg(x + pill_w('#n', 18), r2 - 20, ['#n'], 18, 26))
    L.append(t(x + pill_w('#n', 18) + 10, r2, 'Pain: #1 Period close, #2 Money not yet paid, #3 Order matching, #4 Deductions, #5 Reversals', 18))
    L.append(t(1560, r2, 'Source: BRD v1.5 \u00a73.1', 18, cls='label', anchor='end'))
    return '\n  '.join(out + cards + L), r2 + 16


sbody, sH = asis_slide('ais')
sl = svg('as-is-flow-slide', 'ais', sH, 'As-Is: order-to-cash today (slide cut)',
         'Slide version of the As-Is flow: the eight stages of the merchant\u2019s order-to-cash journey today with who, what and the difficulty of each, and the pains each stage suffers; hours are lost at stages 3 and 5, money is found late at stage 4 and not recovered at stage 7.',
         sbody, arrow=12)
open(OUT, 'w').write(page('As-Is business flow', GENERATED.format('make_asis.py'), [full, sl]))
print('slide', sH)
