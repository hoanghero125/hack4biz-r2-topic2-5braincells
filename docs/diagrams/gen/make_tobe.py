"""Writes docs/diagrams/to-be-flow.html (the full To-Be, its slide cut and the BRD overview). Usage: python3 make_tobe.py [out.html]"""
import os
import sys
from page import page, svg, GENERATED
import tobe_full, tobe_small

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'to-be-flow.html')
body, H = tobe_full.build('tb')
full = svg('to-be-flow', 'tb', H,
           'To-Be: where the AI acts and where people approve',
           'The merchant\u2019s reconciliation with REVIA, numbered as the 13 steps of BRD \u00a73.2, in two bands of lanes for a person, code (rule engine, checker and workflow) and the AI. '
           'Band one: 1 the data is loaded with no personal field; 2 the rule engine computes each order\u2019s expected amount and payout date; 3 it matches both ways, and a person confirms the order suggested for a credit that has none; '
           '4 money not yet due is listed by holder with no action, and becomes an exception when grace ends; 5 the rule engine gives each exception a root cause and exposure; '
           '6 the AI investigates without the rule engine\u2019s answer and a checker rejects unsafe output; 7 a named person decides where evidence conflicts. '
           'Band two: 8 the rule engine sets the action, owner, amount and number of approvals, customer money first; 9 the explanation the AI wrote in its answer of step 6, checked there, goes with the proposal; '
           '10 the approver approves, or returns the proposal with a reason, which sends it back to drafting; two different named people above VND 1,000,000 or for any book change; '
           '11 the approved pack is exported, REVIA sends nothing, and the person acts outside REVIA and marks it sent; 12 each case is followed to close, on a matching bank credit, an approver\u2019s written reason, or an approver\u2019s close once the four legs are settled; '
           '13 the period revenue view rebuilds revenue from the money received. Every check, determination, approval, return, export, mark and close writes an event to the audit trail.',
           body, pdf='REVIA-business-flow-to-be')
sb, sH = tobe_small.slide('tbs')
sl = svg('to-be-flow-slide', 'tbs', sH, 'To-Be: where the AI acts and where people approve (slide cut)',
         'Slide version of the To-Be flow in one row of lanes: code forecasts and matches both ways and a person confirms a suggested order; money not yet due is listed by holder with no action; '
         'the AI investigates each exception while the rule engine finds the cause and a checker guards the AI; a person decides where evidence conflicts; the rule engine sets the action, and the checked explanation by the AI goes with it; '
         'a person approves or returns it with a reason and the workflow checks the approvals; the pack is exported and a person marks it sent; each case is followed and closes on a bank credit, four settled legs closed by an approver, or an approver\u2019s reason; the period revenue view follows.',
         sb, arrow=12)
ob, oH = tobe_small.overview('tbo')
ov = svg('to-be-overview-brd', 'tbo', oH, 'To-Be overview for the BRD',
         'Compact To-Be flow of the reconciliation process for half an A4 page, numbered as BRD \u00a73.2 steps 1 to 13: data in, matching both ways with a person confirming suggested orders, money not yet due, root cause, '
         'the AI investigation guarded by the checker and a person deciding conflicts; then the rule engine setting the action, the explanation by the AI beside it, approval or return by named people, export and marking it sent, '
         'following each case to close and the period revenue view.',
         ob, W=1200)
open(OUT, 'w').write(page('To-Be business flow', GENERATED.format('make_tobe.py'), [full, sl, ov]))
print('slide', sH, 'overview', oH)
print('H', H)
