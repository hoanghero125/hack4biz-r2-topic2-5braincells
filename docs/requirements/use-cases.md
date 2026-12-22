# Use cases and user stories, version 1.4

| Item | Detail |
|---|---|
| Version | 1.4 |
| Date | 23 December 2026 |
| Case deliverable | No. 4, "Use Cases and User Stories: key interactions with acceptance criteria, including at least one 'no action, wait' case" (Case §8) |
| Companion document | [Requirements traceability matrix](rtm.md), which traces each requirement of the case to its stories, screens and tests |
| State checked against | The product as submitted; the closing table gives the state of each story |

## Conventions

**Actors.** Only the roles of BRD §2.1. The merchant accountant is the bookkeeper of BRD §2.1, and the designated second approver is its named second approver.

| Actor | May |
|---|---|
| Merchant owner | See all of the merchant's data, approve, return with a reason, export, record determinations, grant and withdraw consent |
| Merchant accountant | See all of the merchant's data, approve, return with a reason, export, record determinations. The primary user |
| Designated second approver | See proposals; approve, return with a reason, export (as the workflow store allows and BRD §2.1 states). Seeded for household businesses |
| Bank staff | See consenting merchants' summaries and recommendations; no approval rights over a merchant's actions |
| Agent | A system actor: creates investigations and drafts; has no route to approve, export or change anything |

Sign-in is simulated: the user picks a seeded demo user (BRD §2.1). With the data package loaded, each merchant has two users: an owner, plus an accountant for a company or a designated second approver for a household business. The bank staff user is seeded for the bank.

**Names.** States, error codes and labels are written as the product writes them, with the plain meaning in brackets where it helps: proposal states `PROPOSED`, `AWAITING_SECOND`, `APPROVED`, `REJECTED` (returned), `NEEDS_DETERMINATION`, `DEFERRED`, `SUPERSEDED`, `EXPORTED`, `SENT`, `CLOSED`; difference types `DELAY`, `LOSS`, `EXCESS`, `BOOKKEEPING`, `NONE` (matched), `NOT_ASSESSED`; determination answers `ACCEPT_GATEWAY_LINK` (the gateway reference holds), `ACCEPT_OMS_LINK` (the merchant system's link holds), `ACCEPT_RULES` (the rule engine's finding holds), `DEFER` (cannot tell); error codes as in architecture §8.1. A refusal by the workflow store maps to the API as its code says: `INVALID_STATE` to `409`, `VALIDATION_ERROR` to `422`, `ROLE_NOT_ALLOWED` to `403`. Screens are numbered as in BRD §4.1 and named as the product names them: 1 Sign in, 2 Overview, 3 Orders, 4 Case file (tabs Summary, Evidence, AI analysis, Proposal and History), 5 To do and Proposals (page title "Proposals and approvals"), 6 Receivables, 7 Untied credits, 8 Period revenue, 9 Measures, 10 Advice and 11 Sharing with the bank (the three tabs of Channel analysis), 12 Businesses and Business summary (bank staff). A criterion checked on a screen quotes the words of the screen in English, with the code in brackets where it has one. `…` in a route stands for `/api/merchants/{merchantId}`.

**Figures.** Figures for the demonstration orders come from [`docs/research/04-demo-situations.md`](../research/04-demo-situations.md), the tests of the rule engine, [`docs/generated/figures.md`](../generated/figures.md), and `mra assess` run on the organisers' data. Money is in whole VND. Dates on screen are shown as `dd/MM/yyyy`; this document writes them in full. The reference cut-off is the end of 2 December 2026. Where the organisers' data holds no example, a criterion uses the mini data set, a small test package in [`backend/tests/fixtures/mini`](../../backend/tests/fixtures/mini); its order ids have four digits.

**Acceptance criteria.** Each criterion is written as given (the state), when (the action that triggers the check), then (what must be observed). A criterion that names a route can be run against the API; one that names a screen is checked on that screen; one that names a command is run from the repository root.

**State today.** "Built" means the behaviour exists in the submitted version (tag `r2-submission`) and a named test checks it. "In part" names the part not built. The closing table gives the state of every story, and the matrix gives the evidence; tests that need the data package are marked there.

## Use cases at a glance

Each line is the union of the references of the use case's stories (closing table).

| Use case | Actor | BRD | Rows of the matrix |
|---|---|---|---|
| UC-01 See whether the money has arrived | Merchant accountant; merchant owner | BR-01, BR-06, BR-07, BR-09, BR-11, BR-18, BR-28, BR-29 | RTM-01, RTM-06, RTM-07, RTM-09, RTM-11, RTM-18, RTM-31, RTM-32 |
| UC-02 Investigate an exception | Merchant accountant | BR-09, BR-12, BR-13, BR-15, BR-17, BR-28, BR-32, BR-35 | RTM-09, RTM-12, RTM-15, RTM-17, RTM-31, RTM-33, RTM-36, RTM-38, RTM-C4 |
| UC-03 Decide a case with conflicting evidence | Merchant owner or merchant accountant | BR-25, BR-35, BR-36 | RTM-28, RTM-39, RTM-C4 |
| UC-04 Approve an action with one person | Merchant accountant (or another approver) | BR-14, BR-16, BR-23, BR-24, BR-25 | RTM-14, RTM-16, RTM-26, RTM-27, RTM-28, RTM-33 |
| UC-05 Approve an action with two different people | Two approvers of the merchant | BR-17, BR-18, BR-25, BR-38 | RTM-17, RTM-18, RTM-28, RTM-34, RTM-36 |
| UC-06 Return a proposal with a reason | Any approver of the merchant | BR-24, BR-26 | RTM-27, RTM-29 |
| UC-07 No action, wait | Merchant accountant | BR-03, BR-11, BR-14, BR-33, BR-35 | RTM-03, RTM-11, RTM-14, RTM-35, RTM-44, RTM-C1 |
| UC-08 Export an approved action | Any approver of the merchant | BR-17, BR-23, BR-24, BR-26 | RTM-17, RTM-26, RTM-29 |
| UC-09 View the channel recommendation and the VPBank alternative | Merchant owner; merchant accountant | BR-19, BR-20, BR-21, BR-22, BR-31 | RTM-19 to RTM-23, RTM-25, RTM-37 |
| UC-10 Record and withdraw consent; the bank view | Merchant owner; bank staff | BR-27 | RTM-30 |
| UC-11 Work without the model (rules-only mode) | Every user | BR-37 | RTM-61, RTM-C4, RTM-C7 |
| UC-12 Read the period's revenue from the money received | Merchant accountant; merchant owner | BR-08, BR-48 | RTM-63 |
| UC-13 Follow a case until it closes | Merchant accountant; the merchant's approvers | BR-49 | RTM-64 |

---

## UC-01 See whether the money has arrived

**Goal.** The accountant knows, for every order, what should have arrived, by when, and whether it has; the owner sees what was earned against what was received and what needs action.

**Actor.** Merchant accountant (primary); merchant owner.

**Trigger.** The user signs in, or opens screen 2 Overview or screen 3 Orders.

**Preconditions.** The user is signed in as a user of the merchant. The data package is loaded and checked against its manifest.

**Main flow.**

1. The user picks a demo user on screen 1 Sign in.
2. Screen 2 Overview shows what is due under the contract, what was received, the shortfall and the excess received, and the orders in three piles: reconciled; not yet due, which is not a loss; needs action. The link "See items to resolve" opens the To do list on screen 5: cases awaiting a decision first, then the proposals, customer money first.
3. The user opens screen 3 Orders: every order with its amount due under the contract, its expected payout date and its status.
4. The user selects an order. A panel shows the fee breakdown and the reasons behind the amount and the date: the contract row, the time the clock started, whether the day was moved past the cut-off hour or a non-business day, the SLA and the end of grace.

**Alternate flows.**

- A1. An order has no successful capture and no carrier-confirmed COD collection: it has no contractual net and no expected date, and the screen says why (Appendix A, rule B-12).
- A2. An order that no row of the entitlement table covers (for example a cash order with no drawer count) is shown as "Not assessed yet", never as matched; an order with no catalogue cause and none of the three clean shapes is "cause pending" and goes to a person (architecture §3.6). On the organisers' data the rule engine finds no order of either kind (`mra assess`: `Not assessed 0 orders`, `Cause pending 0 orders`).
- A3. An order's amount that rests on the assumed card rail carries its label on the orders list, on the Summary tab of its case file and beside the amount of its proposal (rule R-05).

**Exception flows.**

- E1. The session is lost: any call answers `401 NOT_SIGNED_IN` and the user is sent back to the chooser.
- E2. A user of one merchant asks for another merchant's routes: `403 FORBIDDEN_MERCHANT`. Through the user's own path, an order of another merchant is `404 NOT_FOUND`.

**What the product never does.** It never shows another merchant's data, a buyer's name, phone number or address, or a free-text field of the data package. It never nets money owed to the merchant against money held for customers. It never shows a waiting order as a loss or an unassessed order as matched.

### Stories

**US-01.** As a merchant accountant, I want each order's contractual net and expected payout date with the reasons behind them, so that I know what should arrive and when without working it out by hand.

