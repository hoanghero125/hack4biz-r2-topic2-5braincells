# Testing

The full testing detail: what the suites cover, the four demonstration situations and the edge case, the two merchant views, the agent's evaluation and the edge cases the tests cover. The short version is in the [README](../README.md#testing).

## Test counts

Run the commands under [Checks](running.md#checks).
Results on 23 December 2026, with the organisers' data: back end 9,692 passed and 10 skipped; front end 1,312 passed; browser layout suite 675 passed.
Most skipped tests need the organisers' data, and each skips with a notice; the 10 that still skip with the data are the tests of the model client, which need the optional `ai` extra (the `anthropic` package) and run after `uv sync --extra ai` in `backend`.

## What the suites cover

| Suite | Covers |
|---|---|
| `backend/tests/core/` | Calendar and cut-off edges, whole-VND arithmetic, rule parameters, the data loader, the forecast, matching, every cause and its sizing, bank lines, the payout window, the clean-shape rule for matched orders, the action policy, the Channel analysis measures and the overview figures, the channel recommendation rules (`test_ac_recommend*.py`), the VPBank reference loader and blocks (`test_ac_vpbank.py`), the mini data set, the command line (with `mra figures`, `mra prompt-document` and the drift of `docs/generated/`) and the repository's own rules |
| `backend/tests/workflow/` | The workflow store: proposals and their states, two different named approvers, determinations, consent, merchant scoping, the audit trail, its hash chain and its tamper checks |
| `backend/tests/api/` | Every route and its errors, response conventions, sign-in and the cookie, merchant isolation, no personal data in responses, the engine, the action policy and the store behind the routes (orders, findings, proposals, approvals, answers to findings, consent, the audit list and the export pack), the overview, measures and bank summary from the engine, the recommendation, the 501 answer of its regeneration, the investigation read from the store, `mra proposals create`, the four situations through the API, the rules behind the 409 answers, and the match between the committed OpenAPI file and the code |
| `frontend/src/`, `frontend/e2e/`, `frontend/e2e-smoke/`, `frontend/e2e-walk/` | Component and behaviour tests of the web app, layout and accessibility checks, the end-to-end smoke against the real API with the mirrors of the situations on the mini data set, and the walk of the situations over the organisers' data |

## The four demonstration situations and the edge case

The case fixes three orders and asks for a fourth of the team's choice.
Each entry gives the records that decide it, what the rule engine reports today, why that is right, and how to see it.
The orders are found by the general rules: no product code names them. The records and the arithmetic in full are in [`research/04-demo-situations.md`](research/04-demo-situations.md).

To see an entry, set `MRA_DATA_DIR` to the absolute path of the data package and run its named test, or read the order's line in the assessment file:

```bash
uv run --project backend pytest backend/tests/core/test_assess_data.py -k <test keyword>
mkdir -p out && uv run --project backend mra assess --out out/assess.csv
grep ORD-00047 out/assess.csv
```

On screen, each entry is walked from sign-in to the approval or the export by `npm --prefix frontend run test:walk`, with the agent's stored answers or, with no API key, on the rules alone (see [Front end](running.md#front-end)); [`design/ui-mockup.md`](design/ui-mockup.md), part 3, shows the same journeys on the mini data set.

### 1. Money at risk: ORD-00047, merchant MCH-018

Test keyword `assess_ac7_money_at_risk`.

- Records: a cash-on-delivery order placed on 2 September 2026, a holiday in the sandbox calendar, and delivered on 3 September. The carrier `JNT` collected VND 436,000 and the shipment's remittance is still `pending`; there is no payout line and no bank credit. The contract allows 7 business days and a carrier fee of 150 bps plus VND 11,000.
- Finding: `COD_NOT_REMITTED`, a loss of VND 418,460.
- Why it is right: the holiday moves the base day to Thursday 3 September, so the expected date is Monday 14 September 2026, the same date as the shipment's expected remittance. Grace ends on 15 September, before the cut-off of 2 December, so the money is 79 days past its expected date. The loss is the net after the carrier fee (411,000 + 25,000 − 17,540 = 418,460), not the full collection of 436,000.

### 2. Customer money: ORD-00373, merchant MCH-011

Test keyword `assess_ac7_customer_money`.

- Records: two successful `VNPAY` captures of VND 931,000, three minutes apart on 14 September 2026; one settlement dated 15 September paid both (VND 1,845,614 received); no refund; the books show one receipt. The contract is 88 bps with a payout the next business day.
- Finding: `DUPLICATE_CAPTURE`, an excess. The merchant holds VND 922,807 more than it is entitled to, so the exposure is −922,807.
- Why it is right: the contractual net of one sale is 916,000 + 15,000 − 8,193 = 922,807 (the fee is 931,000 × 88 bps, rounded to 8,193), and twice that arrived on the expected day. The customer was charged 931,000 and is owed that amount; a full refund costs the merchant the 8,193 fee on the second capture unless the provider returns it.

### 3. No loss, no chase: ORD-02186, merchant MCH-018

Test keyword `assess_ac7_no_loss_no_chase`.

- Records: a cash-on-delivery order placed on Saturday 21 November 2026 at 18:58 and delivered on 22 November. The carrier `GHTK` collected VND 134,000, the remittance is `pending`, and there is no payout. It has the same surface as the first situation.
- Finding: `IN_TRANSIT`, a delay with exposure 0: no loss and no action.
- Why it is right: the order was placed on a Saturday, so the base day is Monday 23 November and seven business days later is Wednesday 2 December 2026. Grace ends on 3 December and the cut-off date, 2 December, is not past it, so the order is inside its window. The net of VND 120,990 (119,000 + 15,000 − 13,010) is expected, not lost. Only the date rule separates this order from the first.

### 4. Books wrong, money right (the team's choice): ORD-02095, merchant MCH-030

Test keyword `assess_ac7_bookkeeping_stale_fee`.

- Records: a `MOMO` payment on the own-website channel of a household business. The payout fee is 150 bps of the amount, the contract rate in force since 15 October 2026; the books recorded the superseded rate of 110 bps.
- Finding: `STALE_FEE_SCHEDULE`, bookkeeping. Entitlement and money received are both VND 1,652,830, the exposure is 0, and the books differ from the money by VND 6,712 (a fee of 25,170 against 18,458 booked).
- Why it is right: the provider charged what the contract in force allows, so there is nothing to claim; the books used an old rate, so the correction is internal. The expected payout date is 18 November 2026.

### Edge case: two identifiers disagree, ORD-01482 and ORD-01483, merchant MCH-031

Test keyword `assess_ac7_the_pair`.

- Records: one `MOMO` payment of VND 1,918,000. The gateway's order reference and the payout line name ORD-01483; the merchant's own system links it to ORD-01482. Both orders are delivered, for the same amount.
- Finding: `ORDER_MAPPING_ERROR`: one finding spanning both orders, labelled `CONFLICTING_EVIDENCE` and always sent to a person. The exposure of VND 1,918,000 sits provisionally on ORD-01482, the order the merchant's system links, and ORD-01483 shows 0. The link follows the gateway reference.
- Why it is right: the bank received one payment and one delivered sale of VND 1,918,000 is unpaid, whichever reading is correct. The evidence contradicts itself, so a person decides, and nothing goes to either customer until they do.

### What the assessment file shows

The assessment file shows the code, the difference type, the entitlement, the money received, the exposure, the labels and the always-review flag of each order. It does not show the book difference of VND 6,712 or that the two orders of the pair share one finding; the tests above check both.

### The proposed action and the approval path

The proposed action and the approval path for each situation are the design in section 8.4 of [`proposal/architecture.md`](proposal/architecture.md):

- money at risk: a claim to the carrier with one approver;
- customer money: a refund and a book entry with two;
- no loss, no chase: no action;
- books wrong, money right: an internal book correction with two;
- the edge case: a determination by a person first, then a link and book correction with two.

The rule engine's action policy decides them and its tests check them (`backend/tests/core/test_ac_policy_data.py`, which needs the data package); the API serves them in engine mode, and `backend/tests/api/test_ac_proposals_situations.py` checks each situation through the API, on the mini data set and on the data package.

- On a mis-linked pair nothing is stored before a person answers and the finding reads `AWAITING_DETERMINATION` (`test_ac_proposals_command.py`, `test_ac_routes_findings.py`).
- A link answer stores the determination and creates the proposal in one transaction (`test_ac_proposals_determinations.py`, `backend/tests/workflow/test_ac_determine_and_propose.py`).
- A held proposal that is not a pair answers `409 DETERMINATION_REQUIRED` to an approval (`test_ac_proposals_approvals.py`).
- A two-approval proposal needs two different named people (`backend/tests/workflow/test_ac_determinations.py`, `test_ac_approvals.py`).

## The two merchant views

The case asks for the merchant view and the channel recommendation, with the VPBank alternative, for MCH-018 and MCH-011.
The merchant view is built: the Overview and the Measures and Advice tabs of Channel analysis show it, on `GET …/overview`, `GET …/measures` and `GET …/recommendation`, which answer from the engine, and `docs/generated/figures.md` holds both merchants' measures by channel and by provider.

- MCH-018: 45 orders matched, 6 not yet due, 8 needing action (VND 1,853,890 owed); money matched 46 of 53 due orders (86.79%).
- MCH-011: owed VND 1,838,585 and overpayments to refund VND 1,720,047, never netted.

The tests are `backend/tests/core/test_ac_measures_data.py` and `backend/tests/api/test_ac_routes_measures.py` (the figures of the package need it).

The channel recommendation is built from the rules only (`backend/tests/core/test_ac_recommend_data.py`, `backend/tests/api/test_ac_routes_recommendation.py`): `GET …/recommendation` answers from the engine, and returns sample data in sample mode. In `docs/generated/figures.md` (section 9):

- MCH-018's WEB channel is CHANGE_PROVIDER by `CHANGE_PROVIDER_COD_TO_PREPAID` and its POS channel is KEEP by `KEEP_NO_SUPPORTED_ALTERNATIVE`, with the merchant-level `ADD_SEPARATE_BUSINESS_ACCOUNT`;
- MCH-011's WEB is CHANGE_PROVIDER by the same COD rule, SHOPEE is KEEP (`KEEP_NO_SUPPORTED_ALTERNATIVE`) and TIKTOK is KEEP (`KEEP_SOUND`).

Recommended move for both websites: offer cash-on-delivery buyers VietQR, which each shop already accepts. MCH-018 has 2 website cash-on-delivery orders past due (VND 1,161,970), MCH-011 has 1 (VND 1,723,585). The closest VPBank service, MerchantQR (published fee 0.30% before VAT), costs more than VietQR, which is free under the current contract, so it is the better choice only if it pays within 1 business day; VPBank publishes no settlement time. MCH-018's store keeps its provider (closest VPBank services: MerchantQR 0.30%, POS and SoftPOS 0.70% on domestic debit cards). No VPBank service replaces marketplace escrow.

## The agent

The agent was run over the 367 exception orders of the organisers' data and the run is reported in `docs/generated/agent-eval.md` (see [Evaluate the agent](running.md#evaluate-the-agent)). Seven of its cases are told one by one in [`agent-cases.md`](generated/agent-cases.md): the four situations, the payment linked to two orders, an order where both answers were refused and one where only the wording was.

Measured as agreement of the answer's primary cause with the rule engine, not as accuracy:

- the routine tier's first answer agrees on 335 of 367 cases (91.3%, 95% interval 88.0% to 93.8%), or 93.06% of the 360 valid answers;
- the latest answer, after at most one run on the upper tier when the routine run ends in a refusal, or its answer does not fit the schema, is rejected, agrees only in part, disagrees or gives no opinion, agrees on 367 of 367.

The agent's own answer is shown on 333 of 367 cases (90.74%); the other 34 are shown from the rules. A control test was run on 220 orders waiting for a payout that is not due and 100 clean orders that look like an exception, 320 in all: the agent proposed chasing money on none ([`agent-controls.md`](generated/agent-controls.md)). Repeated runs: 60 exceptions, three of each of the 20 causes, were each asked three times on the small model. 161 of the 180 answers were valid (the other 19 did not fit the schema), and 159 of the 161 named the rules' cause. In 2 cases the cause changed between turns; in 15 cases at least one turn gave no valid answer, which the product sends to the larger model. The same cause came back all three times in 43 of 60. The whole control test was 500 calls and cost USD 1.28. The comparison of models was not done.
The checker and the rules-only stand-in are tested without a model (`backend/tests/guard/`, `backend/tests/agent/`, `backend/tests/batch/`). With no API key, `mra agent rules-only` stores that stand-in for every exception; `backend/tests/batch/test_rules_only.py` checks that each case says so, that an answer of the agent is never replaced, and that the agent can still run afterwards.

## Edge cases covered by tests today

- Case file and controls: the evidence values match the source records; a refused AI answer is listed without its text; a letter cites the approved amount; a reversal step is recorded done once, and a correction of the books needs a second person when one approval was enough (`backend/tests/api/test_evidence_trail.py`, `test_ac_investigations_read.py`, `test_proposal_letter.py`; `backend/tests/core/test_letter.py`; `backend/tests/workflow/test_control_gaps.py`).
- The arithmetic on screen: the parts of the amount due add up to it on every order, each fee equals the rate, base and fixed part of its contract row, and what the books miss equals the payout line less the ledger (`backend/tests/api/test_working_shown.py`).
- Wrong AI answers on the demonstration orders: a claim on the provider for a fee that is right (ORD-02095), a digit outside a reference and another merchant's record (ORD-00047), a claim or a loss sentence on money still on its way (ORD-02186), each stopped by its rule (`backend/tests/guard/test_check_named_orders.py`).
- The letter of a proposal: the AI's text is used only when it cites the proposal's amount, and in a letter to the customer no other amount but what the customer paid; it stays as it stood when it was first approved, whatever the AI answers later; it cannot be printed or copied before the approval; an amount on an assumed card rail keeps its label on paper (`backend/tests/api/test_proposal_letter.py`, `frontend/src/acceptance/proposalLetter.test.tsx`).
- Calendar: the 2 September holiday, weekends, a start exactly at the cut-off hour and one second before, cut-off hours 15 and 24, an SLA of 0 and 7 days, the last overdue day and the first day inside grace (`backend/tests/core/test_ac_calendar.py`).
- Payout window: an order paid in full inside its window is matched; money received above what is owed is an excess at once; a short payout inside the window is in transit for the part still due, and outside it is a loss (`backend/tests/core/test_ac_causes_window.py`).
- Matched means clean: an order is matched only with one of three clean shapes, and a situation the catalogue does not name goes to a person (`backend/tests/core/test_clean_shape.py`, `test_ac_causes_matrix.py`).
- Approvals and the audit trail: the same person cannot give both approvals; a repeated approval is refused; the audit trail refuses update and delete and, against a recorded head, detects a cut or rewritten trail (`backend/tests/workflow/test_ac_approvals.py`, `test_ac_audit.py`, `test_ac_anchor.py`).
