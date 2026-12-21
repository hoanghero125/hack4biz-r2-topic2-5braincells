"""The full To-Be flow: BRD 1.5 section 3.2, steps 1 to 13, in two bands of lanes."""
from svglib import *

W, LX, LW = 1600, 40, 104
P = dict(body=15, title=16, tag=15, lh=19, tlh=20, chip=24, pad=12)
LANES3 = [('P', 'Person', 'Bookkeeper, named approvers'), ('C', 'Code', 'Rule engine, checker, workflow'), ('A', 'AI', 'Agent')]


def caption(out, x1, x2, y, text):
    out.append(t(x1, y, text, 15, True))
    out.append(f'<line class="hair" x1="{fmt(x1)}" y1="{y + 7}" x2="{fmt(x2)}" y2="{y + 7}"/>')


def columns(x0, x1, n, gap):
    w = (x1 - x0 - gap * (n - 1)) / n
    return [(x0 + i * (w + gap), w) for i in range(n)]


def build(prefix='tb'):
    out, svgs = [], []

    def a(pts, cls='conn', ai=False, ident=None):
        m = 'arrow-ai' if ai else 'arrow'
        out.append(f'<path id="{prefix}-{ident}" class="{cls}" d="{ortho(pts)}" marker-end="url(#{prefix}-{m})"/>')

    out.append(t(40, 44, 'To-Be: where the AI acts and where people approve', 24, True))
    out.append(t(1560, 44, 'Source: BRD v1.5 \u00a73.2 (steps 1 to 13), BR-37, BR-49; Case Appendix C (stages 1 to 8)', 15, cls='label', anchor='end'))
    out.append(t(40, 72, 'From data intake to the period close. The rule engine computes every figure, the AI investigates and explains, a checker guards its output, named people decide. With no model, a labelled rules-only mode runs.', 16, cls='label'))

    # ---------- band A: stages 1 to 5, steps 1 to 7 ----------
    cA = columns(160, 1506, 6, 20)
    capA = 106
    caption(out, cA[0][0], cA[0][0] + cA[0][1], capA, '1\u20132 Data provided')
    caption(out, cA[1][0], cA[2][0] + cA[2][1], capA, '3 Reconcile')
    caption(out, cA[3][0], cA[3][0] + cA[3][1], capA, '4 Detect differences')
    caption(out, cA[4][0], cA[5][0] + cA[5][1], capA, '5 Find the cause')
    boxes = {
        'C1': ('C', 0, 'code', 1, 'Data intake', 'Orders, payments, payouts, bank lines, books; no personal field; one merchant per record', ()),
        'C2': ('C', 1, 'code', 2, 'Expected amount', 'Contractual net and payout date per order, under the contract line in force', ()),
        'C3': ('C', 2, 'code', 3, 'Match both ways', 'Order to money and money to order. Each order: matched, not yet due or exception', ()),
        'P3': ('P', 2, 'decide', 3, 'Confirm the order', 'Suggested for a credit with no order', ()),
        'W4': ('C', 3, 'wait', 4, 'Not yet due', 'In the payout window or one business day of grace; by holder, aged; date to look again; no action', ()),
        'C5': ('C', 4, 'code', 5, 'Root cause', 'Cause code, exposure and kind; an overcharge told from an outdated book rate', ()),
        'C6': ('C', 5, 'code', 6, 'Checker', 'Rejects unsafe AI output; one re-run on a stronger model when needed', ()),
        'A6': ('A', 5, 'ai', 6, 'Investigate', 'Each exception, read-only, without the rule engine\u2019s answer; cites records', ()),
        'P7': ('P', 5, 'decide', 7, 'Evidence conflicts', 'A named person decides; nothing is proposed until then', ()),
    }
    B, botA = band(out, svgs, prefix, capA + 16, LANES3, cA, boxes, P, False, LX, LW, W, 17, 15, inline=True)
    yf = B['C1'].y + 36
    a([(B['C1'].r, yf), (B['C2'].x - 1, yf)], ident='e1')
    a([(B['C2'].r, yf), (B['C3'].x - 1, yf)], ident='e2')
    a([(B['C3'].x + 50, B['C3'].y), (B['C3'].x + 50, B['P3'].b + 1)], ident='e3')
    a([(B['C3'].r - 50, B['P3'].b), (B['C3'].r - 50, B['C3'].y - 1)], ident='e4')
    a([(B['C3'].r, yf), (B['W4'].x - 1, yf)], cls='conn conn-wait', ident='e5')
    yr = B['A6'].y + 36
    a([(B['C3'].cx, B['C3'].b), (B['C3'].cx, yr), (B['A6'].x - 1, yr)], ident='e6')
    a([(B['C5'].cx, yr), (B['C5'].cx, B['C5'].b + 1)], ident='e7')
    a([(B['W4'].cx, B['W4'].b), (B['W4'].cx, yr - 1)], ident='e8')
    out.append(t(B['C3'].cx + 10, yr - 8, 'Exception', 15))
    out.append(t(B['W4'].cx + 10, yr - 8, 'Grace ends', 15))
    a([(B['C5'].r, yf), (B['C6'].x - 1, yf)], ident='e9')
    a([(B['A6'].cx, B['A6'].y), (B['A6'].cx, B['C6'].b + 1)], cls='conn conn-ai', ai=True, ident='e10')
    a([(B['C6'].cx, B['C6'].y), (B['C6'].cx, B['P7'].b + 1)], ident='e11')
    ccx = 1532
    a([(B['C6'].r, yf), (ccx - 15, yf)], ident='e12')
    a([(B['P7'].r, B['P7'].cy), (ccx, B['P7'].cy), (ccx, yf - 15)], ident='e13')
    out.append(f'<circle class="chip node" id="{prefix}-toB" cx="{ccx}" cy="{fmt(yf)}" r="14"/>' + t(ccx, yf + 5, '8', 15, True, anchor='middle'))

    # ---------- band B: stages 6 to 8, steps 8 to 13 ----------
    cB = columns(196, 1548, 6, 20)
    cB, x = [], 196
    for w in (210, 196, 214, 190, 266, 176):
        cB.append((x, w)); x += w + 20
    capB = botA + 24
    caption(out, cB[0][0], cB[3][0] + cB[3][1], capB, '6 Remediate')
    caption(out, cB[4][0], cB[4][0] + cB[4][1], capB, '7 Track and close')
    caption(out, cB[5][0], cB[5][0] + cB[5][1], capB, '8 Report and tax (a view)')
    boxes = {
        'C8': ('C', 0, 'code', 8, 'Set the action', 'Action, owner, amount, evidence and number of approvals; customer money first', ()),
        'A9': ('A', 1, 'ai', 9, 'Explain the case', 'In plain language for the approver, citing the records', ()),
        'C9': ('C', 1, 'code', 9, 'Checker', 'Checks the AI\u2019s text; if the agent still disagrees after the re-run, the rule engine\u2019s text is shown', ()),
        'P10': ('P', 2, 'approve', 10, 'Approver decides', 'Approve, or return with a reason, which sends it back to drafting', ()),
        'C10': ('C', 2, 'code', 10, 'Approvals checked', 'Two different people above VND 1,000,000 or for a book change; bank staff and the AI cannot approve', ()),
        'C11': ('C', 3, 'code', 11, 'Export the pack', 'Only after the approvals; REVIA sends and executes nothing', ()),
        'P11': ('P', 3, 'person', 11, 'Mark as sent', 'Sends or applies the action outside REVIA, then marks it sent', ()),
        'C12': ('C', 4, 'code', 12, 'Follow each case to close', 'Draft, awaiting approval, approved, sent, closed; days open. A claim closes on a matching bank credit, a reversal when its four legs settle', ()),
        'P12': ('P', 4, 'approve', 12, 'Approver closes', 'A claim may be closed with a written reason', ()),
        'C13': ('C', 5, 'code', 13, 'Period revenue', 'From money received; non-sales credits apart; a view, not a tax return', ()),
    }
    B2, botB = band(out, svgs, prefix, capB + 16, LANES3, cB, boxes, P, False, LX, LW, W, 17, 15, inline=True)
    yf2 = B2['C8'].y + 36
    bcx = 168
    out.append(f'<circle class="chip node" id="{prefix}-fromA" cx="{bcx}" cy="{fmt(yf2)}" r="14"/>' + t(bcx, yf2 + 5, '8', 15, True, anchor='middle'))
    a([(bcx + 14, yf2), (B2['C8'].x - 1, yf2)], ident='f1')
    xg = (B2['C8'].r + B2['A9'].x) / 2
    a([(B2['C8'].r, B2['C8'].b - 24), (xg, B2['C8'].b - 24), (xg, B2['A9'].cy), (B2['A9'].x - 1, B2['A9'].cy)], ident='f2')
    a([(B2['A9'].cx, B2['A9'].y), (B2['A9'].cx, B2['C9'].b + 1)], cls='conn conn-ai', ai=True, ident='f3')
    xg = (B2['C9'].r + B2['P10'].x) / 2
    a([(B2['C9'].r, yf2), (xg, yf2), (xg, B2['P10'].cy), (B2['P10'].x - 1, B2['P10'].cy)], ident='f4')
    a([(B2['P10'].cx, B2['P10'].b), (B2['P10'].cx, B2['C10'].y - 1)], ident='f5')
    a([(B2['C10'].r, yf2), (B2['C11'].x - 1, yf2)], ident='f6')
    a([(B2['C11'].cx, B2['C11'].y), (B2['C11'].cx, B2['P11'].b + 1)], ident='f7')
    xg = (B2['P11'].r + B2['C12'].x) / 2
    a([(B2['P11'].r, B2['P11'].cy), (xg, B2['P11'].cy), (xg, yf2), (B2['C12'].x - 1, yf2)], ident='f8')
    a([(B2['P12'].cx, B2['P12'].b), (B2['P12'].cx, B2['C12'].y - 1)], ident='f9')
    a([(B2['C12'].r, yf2), (B2['C13'].x - 1, yf2)], ident='f10')

    # audit trail
    ya = botB + 8
    out.append(f'<g transform="translate({LX},{fmt(ya)})">\n    <rect class="node box-code" id="{prefix}-audit" width="{W - 2 * LX}" height="36" rx="2"/>\n    '
               + t(12, 24, 'Audit trail:', 16, True)
               + t(12 + measure('Audit trail: ', 16, True), 24, 'every check, determination, approval, return, export, mark and close is an event chained to the one before; refused actions are logged (BR-26)', 15)
               + '\n  </g>')
    # legend
    yl = ya + 36 + 12
    out.append(f'<line class="hair" x1="40" y1="{fmt(yl)}" x2="1560" y2="{fmt(yl)}"/>')
    r1, r2 = yl + 26, yl + 52
    out.append(t(40, r1, 'Legend', 15, True, 'label'))
    legend_row(out, prefix, 120, r1, [('code', 'Rule engine, checker and workflow'), ('ai', 'The AI acts here'), ('person', 'A person\u2019s step'),
                                       ('approve', 'A person approves or decides here'), ('num', 'Step of BRD \u00a73.2')])
    legend_row(out, prefix, 120, r2, [('wait', 'Wait: no action'), ('aiout', 'AI output, checked before use'), ('circle', 'Continues at the same mark')])
    return '\n  '.join(out + svgs), int(r2 + 13)