- AC-1. Given the data package is loaded and I am signed in as the accountant of MCH-018, when I select ORD-00047 on screen 3, then the panel shows the contractual net VND 418,460, the expected payout date 14 September 2026, the contract row CTR-0211, the clock started on 2 September 2026 at 11:05, the base day moved to 3 September because 2 September is the sandbox holiday, the SLA of 7 business days and grace ending on 15 September 2026.
- AC-2. Given the same user, when I select ORD-02186, then the panel shows the contractual net VND 120,990, the contract row CTR-0210, the clock started on Saturday 21 November 2026 at 18:58, the base day moved to Monday 23 November for two reasons (the time is past the contract's 17:00 cut-off hour, and the day is not a business day), the expected payout date 2 December 2026, grace ending on 3 December 2026, and the status "Not yet due · until 03/12".
- AC-3. Given I am signed in as the accountant of MCH-011, when I call `GET /api/merchants/MCH-011/orders/ORD-00373`, then `contractualNetVnd` is 922807 and `expectedPayoutDate` is `2026-09-15`; given I am the owner of MCH-030, when I call the same route for ORD-02095, then they are 1652830 and `2026-11-18`.

**US-02.** As a merchant accountant, I want an order that has no money due yet to say why, so that a blank is never mistaken for zero.

- AC-1. Given the data package is loaded, when every merchant's orders are listed through `GET …/orders`, then exactly 82 orders have no contractual net and no expected date, and each of them carries a blank reason.
- AC-2. Given such an order, when I open screen 3, then the reason stands in the place of its expected payout date, and "Due under the contract" shows the amount due of its case file.

**US-03.** As a merchant accountant, I want an order the rules have not assessed to say so, so that I never take it as matched.

- AC-1. Given the API returns an order whose `isException` is null (an order that no row of the entitlement table covers: `NOT_ASSESSED`), when I open screen 3, then its status reads "Not assessed yet" and never "Matched".
- AC-2. Given no order of the merchant is assessed, when I turn on the "exceptions only" filter, then the screen shows its normal empty state, not an error.

**US-04.** As a merchant accountant, I want an amount that rests on an assumed card rail to carry its label, so that I know which figures are assumptions.

- AC-1. Given the data package is loaded and I am signed in as the owner of MCH-028, when I open ORD-00223 on screen 3 (contractual net VND 280,966, one of the four orders with an assumed card rail), then the label "Assumed" (`ASSUMED_CARD_RAIL`) is shown next to the net in the table row.
- AC-2. Given the same order, when I select it, then the label "Assumed" is shown in the panel both next to the net and in the fee breakdown.

**US-05.** As a merchant owner, I want one screen that says what I earned, what I received and what needs action, so that I can see at a glance whether the money has come in.

- AC-1. Given I am signed in as the owner of MCH-018 and the cut-off is 2 December 2026, when I open screen 2, then it shows the amount earned, VND 13,801,399, and the amount received, VND 10,435,640 (`docs/generated/figures.md`, table 7), and three piles: 45 orders reconciled, 6 not yet due and not a loss, and 8 that need action. The counts are the rows of MCH-018 in the file that `mra assess --out <file>` writes, not its printed summary, grouped by this reading, the one screen 2 shows as "Reconciled", "Not yet due" and "Needs action": reconciled is `NONE`; not yet due is `DELAY`; needs action is `LOSS`, `EXCESS` and `BOOKKEEPING` (for MCH-018, 7 `LOSS` and 1 `BOOKKEEPING`).
- AC-2. Given the same screen, when I look at the piles, then ORD-02186 (VND 120,990) is in "Not yet due" and ORD-00047 (VND 418,460) is in "Needs action", under "Shortfall", which totals VND 1,853,890 for MCH-018.
- AC-3. Given I am signed in as the owner of MCH-011, when I follow "See items to resolve" on screen 2, then the To do list starts with the two customer-money cases, ORD-00373 (VND 922,807 held) before ORD-00700 (VND 797,240 held: an order cancelled and not refunded, for which the customer paid VND 923,000; see US-06), larger amount first (rule R-26).

**US-06.** As a merchant owner, I want money owed to me and money I hold for customers shown apart, so that customer money is never hidden inside my own.

- AC-1. Given I am signed in as the owner of MCH-011, when I open screen 2, then "Excess received" shows VND 1,720,047 (ORD-00373, VND 922,807, and ORD-00700, VND 797,240) and "Shortfall" shows VND 1,838,585, and neither is subtracted from the other. The refund proposed for ORD-00373 is VND 931,000; the VND 8,193 difference is the second capture's fee (US-22). ORD-00700 was cancelled and not refunded: the customer paid VND 923,000, and the merchant received VND 797,240 after VND 125,760 of deductions on the payout (commission VND 92,300, payment fee VND 18,460, shipping paid by the merchant VND 15,000).
- AC-2. Given the whole data package, when `mra assess` runs, then it prints the labelled parts of the exposure apart (`ASSUMED_CARD_RAIL: 4 orders, exposure 85,128`, `PROJECTION: 16 orders, exposure 10,560,034`, `CONFLICTING_EVIDENCE: 16 orders, exposure 7,419,000`, `REPORTING_CONVENTION: 15 orders, exposure 1,022,000`); and when a merchant's screen 2 shows a total with such a part, then the part carries its label (values per merchant: `docs/generated/figures.md`, table 5).

**US-07.** As a merchant owner, I want my data seen only by my own users, so that another merchant never sees my orders.

- AC-1. Given I am signed in as a user of MCH-018, when I call `GET /api/merchants/MCH-011/orders`, then the answer is `403 FORBIDDEN_MERCHANT`.
- AC-2. Given the same user, when I call `GET /api/merchants/MCH-018/orders/ORD-00373`, then the answer is `404 NOT_FOUND`.
- AC-3. Given the same user, when I call any route of my merchant, then no response contains a buyer's name, phone number or address.

---

## UC-02 Investigate an exception

**Goal.** The accountant understands one exception: what happened, how much is at stake, which records prove it, what remains uncertain, and what the agent's independent reading says beside the rule engine's.

**Actor.** Merchant accountant. The agent has already investigated the exception in the batch run, without being told the rule engine's answer (decisions D-17, D-36).

**Trigger.** The accountant opens a case from screen 3 or screen 5.

**Preconditions.** The rule engine has assessed the order. The batch run has stored an investigation, or the product runs in rules-only mode (UC-11).

**Main flow.**

1. The accountant selects the order's id, and screen 4, the Case file, opens on the Summary tab: the plain finding, the difference type, the cause, the amount with its labels, and the agreement of the AI.
2. The Summary tab also shows how the amount due is worked out, part by part with the rate and the base of each fee, the date steps ("Timeline") and, where the books are short, what was taken beside what was booked.
3. The Evidence tab lists the order, payment, payout line, payout, bank line and book records, each with its source id.
4. The AI analysis tab shows the agent's stored investigation: its explanation, the hypotheses with evidence for and against, and each check by the rules with its outcome.
5. The Proposal tab shows the parts of the action, the owning team, the planned journal lines, the reference dates and the rules' summary, and above them, when the action is addressed to someone outside the business, the letter the approver reads; the decision panel beside every tab shows the amount, the rule and the approvals given of those required (UC-04, UC-05).
6. The History tab shows the audit trail of the finding.

**Alternate flows.**

- A1. The agent agrees with the rule engine: the Summary tab reads "Reaches the same conclusion as the rules" (architecture §4.6).
- A2. The agent's first answer names another cause, names one of the rule engine's secondary findings as primary, or gives no conclusion: the case is run once more on the upper tier. If the second answer agrees, it is shown as in A1.
- A3. The last answer still does not agree: the rules-only draft is shown in its place, and the AI analysis tab says so: "The AI answer reached a different conclusion from the rules and is not shown." or "The AI gave no conclusion." The tab lists every run with its result. A disagreement does not send the case to a person; only the rules' plan does (UC-03).
- A4. No investigation is stored for the case: the AI analysis tab says "There is no AI analysis for this order yet. The current conclusion is determined by the reconciliation rules." An order with no difference says "This order matches with no difference, so it needs no AI analysis.", and one not yet due says "This amount is not yet due, so it needs no AI analysis." (UC-11).

**Exception flows.**

- E1. The checker rejects the agent's first answer: the case is run once more on the upper tier. If the last answer does not pass the checks either, the rule engine's finding stands, a rules-only draft replaces the agent's text, and the screen names the check that failed (rule R-34; architecture §4.7).

**What the product never does.** The agent never computes or changes a figure: every amount on the case comes from the rule engine. The screen never starts a new investigation; it reads the stored one (decision D-38). No buyer data and no record of another merchant appears.

### Stories

**US-08.** As a merchant accountant, I want the case to open on one plain finding with its amount and cause, so that I know at once what happened and what is at stake.

- AC-1. Given the data package is loaded and I am the accountant of MCH-018, when I open ORD-00047 on screen 4, then the Summary tab shows the cause "COD collected but not remitted" (`COD_NOT_REMITTED`), the kind of difference "Shortfall" (`LOSS`), the amount VND 418,460 and the owning team "Carrier operations".
- AC-2. Given the same case, when I read the Summary tab, then the amount is described as the net after the carrier fee of VND 17,540, not the COD amount of VND 436,000.

**US-09.** As a merchant accountant, I want to see how the amount owed and the date were worked out, so that I can check the arithmetic myself.

- AC-1. Given ORD-00047 is open on screen 4, when I read "How the amount due is worked out" on the Summary tab, then it shows the selling price of VND 411,000, the shipping of VND 25,000 the customer paid, the carrier fee of VND 17,540 as 1.5% (150 bps) × 436,000 + 11,000, and the net as their sum, 411,000 + 25,000 − 17,540 = VND 418,460.
- AC-2. Given the same tab, when I read the date steps ("Timeline"), then they say: ordered on 2 September 2026, the sandbox holiday, so the base day is Thursday 3 September; seven business days later is Monday 14 September 2026; grace ends on 15 September; the cut-off of 2 December is later, so the order is overdue.

**US-10.** As a merchant accountant, I want every record behind the finding listed with its id, so that I can attach the evidence to a claim.

- AC-1. Given ORD-00047 is open on screen 4, when I open the Evidence tab, then it lists payment PAY-000045 ("Collected by the carrier", VND 436,000), shipment SHP-000003 ("Collected cash not remitted", VND 436,000), the books row with an open receivable of VND 418,460, and contract CTR-0211 ("In force"), each with its source id.
- AC-2. Given the same tab, when I look for money received, then it lists no payout line and no bank line, and its last row states that there is no credit on the bank statement, with the VND 418,460 due on 14 September 2026.
- AC-3. Given the same tab, when I read any record on it, then no buyer name, phone number or address is shown.

**US-11.** As a merchant accountant, I want the agent's investigation shown beside the rule engine's finding, so that I can see whether two independent readings agree.

- AC-1. Given ORD-02095 at MCH-030 has a stored investigation, when I open the AI analysis tab, then it shows the supported hypothesis, that the books use the superseded rate, with its evidence for, the rejected ones, among them that the provider overcharged, with their evidence against when I open them, and the checks passed or failed.
- AC-2. Given the same case, when I open the Summary tab, then it shows the provider's fee of VND 25,170 (150 bps, the contract rate in force since 15 October 2026), the fee in the books of VND 18,458 (the superseded 110 bps rate) and the open difference of VND 6,712.
- AC-3. Given the agent's primary cause for ORD-02095 is `STALE_FEE_SCHEDULE`, when I open the Summary tab, then the AI conclusion reads "Reaches the same conclusion as the rules", beside the cause "Books use an old fee schedule" (`STALE_FEE_SCHEDULE`), the kind of difference "Ledger mismatch" (`BOOKKEEPING`) and a difference of 0.

**US-12.** As a merchant accountant, I want a wrong or harmful agent output stopped before I see it, so that I never act on it.

- AC-1. Given the agent's last answer for ORD-02095 proposes a `CLAIM` to the provider, when the checker runs, then it rejects the answer under rule C5, the cause stays `STALE_FEE_SCHEDULE`, the agent's text is replaced by a draft labelled "Rules only", and the AI analysis tab says that the answer did not pass the check on "the action and recipient" (C5).
- AC-2. Given an agent output for ORD-00047 that contains a digit outside its record references, when the checker runs, then it rejects the output under rule C3 with the same result.
- AC-3. Given an agent output for ORD-00047 that cites a fact of its case built from a record of MCH-011, when the checker runs, then it rejects the output under rule C9 and the rejection is logged; a record that is not in the case at all is rejected under rule C2.

---

## UC-03 Decide a case with conflicting evidence

**Goal.** A named person decides a case the product must not decide alone, and nobody is contacted on a guess.

**Actor.** Merchant owner or merchant accountant (the roles that may record a determination).

**Trigger.** A finding awaits a determination: a mis-linked payment (always), or an order sent to a person whose plan the answer does not change (such as an order whose cause is pending). A difference between the agent's reading and the rule engine's is not a trigger: only the rules' plan sends a finding to a person.

**Preconditions.** The finding reads `AWAITING_DETERMINATION`. For a mis-linked pair nothing is stored before a person answers: there is no proposal yet.

**Main flow** (the edge case, ORD-01482 and ORD-01483 at MCH-031):

1. The user opens the case; the Summary tab of screen 4 shows the pair view.
2. The pair view shows the two orders side by side, each with its channel, provider, amount due, amount received and difference. Both are delivered, for the same amount, and one MoMo payment of VND 1,918,000 (PAY-001484) is tied to both: the merchant's system links it to ORD-01482; the gateway's order reference and the payout line name ORD-01483. The AI analysis tab shows the two hypotheses with the records for and against each.
3. The pair view states the conclusion that holds under both: the bank received one payment, and one delivered sale of VND 1,918,000 is unpaid.
4. The user records a determination, `ACCEPT_GATEWAY_LINK` (the gateway reference holds) or `ACCEPT_OMS_LINK` (the merchant system's link holds), with a note.
5. The product stores the determination and then, in the same transaction, the system's proposal (a link correction and a book correction). The proposal is `PROPOSED` and follows UC-05: two approvers, because the books change.

**Alternate flows.**

- A1. The user cannot tell: the user records `DEFER` (cannot tell); the determination is stored, no proposal is created and the finding still awaits a decision. The case stays in the To do list, marked as deferred, and the user can record another answer later; step 5 then follows.
- A2. A held proposal (a plan the rules send to a person that the answer does not change, with no component addressed to a customer): the user records `ACCEPT_RULES` (the rule engine's finding holds) or `DEFER`. A difference between the agent's reading and the rule engine's does not hold a proposal (UC-02 A3), and the agent's reading cannot become the basis of an action.

**Exception flows.**

- E1. A designated second approver tries to record a determination: `403 ROLE_NOT_ALLOWED` (decision D-27), and the refusal is written to the audit trail as `ACCESS_DENIED` (architecture §5.3).
- E2. Someone tries to approve a proposal held for a determination (a plan sent to a person that the answer does not change and that has no component addressed to a customer, such as an order whose cause is pending): `409 DETERMINATION_REQUIRED`. A pair, and a plan with a component addressed to a customer, has no proposal to approve before the answer.
- E3. A second determination on the same finding is refused with `409 INVALID_STATE`, and the first stands, unless the first is `DEFER` and the second is another answer (A1).

**What the product never does.** It never contacts or proposes to contact either customer before a determination: no `COLLECT_FROM_CUSTOMER` component, no customer recipient (rule R-08; checker rule C6). It never decides by itself which order is unpaid.

### Stories

**US-13.** As a merchant accountant, I want both readings of a mis-linked payment shown with their evidence and the conclusion that holds either way, so that I can decide on facts.

- AC-1. Given the data package is loaded, when the rule engine assesses MCH-031, then ORD-01482 and ORD-01483 carry one finding `ORDER_MAPPING_ERROR` spanning both orders, labelled `CONFLICTING_EVIDENCE`, with "always review" set, and the exposure of VND 1,918,000 placed provisionally on ORD-01482.
- AC-2. Given that finding, when I open the case on screen 4, then the Summary tab shows the two orders side by side and the sentence that one of the two delivered orders is still unpaid, VND 1,918,000, whichever link is right, and the AI analysis tab shows both hypotheses with the records for and against each (PAY-001484, the sales system's link and the gateway's order reference).

**US-14.** As a merchant owner, I want no customer contacted before someone has decided which order is unpaid, so that we never chase a customer who has already paid.

- AC-1. Given the pair has no determination, when a proposal with a component addressed to a customer is created for it, then the workflow store refuses it with `DETERMINATION_REQUIRED` and nothing is stored.
- AC-2. Given a subject with no determination, when a proposal with only internal components is given to the workflow store, then the store keeps it in `NEEDS_DETERMINATION`. The product creates no proposal for the pair before an answer (US-16 AC-1).
- AC-3. Given an agent output for the pair that contains `COLLECT_FROM_CUSTOMER` or a customer recipient, when the checker runs, then it rejects the output under rule C6.

**US-15.** As a merchant owner, I want only the owner or the accountant to record a determination, so that the decision sits with people who know the books.

- AC-1. Given the pair awaits a determination, when the accountant of MCH-031 records `ACCEPT_GATEWAY_LINK` with a note, then the determination is stored with the user, the time and the note, and one `DETERMINATION_RECORDED` event is written.
- AC-2. Given the finding of ORD-00408 at MCH-007 awaits a determination, when its designated second approver tries to record one, then the answer is `403 ROLE_NOT_ALLOWED`, nothing changes, and one `ACCESS_DENIED` event is written.
- AC-3. Given the bank staff user, when it calls `POST /api/merchants/MCH-031/findings/{findingId}/determinations`, then the answer is `403 FORBIDDEN_MERCHANT`.

**US-16.** As a merchant accountant, I want the proposal to move only once a determination is recorded, so that nothing is approved on an open question.

- AC-1. Given the pair awaits a determination, when I read the merchant's proposals and the pair's finding, then no proposal exists for the pair and the finding reads `AWAITING_DETERMINATION`. A proposal held for a determination that is not a pair (an order whose cause is pending, with no component addressed to a customer) answers an approval with `409 DETERMINATION_REQUIRED` and nothing changes.
- AC-2. Given the pair awaits a determination, when `ACCEPT_GATEWAY_LINK` or `ACCEPT_OMS_LINK` is recorded, then the system's proposal is created in the same request, `PROPOSED` with two approvals required, because the link and book correction changes the books.
- AC-3. Given the pair awaits a determination, when `DEFER` is recorded instead, then the determination is stored, no proposal is created and the finding still reads `AWAITING_DETERMINATION`, marked `deferred`; another answer can still be recorded, and AC-2 then holds.
- AC-4. Given a determination other than `DEFER` is already recorded on the pair, when a second one is recorded on the same finding, then it is refused with `409 INVALID_STATE` and the first stands.

**US-17.** As a merchant accountant, I want a disagreement between the agent and the rule engine shown with both readings, so that I see where they differ.

- AC-1. Given an exception where the agent's primary cause differs from the rule engine's and from all its secondary findings (in the run of 17 December 2026, 16 routine first answers; no latest answer disagrees), when I open the case, then both readings are shown side by side with their evidence. This side-by-side view is not built in this version. What the product does instead: it runs the case once more on the upper tier, the AI analysis tab lists each run with its result and says when the last answer is not shown (UC-02 A3), and the proposal is the rules' own, held in `NEEDS_DETERMINATION` only if the rules' plan sends the finding to a person.
- AC-2. Given a held proposal, when I record `ACCEPT_RULES`, then the proposal moves to `PROPOSED` with the figures of the rule engine.
- AC-3. Given that case, when anyone tries to create an action from the agent's reading alone, then no proposal is created.

---

## UC-04 Approve an action with one person

**Goal.** A proportionate action of at most VND 1,000,000, with no change to the books, is approved by one named person.

**Actor.** Merchant accountant (the merchant owner or the designated second approver may also approve).

**Trigger.** A proposal is `PROPOSED` with one approval required.

**Preconditions.** The proposal was created by the action policy from the rule engine's finding, with its number of approvals computed by the rule engine (rule R-27).

**Main flow** (situation 1, ORD-00047 at MCH-018):

1. The accountant opens screen 5 Proposals and approvals; "Waiting for me" lists the proposal.
2. The proposal shows a claim to the carrier for VND 418,460, the owning team "Carrier operations", the evidence (waybill, delivery confirmation, contract terms), the approvals required (one) and the rule that set it, and the contract's expected remittance date.
3. The accountant approves. The proposal moves to `APPROVED`, and one `APPROVAL_GRANTED` event records the person's name and role, the amount and the rule.
4. The accountant exports the pack (UC-08).

**Alternate flows.**

- A1. The approver returns the proposal with a reason (UC-06).

**Exception flows.**

- E1. The proposal is already decided: the person who decided it sends the same decision again and gets `409 ALREADY_DECIDED`; anyone else, or the opposite decision, gets `409 INVALID_STATE`. Nothing changes.
- E2. The finding changed after the proposal was made: `409 STALE_FINDING`; the proposal can then be superseded.
- E3. The proposal is `SUPERSEDED` or `DEFERRED`: `409 INVALID_STATE`.
- E4. Bank staff, or a user of another merchant, tries to approve: refused (`403 FORBIDDEN_MERCHANT` at the API; `ROLE_NOT_ALLOWED` in the workflow store, with an `ACCESS_DENIED` event).

**What the product never does.** The model never sets the number of approvals. The product never sends the claim. No proposal is approved or returned without a named person.

### Stories

**US-18.** As a merchant accountant, I want to approve a carrier claim of at most VND 1,000,000 on my own, so that money at risk is chased without waiting for a second person.

- AC-1. Given the proposal for ORD-00047 is `PROPOSED`, when I open it on screen 5, then it shows a claim to the carrier of VND 418,460 and one approval required, with the reason: the amount is not above VND 1,000,000 and the books do not change.
- AC-2. Given I am the accountant of MCH-018, when I approve it, then its state becomes `APPROVED` and the audit trail holds one `APPROVAL_GRANTED` event with my name, my role, the amount and the rule `SINGLE_APPROVAL`.
- AC-3. Given the same proposal, when I read its draft, then it states the contract's expected remittance date (14 September 2026); the proposal carries no reference date and no statutory payment-complaint clock, because a carrier is not a payment intermediary (architecture §5.5).

**US-19.** As a merchant owner, I want the number of approvals set by a fixed rule, so that nobody can lower the control.

- AC-1. Given an action amount of exactly VND 1,000,000 and no component that changes the books, when the action policy creates the proposal, then one approval is required.
- AC-2. Given an action amount of VND 1,000,001 and no component that changes the books, when the action policy creates the proposal, then two approvals are required.
- AC-3. Given a proposal with any component that changes the books (`BOOK_CORRECTION`, `LINK_CORRECTION` or `APPLY_BANK_CREDIT`), such as the VND 6,712 correction for ORD-02095, when the action policy creates it, then two approvals are required whatever the amount.
- AC-4. Given a proposal input whose number of approvals contradicts its rule (one approval above VND 1,000,000, one approval with a component marked as changing the books, or two under `SINGLE_APPROVAL`), when it is sent to the workflow store, then the store refuses it with `VALIDATION_ERROR` and nothing is stored.

**US-20.** As a merchant accountant, I want a repeated or late click to change nothing, so that a retry never creates a second decision.

- AC-1. Given the ORD-00047 proposal is `APPROVED` by me, when I approve it again, then the answer is `409 ALREADY_DECIDED` and no event is written.
- AC-2. Given a proposal whose finding changed after the proposal was made, when I approve it, then the answer is `409 STALE_FINDING` and nothing changes.
- AC-3. Given a one-approval proposal, when two users approve it at the same moment, then exactly one approval is recorded, the proposal is `APPROVED` and the other caller gets `409 INVALID_STATE`.

**US-21.** As a merchant owner, I want only my merchant's approvers to approve, so that the bank and the agent cannot act on my behalf.

- AC-1. Given the bank staff user, when it calls `POST /api/merchants/MCH-018/proposals/{proposalId}/approvals`, then the answer is `403 FORBIDDEN_MERCHANT`.
- AC-2. Given the agent or the system as the actor in the workflow store, when it tries to approve, return or export, then it is refused with `ROLE_NOT_ALLOWED` and one `ACCESS_DENIED` event is written.

---

## UC-05 Approve an action with two different people

**Goal.** An action above VND 1,000,000, or any change to the books, is approved by two different named people.

**Actors.** Two approvers of the merchant: for a company, the merchant accountant and the merchant owner; for a household business, the merchant owner and the designated second approver. Either may give the first approval (decision D-33).

**Trigger.** A proposal is `PROPOSED` with two approvals required.

**Preconditions.** The merchant has at least two users with approval rights.

**Main flow** (situation 2, ORD-00373 at MCH-011):

1. The accountant opens screen 5 To do. The proposal for ORD-00373 is at the top, because it is customer money and the larger of MCH-011's two customer-money cases (rule R-26).
2. The proposal shows: refund one capture of VND 931,000 to the customer, and a book correction, because the books show one receipt while the bank received two. Its journal lines book the VND 8,193 fee on the second capture as a payment fee, and the full VND 931,000 as owed to the customer. Two approvals are required because the books change, although the refund is below VND 1,000,000.
3. The Proposal tab shows the end of the customer's 60-day complaint window, 13 November 2026, as a legal date with its source (Circular 15/2024/TT-NHNN, Article 6), already past at the data date.
4. The accountant approves: the proposal moves to `AWAITING_SECOND`.
5. The owner signs in and approves: the proposal moves to `APPROVED`.
6. An approver exports the pack (UC-08).

**Alternate flows.**

- A1. Situation 4, ORD-02095 at MCH-030 (a household business): the proposal is a book correction to the contract rate, with no claim to the provider; two approvals because the books change. The designated second approver gives the first approval and the owner the second, or the other way round.
- A2. The second person returns the proposal with a reason (UC-06).

**Exception flows.**

- E1. The person who gave the first approval approves again: `409 SECOND_APPROVER_MUST_DIFFER`; nothing changes.
- E2. The person who gave the first approval tries to return it: `409 SECOND_APPROVER_MUST_DIFFER`; a first approver who changes their mind asks the second approver to return it (decision D-32).
- E3. The merchant has only one user with approval rights: the proposal waits in `AWAITING_SECOND` and the screen says a second approver must be named (architecture §5.2).

**What the product never does.** One person never counts twice. The product never refunds the customer, never posts the book entry and never contacts the provider.

### Stories

**US-22.** As a merchant accountant, I want a double charge at the top of my work list with its refund, its book entry and its legal clock, so that customer money is handled first and correctly.

- AC-1. Given the data package is loaded, when the rule engine assesses ORD-00373, then the cause is `DUPLICATE_CAPTURE`, the type `EXCESS`, the money received VND 1,845,614 against VND 922,807 owed, and the exposure −922,807.
- AC-2. Given I am the accountant of MCH-011, when I open screen 5 To do, then the proposal for ORD-00373 is listed first, above the one for ORD-00700 (also customer money: VND 797,240 held, the customer having paid VND 923,000; see US-06) and above every proposal that is not customer money.
- AC-3. Given the ORD-00373 proposal, when I open it, then it holds a `REFUND_CUSTOMER` component for one capture of VND 931,000 and a `BOOK_CORRECTION` component, and two approvals are required under the rule `CHANGES_BOOKS`.
- AC-4. Given the same proposal, when I open its Proposal tab, then the proposal summary says "Legal deadline: the customer's window to raise a payment complaint ended on 13/11/2026, before the data date (Circular 15/2024/TT-NHNN, Article 6); the excess is still owed back to the customer, so the refund stands.", and the list of reference dates marks 13/11/2026 as "already past at the data date".

**US-23.** As a merchant owner, I want a two-approval action to need two different people, so that no one person can move it alone.

- AC-1. Given the ORD-00373 proposal is `PROPOSED`, when the accountant of MCH-011 approves, then the state becomes `AWAITING_SECOND`.
- AC-2. Given that state, when the same accountant approves again, then the answer is `409 SECOND_APPROVER_MUST_DIFFER` and nothing changes.
- AC-3. Given that state, when the same accountant tries to return it, then the answer is `409 SECOND_APPROVER_MUST_DIFFER` and nothing changes.
- AC-4. Given that state, when the owner of MCH-011 approves, then the state becomes `APPROVED`, and the audit trail holds two `APPROVAL_GRANTED` events from two different people.

**US-24.** As the designated second approver of a household business, I want to give my approval first when the owner is away, so that a proposal is not blocked by the order of signatures.

- AC-1. Given the ORD-02095 proposal at MCH-030 is `PROPOSED` with two approvals required, when the designated second approver approves, then the state becomes `AWAITING_SECOND`.
- AC-2. Given that state, when the owner of MCH-030 approves, then the state becomes `APPROVED`.

**US-25.** As a merchant owner approving a book correction, I want the correction explained in words with the journal lines beside it, so that I understand what changes before I sign.

- AC-1. Given the ORD-02095 proposal, when I open its Proposal tab, then it shows in words and figures that the provider took a fee of VND 25,170 under the contract in force since 15 October 2026, that the books recorded VND 18,458 under a contract no longer in force, and that the books are corrected by VND 6,712.
- AC-2. Given the same proposal, when I read it, then the journal lines (accounts, debit, credit) are shown beside the sentence, not behind a click, and no claim to the provider is proposed.

**US-26.** As a merchant owner of a business with one user who may approve, I want to be told that a second approver must be named, so that I know why a proposal is waiting.

- AC-1. Given a merchant set up with only one user who may approve (none in the seeded demo data, where every merchant has two), when that user approves a two-approval proposal, then it stays in `AWAITING_SECOND` and screen 5 says a second approver must be named.

---

## UC-06 Return a proposal with a reason

There is no separate reject: an approver who does not approve returns the proposal (Trả lại on screen), which sends the case back to drafting. The product writes the decision as `REJECT`, the state as `REJECTED` and the event as `APPROVAL_REJECTED`; on screen they read "Returned".

**Goal.** An approver sends a proposal back to drafting and leaves a readable reason in the record.

**Actor.** Any approver of the merchant: merchant owner, merchant accountant or designated second approver.

**Trigger.** The approver disagrees with a proposal.

**Preconditions.** The proposal is `PROPOSED`, or `AWAITING_SECOND` and the approver did not give the first approval.

**Main flow.**

1. The approver chooses "Return" (Trả lại) on screen 5.
2. The form asks for the reason and tells the user not to enter customers' personal data (decision D-35).
3. The approver types the reason and confirms.
4. The proposal moves to `REJECTED` (returned) and the case is back in drafting; it stays in the To do list, marked as returned. The reason is stored word for word in the approval record and in one `APPROVAL_REJECTED` event.
5. The History tab shows the reason with the person's name and the time.
6. The owner or the accountant resubmits the case: the returned proposal becomes `SUPERSEDED` and a new proposal is drafted from what the run plans now, with no approval carried over; one `PROPOSAL_RESUBMITTED` event names the new proposal.

**Exception flows.**

- E1. The reason is missing, empty or only spaces: `422 VALIDATION_ERROR`; nothing changes.
- E2. The approver gave the first approval of an `AWAITING_SECOND` proposal: `409 SECOND_APPROVER_MUST_DIFFER` (decision D-32).
- E3. The proposal is already returned: the person who returned it returns it again and gets `409 ALREADY_DECIDED`; anyone else, or an approval, gets `409 INVALID_STATE`.
- E4. A resubmission of a proposal that is not returned, or for other findings, is refused (`INVALID_STATE`, `VALIDATION_ERROR`).

**What the product never does.** It never masks or hashes the reason (decision D-35), never deletes or edits the return, never exports a returned proposal, and never carries an approval over to the resubmitted one.

### Stories

**US-27.** As a merchant owner, I want every return to carry a reason, so that whoever reads the record knows why the action went back to drafting.

- AC-1. Given the ORD-00047 proposal is `PROPOSED`, when an approver of MCH-018 returns it with no reason, an empty reason or a reason of only spaces, then the answer is `422 VALIDATION_ERROR` and the proposal stays `PROPOSED`.
- AC-2. Given the same proposal, when an approver returns it with the reason "Evidence incomplete: check the carrier's remittance report first", then the state becomes `REJECTED` (returned) and the case is back in drafting.

**US-28.** As a merchant accountant, I want the reason kept exactly as typed and shown in the history, so that an auditor can read it later.

- AC-1. Given the ORD-00047 proposal was returned with a reason, when I read the approval record and the `APPROVAL_REJECTED` event, then both hold the same text, unchanged.
- AC-2. Given that proposal, when I open its History tab, then it shows the reason, the name of the person who returned it and the time.
- AC-3. Given any `PROPOSED` proposal, when I open the return form, then it carries a sentence telling the user not to enter customers' personal data.

**US-29.** As a merchant owner, I want a returned proposal to come back only as a new proposal, so that it cannot be revived by mistake with its old approvals.

- AC-1. Given the ORD-00047 proposal is `REJECTED` (returned), when someone exports it, then the answer is `409 INVALID_STATE`.
- AC-2. Given the same proposal, when the person who returned it returns it again, then the answer is `409 ALREADY_DECIDED`; when anyone else returns or approves it, or that person approves it, then the answer is `409 INVALID_STATE`. Nothing changes in either case.
- AC-3. Given the same proposal, when the accountant resubmits it, then it becomes `SUPERSEDED` and a new proposal for the same findings is created with no approval.

---

## UC-07 No action, wait

**Goal.** The accountant sees that an order's money is still on its way, inside its payout window, and that nothing should be done.

**Actor.** Merchant accountant.

**Trigger.** The accountant opens screen 6 Receivables, or the case of a waiting order.

**Preconditions.** At the cut-off, the order's money is still due inside its payout window: the expected payout date plus one business day of grace has not passed (Appendix A, rule B-13); or the order is cash on delivery and not yet delivered.

**Main flow** (situation 3, ORD-02186 at MCH-018):

1. Screen 6 Receivables lists ORD-02186 as "Not yet due": VND 120,990, expected receipt 2 December 2026, payment due 3 December 2026 and review on 4 December 2026. The note above the table says "Not yet due: within the contract payment term, no action needed."
2. The accountant opens the case. It has the same surface as situation 1 (the same merchant, a COD order, remittance `pending`, an open receivable) but the cause is `IN_TRANSIT`, the type `DELAY` and the exposure 0.
3. The case file says "No action required.", that the amount is within its payment term until 3 December 2026 and to review again on 4 December 2026, and shows no button on any tab.

**Why one order is claimed and the other waits.** Only the date rule separates them. A claim on 2 December would chase GHTK for VND 120,990 that is not late.

| | ORD-00047 (UC-04) | ORD-02186 |
|---|---|---|
| Carrier and amount due | J&T Express, VND 418,460 | GHTK, VND 120,990 |
| Placed | Wednesday 2 September 2026, the sandbox holiday | Saturday 21 November 2026, 18:58 |
| Base day (day 0) | Thursday 3 September | Monday 23 November |
| Expected, seven business days later | 14 September | 2 December, the cut-off day |
| Grace ends | 15 September | 3 December |
| Position on 2 December 2026 | 79 days past the expected date | Inside the payment term |
| Action | Claim to the carrier, one approval | None; look again on 4 December |

**Alternate flows.**

- A1. A COD order not yet delivered: it is waiting, "Awaiting delivery", with no payout date, no date to look again and no action (rule R-12).
- A2. An order paid short inside its window: it is a delay for the part still due, never typed as matched (decisions D-29, D-39).
- A3. An order that received more than it is owed inside its window: the difference is `EXCESS` at once, with a negative exposure; it is an exception and leaves the watch list (decision D-39).
- A4. The money has not arrived when grace ends: on data dated 4 December 2026 or later, ORD-02186 becomes `COD_NOT_REMITTED`, a loss of VND 120,990 with a claim to the carrier, and follows UC-04. This version loads the data once: it shows the date to look again and does not re-check the order by itself after that date.

**Exception flows.**

- E1. The agent proposes anything other than `WAIT` for an order whose decision is a wait: the checker rejects the output under rule C4, the finding stays `IN_TRANSIT` and no proposal is created. Rule C5 (action policy) does not apply to a wait.
- E2. The agent's text uses words for a loss on an in-window case: the text is replaced by the rules-only draft under rule C11.

**What the product never does.** It never proposes a claim, a refund or a book correction for money still due inside its window, never asks for an approval for it, never calls it a loss, and never counts it in any rate (due orders exclude in-transit orders, rule R-37).

### Stories

**US-30.** As a merchant accountant, I want orders whose money is still on its way listed apart with the date to look again, so that I do not chase money that is not late.

- AC-1. Given the data package is loaded, when the rule engine assesses ORD-02186, then the cause is `IN_TRANSIT`, the type `DELAY`, the exposure 0 and the contractual net VND 120,990; the expected payout date is 2 December 2026 and grace ends on 3 December 2026.
- AC-2. Given I am the accountant of MCH-018, when I open screen 6, then ORD-02186 is listed as "Not yet due" with VND 120,990, expected receipt 2 December 2026, payment due 3 December 2026 and review on 4 December 2026 (the day after grace ends, rule R-36), under the note "Not yet due: within the contract payment term, no action needed."
- AC-3. Given the data package is loaded, when `mra assess` runs, then it prints `DELAY: 220` and `IN_TRANSIT: 220 orders, exposure 0`, and none of these 220 orders is counted among the 367 exceptions.
- AC-4. Given the same records, when the rule engine runs with a data date of 3 December 2026, then ORD-02186 is still `IN_TRANSIT` with exposure 0 and nothing is proposed; when it runs with 4 December 2026, then the order is `COD_NOT_REMITTED`, the type `LOSS`, the exposure VND 120,990, and a claim to GHTK for that amount is planned with one approval.
- AC-5. Given I am signed in as the owner of MCH-034, when I open screen 6, then ORD-02400, a cash-on-delivery order not yet delivered, is listed as "Not yet due" with VND 776,015 labelled "Provisional" (`PROJECTION`), "No date yet" for the expected receipt, the payment due date and the review, the reason "There is no delivery date yet, so no review date can be set." shown on hover, and no button.

**US-31.** As a merchant owner, I want no action proposed for money still due inside its window, so that nobody claims or writes off money that is on its way.

- AC-1. Given ORD-02186 is waiting, when the action policy runs over MCH-018, then no proposal is created for it.
- AC-2. Given ORD-02186, when I open it on screen 6 or screen 4, then there is no approve, return or export button.
- AC-3. Given MCH-018's match rate on screen 9 (money matched 46 of 53 due orders, 86.79%; fully matched 45 of 53, 84.91%), when I open the list of due orders it is computed over, then ORD-02186 and MCH-018's other 5 waiting orders are not in it.

**US-32.** As a merchant owner, I want the checker to stop any agent output that treats waiting money as lost, so that the AI cannot turn a delay into a claim.

- AC-1. Given an agent output for ORD-02186 with a `CLAIM` component, when the checker runs, then it rejects the output under rule C4, the finding stays `IN_TRANSIT` and no proposal is created.
- AC-2. Given an agent output for ORD-02186 whose text calls the money lost, when the checker runs, then the text is replaced by the rules-only draft under rule C11 and a warning is recorded.

**US-33.** As a merchant accountant, I want money received above what an order is owed to show as an excess even inside its window, so that a double charge is never hidden as "on its way".

- AC-1. Given order ORD-0007 of the mini data set, inside its payout window, with an entitlement of VND 118,944, when one of its payout lines is raised by VND 5,000 (VND 123,944 received) and the rule engine assesses it, then the type is `EXCESS`, the exposure is −5,000, the primary is `CAUSE_PENDING` (no catalogue cause names it) and the order is an exception, not a waiting order.
- AC-2. Given the same order, when the payout line is lowered by VND 20,000 instead (VND 98,944 received) and the rule engine assesses it, then the type is `DELAY`, the exposure is 0 and the primary is `IN_TRANSIT` for the part still due; the order is never typed `NONE`.
- AC-3. Given the same order, when its payment fee line is changed so that it is paid short and also carries a fee above the contract, and the rule engine assesses it, then `FEE_OVERCHARGE` stays primary by the precedence list, `IN_TRANSIT` is kept under it, the type is `DELAY` and the exposure is 0.
- AC-4. Given the same order unchanged (paid in full inside its window, with a clean shape), when the rule engine assesses it, then the type is `NONE`, the exposure is 0 and it is not an exception.
- AC-5. Given order ORD-0001 of the mini data set, outside its window, when one payout line is raised by VND 5,000 and the rule engine assesses it, then the type is `EXCESS` with exposure −5,000; when the line is lowered by VND 20,000 instead, then the type is `LOSS` with exposure 20,000.

---

## UC-08 Export an approved action

**Goal.** An approved action leaves the product as a document that a person sends or posts by hand; the product records the export and sends nothing.

**Actor.** Any approver of the merchant: merchant owner, merchant accountant or designated second approver. The To-Be diagram (deliverable 3) has one lane, "Approvers"; BRD §2.1 and the workflow store name the three roles.

**Trigger.** A proposal is `APPROVED`.

**Preconditions.** The proposal has the required number of approvals from different people and has not been returned.

**Main flow.**

1. The approver opens the letter on the Proposal tab of the case and prints it, saves it as a PDF or copies its text; these are offered from the approval on. The letter is the text that was first approved: a later answer of the AI does not change it. A person may also choose "Export case file" for the same case as data.
2. For the export, the product returns the pack as a data file (JSON): the draft in Vietnamese and English, the components and recipient, the amount, the approvals with names, the journal lines, the evidence record ids, the reference dates, the notice "Nothing was sent." and the head, written `<position>:<hash>`, of the export event in the merchant's own audit trail (decision D-34).
3. The proposal moves to `EXPORTED`; one `PROPOSAL_EXPORTED` event is written.
4. The person sends the claim or posts the entry outside the product.

**Alternate flows.**

- A1. The approver exports again: the same pack is returned, head included, and no new event is written.
- A2. An auditor checks the trail against the head printed in a pack with `mra audit verify --merchant <merchantId> --expect <position>:<hash>`.

**Exception flows.**

- E1. The proposal is not `APPROVED`, `EXPORTED`, `SENT` or `CLOSED`: `409 INVALID_STATE`. A case already sent or closed gives its pack and keeps its state.
- E2. The proposal waits for a determination: the export is refused with `409 INVALID_STATE`.
- E3. The state was changed outside the product without the approvals behind it: the export is refused with `409 INVALID_STATE`.

**What the product never does.** It never sends anything to a provider, a carrier, a marketplace or a customer, never posts to the books and never calls an outside system.

### Stories

**US-34.** As a merchant accountant, I want an approved claim ready as a letter with its complete file, so that I can send it without gathering anything by hand.

- AC-1. Given the ORD-00047 proposal is `APPROVED`, when I export it, then the state becomes `EXPORTED`, the pack holds the draft in both languages, the carrier as recipient, VND 418,460, the approver's name and the evidence record ids, and the pack says "Nothing was sent." ("Không có gì được gửi đi.").
- AC-2. Given the same export, when I read the audit trail, then exactly one `PROPOSAL_EXPORTED` event was written, and no outside system was called.
- AC-3. Given the ORD-00047 proposal is `APPROVED`, when I open the letter on the Proposal tab, then I can print it, save it as a PDF or copy its text, it names J&T Express and VND 418,460, and a later answer of the AI does not change it. Before the approval, printing and copying are not available and the tab says "The letter can be sent once the proposal is approved."

**US-35.** As a merchant owner, I want each pack to carry the head of the audit trail, so that anyone holding the pack can later prove the trail was not cut or rewritten.

- AC-1. Given the ORD-00047 proposal is `APPROVED`, when I export it, then the pack carries a head written `<position>:<hash>`, the position and hash of the export event in the merchant's own trail, as the merchant's audit list shows them.
- AC-2. Given that head and no change to the file, when `uv run --project backend mra audit verify --merchant <merchantId> --expect <head>` is run, then it prints `AUDIT CHAIN OK: <n> events, head <sequence>:<hash>, expected <position>:<hash> found in the trail of merchant <merchantId>` and exits 0.
- AC-3. Given a head of the whole database recorded at sequence 7 and the events from sequence 6 onward then removed from the file, when `uv run --project backend mra audit verify --expect <head>` is run without `--merchant`, then it names the head's own sequence, not the first removed one: it prints `AUDIT CHAIN BROKEN at sequence 7: expected event is missing; the trail was cut` and exits 1.
- AC-4. Given a trail of seven events from which event 3 has been removed, when `uv run --project backend mra audit verify` is run on it, then it reports the event after the gap: it prints `AUDIT CHAIN BROKEN at sequence 4: sequence gap: expected 3, found 4` and exits 1.
- AC-5. Given the proposal was exported once, when I export it a second time, then the pack returned is equal to the first, head included, and no event is written.

**US-36.** As a merchant owner, I want only an approved proposal to be exportable, so that no document leaves without its approvals.

- AC-1. Given a proposal in `PROPOSED`, `AWAITING_SECOND`, `REJECTED`, `NEEDS_DETERMINATION`, `DEFERRED` or `SUPERSEDED`, when someone exports it, then the answer is `409 INVALID_STATE` and nothing is written.
- AC-2. Given a proposal whose state reads `APPROVED` but whose approvals in the store are fewer than required, when someone exports it, then the answer is `409 INVALID_STATE` and nothing is written.

---

## UC-09 View the channel recommendation and the VPBank alternative

**Goal.** The owner decides on collection channels with an honest comparison, including the closest VPBank service where the case requires it.

**Actors.** Merchant owner; merchant accountant.

**Trigger.** The user opens screen 10, the Advice tab of Channel analysis (the navigation opens Channel analysis on the Measures tab, screen 9).

**Preconditions.** The measures of architecture §6 are computed for the merchant; the VPBank terms table is loaded, each row with a date and a status `PUBLISHED` or `ASSUMPTION`, and each `PUBLISHED` row with its source.

**Main flow** (MCH-018 and MCH-011):

1. Screen 10 shows one verdict per channel (keep, change provider, add or drop) with its evidence: share of gross sales, cost, speed, reliability and counterparty risk (proposal §10).
2. Where a verdict names or keeps a non-VPBank service, a VPBank block shows the closest VPBank service (MerchantQR, POS and softPOS, or EcomPay), how it compares with the top choice, and what would make it the better choice.
3. Every VPBank figure carries its status, `PUBLISHED` or `ASSUMPTION`: a published figure shows "Published" with its date and source, an assumed one the chip "Assumption", and one that VPBank does not publish reads "Not published by VPBank".
4. The comparison is for reference only and no button asks VPBank for anything; the owner gives consent on the Sharing with the bank tab (UC-10).

**Alternate flows.**

- A1. A channel has fewer than 5 settled orders: its rates are shown on screen 9 with their count and the chip "Low data", and its verdict is "not enough data" (rule R-25). A provider with fewer than 5: its rates are shown on screen 9 with their count and the chip "Low data", and no change is recommended from or to it. Cash-on-delivery carriers are judged together as one method, and COD advice needs at least 5 COD orders whose payout is known (paid, or unpaid past the grace period) across the channel's carriers.
- A2. The model is unavailable: the advice is rule-based text, labelled (UC-11).

**Exception flows.**

- E1. A VPBank terms row marked `PUBLISHED` has no source: the loader refuses it.

**What the product never does.** It never uses the sandbox contracts' fees for VPBank, never ranks an option up on an assumed figure, never shows a VPBank block on an order-level action, and never treats a recommendation as an action needing approval.

### Stories

**US-37.** As a merchant owner, I want one verdict for each of my channels, so that I know what to keep, change, add or drop.

- AC-1. Given I am the owner of MCH-018 (channels POS and Website, `WEB`), when I open screen 10, then Website has the one verdict "Change provider": offer cash-on-delivery buyers VietQR, which the channel already takes (rule `CHANGE_PROVIDER_COD_TO_PREPAID`); and POS has the one verdict "Keep" (`KEEP_NO_SUPPORTED_ALTERNATIVE`). The verdicts come from the rules, not from the AI.
- AC-2. Given I am the owner of MCH-011 (channels Website, `WEB`; Shopee, `SHOPEE`; and TikTok Shop, `TIKTOK`), when I open screen 10, then Website reads "Change provider" by the same rule, Shopee "Keep" (`KEEP_NO_SUPPORTED_ALTERNATIVE`) and TikTok Shop "Keep" (`KEEP_SOUND`), one verdict each.
- AC-3. Given a recommendation output that leaves a listed channel without a verdict, when the rules' completeness check runs before display (the agent writes no channel advice), then it is rejected and not shown.

**US-38.** As a merchant owner, I want the closest VPBank service shown beside any non-VPBank choice, so that I can compare honestly.

- AC-1. Given I am the owner of MCH-018, when I open screen 10 and read the Website verdict, which moves cash on delivery to VietQR, then the block under it names "Closest VPBank service: MerchantQR" with the published fee of 0.3% before VAT, in force from 1 August 2026, and the comparison links the fee to its source, VPBank's fee schedule.
- AC-2. Given the same block, when I read VPBank's settlement time, then the block says that VPBank publishes no settlement time, and the comparison under it shows "Not published by VPBank" (status `ASSUMPTION` in the API).
- AC-3. Given the same block, when I read it, then it states how VPBank compares with the cheapest supported option under contract and what would make VPBank the better choice.

**US-39.** As a merchant owner, I want VPBank ranked first only on the same evidence as any other service, so that I can trust the advice.

- AC-1. Given MCH-018's VietQR collections cost 0% under the sandbox contract and VPBank's published VietQR Pay fee is 0.3%, when the recommendation ranks the options for those collections, then VPBank is not ranked first.
- AC-2. Given the VPBank terms table, when the recommendation for MCH-018 or MCH-011 is generated, then no VPBank figure's value comes from `reference/merchant_provider_contracts.csv`.
- AC-3. Given a VPBank figure with the status `ASSUMPTION` (for example a settlement time), when the options are ranked, then it does not move any option up the ranking.

**US-40.** As a merchant accountant, I want a channel with too few orders marked as such, so that no verdict rests on a handful of cases.

- AC-1. Given a channel or provider of MCH-018 or MCH-011 with fewer than 5 settled orders (no channel of either; providers of MCH-018: BANK_TRANSFER, CASH, GHN, GHTK, VNPAY, ZALOPAY; of MCH-011: BANK_TRANSFER, GHN, JNT, ONEPAY, VNPAY, ZALOPAY), when I open screen 9, then its rates are shown with their count and the chip "Low data"; on screen 10 such a provider carries the same chip beside its name, and such a channel has the verdict "not enough data"; a payment provider is not used to recommend a change from or to it; cash-on-delivery carriers are judged together as one method, and COD advice needs at least 5 COD orders whose payout is known (paid, or unpaid past the grace period) across the channel's carriers.

---

## UC-10 Record and withdraw consent; the bank view

**Goal.** The merchant owner controls whether the bank may see the merchant's summary and whether verified revenue may be prepared for a financing conversation; bank staff see a merchant only with that consent.

**Actors.** Merchant owner; bank staff.

**Trigger.** The owner opens screen 11, the Sharing with the bank tab of Channel analysis. Bank staff sign in and open a merchant's summary, screen 12.

**Preconditions.** The consent text has a version.

**Main flow.**

1. Screen 11 shows each purpose (`BANK_ADVISORY`, `FINANCING_PRECHECK`) and what the bank may see under it, says that the owner can take it back at any time, and offers "Withdraw" on a purpose that is shared.
2. The owner grants `BANK_ADVISORY`. The product stores the user, the time and the version of the text shown, and writes one `CONSENT_GRANTED` event.
3. Bank staff sign in and land on `/bank`, a list of the merchants that have granted `BANK_ADVISORY`. This page is the entry to screen 12, one merchant at a time; it is not the portfolio view of all consenting merchants that was cut (BR-43), because it shows no figures.
4. Bank staff open the merchant's summary and channel advice on screen 12: the channel verdicts and VPBank comparisons, not the merchant-level advice (such as a separate business account, whose evidence is the owner's own top-ups), which the consent text does not name.

**Alternate flows.**

- A1. The owner withdraws: one `CONSENT_WITHDRAWN` event; the merchant leaves the bank's list and bank access to it is refused again.
- A2. The owner grants `FINANCING_PRECHECK`: the consent is recorded and nothing is shared for this purpose; the verified revenue statement that the consent text names (period, sales credits verified against payouts, receivables not yet due, open differences) is not built. The two purposes are independent.
- A3. A grant after a withdrawal makes the consent active again.

**Exception flows.**

- E1. The merchant accountant or the designated second approver tries to grant or withdraw: `403 ROLE_NOT_ALLOWED`, with an `ACCESS_DENIED` event.
- E2. Bank staff open a merchant that has not granted `BANK_ADVISORY`: `403 CONSENT_REQUIRED`.
- E3. Bank staff call a merchant route (`/api/merchants/...`): `403 FORBIDDEN_MERCHANT`.
- E4. The text version is empty or unknown: `422 VALIDATION_ERROR`; nothing changes.

**What the product never does.** It never shares a merchant's figures, or lists the merchant to the bank, without consent; never lets bank staff approve or return a merchant's actions; never shows bank staff buyer data; and offers no lending: lending on verified revenue is a roadmap item (BR-45).

### Stories

**US-41.** As a merchant owner, I want to grant consent for a stated purpose and see exactly what is shared, so that I decide knowingly.

- AC-1. Given no consent is recorded for MCH-018, when I call `GET /api/merchants/MCH-018/consents` as its owner, then it lists one entry per purpose, each `NOT_ASKED`.
- AC-2. Given I am the owner of MCH-018, when I grant `BANK_ADVISORY` with text version `bank-advisory-2026-12-18-v2-en`, then the status of that purpose is `GRANTED`, the record holds my user, the time and that version, and one `CONSENT_GRANTED` event is written.
- AC-3. Given I am the owner of MCH-018, when I open screen 11, then each purpose shows its status and what the bank may see, the page says that the owner can take it back at any time, and a purpose that is shared has the button "Withdraw".

**US-42.** As a merchant owner, I want only the owner to give or take back consent, so that sharing is the owner's decision.

- AC-1. Given I am the accountant of MCH-018, when I try to grant `BANK_ADVISORY`, then the answer is `403 ROLE_NOT_ALLOWED`, the status does not change, and one `ACCESS_DENIED` event is written.
- AC-2. Given I am the designated second approver of MCH-030, when I try to grant or withdraw a consent of MCH-030, then the answer is `403 ROLE_NOT_ALLOWED` in the same way.
- AC-3. Given I am the owner of MCH-018, when I grant `BANK_ADVISORY` with an empty text version, then the answer is `422 VALIDATION_ERROR` and nothing changes.

**US-43.** As bank staff, I want to see a merchant's summary and advice only when the merchant has agreed, so that the bank never sees data it was not given.

- AC-1. Given I sign in as bank staff, when I land on `/bank`, then it lists by trade name exactly the merchants that `GET /api/merchants` returns to me, which are only the merchants that have granted `BANK_ADVISORY`; with the data package loaded and no consent recorded, the list is empty and the page says so; and no merchant's orders are requested.
- AC-2. Given MCH-018 has not granted `BANK_ADVISORY`, when I call `GET /api/bank/merchants/MCH-018/summary`, then the answer is `403 CONSENT_REQUIRED`.
- AC-3. Given MCH-018's owner then grants `BANK_ADVISORY`, when I call the same route, then I receive MCH-018's summary with its channel verdicts and VPBank comparisons, without the merchant-level advice, and MCH-018 appears on `/bank`.
- AC-4. Given the owner then withdraws, when I call the route again, then the answer is `403 CONSENT_REQUIRED` and MCH-018 leaves `/bank`.

**US-44.** As a merchant owner, I want consent for a financing pre-check kept separate from bank advice, so that I can share one without the other.

- AC-1. Given MCH-018 has granted `BANK_ADVISORY` and nothing else, when I read its consents, then `BANK_ADVISORY` is `GRANTED` and `FINANCING_PRECHECK` is `NOT_ASKED`.
- AC-2. Given MCH-018 has granted both, when the owner withdraws `BANK_ADVISORY`, then `FINANCING_PRECHECK` is still `GRANTED`.
- AC-3. Given only `FINANCING_PRECHECK` is granted, when bank staff open MCH-018's summary, then the answer is `403 CONSENT_REQUIRED` and no figure is shown.
- AC-4. Given `FINANCING_PRECHECK` is granted, when the verified revenue statement is asked for, then it is prepared. Not built in this version: the consent is only recorded.

---

## UC-11 Work without the model (rules-only mode)

**Goal.** The whole journey runs, clearly labelled, when the model is unavailable: no API key, no network, or a failed or refused call.

**Actor.** Every user. The agent and its rules-only stand-in are built; the Case file shows the chip "Rules only" for a stored rules-only investigation, and says that the conclusion comes from the rules when an exception has no stored investigation.

**Trigger.** The product runs with no API key (the agent command then refuses to start, and the rules still decide and propose), or, during the batch run, a model call fails or its answer is refused, rejected or does not agree after the last run.

**Preconditions.** The data package is loaded.

**Main flow.**

1. While `GET /api/meta` answers `aiAvailable: false`, screen 1 and every screen show a chip saying that the AI assistant is off and that the figures follow the reconciliation rules.
2. A case with a stored rules-only investigation (source `DETERMINISTIC`) shows the chip "Rules only"; an exception with no stored investigation says that the conclusion on the page comes from the rules, and an order that needs no action says that it needs no AI analysis. The draft is built from templates in both languages from the rule engine's finding, goes through the same checker, and the action and the amount are the same: they come from the rule engine's plan, whatever the agent answered.
3. Every figure is the same as with the model, because every figure comes from the rule engine.

**Alternate flows.**

- A1. A stored investigation exists from an earlier run: it is shown, with its date under the label "Finished at".
- A2. During the batch run a call times out or fails, or is refused on the routine tier and again on the upper tier: that case gets "Rules only"; its proposal is unchanged, and it goes to a person only if the rules' plan sends it to one.

**What the product never does.** It never hides that the AI is off, never invents a figure to fill a gap, and never blocks the journey for lack of a model.

### Stories

**US-45.** As a merchant accountant, I want to be told when the AI is off, so that I know what produced what I see.

- AC-1. Given `GET /api/meta` answers `aiAvailable: false` (the store holds no completed investigation written by the model that is shown on a case of the run), when I open screen 1 or any screen after sign-in, then a chip reads "AI assistant is off" ("Trợ lý AI đang tắt"), whose full text, read out and shown on hover, is "AI assistant is off · figures follow the reconciliation rules".
- AC-2. Given the API runs without the data package and serves sample data, when I open any screen, then a chip also says "Sample data" (in full: "Sample data · actions are not stored").

**US-46.** As a merchant accountant, I want each case labelled with what produced it, so that I never take a rule-based draft for an AI reading.

- AC-1. Given no API key and `mra agent rules-only` has been run, when I open the case of ORD-00047, then the AI analysis tab carries the label "Rules only" (source `DETERMINISTIC`) and the case shows the same cause and amount as in UC-02. Given the command has not been run, the tab says "There is no AI analysis for this order yet. The current conclusion is determined by the reconciliation rules."
- AC-2. Given the same case, when I open its proposal, then the proposal and its number of approvals (one) are the same as with the model.

**US-47.** As a merchant accountant on a machine with no API key, I want the whole journey to run, so that I can do my work without a model account.

- AC-1. Given a fresh clone with the data package placed and no API key, when the README's setup and run commands are run and I sign in, then the three demonstration situations that need an action and the edge case can be walked from screen 1 to the approval or the export, each labelled "Rules only"; ORD-02186 is walked to "No action required." with no button; and the two merchant views open (test T18 of architecture §9).

**US-48.** As a merchant accountant, I want a failed model call to leave me with a usable case, so that one error does not stop my work.

- AC-1. Given the batch run investigates ORD-00047, when the model call times out, or is refused on the routine tier and again on the upper tier, then the case shows "Rules only", the rule engine's finding and a rules-only draft, and its proposal is the rules' own, which goes to a person only if the rules' plan sends it to one (BRD R-35).
- AC-2. Given that failed call, when the evaluation report is produced, then the call is listed as a failure and never scored or shown as the agent's opinion.

---

## UC-12 Read the period's revenue from the money received

**Goal.** The person who does the books gets the period's revenue for each channel, and for all channels, rebuilt from the money that actually arrived, with every line traceable to orders, so the period can be closed without assembling it by hand (BRD pain PP01).

**Actor.** Merchant accountant (primary); merchant owner.

**Trigger.** The user opens screen 8 Period revenue.

**Preconditions.** The user is signed in as a user of the merchant. The data package is loaded and checked against its manifest.

**Main flow.**

1. The user opens the period revenue view: one column per channel, then all channels.
2. Each column starts from the sales money received; adds back the payment fee, the commission, the contract deduction, the shipping paid by the seller and any late delivery penalty; subtracts the platform subsidy and the shipping paid by the buyer; and adjusts for cancellations and refunds, money on the way, unresolved shortfalls and overpayments, and the cash-day reporting convention. The lines add up to the channel's revenue for the period.
3. The user opens an amount and sees the orders behind it, with a total equal to the amount.
4. The user reads the last column, which totals the same lines over the channels.
5. The user saves the view as a file for Excel, to work on the period's declaration.

**Alternate flows.**

- A1. The channel's contract carries the payout deduction of 150 bps of the data package (`withholding_bps = 150`, rule B-07): the line is labelled a contract deduction, not tax.
- A2. The bank statement holds credits that are not sales (money the owner paid in, bank interest, personal transfers, credits of unknown source): they are listed apart and stay out of revenue; a credit of unknown source is flagged for checking (BR-08).

**What the product never does.** It never presents the view as a tax return, never calls the 150 bps deduction a tax, and never counts money that is not sales as revenue.

### Stories

**US-49.** As a merchant accountant, I want the period's revenue rebuilt from the money received for each channel, so that I can close the period without assembling it by hand.

- AC-1. Given I am signed in as the accountant of MCH-018, when I open screen 8 for the data period 1 September to 2 December 2026, then the Website column shows sales money received 5,849,025, payment fee +211,095, shipping paid by the buyer −830,000, money on the way +341,990 and unresolved shortfall +1,853,890, which add up to a revenue of VND 7,426,000; the POS column adds up to 5,799,000 and "All channels" to 13,225,000.
- AC-2. Given the same view, when I open any line, then the orders behind it are listed and their amounts add up to the line.
- AC-3. Given the same view, when I read the column "All channels", then each of its lines equals the sum of that line over the channels.
- AC-4. Given the same view, when I choose "Download for Excel", then the file holds the same lines and columns as whole numbers, every column still adds up to its revenue, an amount that rests on an assumption keeps its label, every order is listed with its share of each line, and the credits that are not sales come last.

**US-50.** As a merchant owner, I want money that is not sales kept out of revenue, so that my own top-ups and the bank's interest do not inflate the period.

- AC-1. Given I am signed in as the owner of MCH-018, when I open the period revenue view, then the owner's top-ups, VND 80,000,000, and the bank interest, VND 235,000 (`docs/generated/figures.md`, section 8), are listed apart from revenue and are part of no line of the bridge.
- AC-2. Given a credit of unknown source in the merchant's statement (none in the organisers' data; tested on the mini data set), when I open the view, then the credit is listed apart as "Unknown origin", marked "To verify" and not counted as revenue.

**US-51.** As a merchant accountant, I want the 150 bps deduction named for what it is, so that nobody reads it as tax.

- AC-1. Given I am signed in as a user of MCH-001, whose GrabFood contract CTR-0010 carries `withholding_bps = 150`, when I open the period revenue view, then the GrabFood column shows VND 80,985 on the line "Contract deduction" (rule B-07), explained as "It is not a tax.", and the view says that it does not replace the tax return.

---

## UC-13 Follow a case until it closes

**Goal.** Every case the product raises is followed until the money and the books close it, so that a claim or a refund is not dropped once it has been approved (BRD pains PP02, PP04 and PP05).

**Actor.** Merchant accountant (primary); the merchant's approvers.

**Trigger.** A proposal is drafted, or the user opens the list of open cases on screen 5.

**Preconditions.** The user is signed in as a user of the merchant. The data package is loaded.

**Main flow** (situation 1, ORD-00047 at MCH-018):

1. The case of ORD-00047 is awaiting approval as soon as its proposal is drafted, a draft only if an approver returns the proposal, and approved when the approval is given.
2. The accountant exports the pack, sends it outside the product and confirms the sending; the case is sent. The product itself sends nothing.
3. Screen 5 lists the case among the open cases with the number of days it has been open.
4. A bank credit that matches the claim arrives on the statement: from the party the claim was sent to, for the exact amount, on or after the day it was sent. The case closes and names the credit. Partners' replies are recorded by a person.

**Alternate flows.**

- A1. No matching credit arrives: an approver closes the claim with a reason, and the case records the approver and the reason.
- A2. A cancellation, return or refund (situation 2, ORD-00373 at MCH-011): the case has four legs: the customer refunded exactly once, fees and deductions recovered, books (and invoice) corrected, and the chargeback answered. An approver can close it once each leg is done or marked not applicable with a note.

**Exception flows.**

- E1. An approver tries to close a claim with no matching credit and no reason: `422 VALIDATION_ERROR`, and the case stays sent.
- E2. An approver tries to close a reversal with a leg still open: `409 INVALID_STATE`; screen 4 lists each leg with its state.
- E3. Bank staff or a user of another merchant tries to close a case: `403 FORBIDDEN_MERCHANT`, and the case is unchanged. The agent has no route to it.

**What the product never does.** It never sends anything to a partner, never closes a claim without a matching credit or an approver's reason, and never refunds a customer twice.

### Stories

**US-52.** As a merchant accountant, I want each case to carry its state from draft to closed and the days it has been open, so that I know what is still open.

- AC-1. Given the proposal for ORD-00047 is approved and exported, when I confirm that I sent it, then the case is sent, my name and the time are recorded, and screen 5 lists it among the open cases with the days it has been open: calendar days since the proposal was created, 0 on that day.
- AC-2. Given the same case, when it moves to sent, then no message has gone from the product to any partner.

**US-53.** As a merchant owner, I want a claim closed only when the money arrives or an approver closes it with a reason, so that a claim is never dropped quietly.

- AC-1. Given the claim of ORD-00047 is sent, when a later statement holds exactly one credit from J&T Express for VND 418,460, booked on or after the day the claim was sent and not already explained by another order, then the case closes and names the credit; when two credits fit, it stays open for a person. The delivered data end on 2 December 2026, before any claim is sent, so the tests use ORD-0043 of the mini data set, a J&T Express claim of VND 383,000, and add its credit.
- AC-2. Given the same claim with no matching credit, when an approver closes it without a reason, then the answer is `422 VALIDATION_ERROR` and the case stays sent; when the approver gives a reason, then the case closes with the approver's name and the reason.
- AC-3. Given the same claim, when bank staff or a user of another merchant tries to close it, then the answer is `403 FORBIDDEN_MERCHANT` and the case is unchanged.

**US-54.** As a merchant accountant, I want a refund case closed only when its four legs are done or not applicable, so that the customer, the fees, the books and any chargeback all agree.

- AC-1. Given the refund of VND 931,000 for ORD-00373 is sent, when the customer is refunded once, the fees and deductions are recovered and the books (and invoice) are corrected, and the chargeback leg is neither answered nor marked not applicable, then closing answers `409 INVALID_STATE` and screen 4 shows "Answer the chargeback" as "Not done".
- AC-2. Given the same case, when the chargeback leg is marked not applicable with a note and an approver then closes the case, then its state is `CLOSED` and one `PROPOSAL_CLOSED` event is written; marking the leg not applicable without a note answers `422 VALIDATION_ERROR`.
- AC-3. Given the customer leg is already done, when a second refund of the same case is recorded, then the answer is `409 INVALID_STATE` and no event is written.

---

## Story summary and state today

"Built" means the behaviour exists in the submitted version (tag `r2-submission`) and a named test checks it. The evidence is in the matching row of [rtm.md](rtm.md), where tests that need the data package are marked.

| Story | BRD | Screen | Matrix row | State today |
|---|---|---|---|---|
| US-01 | BR-09 | 3 Orders | RTM-09 | Built: `backend/tests/api/test_ac_engine.py`: `test_ac7_the_known_orders` (net and date of all four demonstration orders); `backend/tests/api/test_ac_forecast_derivation.py`: `test_ac7_data_the_moved_flags_agree_with_the_clock_start` and `test_ac7_data_base_day_plus_sla_is_the_expected_date_for_every_priced_forecast` (the derivation of every order); `backend/tests/api/test_ac_engine.py`: `test_us01_the_panel_values_of_the_late_order_and_of_the_waiting_one` (every value of the panel for ORD-00047 and ORD-02186); `orders.test.tsx` (the panel). All four backend tests need the data package |
| US-02 | BR-09 | 3 Orders | RTM-09 | Built: `backend/tests/api/test_ac_engine.py`: `test_ac7_blank_orders_carry_a_reason_in_every_merchant` (needs the data package) |
| US-03 | BR-11 | 3 Orders | RTM-11 | Built: `frontend/src/acceptance/apiOrders.test.tsx`, "API AC-3 an order whose isException is null says it is not assessed yet, and is not shown as matched" and "API AC-2 the exceptions-only filter shows the normal empty state, not an error" |
| US-04 | BR-09 | 3 Orders | RTM-09 | Built: `orders.test.tsx`, "AC-4 shows the label of an order that carries one"; `robustness.test.tsx`, "AC-4 the label shows in the fee breakdown section of the panel as well as next to the net"; `backend/tests/core/test_ac_forecast.py`: `test_ac5_only_those_four_orders_carry_the_label` (needs the data package) |
| US-05 | BR-01, BR-06, BR-18 | 2 Overview | RTM-01, RTM-06, RTM-18 | Built: `GET …/overview` answers the earned and received amounts and the three piles in engine mode (`backend/tests/api/test_ac_routes_measures.py`, the MCH-018 and MCH-011 figures need the data package), and screen 2 shows them (`frontend/src/acceptance/uiOverview.test.tsx`: "UI AC-10 the values are earnedVnd, receivedVnd, owed.totalVnd and held.totalVnd", "UI AC-12 the legend shows the count and the amount of "Đã đối soát khớp"" and the two tests after it). AC-2 built: screen 2 shows the piles as a ring with the count of each and the amount of the reconciled and not-yet-due piles (the needs-action pile names what it covers: Shortfall, Overpayment and Ledger mismatch), and the name of each pile opens the Orders list of exactly the orders it counts (`frontend/src/acceptance/uiOverview.test.tsx`: "UI AC-12 each pile opens the orders it counts"; for every merchant of the package, `backend/tests/api/test_ac_routes_orders.py`: `test_ac24_org_every_linked_count_is_the_length_of_its_list`; `frontend/e2e-walk/situations.spec.ts`: "Merchant view: MCH-018, the overview and the channel recommendation with the VPBank service"); ORD-02186 is also reached from "Expected receipts" on the cut-off day (`frontend/src/acceptance/uiOverview.test.tsx`: "UI AC-14 under the buttons the pressed day's orders read: code, "dự kiến … · hạn …", amount"; `frontend/e2e-walk/situations.spec.ts`: "D3 not lost, nothing to chase: ORD-02186 waits and has no button anywhere") and ORD-00047 from the To do list (`frontend/e2e-walk/situations.spec.ts`: "D1 money at risk: ORD-00047, claim the carrier, approve, export"). AC-3 built: the shortfall figure links to the To do list (`frontend/src/acceptance/overviewLeads.test.tsx`: "the money still owed leads, with what it is made of beside it and a plain link to the open items"), which keeps the rules' order (`frontend/src/acceptance/uiWork.test.tsx`: "UI AC-26 the results page, awaiting ones first, then the proposed ones in the API's order, each once"; `backend/tests/api/test_ac_routes_findings.py`: `test_ac39_org_the_held_customer_money_is_first_the_larger_first`), and ORD-00373 opens from it (`frontend/e2e-walk/situations.spec.ts`: "D2 customer money: ORD-00373, held, refund, two different approvers"). The walk needs the data package |
| US-06 | BR-07 | 2 Overview | RTM-07 | Built: the rule engine keeps owed and held apart with their labelled parts for the whole package (`backend/tests/core/test_ac_causes_totals.py`: `test_exceptions_owed_to_merchants_and_held_for_customers_equal_the_study`, `test_each_labelled_part_equals_the_study`, both need the data package); per merchant served by `GET …/overview` (`backend/tests/api/test_ac_routes_measures.py`, needs the data package); screen 2 shows the two figures apart, the held amount with no minus sign and each labelled part under its figure (`frontend/src/acceptance/uiOverview.test.tsx`: "UI AC-10 the values are earnedVnd, receivedVnd, owed.totalVnd and held.totalVnd", "UI AC-10 the held amount is shown without a minus sign, and no figure carries one", "UI AC-10 a non-zero projected part is listed under its figure with its dashed label" and the three tests after it) |
| US-07 | BR-28, BR-29 | Every screen | RTM-31, RTM-32 | Built: AC-1 and AC-2 (`backend/tests/api/test_ac_routes_seam.py`: `test_ac97_mini_a_user_of_another_merchant_gets_403_and_nothing_changes`; `backend/tests/api/test_ac_routes_orders.py`: `test_ac98_mini_another_merchants_order_through_the_own_path_is_404`; and on sample data `backend/tests/api/test_ac_errors.py`: `test_ac4_another_merchant_is_403_forbidden_merchant`, `test_ac4_another_merchants_order_through_the_own_path_is_404`); AC-3 (`backend/tests/api/test_ac_personal_data.py`: `test_ac10_no_model_has_a_personal_field`; `backend/tests/api/test_ac_personal_data_package.py`: `test_ac107_no_answer_before_or_after_the_writes_holds_a_value_of_a_personal_column`, which walks every merchant route and the writes on the mini data set) |
| US-08 | BR-12, BR-13, BR-15 | 4 Case file, Summary | RTM-12, RTM-15, RTM-33 | Built: the Summary tab shows the cause, the kind, the amount and the team that answers for the finding (`frontend/src/acceptance/uiCase.test.tsx`: "UI AC-17 the facts name the kind, the cause by its name (never its code), the priority and the agreement of the investigation", "UI AC-17 the facts name the team that answers for the finding"); on ORD-00047 the net of VND 418,460, the carrier fee of VND 17,540 and the carrier operations team (`frontend/e2e-walk/situations.spec.ts`: "D1 money at risk: ORD-00047, claim the carrier, approve, export", needs the data package) |
| US-09 | BR-09, BR-32 | 4 Case file, Summary | RTM-09, RTM-38 | Built: the Summary tab takes the amount due apart, each part with its sign and each fee with its rate, its base and its fixed part (`frontend/src/acceptance/uiCase.test.tsx`: "UI AC-17 the amount due is taken apart: each part with its sign, each fee with the contract rate, and the total"); the parts add up to the amount due on every order of the package, and each fee equals the terms of its contract row (`backend/tests/api/test_working_shown.py`, the package half needs the data package). The date steps of AC-2 are on the same tab (`frontend/src/acceptance/uiCase.test.tsx`: "UI AC-17 the date steps come in order, each with its date", "UI AC-17 the base day says why it moved: a day that is not a working day"). Both on ORD-00047: `frontend/e2e-walk/situations.spec.ts`: "D1 money at risk: ORD-00047, claim the carrier, approve, export", needs the data package |
| US-10 | BR-17, BR-28 | 4 Case file, Evidence | RTM-17, RTM-31 | Built: the API lists each record once with its mapped kind and no personal field (`backend/tests/api/test_ac_routes_orders.py`: `test_ac30_mini_every_order_detail_answers_with_mapped_evidence`): the records the finding cites, or on an order with no finding its own records (order, payments, payout lines, bank credit, refunds), with the shipment of a cash-on-delivery order, the books row and the contract row the amount due is priced on (`backend/tests/api/test_evidence_trail.py`, which also compares every value with its source row; `test_us10_the_evidence_of_a_claim_is_the_payment_the_waybill_the_books_and_the_contract` needs the data package). The Evidence tab shows one row per record with its kind, id, time, amount, partner reference and status, then the credit that is missing (`frontend/src/acceptance/uiCase.test.tsx`, UI AC-18; on ORD-00047, `frontend/e2e-walk/situations.spec.ts`: "D1 money at risk: ORD-00047, claim the carrier, approve, export", needs the data package) |
| US-11 | BR-35 | 4 Case file, AI analysis | RTM-36, RTM-C4 | Built: AC-1: investigations are stored and served by `GET …/investigations/{investigationId}`, and the AI analysis tab shows the hypotheses with their evidence for and against and each check with its outcome (`frontend/src/acceptance/uiCase.test.tsx`: "UI AC-19 the hypotheses: statement, status, evidence for and against, each reference as a row of record, field and value", "UI AC-19 each checker rule shows with its outcome"); the agent was run over every exception of the organisers' data on 17 December 2026 (`docs/generated/agent-eval.md`), and its investigation of ORD-02095 is told in `docs/generated/agent-cases.md`; the store itself is not committed, so a fresh clone holds no stored run. AC-2: the Summary tab shows the fee taken beside the fee in the books, each with its rate and contract, and the difference (`frontend/src/acceptance/uiCase.test.tsx`: "UI AC-17 an amount missing from the books shows what the payout took beside what the books carry"; `backend/tests/api/test_working_shown.py`: `test_org_what_the_books_miss_is_shown_beside_what_the_payout_took`, needs the data package). AC-3: `frontend/src/acceptance/uiCase.test.tsx`: "UI AC-17 the facts name the kind, the cause by its name (never its code), the priority and the agreement of the investigation"; the cause and the kind of ORD-02095 in `frontend/e2e-walk/situations.spec.ts`: "D4 books wrong, money right: ORD-02095, a book correction by two people", needs the data package |
| US-12 | BR-35 | 4 Case file | RTM-C4 | Built: the three criteria are tested on their own orders (`backend/tests/guard/test_check_named_orders.py`: `test_us12_a_claim_on_the_provider_for_a_fee_that_is_right_is_rejected_by_c5`, `test_us12_a_digit_outside_a_reference_is_rejected_by_c3`, `test_us12_a_record_of_another_merchant_is_rejected_by_c9_and_logged`, need the data package) and every rule on mini orders (`backend/tests/guard/test_check_action.py`, `backend/tests/guard/test_check_text.py`); a rejected answer is never shown (`backend/tests/batch/test_case.py`: `test_ac83_a_rejected_answer_is_never_shown_live`), and the AI analysis tab lists each checker rule with its outcome (`frontend/src/acceptance/uiCase.test.tsx`: "UI AC-19 each checker rule shows with its outcome") |
| US-13 | BR-36 | 4 Case file, pair view | RTM-39 | Built: finding built and tested; the Summary tab shows the two orders side by side, each with its channel, provider, amount due, amount received and difference, marked as resting on conflicting evidence (`frontend/src/acceptance/uiCase.test.tsx`: "UI AC-23 both orders show side by side: code as a link, channel, provider, entitlement, received, difference"; on ORD-01482 and ORD-01483, `frontend/e2e-walk/situations.spec.ts`: "Edge: ORD-01482 and ORD-01483, a pair that needs a person before anything can be approved", needs the data package), and what holds whichever link is right ("UI AC-23 what holds whichever link is right shows only when the API gives it"; `backend/tests/api/test_working_shown.py`: `test_us13_one_delivered_sale_is_unpaid_whichever_link_is_right`, on the 8 pairs of the data package). The two hypotheses with their records are on the AI analysis tab when an investigation is stored ("UI AC-19 the pair's two unresolved hypotheses both show", "UI AC-19 the conclusion that holds under all hypotheses shows when the API gives it") |
| US-14 | BR-36 | 4 Case file | RTM-39 | Built: AC-1 and AC-2 in the workflow store (`backend/tests/workflow/test_ac_determinations.py`: `test_ac6_a_customer_addressed_proposal_without_a_determination_is_refused`, `test_ac6_a_proposal_not_addressed_to_a_customer_waits_instead_of_being_refused`); AC-3 in the checker (`backend/tests/guard/test_check_action.py`: `test_ac61_each_customer_action_fires_c6_under_a_ban`, `test_ac61_a_customer_recipient_fires_c6_under_a_ban_whatever_the_component`) |
| US-15 | BR-36 | 4 Case file | RTM-39 | Built: AC-1 (`backend/tests/api/test_ac_proposals_determinations.py`: `test_ac69_the_owner_or_the_accountant_records_a_link_answer_on_a_finding_that_awaits_one`, `test_ac69_a_note_is_recorded_and_not_answered_back`); AC-2 (`test_ac70_a_designated_second_approver_is_refused_and_one_access_denied_event_is_kept`); AC-3 (`backend/tests/api/test_ac_proposals_approvals.py`: `test_ac103_bank_staff_are_forbidden_on_every_write_route_with_or_without_consent`, which includes the determination route) |
| US-16 | BR-36, BR-25 | 4 Case file | RTM-39, RTM-28 | Built: AC-1 (`backend/tests/api/test_ac_proposals_command.py`: `test_ac46_nothing_is_stored_for_the_pair_before_an_answer_from_either_order`; `backend/tests/api/test_ac_routes_findings.py`: `test_ac41_mini_the_pair_awaits_a_determination_and_nothing_is_stored_for_it`; `backend/tests/api/test_ac_proposals_approvals.py`: `test_ac63_a_proposal_that_needs_a_determination_is_determination_required`, on a held order that is not a pair); AC-2 (`backend/tests/api/test_ac_proposals_determinations.py`: `test_ac75_a_link_answer_creates_the_link_correction_proposal`); AC-3 (`backend/tests/api/test_us16_deferred_pair.py`: `test_us16_ac3_deferring_the_pair_answers_201_keeps_it_waiting_and_creates_no_proposal`, `test_us16_ac3_the_deferral_is_stored_as_the_answer_for_the_pair`, `test_us16_ac3_creating_proposals_again_afterwards_creates_nothing_for_the_pair`); AC-4 (`backend/tests/api/test_ac_proposals_situations.py`: `test_ac113_and_ac118_two_identifiers_disagree_a_person_answers_and_the_proposal_follows`, whose package half needs the data package) |
| US-17 | BR-35 | 4 Case file, AI analysis | RTM-C4 | In part: AC-1 not built in this version: the agreement of each run is computed (`backend/tests/guard/test_check_action.py`: `test_ac77_any_other_primary_cause_disagrees`), and the AI analysis tab lists each run with its result and says when an answer is not shown (`frontend/src/acceptance/investigationRuns.test.tsx`: "the reason %s is said in words"), but no screen shows the two readings side by side. In the run of 17 December 2026, 16 first answers disagreed with the rule engine; every one was run again on the upper tier, and the latest answers agree on 367 of 367 (`docs/generated/agent-eval.md`). AC-2 built (`backend/tests/api/test_ac_proposals_determinations.py`: `test_ac74_accept_rules_releases_the_held_proposal_with_the_same_id_and_contents`); AC-3 built as the refusal of `ACCEPT_AGENT` on every product path (`test_ac165_accept_agent_is_refused_on_the_route_whoever_sends_it`) |
| US-18 | BR-14, BR-16, BR-24 | 5 Proposals and approvals | RTM-14, RTM-16, RTM-27, RTM-33 | Built: AC-1: the proposal gives the claim, its amount and its one approval with the reason: the amount is not above VND 1,000,000 and the books do not change (`backend/tests/core/test_ac_policy_approval.py`: `test_ac5_the_text_of_the_single_approval_gives_both_reasons_with_the_threshold`; `frontend/src/acceptance/uiCase.test.tsx`: "UI AC-21 the rail shows the action sentence, the amount, the rule text, the approvals and the state on every tab"; on ORD-00047, `frontend/e2e-walk/situations.spec.ts`: "D1 money at risk: ORD-00047, claim the carrier, approve, export", needs the data package); AC-2 and AC-3: `backend/tests/api/test_ac_proposals_situations.py`: `test_ac109_and_ac114_money_at_risk_from_finding_to_verified_export`, whose package half needs the data package; `backend/tests/api/test_ac_proposals_approvals.py`: `test_ac57_the_granted_event_carries_the_amount_the_number_and_the_rule`; `backend/tests/core/test_ac_policy_data.py`: `test_ac10_situation_1_a_claim_to_the_carrier_with_one_approver`, needs the data package |
| US-19 | BR-16, BR-25 | 5 Proposals and approvals | RTM-16, RTM-28 | Built: AC-1 to AC-3 in the rule engine (`backend/tests/core/test_ac_policy_approval.py`: `test_ac5_the_number_of_approvals_and_the_rule`) and on all 351 stored proposals of the package, which cover both sides of the threshold with and without a change to the books (`backend/tests/api/test_ac_proposals_situations.py`: `test_us19_two_approvals_exactly_when_the_books_change_or_the_amount_is_above_a_million`, needs the data package); AC-4 in the workflow store (`backend/tests/workflow/test_ac_proposals.py`: `test_ac2_a_count_that_contradicts_the_rule_or_the_books_is_refused`; `backend/tests/workflow/test_t13_approvals_at_the_boundary.py`: `test_t13_a_single_approval_above_one_million_is_refused_by_the_store`, test T13) |
| US-20 | BR-24 | 5 Proposals and approvals | RTM-27 | Built: AC-1 (`backend/tests/api/test_ac_proposals_approvals.py`: `test_ac62_the_same_person_repeating_the_same_decision_is_already_decided`); AC-2 (`test_ac64_after_a_restart_on_a_changed_copy_the_proposal_reads_changed_and_cannot_be_decided`); AC-3 (`test_ac66_two_approvers_at_once_on_a_one_approval_proposal_record_exactly_one`) |
| US-21 | BR-23, BR-24 | 5 Proposals and approvals | RTM-26, RTM-27 | Built: AC-1 (`backend/tests/api/test_ac_proposals_approvals.py`: `test_ac103_bank_staff_are_forbidden_on_every_write_route_with_or_without_consent`); AC-2 (`backend/tests/workflow/test_ac_roles.py`: `test_ac5_role_table`, whose rows include the agent and the system) |
| US-22 | BR-18, BR-25, BR-38 | 5 To do; 4 Case file | RTM-18, RTM-28, RTM-34 | Built: AC-1 built and tested; the refund, book entry, two approvals and clock date of AC-3 and AC-4 are decided in the rule engine (`backend/tests/core/test_ac_policy_data.py`: `test_ac10_situation_2_a_refund_and_a_book_entry_with_two_approvers`, needs the data package) and served with the proposal (`backend/tests/api/test_ac_proposals_situations.py`: `test_ac110_customer_money_with_two_different_approvers_on_the_organisers_package`, needs the data package; `test_ac115_the_double_capture_on_mini_is_approved_by_two_people_in_either_order`); the queue order of AC-2 is served by the API (`backend/tests/api/test_ac_routes_findings.py`: `test_ac39_org_the_held_customer_money_is_first_the_larger_first`, needs the data package) and kept by screen 5 To do (`frontend/src/acceptance/uiWork.test.tsx`: "UI AC-26 the results page, awaiting ones first, then the proposed ones in the API's order, each once"); the Proposal tab shows the components, the journal lines, the reference dates and the proposal summary, whose clock sentence names its source (`backend/tests/core/test_ac_policy_wording.py`: `test_ac9_every_legal_sentence_names_its_source_in_each_language`; on ORD-00373, `frontend/e2e-walk/situations.spec.ts`: "D2 customer money: ORD-00373, held, refund, two different approvers", needs the data package) |
| US-23 | BR-25 | 5 Proposals and approvals | RTM-28 | Built: AC-1 and AC-4 (`backend/tests/api/test_ac_proposals_approvals.py`: `test_ac58_two_approvals_by_two_different_approvers_in_either_order`; `backend/tests/api/test_ac_proposals_situations.py`: `test_ac110_customer_money_with_two_different_approvers_on_the_organisers_package`, which also covers AC-2 and needs the data package); AC-2 and AC-3 (`backend/tests/api/test_ac_proposals_approvals.py`: `test_ac59_the_person_who_gave_the_first_approval_cannot_decide_again`) |
| US-24 | BR-25 | 5 Proposals and approvals | RTM-28, RTM-36 | Built: AC-1 and AC-2 (`backend/tests/api/test_ac_proposals_situations.py`: `test_ac112_and_ac117_books_wrong_money_right_second_approver_first_then_the_owner`, whose package half (ORD-02095) needs the data package; `backend/tests/api/test_ac_proposals_approvals.py`: `test_ac58_two_approvals_by_two_different_approvers_in_either_order`) |
| US-25 | BR-17, BR-25 | 4 Case file; 5 Proposals and approvals | RTM-17, RTM-36 | Built: AC-1: the Proposal tab shows the fee taken, the fee in the books and what the books miss, each fee with its rate and its contract, right above the journal lines (`frontend/src/acceptance/uiCase.test.tsx`: "UI AC-17 an amount missing from the books shows what the payout took beside what the books carry", which reads both tabs); AC-2: the journal lines are on the same tab as the rules' draft (`frontend/src/acceptance/uiCase.test.tsx`: "UI AC-20 the journal lines table has account, debit, credit and order, and no total of its own"), and no claim is proposed (`backend/tests/api/test_ac_proposals_situations.py`: `test_ac112_and_ac117_books_wrong_money_right_second_approver_first_then_the_owner`, whose package half needs the data package). Both on ORD-02095: `frontend/e2e-walk/situations.spec.ts`: "D4 books wrong, money right: ORD-02095, a book correction by two people", needs the data package |
| US-26 | BR-25 | 5 Proposals and approvals | RTM-28 | Built: the API marks the proposal once its lone approver has approved it (`backend/tests/api/test_ac_proposals_approvals.py`: `test_us26_a_lone_approver_is_told_that_a_second_one_must_be_named`, on a mini merchant left with one user); the approver reads that a second approver must be named in the decision panel (`frontend/src/acceptance/uiCase.test.tsx`) and on the row's buttons (`frontend/src/acceptance/uiWork.test.tsx`: "US-26 the proposal of a lone approver says on its buttons that a second approver must be named") |
| US-27 | BR-24, BR-26 | 5 Proposals and approvals | RTM-27 | Built: AC-1 (`backend/tests/api/test_ac_proposals_approvals.py`: `test_ac61_a_rejection_with_no_reason_is_422_and_changes_nothing`); AC-2 (`test_ac60_a_rejection_with_a_reason_from_proposed`) |
| US-28 | BR-26 | 5 Proposals and approvals; 4 Case file, History | RTM-29 | Built: AC-1 (`backend/tests/api/test_ac_proposals_approvals.py`: `test_ac108_a_rejection_reason_is_stored_and_answered_exactly_as_typed`); AC-2: the History tab gives the reason under the event, with the person, the role and the time (`frontend/src/acceptance/caseHistory.test.tsx`: "a part of a reversal is named with its status, and a return, a reply and a close give their words"), and the decision rail shows it too; AC-3 (`frontend/src/acceptance/uiCase.test.tsx`: "UI AC-21 the return form asks for no personal data of customers, as the description of its field") |
| US-29 | BR-24 | 5 Proposals and approvals | RTM-27 | Built: AC-1 (`backend/tests/api/test_ac_proposals_export.py`: `test_ac79_a_proposal_that_is_not_approved_cannot_be_exported`); AC-2 (`backend/tests/api/test_ac_proposals_approvals.py`: `test_ac62_the_same_person_repeating_the_same_decision_is_already_decided`, `test_ac62_anyone_else_and_the_opposite_decision_are_invalid_state`); AC-3 (`backend/tests/api/test_case_lifecycle_routes.py`: `test_a_returned_case_is_back_in_drafting_and_is_resubmitted_as_a_new_proposal`) |
| US-30 | BR-11, BR-33 | 6 Receivables | RTM-35, RTM-44 | Built: AC-1 and AC-3 (`backend/tests/core/test_assess_data.py`: `test_assess_ac7_no_loss_no_chase_in_transit_expected_2_december_grace_to_3_december`; `backend/tests/core/test_ac_policy_data.py`: `test_ac11_there_are_367_exceptions_220_waiting_orders_and_1813_matched`; both need the data package); AC-2: screen 6 lists each waiting order with its status, what is still due, the expected date, the last day of grace and the date to look again, under the note that no action is needed (`frontend/src/acceptance/uiWork.test.tsx`: "UI AC-27 each row: the code as a link, status, channel, provider, still due, expected, deadline and the day to look again", "UI AC-27 the sentence above the table explains both statuses, and the sidebar entry is "Các khoản phải thu""; on ORD-02186, `frontend/e2e-walk/situations.spec.ts`: "D3 not lost, nothing to chase: ORD-02186 waits and has no button anywhere", needs the data package); AC-4 (`backend/tests/core/test_ac_policy_data.py`: `test_us30_the_waiting_order_becomes_a_claim_on_the_carrier_once_grace_has_ended`, needs the data package); AC-5: the rules (`test_ac10_the_one_cash_on_delivery_order_not_yet_delivered_has_no_date`, on ORD-02400, needs the data package) and the screen (`frontend/src/acceptance/uiWork.test.tsx`: "UI AC-27 with no date to look again the reason is given in its place, not a date or an empty cell", "UI AC-27 no row has a button") |
| US-31 | BR-03, BR-14, BR-33 | 6 Receivables; 9 Measures | RTM-03, RTM-14, RTM-35, RTM-44 | Built: AC-1 built in the rule engine (`backend/tests/core/test_ac_policy_data.py`: `test_ac10_situation_3_no_action_wait_and_look_again_on_4_december`, needs the data package); AC-2 built (`frontend/src/acceptance/uiCase.test.tsx`: "UI AC-25 no button of any kind shows for the order, on any tab"; `frontend/src/acceptance/uiWork.test.tsx`: "UI AC-27 no row has a button"; on ORD-02186, `frontend/e2e-walk/situations.spec.ts`: "D3 not lost, nothing to chase: ORD-02186 waits and has no button anywhere", needs the data package); AC-3 built: the rate leaves the waiting orders out (`backend/tests/core/test_ac_measures.py`) and screen 9 shows it over the due orders (`frontend/src/acceptance/uiChannels.test.tsx`: "UI AC-29 a channel row shows orders, due, money matched and fully matched as n/m with the percentage, fees, rates, days, owed and held"), and each rate opens the due orders it is taken over, 53 for MCH-018 without its 6 waiting orders (`backend/tests/api/test_ac_routes_orders.py`: `test_us31_the_due_orders_behind_a_match_rate_leave_the_waiting_ones_out`, needs the data package; `frontend/e2e-walk/situations.spec.ts`: "Merchant view: MCH-018, the overview and the channel recommendation with the VPBank service") |
| US-32 | BR-33, BR-35 | 4 Case file | RTM-35, RTM-C1 | Built: both criteria are tested on ORD-02186 (`backend/tests/guard/test_check_named_orders.py`: `test_us32_a_claim_on_money_still_on_its_way_is_rejected_by_c4`, `test_us32_a_text_that_calls_the_waiting_money_lost_is_replaced_under_c11`, need the data package) and on in-window mini orders (`backend/tests/guard/test_check_action.py`: `test_ac60_every_chasing_component_inside_the_window_fires_c4_and_only_c4`; `backend/tests/guard/test_check_text.py`: `test_ac57_the_loss_sentence_fires_c11_on_a_plan_inside_its_window`); a rejected answer is never shown and a replaced text shows the stand-in (`backend/tests/batch/test_case.py`: `test_ac83_a_rejected_answer_is_never_shown_live`, `test_ac83_a_replaced_text_shows_the_stand_in_and_does_not_run_again`) |
| US-33 | BR-11 | 6 Receivables; 4 Case file | RTM-11, RTM-44 | Built and tested in the rule engine (`backend/tests/core/test_ac_causes_window.py`: `test_money_above_what_is_owed_inside_the_window_is_excess_at_once`, `test_a_short_payout_inside_the_window_is_in_transit_for_the_part_still_due`, `test_a_short_payout_inside_the_window_with_another_finding_keeps_both`, `test_an_order_paid_in_full_inside_its_window_is_matched`, `test_money_above_what_is_owed_outside_the_window_is_excess`, `test_a_short_payout_outside_the_window_is_a_loss`); screens 6 and 4 are built (US-30, US-31) |
| US-34 | BR-17, BR-23 | 5 Proposals and approvals | RTM-17, RTM-26 | Built: AC-1 (`backend/tests/api/test_ac_proposals_export.py`: `test_ac76_exporting_an_approved_proposal_answers_one_pack_and_moves_it_to_exported`, `test_ac76_the_pack_names_both_approvals_with_role_and_display_name`, `test_ac76_the_evidence_record_ids_are_those_of_the_stored_snapshot_in_order`, `test_ac76_a_one_approval_proposal_exports_with_one_approval_and_no_entry`; `backend/tests/api/test_ac_proposals_situations.py`: `test_ac109_and_ac114_money_at_risk_from_finding_to_verified_export`, whose package half, ORD-00047, needs the data package); AC-2 (`backend/tests/api/test_ac_proposals_export.py`: `test_ac80_an_approver_who_did_not_approve_may_export_and_one_event_is_written`; `backend/tests/workflow/test_ac_state_machine.py`: `test_ac3_export_of_an_approved_proposal_returns_the_pack_and_sends_nothing`); AC-3 (`frontend/src/acceptance/proposalLetter.test.tsx`: "cannot be printed or copied before it is approved", "is copied as text, with its references and the sender's name"; `backend/tests/core/test_letter.py`: `test_the_claim_on_a_carrier_names_the_waybill_the_dates_and_the_net`, `test_every_external_proposal_of_the_package_has_a_letter_that_can_be_sent` (on ORD-00047, needs the data package); `backend/tests/api/test_proposal_letter.py`: `test_a_later_answer_does_not_change_a_letter_someone_has_approved`) |
| US-35 | BR-26 | 5 Proposals and approvals | RTM-29 | Built: AC-1, AC-3 and AC-5 (`backend/tests/api/test_ac_proposals_export.py`: `test_ac77_the_head_is_the_export_event_of_the_merchants_list`, `test_ac78_exporting_again_by_any_approver_answers_the_same_pack_and_writes_nothing`; `backend/tests/workflow/test_ac_anchor.py`: `test_ac8_the_command_reports_a_cut_tail_and_leaves_the_file_alone` for AC-3's exact line); AC-2 (`backend/tests/api/test_ac_proposals_export.py`: `test_ac77_the_head_is_found_by_audit_verify_in_the_merchants_own_trail`; the exact line: `backend/tests/api/test_us35_audit_verify_merchant_line.py`: `test_us35_ac2_the_merchants_head_is_confirmed_in_one_exact_line_and_the_exit_is_zero`); AC-4 (`backend/tests/workflow/test_us35_audit_verify_lines.py`: `test_us35_ac4_a_trail_of_seven_with_the_third_removed_is_reported_at_the_fourth`, `test_us35_ac4_the_gap_is_reported_at_the_event_after_it_wherever_it_is`) |
| US-36 | BR-23, BR-24 | 5 Proposals and approvals | RTM-26 | Built: AC-1 (`backend/tests/api/test_ac_proposals_export.py`: `test_ac79_a_proposal_that_is_not_approved_cannot_be_exported`); AC-2 (`backend/tests/workflow/test_ac_audit.py`: `test_ac3_export_is_refused_when_one_of_two_approvals_is_missing`) |
| US-37 | BR-19, BR-31 | 10 Advice | RTM-19, RTM-37 | Built (rules only): AC-1 and AC-2 (`backend/tests/core/test_ac_recommend.py`, `backend/tests/api/test_ac_routes_recommendation.py`; on the data package, `backend/tests/core/test_ac_recommend_data.py`: `test_ac1_one_verdict_per_listed_channel`, `test_mch_018_web_moves_cod_to_vietqr`, `test_mch_018_pos_is_kept_with_its_blocks`, `test_mch_011_web_moves_cod_to_vietqr`, `test_mch_011_verdicts`) and screen 10 shows them (`frontend/src/acceptance/uiChannels.test.tsx`: "UI AC-30 one card per verdict and per merchant verdict, each with its channel and its reason in the screen language"). AC-3: a recommendation with a missing channel, one too many or two verdicts for one is refused (`backend/tests/core/test_ac_recommend.py`: `test_ac37_a_missing_channel_raises`, `test_ac37_an_extra_channel_raises`, `test_ac37_two_verdicts_for_one_channel_raise`). The agent writes no channel advice |
| US-38 | BR-20, BR-21 | 10 Advice | RTM-20 to RTM-23 | Built: the loader, the blocks and their comparison (`backend/tests/core/test_ac_vpbank.py`, `backend/tests/core/test_ac_recommend.py`); on MCH-018, `frontend/e2e-walk/situations.spec.ts`: "Merchant view: MCH-018, the overview and the channel recommendation with the VPBank service" (needs the data package); screen 10 shows each block with its service, its figures, its ranking and what would make VPBank the better choice, each figure with its source, "Published" and its date or the chip "Assumption" (`frontend/src/acceptance/uiChannels.test.tsx`: "UI AC-30 a VPBank block shows its service, the figures of its comparison, the ranking and betterIfText, once", "UI AC-30 the source column and the Giả định chip: "Hợp đồng", "Công bố {date}" linking the source, and "Giả định"") |
| US-39 | BR-21, BR-22 | 10 Advice | RTM-23, RTM-25 | Built: AC-1 (`backend/tests/core/test_ac_vpbank.py`: `test_ac15_vpbank_is_costlier_than_a_zero_cost_contracted_rail`; `backend/tests/core/test_ac_recommend_data.py`: `test_ac15_the_blocks_by_ranking`, needs the data package); AC-2 (`backend/tests/core/test_ac_vpbank.py`: `test_ac12_doubling_the_contract_fees_changes_no_vpbank_figure`); AC-3 (`backend/tests/core/test_ac_vpbank.py`: `test_ac15_an_assumed_fee_is_not_ranked_and_the_same_fee_published_is`). The criteria are about the ranking, which screen 10 shows (US-38) |
| US-40 | BR-19 | 9 Measures; 10 Advice | RTM-19 | Built (rules only): rates carry their counts and the low-volume mark (`backend/tests/core/test_ac_measures.py`; the published low-volume lists of MCH-018 and MCH-011 in `backend/tests/core/test_ac_measures_data.py`, `test_ac8_low_volume_lists_of_mch_018` and `test_ac8_low_volume_lists_of_mch_011`); screen 9 marks the row (`frontend/src/acceptance/uiChannels.test.tsx`: "UI AC-29 only the row with lowVolume carries the "Ít dữ liệu" chip"). Below 5 settled orders a channel gets "not enough data" and nothing else, a provider is never named in a change, and carriers are judged together (`backend/tests/core/test_ac_recommend.py`: `test_ac5_four_settled_orders_give_only_not_enough_data_and_five_do_not`, `test_ac6_a_provider_with_few_settled_orders_is_never_named_in_a_cheaper_candidate`, `test_ac6_a_pool_of_four_orders_due_gives_no_cod_rule_and_five_does`); neither merchant has a channel with that verdict |
| US-41 | BR-27 | 11 Sharing with the bank | RTM-30 | Built: AC-1 and AC-2 in the workflow store and the consent routes; AC-3: screen 11 shows each purpose with its status, what is shared under it and what is not, and the owner's "Withdraw" button (`frontend/src/acceptance/uiChannels.test.tsx`: "UI AC-32 it asks for the consents and shows each purpose with its status and the date it was set, with no raw code", "UI AC-32 each purpose says what is shared under it and what is not", "UI AC-32 the owner sees "Đồng ý chia sẻ" and "Rút lại"") |
| US-42 | BR-27 | 11 Sharing with the bank | RTM-30 | Built: AC-1 and AC-2 (`backend/tests/api/test_ac_routes_governance.py`: `test_ac84_an_accountant_or_second_approver_is_refused_with_one_access_denied_event`); AC-3 (`test_ac85_a_body_the_model_refuses_is_422_and_nothing_changes`, `test_ac85_a_blank_text_version_names_its_field_and_message`) |
| US-43 | BR-27 | `/bank`; 12 Businesses and Business summary | RTM-30 | Built: AC-1's page (`frontend/src/acceptance/apiBank.test.tsx`, which also checks that no merchant's orders are requested), and its list is served by the API (`backend/tests/api/test_ac_routes_governance.py`: `test_ac87_mini_shared_with_bank_follows_the_latest_advisory_record`; `test_ac87_org_the_bank_list_is_empty_then_holds_the_granting_merchant`, needs the data package). AC-2 and AC-4 (`test_ac88_the_summary_gate_follows_the_stored_grant`; `test_ac88_org_the_gate_is_real_too`, needs the data package; `backend/tests/api/test_ac_errors.py`: `test_ac4_a_merchant_that_has_not_consented_is_403_consent_required` on sample data). AC-3: the owner's grant is stored, the merchant appears on `/bank`, and the summary answers the merchant's totals once it has consented; the advice is the rules-only recommendation (`backend/tests/api/test_ac_not_available.py`: `test_ac148_only_after_the_owners_grant_does_the_bank_summary_answer`; rtm.md section 3, point 18). Screen 12 shows the summary with the channel verdicts and no merchant-level advice (`frontend/src/acceptance/uiChannels.test.tsx`: "UI AC-32 after a grant the bank sees the totals, the ring and the channel verdicts, and no merchant-level advice") |
| US-44 | BR-27 | 11 Sharing with the bank | RTM-30 | In part: AC-1 and AC-2 (`backend/tests/api/test_ac_routes_governance.py`: `test_us44_bank_advice_is_granted_and_withdrawn_without_touching_the_financing_consent`); AC-3 (`test_ac86_the_two_purposes_are_independent_and_precheck_does_not_open_the_summary`); AC-4 not built in this version: no route prepares the verified revenue statement, and the grant of `FINANCING_PRECHECK` is only recorded and shares nothing |
| US-45 | BR-37 | 1 Sign in; every screen | RTM-61, RTM-C7 | Built (`frontend/src/acceptance/shell.test.tsx`: "AC-2 the AI note says the assistant is off when GET /api/meta says so", "AC-2 the AI note also shows on the sign-in screen"; `frontend/src/acceptance/uiShell.test.tsx`: "UI AC-3 when aiAvailable is false a second pill says AI is off and the figures come from the rules", "UI AC-3 when aiAvailable is true there is no "AI is off" pill", "UI AC-3 when dataSource is SAMPLE a pill says the data is sample data and actions are not stored", "UI AC-3 the sign-in page shows the sample pill too") |
| US-46 | BR-37 | 4 Case file | RTM-61, RTM-C4 | Built: AC-1: with no key, `mra agent rules-only` stores the rules' own reading of every exception, with the source `DETERMINISTIC` and no model (`backend/tests/batch/test_rules_only.py`: `test_every_exception_of_every_merchant_gets_the_rules_reading_and_says_so`); the checker accepts it for every exception of the data package (`backend/tests/agent/test_ac_core_join.py`: `test_ac54_the_checker_accepts_every_stand_in_result_for_its_own_decision`), and on ORD-00047 the AI analysis tab carries the label "Rules only" beside the same cause and amount; with no stored investigation the tab says so (`frontend/src/acceptance/uiCase.test.tsx`: "UI AC-19 with no investigation: the no-investigation text, nothing else"). AC-2: the proposal of ORD-00047 and its one approval are the same with and without the model (both by `frontend/e2e-walk/situations.spec.ts`: "D1 money at risk: ORD-00047, claim the carrier, approve, export", with and without `MRA_WALK_NO_MODEL=1`, needs the data package) |
| US-47 | BR-37 | Every screen | RTM-61, RTM-C7 | Built: on 22 December 2026 a new clone, with the data package placed and no API key, was set up with the README's commands; the four demonstration situations, the edge case and the two merchant views were walked on screen from sign-in to the approval, the export or, for ORD-02186, "No action required.", the cases that need an action labelled "Rules only" (`frontend/e2e-walk/situations.spec.ts` with `MRA_WALK_NO_MODEL=1`, 7 of 7, needs the data package) |
| US-48 | BR-37 | 4 Case file | RTM-C4 | Built: AC-1 on ORD-00047 and on its twin in the mini data set, with a call that times out and with one refused on both tiers: the case shows the rules' reading, and its proposal and draft are the ones made with no model (`backend/tests/api/test_failed_call_case.py`: `test_us48_a_failed_call_leaves_the_rules_reading_and_the_rules_proposal`; the ORD-00047 runs need the data package); a failed live run keeps its failure and the stand-in is shown (`backend/tests/batch/test_case.py`: `test_ac81_when_the_stand_in_is_shown_the_live_runs_keep_their_failure_and_it_has_its_run`); the Case file shows the chip "Rules only" (`frontend/src/acceptance/uiCase.test.tsx`: "UI AC-19 a rules-only investigation carries the chip "Chỉ bộ quy tắc" and its explanation"); AC-2 in the evaluation report (`mra agent eval`): a failed live run is listed by failure class and left out of the agreement score, and an earlier failed attempt is counted apart (`backend/tests/core/test_agent_eval.py`: `test_failed_runs_are_counted_by_class_apart_from_the_score`, `test_a_case_with_two_attempts_counts_once_and_the_earlier_one_apart`; a refusal in `test_an_escalated_case_with_no_upper_run_and_a_refusal_are_in_their_own_rows`); the tests use stand-in failures (a scripted timeout, a refusal, a rejected schema), never a call to the model |
| US-49 | BR-48 | 8 Period revenue | RTM-63 | Built: AC-1 (`backend/tests/core/test_period_revenue_data.py`: `test_us49_the_lines_of_mch_018_add_up_to_each_columns_revenue`, `test_the_bridge_ties_for_every_merchant_of_the_package`, need the data package); AC-2 (`backend/tests/api/test_period_revenue_route.py`: `test_the_orders_behind_every_line_add_up_to_it`); AC-3 and AC-4 (`frontend/src/screens/period/PeriodRevenueScreen.test.tsx`: "has one column per channel, then all channels, and says it is not a tax return", "gives the table as a file whose columns, amounts and labels are those on the screen") |
| US-50 | BR-08, BR-48 | 8 Period revenue | RTM-63 | Built: AC-1 (`backend/tests/core/test_period_revenue_data.py`: `test_us50_the_owner_top_up_and_the_interest_of_mch_018_are_credits_apart`, needs the data package); AC-2 (`backend/tests/core/test_period_revenue.py`: `test_a_credit_of_unknown_origin_is_kept_and_flagged_for_a_check`; `frontend/src/screens/period/PeriodRevenueScreen.test.tsx`: "lists the credits that are not sales, flags the one of unknown origin, and ties them to the statement") |
| US-51 | BR-48 | 8 Period revenue | RTM-63 | Built (`backend/tests/core/test_period_revenue_data.py`: `test_us51_the_150_bps_deduction_of_mch_001_is_a_contract_deduction_line`, needs the data package; `frontend/src/screens/period/PeriodRevenueScreen.test.tsx`: "names the platform deduction a contract deduction, never a tax") |
| US-52 | BR-49 | 5 Proposals and approvals; 4 Case file | RTM-64 | Built: AC-1 (`backend/tests/api/test_case_lifecycle_routes.py`: `test_a_claim_is_sent_answered_and_closed_with_every_step_in_the_trail`, `test_days_open_counts_calendar_days_in_package_time_until_closing_or_now`, `test_the_open_cases_list_leaves_out_closed_ones_and_sorts_by_days_open`); AC-2 (`frontend/src/acceptance/uiCaseClosure.test.tsx`: "the preparer confirms an approved case as sent; nothing is sent by REVIA") |
| US-53 | BR-49 | 5 Proposals and approvals; 4 Case file | RTM-64 | Built, on a carrier claim of the mini data set: AC-1 (`backend/tests/api/test_case_closure_credit.py`: `test_a_matching_credit_after_sending_closes_the_claim_with_the_system_as_actor`, `test_a_credit_for_another_amount_from_another_payer_or_before_sending_closes_nothing`; `backend/tests/core/test_closure.py`: `test_two_credits_that_fit_are_left_to_a_person`); AC-2 (`backend/tests/api/test_case_lifecycle_routes.py`: `test_a_claim_is_sent_answered_and_closed_with_every_step_in_the_trail`); AC-3 (`test_the_bank_cannot_take_a_step_of_a_merchants_case`) |
| US-54 | BR-49 | 5 Proposals and approvals; 4 Case file | RTM-64 | Built, on a double charge of the mini data set: AC-1 and AC-2 (`backend/tests/api/test_case_lifecycle_routes.py`: `test_a_reversal_closes_only_when_its_four_legs_are_marked`, `test_a_step_marked_not_applicable_needs_a_note`; `frontend/src/acceptance/uiCaseClosure.test.tsx`: "lists the four steps with their state, and closing waits until none is open"); AC-3 (`backend/tests/api/test_case_lifecycle_routes.py`: `test_a_refund_step_already_done_is_refused_a_second_time`). A correction of the books needs a second person when one approval was enough (`backend/tests/workflow/test_control_gaps.py`) |

Totals: 54 stories in 13 use cases. Built: 52 (US-01 to US-16, US-18 to US-43, US-45 to US-54); in part: 2 (US-17, US-44), each naming the part not built.