def legend_row(out, prefix, x, y, items, size=15, gap=26):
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
        elif sw == 'num':
            w = measure('10', size, True) + 10
            out.append(f'<rect class="num" x="{fmt(x)}" y="{fmt(top)}" width="{fmt(w)}" height="{h}" rx="3"/>' + t(x + w / 2, y, '10', size, True, 'on-dark', 'middle'))
        elif sw == 'wait':
            w = 40
            out.append(f'<path class="conn conn-wait no-check" d="M {fmt(x)} {fmt(y - 5)} H {fmt(x + w)}" marker-end="url(#{prefix}-arrow)"/>')
        elif sw == 'aiout':
            w = 40
            out.append(f'<path class="conn conn-ai no-check" d="M {fmt(x)} {fmt(y - 5)} H {fmt(x + w)}" marker-end="url(#{prefix}-arrow-ai)"/>')
        elif sw == 'circle':
            w = 24
            out.append(f'<circle class="chip" cx="{fmt(x + 12)}" cy="{fmt(y - 5)}" r="12"/>' + t(x + 12, y, '8', size, True, anchor='middle'))
        elif sw == 'pill':
            w = pill_w('#n', size)
            out.append(pills_svg(x + w, top, ['#n'], size, h))
        x += w + 10
        out.append(t(x, y, text, size))
        x += measure(text, size) + gap
    return x
