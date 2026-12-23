# Use cases and user stories, version 1.5

Deliverable 4. The master is the Word file [REVIA-use-cases-v1.5.docx](REVIA-use-cases-v1.5.docx); this page carries its text, and the [traceability matrix](rtm.md) links each story to the case and the tests.

## Find a use case

Each use case pairs the operating flow with its acceptance tests. The final index maps each story to its BRD requirements, screens and delivery status.

| **ID** | **User goal** | **Stories** | **RTM rows¹** |
|----|----|----|----|
| [**UC-01**](#uc-01-check-whether-payment-arrived) | Check whether payment arrived | 01 - 07 | 01, 06, 07, 09, 11, 18, 31, 32 |
| [**UC-02**](#uc-02-investigate-an-exception) | Investigate an exception | 08 - 12 | 09, 12, 15, 17, 31, 33, 36, 38, C4 |
| [**UC-03**](#uc-03-resolve-conflicting-evidence) | Resolve conflicting evidence | 13 - 17 | 28, 39, C4 |
| [**UC-04**](#uc-04-approve-an-action-with-one-person) | Approve an action with one person | 18 - 21 | 14, 16, 26, 27, 28, 33 |
| [**UC-05**](#uc-05-approve-an-action-with-two-people) | Approve an action with two people | 22 - 26 | 17, 18, 28, 34, 36 |
| [**UC-06**](#uc-06-return-a-proposal-for-revision) | Return a proposal for revision | 27 - 29 | 27, 29 |
| [**UC-07**](#uc-07-no-action-wait) | No action, wait | 30 - 33 | 03, 11, 14, 35, 44, C1 |
| [**UC-08**](#uc-08-export-an-approved-action) | Export an approved action | 34 - 36 | 17, 26, 27, 29 |
| [**UC-09**](#uc-09-compare-channels-and-vpbank-services) | Compare channels and VPBank services | 37 - 40 | 19-23, 25, 37 |
| [**UC-10**](#uc-10-manage-consent-and-bank-access) | Manage consent and bank access | 41 - 44 | 30 |
| [**UC-11**](#uc-11-continue-in-rules-only-mode) | Continue in rules-only mode | 45 - 48 | 61, C4, C7 |
| [**UC-12**](#uc-12-reconstruct-period-revenue) | Reconstruct period revenue | 49 - 51 | 63 |
| [**UC-13**](#uc-13-track-a-case-to-closure) | Track a case to closure | 52 - 54 | 64 |

¹ Add the RTM- prefix to each number or code. The [last table](#story-summary-and-state-today) names the tests of each story.

**Demonstration guide / Data cut-off 2 December 2026, 23:59:59 ICT**

| **Situation** | **Order · merchant** | **Decision to demonstrate** | **Use case** |
|----|----|----|----|
| **Money at risk** | ORD-00047 · MCH-018 | Claim VND 418,460 from the carrier after grace. | 04, 08, 13 |
| **Customer money** | ORD-00373 · MCH-011 | Refund once and correct the books. Two approvals. | 02, 05, 13 |
| **No action, wait** | ORD-02186 · MCH-018 | Leave VND 120,990 in transit. Review on 4 December. | 07 |
| **Team’s choice** | ORD-02095 · MCH-030 | Correct the fee in the books. No provider claim. | 02, 05 |
| **Additional edge case** | ORD-01482 / 01483 · MCH-031 | Resolve one payment linked to two orders. | 03 |

**How to read each test**

BF denotes a basic step. AF and EF identify alternatives and exceptions at the indicated step. Read AC numbers within their parent story, for example US-30 / AC-4. Each row states the setup, the action and the expected result. Where a test refers to the same order or user, it is the one named just above.

## Roles and decision rules

| **Actor** | **Scope in this release** |
|----|----|
| **Merchant owner** | Review this merchant’s data, record determinations, approve, return and export. Only the owner can grant or withdraw consent. |
| **Merchant accountant** | The bookkeeper in BRD §2.1. Investigates, records determinations and may approve, return or export eligible proposals. |
| **Designated second approver** | Household business role. Review, approve, return or export proposals. May give the first approval but cannot record determinations. |
| **Bank staff** | Read one authorised summary and its channel recommendations at a time. No merchant decisions or access to buyer information. |
| **REVIA and the agent** | Rules determine values, actions and approval counts. The agent investigates and drafts. It cannot approve, export, move money, post entries or send claims. |

**Who decides and who executes**

Sign-in uses seeded demo identities. Each merchant has an owner plus an accountant for a company or a designated second approver for a household business. Bank staff use a separate identity.

| **Control** | **Decision** |
|----|----|
| **One approval** | Up to and including VND 1,000,000, provided no component changes the books. |
| **Two approvals** | Above VND 1,000,000 or any change to the books. Count distinct named individuals. |
| **Separation of duties** | REVIA prepares every proposal from the rules’ plan, so nobody approves a draft of their own. Two approvals always come from two different people. Limit of this release: the owner or accountant who resubmits a returned case may also approve it. |
| **Manual execution** | An export is a handoff. The merchant performs the external action and records dispatch separately. An approved or exported proposal is not proof of recovery. |

**Reading the evidence**

Amounts are whole VND. Screens use dd/MM/yyyy. Orders with four digits belong to backend/tests/fixtures/mini. Five-digit order IDs refer to the organiser dataset. Figures follow the team’s rule-engine tests, mra assess, docs/research/04-demo-situations.md and docs/generated/figures.md. Legal date labels in acceptance tests reproduce the UI for the supplied cases.

Run CLI checks from the repository root. An ellipsis in a route stands for /api/merchants/{merchantId}. Screen labels and error codes are test expectations. Store refusals map to HTTP 409 for INVALID_STATE, 422 for VALIDATION_ERROR and 403 for ROLE_NOT_ALLOWED.

The difference types are DELAY, LOSS, EXCESS, BOOKKEEPING, NONE and NOT_ASSESSED. Track open exposure separately from contractual dues. A delay within terms has no open loss. Customer funds must remain separate from amounts owed to the merchant.

**Delivery status**

52 stories are built and two are built in part. “Built” means the release includes the behaviour and a named test in the companion matrix. For US-17 and US-44, the unmet target is separated from the current result. The release does not automatically rerun the review in UC-07.

## UC-01 Check whether payment arrived

| **Actor** | Accountant or owner / US-01 - 07 |
|----|----|
| **Trigger** | Open Overview or Orders after sign-in. |
| **Preconditions** | The merchant’s data has passed manifest checks. |
| **Postconditions** | Matched: finish review. Waiting with no other issue: UC-07. Exception: investigate in UC-02. If the rules require a determination, continue to UC-03. Do not count unassessed orders as matched. |

**Basic flow**

| **Step** | **Actor** | **Action and result** |
|----|----|----|
| **BF-1** | User | Choose a demo identity on screen 1 and open the merchant’s Overview. |
| **BF-2** | REVIA | Show contractual dues, receipts, shortfalls and excess separately. “See items to resolve” opens screen 5 with determinations before proposals and customer funds first within the queue. |
| **BF-3** | User | Open Orders and select an order to inspect its entitlement, status and expected payout. |
| **BF-4** | REVIA | Show the effective contract, fee bases, clock start, calendar and cut-off adjustments, SLA and grace end. |

**Alternatives and exceptions**

| **ID** | **From** | **Condition** | **Response or next step** |
|----|----|----|----|
| **AF-1** | BF-4 | No capture or confirmed COD collection | No contractual net or date. Explain the missing entitlement (B-12). |
| **AF-2** | BF-3 | No applicable assessment | Show “Not assessed yet”. Route an unresolved cause to a person. Neither is a match (architecture §3.6). |
| **AF-3** | BF-4 | Assumed card rail | Label the assumption in Orders, the case summary and the proposal (R-05). |
| **EF-1** | BF-1 | Session lost | Return 401 NOT_SIGNED_IN and reopen the user chooser. |
| **EF-2** | BF-3 | Another merchant’s data | Refuse a foreign route (403) or hide a foreign order on the user’s own route (404). |

**Data protection** Show only the signed-in merchant’s records. Never display or return buyer names, phone numbers, addresses or the source dataset’s free-text fields through the UI or API.

### US-01 Check the amount and payout date

As a merchant accountant, I want to see the net amount and payout date for every order, so that I can plan receipts without manual calculations.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Holiday start | **Given** the data package is loaded and I am signed in as the accountant of MCH-018, **when** I select ORD-00047 on screen 3, **then** the panel shows the contractual net VND 418,460, the expected payout date 14 September 2026, the contract row CTR-0211, the clock started on 2 September 2026 at 11:05, the base day moved to 3 September because 2 September is the sandbox holiday, the SLA of 7 business days and grace ending on 15 September 2026. |
| **AC-2** | Weekend start | **Given** the same user, **when** I select ORD-02186, **then** the panel shows the contractual net VND 120,990, the contract row CTR-0210, the clock started on Saturday 21 November 2026 at 18:58, the base day moved to Monday 23 November for two reasons (the time is past the contract's 17:00 cut-off hour, and the day is not a business day), the expected payout date 2 December 2026, grace ending on 3 December 2026, and the status "Not yet due · until 03/12". |
| **AC-3** | Order API | **Given** I am signed in as the accountant of MCH-011, **when** I call GET /api/merchants/MCH-011/orders/ORD-00373, **then** contractualNetVnd is 922807 and expectedPayoutDate is 2026-09-15; **given** I am the owner of MCH-030, **when** I call the same route for ORD-02095, **then** they are 1652830 and 2026-11-18. |

### US-02 Explain missing entitlements

As a merchant accountant, I want to see why an amount or date is missing, so that I do not mistake a blank for zero.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | No entitlement | **Given** the data package is loaded, **when** every merchant's orders are listed through GET …/orders, **then** exactly 82 orders have no contractual net and no expected date, and each of them carries a reason explaining the blank fields. |
| **AC-2** | Reason shown | **Given** such an order, **when** I open screen 3, **then** the reason stands in the place of its expected payout date, and "Due under the contract" shows the amount due of its case file. |

### US-03 Distinguish unassessed orders

As a merchant accountant, I want unassessed orders clearly marked, so that I do not count them as reconciled.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Status label | **Given** the API returns an order whose isException is null (an order that no row of the entitlement table covers: NOT_ASSESSED), **when** I open screen 3, **then** its status reads "Not assessed yet" and never "Matched". |
| **AC-2** | Exception filter | **Given** no order of the merchant is assessed, **when** I turn on the "exceptions only" filter, **then** the screen shows its normal empty state, not an error. |

### US-04 Identify assumed card rails

As a merchant accountant, I want assumed card rails labelled, so that I know which amounts depend on an assumption.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Order list | **Given** the data package is loaded and I am signed in as the owner of MCH-028, **when** I open ORD-00223 on screen 3 (contractual net VND 280,966, one of the four orders with an assumed card rail), **then** the label "Assumed" (ASSUMED_CARD_RAIL) is shown next to the net in the table row. |
| **AC-2** | Detail panel | **Given** the same order, **when** I select it, **then** the label "Assumed" is shown in the panel both next to the net and in the fee breakdown. |

### US-05 Review receipts and priorities

As a merchant owner, I want a single view of earnings, receipts and outstanding items, so that I can prioritise work.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Overview totals | **Given** I am signed in as the owner of MCH-018 and the cut-off is 2 December 2026, **when** I open screen 2, **then** it shows the amount earned, VND 13,801,399, and the amount received, VND 10,435,640 (docs/generated/figures.md, table 7), and three piles: 45 orders reconciled, 6 not yet due and not a loss, and 8 that need action. The counts are the rows of MCH-018 in the file that mra assess --out \<file\> writes, not its printed summary, grouped by this reading, the one screen 2 shows as "Reconciled", "Not yet due" and "Needs action": reconciled is NONE; not yet due is DELAY; needs action is LOSS, EXCESS and BOOKKEEPING (for MCH-018, 7 LOSS and 1 BOOKKEEPING). |
| **AC-2** | Waiting orders | **Given** the same screen, **when** I look at the piles, **then** ORD-02186 (VND 120,990) is in "Not yet due" and ORD-00047 (VND 418,460) is in "Needs action", under "Shortfall", which totals VND 1,853,890 for MCH-018. |
| **AC-3** | Work queue | **Given** I am signed in as the owner of MCH-011, **when** I follow "See items to resolve" on screen 2, **then** the To do list starts with the two customer-money cases, ORD-00373 (VND 922,807 held) before ORD-00700 (VND 797,240 held: an order cancelled and not refunded, for which the customer paid VND 923,000; see US-06), larger amount first (rule R-26). |

### US-06 Separate shortfalls from customer funds

As a merchant owner, I want shortfalls and customer funds shown separately, so that one cannot hide the other.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Separate balances | **Given** I am signed in as the owner of MCH-011, **when** I open screen 2, **then** "Excess received" shows VND 1,720,047 (ORD-00373, VND 922,807, and ORD-00700, VND 797,240) and "Shortfall" shows VND 1,838,585, and neither is subtracted from the other. The refund proposed for ORD-00373 is VND 931,000; the VND 8,193 difference is the second capture's fee (US-22). ORD-00700 was cancelled and not refunded: the customer paid VND 923,000, and the merchant received VND 797,240 after VND 125,760 of deductions on the payout (commission VND 92,300, payment fee VND 18,460, shipping paid by the merchant VND 15,000). |
| **AC-2** | Exposure labels | **Given** the whole data package, **when** mra assess runs, **then** it prints the labelled parts of the exposure apart (ASSUMED_CARD_RAIL: 4 orders, exposure 85,128, PROJECTION: 16 orders, exposure 10,560,034, CONFLICTING_EVIDENCE: 16 orders, exposure 7,419,000, REPORTING_CONVENTION: 15 orders, exposure 1,022,000); and **when** a merchant's screen 2 shows a total with such a part, **then** the part carries its label (values per merchant: docs/generated/figures.md, table 5). |

### US-07 Protect merchant and buyer data

As a merchant owner, I want access restricted to my business, so that other merchants cannot see my orders.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Foreign route | **Given** I am signed in as a user of MCH-018, **when** I call GET /api/merchants/MCH-011/orders, **then** the answer is 403 FORBIDDEN_MERCHANT. |
| **AC-2** | Foreign order | **Given** the same user, **when** I call GET /api/merchants/MCH-018/orders/ORD-00373, **then** the answer is 404 NOT_FOUND. |
| **AC-3** | Buyer privacy | **Given** the same user, **when** I call any route of my merchant, **then** no response contains a buyer's name, phone number or address. |

## UC-02 Investigate an exception

| **Actor** | Merchant accountant / US-08 - 12 |
|----|----|
| **Trigger** | Open a case from Orders or To do. |
| **Preconditions** | The order has been assessed. A batch investigation or rules-only result is available. |
| **Postconditions** | The user can trace the finding to its records and decide which review path applies. |

**Basic flow**

| **Step** | **Actor** | **Action and result** |
|----|----|----|
| **BF-1** | Accountant | Open Summary on screen 4. Check the cause, difference, amount labels and AI agreement. |
| **BF-2** | REVIA | Show fees, bases, rate and Timeline. If the books are short, compare the amount taken with the amount booked. |
| **BF-3** | Accountant | Trace order, payment, payout line, batch, bank and book IDs on Evidence. |
| **BF-4** | REVIA | Show stored hypotheses, evidence for and against, and check results. Opening the tab never reruns the model (D-38). The batch agent did not see the rules’ answer (D-17, D-36). |
| **BF-5** | Accountant | Review the action, owner, journal, dates and external letter where applicable. Check the decision panel for the amount, rule and approvals required (UC-04/05). |
| **BF-6** | REVIA | Show the finding’s audit trail in History. The rule engine supplies all figures. |

**Alternatives and exceptions**

| **ID** | **From** | **Condition** | **Response or next step** |
|----|----|----|----|
| **AF-1** | BF-4 | AI agrees | Show “Reaches the same conclusion as the rules” on Summary. |
| **AF-2** | BF-4 | First answer differs or lacks a conclusion | During batch processing, retry once on the upper tier, including when a secondary cause was selected. On agreement use AF-1. |
| **AF-3** | BF-4 | Final disagreement or no conclusion | Show the rules-only draft and run history. Suppress the AI text and explain why. Only the rules can require a determination (UC-03). |
| **AF-4** | BF-4 | No stored analysis | Distinguish a rules-based finding from a matched or waiting order that needs no AI analysis (UC-11). |
| **EF-1** | BF-4 | Checker rejects the answer | Retry once on the upper tier. If still invalid, retain the finding, identify the failed check and use the rules-only draft (R-34). |

### US-08 Read the primary finding

As a merchant accountant, I want a concise finding with its cause and amount, so that I can assess the risk immediately.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | COD shortfall | **Given** the data package is loaded and I am the accountant of MCH-018, **when** I open ORD-00047 on screen 4, **then** the Summary tab shows the cause "COD collected but not remitted" (COD_NOT_REMITTED), the kind of difference "Shortfall" (LOSS), the amount VND 418,460 and the owning team "Carrier operations". |
| **AC-2** | Amount label | **Given** the same case, **when** I read the Summary tab, **then** the amount is described as the net after the carrier fee of VND 17,540, not the COD amount of VND 436,000. |

### US-09 Trace contract calculations

As a merchant accountant, I want to trace fees and dates to contract terms, so that I can verify the calculation.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Fee basis | **Given** ORD-00047 is open on screen 4, **when** I read "How the amount due is worked out" on the Summary tab, **then** it shows the selling price of VND 411,000, the shipping of VND 25,000 the customer paid, the carrier fee of VND 17,540 as 1.5% (150 bps) × 436,000 + 11,000, and the net as their sum, 411,000 + 25,000 − 17,540 = VND 418,460. |
| **AC-2** | Payout timeline | **Given** the same tab, **when** I read the date steps ("Timeline"), **then** they say: ordered on 2 September 2026, the sandbox holiday, so the base day is Thursday 3 September; seven business days later is Monday 14 September 2026; grace ends on 15 September; the cut-off of 2 December is later, so the order is overdue. |

### US-10 Inspect source records

As a merchant accountant, I want source IDs for each record, so that I can support a claim with evidence.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Payment trail | **Given** ORD-00047 is open on screen 4, **when** I open the Evidence tab, **then** it lists payment PAY-000045 ("Collected by the carrier", VND 436,000), shipment SHP-000003 ("Collected cash not remitted", VND 436,000), the books row with an open receivable of VND 418,460, and contract CTR-0211 ("In force"), each with its source id. |
| **AC-2** | Missing payout | **Given** the same tab, **when** I look for money received, **then** it lists no payout line and no bank line, and its last row states that there is no credit on the bank statement, with the VND 418,460 due on 14 September 2026. |
| **AC-3** | Masked evidence | **Given** the same tab, **when** I read any record on it, **then** no buyer name, phone number or address is shown. |

### US-11 Compare the investigation with the rules

As a merchant accountant, I want to compare the agent’s assessment with the rules, so that I can check whether they agree.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Hypotheses | **Given** ORD-02095 at MCH-030 has a stored investigation, **when** I open the AI analysis tab, **then** it shows the supported hypothesis, that the books use the superseded rate, with its evidence for, the rejected ones, among them that the provider overcharged, with their evidence against when I open them, and the checks passed or failed. |
| **AC-2** | Rule finding | **Given** the same case, **when** I open the Summary tab, **then** it shows the provider's fee of VND 25,170 (150 bps, the contract rate in force since 15 October 2026), the fee in the books of VND 18,458 (the superseded 110 bps rate) and the open difference of VND 6,712. |
| **AC-3** | Agreement | **Given** the agent's primary cause for ORD-02095 is STALE_FEE_SCHEDULE, **when** I open the Summary tab, **then** the AI conclusion reads "Reaches the same conclusion as the rules", beside the cause "Books use an old fee schedule" (STALE_FEE_SCHEDULE), the kind of difference "Ledger mismatch" (BOOKKEEPING) and a difference of 0. |

### US-12 Block unsafe AI output

As a merchant accountant, I want unsafe or unsupported drafts blocked, so that I do not act on misleading advice.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Wrong action | **Given** the agent's last answer for ORD-02095 proposes a CLAIM to the provider, **when** the checker runs, **then** it rejects the answer under rule C5, the cause stays STALE_FEE_SCHEDULE, the agent's text is replaced by a draft labelled "Rules only", and the AI analysis tab says that the answer did not pass the check on "the action and recipient" (C5). |
| **AC-2** | Unverified digits | **Given** an agent output for ORD-00047 that contains a digit outside its record references, **when** the checker runs, **then** it rejects the output under rule C3 with the same result. |
| **AC-3** | Wrong merchant | **Given** an agent output for ORD-00047 that cites a fact of its case built from a record of MCH-011, **when** the checker runs, **then** it rejects the output under rule C9 and the rejection is logged; a record that is not in the case at all is rejected under rule C2. |

## UC-03 Resolve conflicting evidence

| **Actor** | Owner or accountant / US-13 - 17 |
|----|----|
| **Trigger** | The rules flag a case for human determination. |
| **Preconditions** | The finding is AWAITING_DETERMINATION. For a conflicting pair, no proposal exists yet. |
| **Postconditions** | A named decision releases the permitted plan. Deferral keeps the finding open. |

**Basic flow**

| **Step** | **Actor** | **Action and result** |
|----|----|----|
| **BF-1** | User | Open the pair view for MCH-031 on screen 4. Compare both delivered orders, channels, providers, dues and receipts. |
| **BF-2** | REVIA | Show how PAY-001484 links to ORD-01482 in the merchant system and ORD-01483 in the gateway and payout line. Present evidence for each hypothesis. |
| **BF-3** | REVIA | Show the common finding. One MoMo payment arrived, leaving one VND 1,918,000 sale unpaid. Do not identify or contact a debtor on a guess (R-08, C6). |
| **BF-4** | User | Select ACCEPT_GATEWAY_LINK or ACCEPT_OMS_LINK and enter a note. |
| **BF-5** | REVIA | Save the decision and create the link and book correction atomically. Route PROPOSED to UC-05. |

**Alternatives and exceptions**

| **ID** | **From** | **Condition** | **Response or next step** |
|----|----|----|----|
| **AF-1** | BF-4 | Cannot decide | Record DEFER. Keep the case in To do without a new proposal. Resume at BF-4 when evidence improves. |
| **AF-2** | BF-4 | Existing internal plan held | For a plan unaffected by the answer and without a customer action, accept the rules or defer. AI disagreement alone does not create a hold. |
| **EF-1** | BF-4 | Designated second approver | Refuse with 403 ROLE_NOT_ALLOWED and log ACCESS_DENIED (D-27). |
| **EF-2** | BF-5 | Premature approval | Return 409 DETERMINATION_REQUIRED for a held proposal. No pair or customer proposal exists before the decision. |
| **EF-3** | BF-4 | Already decided | Return 409 INVALID_STATE unless replacing a prior DEFER with a decision. |

### US-13 Compare competing payment links

As a merchant accountant, I want both possible payment links and their common finding, so that I can decide from evidence.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Linked orders | **Given** the data package is loaded, **when** the rule engine assesses MCH-031, **then** ORD-01482 and ORD-01483 carry one finding ORDER_MAPPING_ERROR spanning both orders, labelled CONFLICTING_EVIDENCE, with "always review" set, and the exposure of VND 1,918,000 placed provisionally on ORD-01482. |
| **AC-2** | Evidence pair | **Given** that finding, **when** I open the case on screen 4, **then** the Summary tab shows the two orders side by side and the sentence that one of the two delivered orders is still unpaid, VND 1,918,000, whichever link is right, and the AI analysis tab shows both hypotheses with the records for and against each (PAY-001484, the sales system's link and the gateway's order reference). |

### US-14 Prevent premature customer contact

As a merchant owner, I want customer contact blocked until the unpaid order is identified, so that a paying customer is not pursued.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | External action | **Given** the pair has no determination, **when** a proposal with a component addressed to a customer is created for it, **then** the workflow store refuses it with DETERMINATION_REQUIRED and nothing is stored. |
| **AC-2** | Internal hold | **Given** a subject with no determination, **when** a proposal with only internal components is **given** to the workflow store, **then** the store keeps it in NEEDS_DETERMINATION. The product creates no proposal for the pair before an answer (US-16 AC-1). |
| **AC-3** | Checker block | **Given** an agent output for the pair that contains COLLECT_FROM_CUSTOMER or a customer recipient, **when** the checker runs, **then** it rejects the output under rule C6. |

### US-15 Restrict who can decide a finding

As a merchant owner, I want only the owner or accountant to resolve disputed evidence, so that someone familiar with the books decides.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Accountant | **Given** the pair awaits a determination, **when** the accountant of MCH-031 records ACCEPT_GATEWAY_LINK with a note, **then** the determination is stored with the user, the time and the note, and one DETERMINATION_RECORDED event is written. |
| **AC-2** | Second approver | **Given** the finding of ORD-00408 at MCH-007 awaits a determination, **when** its designated second approver tries to record one, **then** the answer is 403 ROLE_NOT_ALLOWED, nothing changes, and one ACCESS_DENIED event is written. |
| **AC-3** | API restriction | **Given** the bank staff user, **when** it calls POST /api/merchants/MCH-031/findings/{findingId}/determinations, **then** the answer is 403 FORBIDDEN_MERCHANT. |

### US-16 Release a proposal only after a decision

As a merchant accountant, I want a decision before a proposal can proceed, so that unresolved findings cannot be approved.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Pending decision | **Given** the pair awaits a determination, **when** I read the merchant's proposals and the pair's finding, **then** no proposal exists for the pair and the finding reads AWAITING_DETERMINATION. A proposal held for a determination that is not a pair (an order whose cause is pending, with no component addressed to a customer) answers an approval with 409 DETERMINATION_REQUIRED and nothing changes. |
| **AC-2** | Choose a link | **Given** the pair awaits a determination, **when** ACCEPT_GATEWAY_LINK or ACCEPT_OMS_LINK is recorded, **then** the system's proposal is created in the same request, PROPOSED with two approvals required, because the link and book correction changes the books. |
| **AC-3** | Defer | **Given** the pair awaits a determination, **when** DEFER is recorded instead, **then** the determination is stored, no proposal is created and the finding still reads AWAITING_DETERMINATION, marked deferred; another answer can still be recorded, and AC-2 **then** holds. |
| **AC-4** | Final decision | **Given** a determination other than DEFER is already recorded on the pair, **when** a second one is recorded on the same finding, **then** it is refused with 409 INVALID_STATE and the first stands. |

### US-17 Compare conflicting conclusions / In part

As a merchant accountant, I want both conclusions and their evidence shown together, so that I can examine disagreements.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Target view | **Given** an exception where the agent's primary cause differs from the rule engine's and from all its secondary findings (in the run of 17 December 2026, 16 routine first answers; no latest answer disagrees), **when** I open the case, **then** the target is a side-by-side evidence view (not built). In this release, the product runs the case once more on the upper tier, the AI analysis tab lists each run with its result and says **when** the last answer is not shown (UC-02 AF-3), and the proposal is the rules' own, held in NEEDS_DETERMINATION only if the rules' plan sends the finding to a person. |
| **AC-2** | Accept rules | **Given** a held proposal, **when** I record ACCEPT_RULES, **then** the proposal moves to PROPOSED with the figures of the rule engine. |
| **AC-3** | AI-only action | **Given** that case, **when** anyone tries to create an action from the agent's reading alone, **then** no proposal is created. |

## UC-04 Approve an action with one person

| **Actor** | Named merchant approver / US-18 - 21 |
|----|----|
| **Trigger** | Open a PROPOSED action requiring one approval. |
| **Preconditions** | The action policy sets one approval under R-27. The amount is at most VND 1,000,000 and the books do not change. |
| **Postconditions** | A named approval authorises export. The claim has not been sent. |

**Basic flow**

| **Step** | **Actor** | **Action and result** |
|----|----|----|
| **BF-1** | Accountant | Open “Waiting for me” on screen 5 for ORD-00047 at MCH-018. |
| **BF-2** | REVIA | Show the VND 418,460 carrier claim, Carrier operations, waybill, delivery proof, contract terms, expected date and approval rule. |
| **BF-3** | Approver | Approve the claim. REVIA records APPROVED and one APPROVAL_GRANTED event with name, role, amount and rule. |
| **BF-4** | Approver | Export the approved pack under UC-08. |

**Alternatives and exceptions**

| **ID** | **From** | **Condition** | **Response or next step** |
|----|----|----|----|
| **AF-1** | BF-3 | Disagree | Return with a reason under UC-06. |
| **EF-1** | BF-3 | Already decided | Reject the same person’s identical retry as 409 ALREADY_DECIDED. Other decisions return 409 INVALID_STATE. |
| **EF-2** | BF-3 | Finding changed | Return 409 STALE_FINDING. Allow the obsolete proposal to be superseded. |
| **EF-3** | BF-3 | Superseded or deferred | Return 409 INVALID_STATE without changing the record. |
| **EF-4** | BF-3 | Bank or foreign user | Refuse the API call with 403 FORBIDDEN_MERCHANT. The store logs ACCESS_DENIED for ROLE_NOT_ALLOWED. |

**Approval scope** UC-04 and UC-05 use proposals that REVIA prepares from the rules’ plan. The owner, the accountant or the designated second approver may approve them. US-23 tests that two approvals come from two people.

### US-18 Approve a carrier claim

As a merchant accountant, I want to approve eligible carrier claims up to VND 1,000,000 alone, so that recovery can start promptly.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Claim details | **Given** the proposal for ORD-00047 is PROPOSED, **when** I open it on screen 5, **then** it shows a claim to the carrier of VND 418,460 and one approval required, with the reason: the amount is not above VND 1,000,000 and the books do not change. |
| **AC-2** | Named approval | **Given** I am the accountant of MCH-018, **when** I approve it, **then** its state becomes APPROVED and the audit trail holds one APPROVAL_GRANTED event with my name, my role, the amount and the rule SINGLE_APPROVAL. |
| **AC-3** | Draft evidence | **Given** the same proposal, **when** I read its draft, **then** it states the contract's expected remittance date (14 September 2026); the proposal carries no reference date and no statutory payment-complaint clock, because a carrier is not a payment intermediary (architecture §5.5). |

### US-19 Apply the approval threshold

As a merchant owner, I want approval counts set by fixed rules, so that nobody can lower the required control.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | At threshold | **Given** an action amount of exactly VND 1,000,000 and no component that changes the books, **when** the action policy creates the proposal, **then** one approval is required. |
| **AC-2** | Above threshold | **Given** an action amount of VND 1,000,001 and no component that changes the books, **when** the action policy creates the proposal, **then** two approvals are required. |
| **AC-3** | Books change | **Given** a proposal with any component that changes the books (BOOK_CORRECTION, LINK_CORRECTION or APPLY_BANK_CREDIT), such as the VND 6,712 correction for ORD-02095, **when** the action policy creates it, **then** two approvals are required whatever the amount. |
| **AC-4** | Invalid count | **Given** a proposal input whose number of approvals contradicts its rule (one approval above VND 1,000,000, one approval with a component marked as changing the books, or two under SINGLE_APPROVAL), **when** it is sent to the workflow store, **then** the store refuses it with VALIDATION_ERROR and nothing is stored. |

### US-20 Prevent duplicate and stale decisions

As a merchant accountant, I want duplicate and outdated decisions blocked, so that a retry cannot create a second approval.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Retry | **Given** the ORD-00047 proposal is APPROVED by me, **when** I approve it again, **then** the answer is 409 ALREADY_DECIDED and no event is written. |
| **AC-2** | Stale finding | **Given** a proposal whose finding changed after the proposal was made, **when** I approve it, **then** the answer is 409 STALE_FINDING and nothing changes. |
| **AC-3** | Concurrent clicks | **Given** a one-approval proposal, **when** two users approve it at the same moment, **then** exactly one approval is recorded, the proposal is APPROVED and the other caller gets 409 INVALID_STATE. |

### US-21 Limit approval to eligible users

As a merchant owner, I want only my eligible approvers to decide, so that neither the bank nor the agent can act for me.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | API access | **Given** the bank staff user, **when** it calls POST /api/merchants/MCH-018/proposals/{proposalId}/approvals, **then** the answer is 403 FORBIDDEN_MERCHANT. |
| **AC-2** | Store refusal | **Given** the agent or the system as the actor in the workflow store, **when** it tries to approve, return or export, **then** it is refused with ROLE_NOT_ALLOWED and one ACCESS_DENIED event is written. |

## UC-05 Approve an action with two people

| **Actor** | Two distinct merchant approvers / US-22 - 26 |
|----|----|
| **Trigger** | Open a two-approval proposal. |
| **Preconditions** | The amount exceeds VND 1,000,000 or any component changes the books. This example starts with a system-generated proposal. Two distinct eligible people must approve. |
| **Postconditions** | Only two distinct approvals release the pack for export. |

**Basic flow**

| **Step** | **Actor** | **Action and result** |
|----|----|----|
| **BF-1** | Accountant | Open To do for MCH-011. ORD-00373 leads the queue as the larger customer-money case (R-26). |
| **BF-2** | REVIA | Show a VND 931,000 refund plus a book correction. Two captures reached the bank but only one was booked. Record the proposed VND 8,193 payment fee separately from the amount owed to the customer. |
| **BF-3** | REVIA | Show on Proposal the end of the customer’s 60-day complaint window, 13 November 2026, with its source. It is before the data cut-off. |
| **BF-4** | Accountant | Give the first approval. REVIA records AWAITING_SECOND. |
| **BF-5** | Owner | Approve under a different identity. REVIA records APPROVED. |
| **BF-6** | Approver | Export under UC-08. The merchant handles refunds and postings outside REVIA. |

**Alternatives and exceptions**

| **ID** | **From** | **Condition** | **Response or next step** |
|----|----|----|----|
| **AF-1** | BF-4 | Household business | For ORD-02095 at MCH-030 correct the books without a provider claim. The owner and designated second approver may act in either order (D-33). |
| **AF-2** | BF-5 | Second person disagrees | Return the proposal under UC-06. |
| **EF-1** | BF-5 | First approver retries | Return 409 SECOND_APPROVER_MUST_DIFFER. Preserve the first decision. |
| **EF-2** | BF-5 | First approver tries to return | Apply the same refusal. A different approver must return it (D-32). |
| **EF-3** | BF-5 | No second user | Keep AWAITING_SECOND and request a named second approver. |

**Amount basis** The net excess is VND 922,807. Refund the full duplicate capture of VND 931,000 and account for the VND 8,193 fee separately. The journal change triggers two approvals.

### US-22 Prioritise and correct a duplicate capture

As a merchant accountant, I want duplicate charges prioritised with their refund and correction, so that customer funds are returned correctly.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Net excess | **Given** the data package is loaded, **when** the rule engine assesses ORD-00373, **then** the cause is DUPLICATE_CAPTURE, the type EXCESS, the money received VND 1,845,614 against VND 922,807 owed, and the exposure −922,807. |
| **AC-2** | Priority | **Given** I am the accountant of MCH-011, **when** I open screen 5 To do, **then** the proposal for ORD-00373 is listed first, above the one for ORD-00700 (also customer money: VND 797,240 held, the customer having paid VND 923,000; see US-06) and above every proposal that is not customer money. |
| **AC-3** | Refund and books | **Given** the ORD-00373 proposal, **when** I open it, **then** it holds a REFUND_CUSTOMER component for one capture of VND 931,000 and a BOOK_CORRECTION component, and two approvals are required under the rule CHANGES_BOOKS. |
| **AC-4** | Reference dates | **Given** the same proposal, **when** I open its Proposal tab, **then** the proposal summary says "Legal deadline: the customer's window to raise a payment complaint ended on 13/11/2026, before the data date (Circular 15/2024/TT-NHNN, Article 6); the excess is still owed back to the customer, so the refund stands.", and the list of reference dates marks 13/11/2026 as "already past at the data date". |

### US-23 Require independent approvals

As a merchant owner, I want two distinct approvals for sensitive actions, so that one person cannot authorise them alone.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | First decision | **Given** the ORD-00373 proposal is PROPOSED, **when** the accountant of MCH-011 approves, **then** the state becomes AWAITING_SECOND. |
| **AC-2** | Repeat approval | **Given** that state, **when** the same accountant approves again, **then** the answer is 409 SECOND_APPROVER_MUST_DIFFER and nothing changes. |
| **AC-3** | Self-return | **Given** that state, **when** the same accountant tries to return it, **then** the answer is 409 SECOND_APPROVER_MUST_DIFFER and nothing changes. |
| **AC-4** | Second decision | **Given** that state, **when** the owner of MCH-011 approves, **then** the state becomes APPROVED, and the audit trail holds two APPROVAL_GRANTED events from two different people. |

### US-24 Allow either eligible approver to start

As the designated second approver of a household business, I want to approve first when the owner is away, so that the order of signatures does not delay review.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Delegate first | **Given** the ORD-02095 proposal at MCH-030 is PROPOSED with two approvals required, **when** the designated second approver approves, **then** the state becomes AWAITING_SECOND. |
| **AC-2** | Owner second | **Given** that state, **when** the owner of MCH-030 approves, **then** the state becomes APPROVED. |

### US-25 Explain the accounting correction

As a merchant owner approving a book correction, I want the proposed journal lines explained, so that I understand the change before signing.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Explanation | **Given** the ORD-02095 proposal, **when** I open its Proposal tab, **then** it shows in words and figures that the provider took a fee of VND 25,170 under the contract in force since 15 October 2026, that the books recorded VND 18,458 under a contract no longer in force, and that the books are corrected by VND 6,712. |
| **AC-2** | Journal entries | **Given** the same proposal, **when** I read it, **then** the journal lines (accounts, debit, credit) are shown beside the sentence, not behind a click, and no claim to the provider is proposed. |

### US-26 Flag a missing second approver

As a merchant owner of a business with one user who may approve, I want to see when another approver is needed, so that I can resolve a blocked proposal.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Blocked approval | **Given** a merchant set up with only one user who may approve (none in the seeded demo data, where every merchant has two), **when** that user approves a two-approval proposal, **then** it stays in AWAITING_SECOND and screen 5 says a second approver must be named. |

## UC-06 Return a proposal for revision

| **Actor** | Eligible merchant approver / US-27 - 29 |
|----|----|
| **Trigger** | Disagree with the proposed action. |
| **Preconditions** | The proposal is PROPOSED or awaits a different second approver. |
| **Postconditions** | A return leaves the case in drafting with its reason. A resubmitted case is a new proposal and needs every approval again. |

**Basic flow**

| **Step** | **Actor** | **Action and result** |
|----|----|----|
| **BF-1** | Approver | Choose “Return” on screen 5. This is the only rejection route. |
| **BF-2** | REVIA | Request a reason and warn against entering personal data. The reason is stored verbatim (D-35). |
| **BF-3** | Approver | Enter the reason and confirm the decision. |
| **BF-4** | REVIA | Record REJECT, set REJECTED and log APPROVAL_REJECTED. Show “Returned” in To do and return the case to drafting. |
| **BF-5** | REVIA | Keep the exact reason, identity and time in History. Block export of the returned version. |
| **BF-6** | Owner or accountant | When ready, resubmit the same findings. REVIA marks the old version SUPERSEDED and logs the new ID in PROPOSAL_RESUBMITTED. Reapply the policy with no prior approvals. Route to UC-04 (one) or UC-05 (two). |

**Exception flows**

| **ID** | **From** | **Condition** | **Response or next step** |
|----|----|----|----|
| **EF-1** | BF-3 | Blank reason | Return 422 VALIDATION_ERROR. Preserve state. |
| **EF-2** | BF-1 | First approver returns | Return 409 SECOND_APPROVER_MUST_DIFFER during second review. |
| **EF-3** | BF-4 | Already returned | Same return by the same user gives 409 ALREADY_DECIDED. Other decisions give 409 INVALID_STATE. |
| **EF-4** | BF-6 | Invalid resubmission | Reject the wrong state (INVALID_STATE) or changed findings (VALIDATION_ERROR). |

### US-27 Require a reason for return

As a merchant owner, I want a reason for every return, so that the preparer knows what needs revision.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Blank reason | **Given** the ORD-00047 proposal is PROPOSED, **when** an approver of MCH-018 returns it with no reason, an empty reason or a reason of only spaces, **then** the answer is 422 VALIDATION_ERROR and the proposal stays PROPOSED. |
| **AC-2** | Valid return | **Given** the same proposal, **when** an approver returns it with the reason "Evidence incomplete: check the carrier's remittance report first", **then** the state becomes REJECTED (returned) and the case is back in drafting. |

### US-28 Preserve the reason in history

As a merchant accountant, I want the exact reason in the history, so that an auditor can verify the decision.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Exact text | **Given** the ORD-00047 proposal was returned with a reason, **when** I read the approval record and the APPROVAL_REJECTED event, **then** both hold the same text, unchanged. |
| **AC-2** | History entry | **Given** that proposal, **when** I open its History tab, **then** it shows the reason, the name of the person who returned it and the time. |
| **AC-3** | Privacy warning | **Given** any PROPOSED proposal, **when** I open the return form, **then** it carries a sentence telling the user not to enter customers' personal data. |

### US-29 Resubmit as a new proposal

As a merchant owner, I want a fresh proposal after revision, so that earlier approvals cannot be reused.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Export block | **Given** the ORD-00047 proposal is REJECTED (returned), **when** someone exports it, **then** the answer is 409 INVALID_STATE. |
| **AC-2** | Repeat decision | **Given** the same proposal, **when** the person who returned it returns it again, **then** the answer is 409 ALREADY_DECIDED; **when** anyone else returns or approves it, or that person approves it, **then** the answer is 409 INVALID_STATE. Nothing changes in either case. |
| **AC-3** | Fresh proposal | **Given** the same proposal, **when** the accountant resubmits it, **then** it becomes SUPERSEDED and a new proposal for the same findings is created with no approval. |

## UC-07 No action, wait

| **Actor** | Merchant accountant / US-30 - 33 |
|----|----|
| **Trigger** | Open Receivables or a waiting case. |
| **Preconditions** | At initial review, the payout date plus one business day of grace has not passed (case Appendix A, B-13), or COD delivery is pending. Check for independent discrepancies before waiting. |
| **Postconditions** | While waiting without another discrepancy, show the review date if known and create no financial action or approval request. Reassessment may resolve the item or reveal an exception. |

**Basic flow**

| **Step** | **Actor** | **Action and result** |
|----|----|----|
| **BF-1** | REVIA | List ORD-02186 at MCH-018 as “Not yet due” on screen 6. Show the contractual net and three dates below. |
| **BF-2** | Accountant | Open the case and verify IN_TRANSIT, DELAY and zero exposure despite the outstanding receivable. |
| **BF-3** | REVIA | Display “No action required.” Hide financial actions across all tabs. Exclude waiting items from due-order rates (R-37). |

**Alternatives and exceptions**

| **ID** | **From** | **Condition** | **Response or next step** |
|----|----|----|----|
| **AF-1** | BF-1 | Undelivered COD | Show “Awaiting delivery” without a payout or review date (R-12). |
| **AF-2** | BF-2 | Partial receipt in time | Keep the outstanding portion in DELAY. Do not mark it matched (D-29, D-39). |
| **AF-3** | BF-2 | Excess received | Classify EXCESS immediately with negative exposure and remove it from the watch list (D-39). |
| **AF-4** | BF-3 | Unpaid after grace | For ORD-02186 on 4 December or later, investigate the unpaid balance in UC-02, then take the net carrier claim to UC-04. |
| **AF-5** | BF-3 | Fully paid and matched | On reassessment, record the match, remove the order from the waiting list and end review without a financial action. |
| **EF-1** | BF-3 | AI suggests action | Reject under C4. Preserve IN_TRANSIT without a proposal. C5 does not apply to WAIT. |
| **EF-2** | BF-3 | AI describes a loss | Replace the text with the rules-only draft and log a warning (C11). |

**Two COD receivables, two different decisions**

| **MCH-018** | **ORD-00047 / J&T Express** | **ORD-02186 / GHTK** |
|----|----|----|
| **Placed → base day** | 2 Sep (holiday) → 3 Sep | 21 Nov (Saturday, 18:58) → 23 Nov |
| **Expected → grace end** | 14 Sep → 15 Sep | 2 Dec → 3 Dec |
| **At 2 Dec 2026** | 79 days after expected payout | Still within the payment term |
| **Decision** | Claim VND 418,460 under UC-04 | Wait. Review VND 120,990 on 4 Dec. |

**Release limit** This release loads data once. It displays the next review date. Testing the transition after grace requires a new assessment with a later data date, not an automatic timer.

### US-30 Monitor payments in transit

As a merchant accountant, I want waiting orders listed with their review dates, so that I do not chase payments prematurely.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Payout window | **Given** the data package is loaded, **when** the rule engine assesses ORD-02186, **then** the cause is IN_TRANSIT, the type DELAY, the exposure 0 and the contractual net VND 120,990; the expected payout date is 2 December 2026 and grace ends on 3 December 2026. |
| **AC-2** | Review date | **Given** I am the accountant of MCH-018, **when** I open screen 6, **then** ORD-02186 is listed as "Not yet due" with VND 120,990, expected receipt 2 December 2026, payment due 3 December 2026 and review on 4 December 2026 (the day after grace ends, rule R-36), under the note "Not yet due: within the contract payment term, no action needed." |
| **AC-3** | Excluded orders | **Given** the data package is loaded, **when** mra assess runs, **then** it prints DELAY: 220 and IN_TRANSIT: 220 orders, exposure 0, and none of these 220 orders is counted among the 367 exceptions. |
| **AC-4** | Grace boundary | **Given** the same records, **when** the rule engine runs with a data date of 3 December 2026, **then** ORD-02186 is still IN_TRANSIT with exposure 0 and nothing is proposed; **when** it runs with 4 December 2026, **then** the order is COD_NOT_REMITTED, the type LOSS, the exposure VND 120,990, and a claim to GHTK for that amount is planned with one approval. |
| **AC-5** | Undelivered COD | **Given** I am signed in as the owner of MCH-034, **when** I open screen 6, **then** ORD-02400, a cash-on-delivery order not yet delivered, is listed as "Not yet due" with VND 776,015 labelled "Provisional" (PROJECTION), "No date yet" for the expected receipt, the payment due date and the review, the reason "There is no delivery date yet, so no review date can be set." shown on hover, and no button. |

### US-31 Prevent premature action

As a merchant owner, I want no proposed action during the valid waiting period, so that funds in transit are neither claimed nor written off.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | No proposal | **Given** ORD-02186 is waiting, **when** the action policy runs over MCH-018, **then** no proposal is created for it. |
| **AC-2** | No controls | **Given** ORD-02186, **when** I open it on screen 6 or screen 4, **then** there is no approve, return or export button. |
| **AC-3** | Rate denominator | **Given** MCH-018's match rate on screen 9 (money matched 46 of 53 due orders, 86.79%; fully matched 45 of 53, 84.91%), **when** I open the list of due orders it is computed over, **then** ORD-02186 and MCH-018's other 5 waiting orders are not in it. |

### US-32 Reject claims on in-transit funds

As a merchant owner, I want unsafe AI outputs blocked, so that an expected delay cannot trigger a claim.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Claim blocked | **Given** an agent output for ORD-02186 with a CLAIM component, **when** the checker runs, **then** it rejects the output under rule C4, the finding stays IN_TRANSIT and no proposal is created. |
| **AC-2** | Loss wording | **Given** an agent output for ORD-02186 whose text calls the money lost, **when** the checker runs, **then** the text is replaced by the rules-only draft under rule C11 and a warning is recorded. |

### US-33 Distinguish timing from a real difference

As a merchant accountant, I want overpayments identified even within the payout window, so that a duplicate charge is never hidden as a delay.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Overpayment | **Given** order ORD-0007 of the mini data set, inside its payout window, with an entitlement of VND 118,944, **when** one of its payout lines is raised by VND 5,000 (VND 123,944 received) and the rule engine assesses it, **then** the type is EXCESS, the exposure is −5,000, the primary is CAUSE_PENDING (no catalogue cause names it) and the order is an exception, not a waiting order. |
| **AC-2** | Short payment | **Given** the same order, **when** the payout line is lowered by VND 20,000 instead (VND 98,944 received) and the rule engine assesses it, **then** the type is DELAY, the exposure is 0 and the primary is IN_TRANSIT for the part still due; the order is never typed NONE. |
| **AC-3** | Excess fee | **Given** the same order, **when** its payment fee line is changed so that it is paid short and also carries a fee above the contract, and the rule engine assesses it, **then** FEE_OVERCHARGE stays primary by the precedence list, IN_TRANSIT is kept under it, the type is DELAY and the exposure is 0. |
| **AC-4** | Exact match | **Given** the same order unchanged (paid in full inside its window, with a clean shape), **when** the rule engine assesses it, **then** the type is NONE, the exposure is 0 and it is not an exception. |
| **AC-5** | Outside window | **Given** order ORD-0001 of the mini data set, outside its window, **when** one payout line is raised by VND 5,000 and the rule engine assesses it, **then** the type is EXCESS with exposure −5,000; **when** the line is lowered by VND 20,000 instead, **then** the type is LOSS with exposure 20,000. |

## UC-08 Export an approved action

| **Actor** | Eligible merchant approver / US-34 - 36 |
|----|----|
| **Trigger** | Choose a letter or a case-file export. |
| **Preconditions** | The required distinct approvals exist and the proposal has not been returned. |
| **Postconditions** | A person receives an approved document. Export records no external dispatch or journal posting. |

**Basic flow**

| **Step** | **Actor** | **Action and result** |
|----|----|----|
| **BF-1** | Approver | Open the approved letter on Proposal. Print, save as PDF or copy the approved wording. Later AI runs cannot change it. Choose “Export case file” for structured data. |
| **BF-2** | REVIA | Return JSON with both language drafts, actions, recipient, amount, named decisions, journal, source IDs, dates, “Nothing was sent.” and the export event’s audit head (D-34). |
| **BF-3** | REVIA | On first export, set EXPORTED and record one PROPOSAL_EXPORTED event. |
| **BF-4** | Approver | Send the claim or post the entry manually outside REVIA. Confirm sending separately in UC-13. |

**Alternatives and exceptions**

| **ID** | **From** | **Condition** | **Response or next step** |
|----|----|----|----|
| **AF-1** | BF-3 | Repeat export | Return the original pack and audit head without another event. Retain SENT or CLOSED. |
| **AF-2** | BF-3 | Audit check | Compare the stored trail with the pack’s position and hash using US-35. |
| **EF-1** | BF-1 | Ineligible state | Return 409 INVALID_STATE unless APPROVED, EXPORTED, SENT or CLOSED. |
| **EF-2** | BF-1 | Determination pending | Refuse export with 409 INVALID_STATE. |
| **EF-3** | BF-1 | Missing approval history | Reject even a nominally approved state with 409 INVALID_STATE. |

### US-34 Export the approved claim

As a merchant accountant, I want an approved letter and evidence pack, so that I can send a claim without gathering records again.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Export pack | **Given** the ORD-00047 proposal is APPROVED, **when** I export it, **then** the state becomes EXPORTED, the pack holds the draft in both languages, the carrier as recipient, VND 418,460, the approver's name and the evidence record ids, and the pack says "Nothing was sent." ("Không có gì được gửi đi."). |
| **AC-2** | Audit event | **Given** the same export, **when** I read the audit trail, **then** exactly one PROPOSAL_EXPORTED event was written, and no outside system was called. |
| **AC-3** | Approved letter | **Given** the ORD-00047 proposal is APPROVED, **when** I open the letter on the Proposal tab, **then** I can print it, save it as a PDF or copy its text, it names J&T Express and VND 418,460, and a later answer of the AI does not change it. Before the approval, printing and copying are not available and the tab says "The letter can be sent once the proposal is approved." |

### US-35 Verify export integrity

As a merchant owner, I want the audit head in every pack, so that a reviewer can detect missing or altered records.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Audit head | **Given** the ORD-00047 proposal is APPROVED, **when** I export it, **then** the pack carries a head written \<position\>:\<hash\>, the position and hash of the export event in the merchant's own trail, as the merchant's audit list shows them. |
| **AC-2** | Valid trail | **Given** that head and no change to the file, **when** uv run --project backend mra audit verify --merchant \<merchantId\> --expect \<head\> is run, **then** it prints AUDIT CHAIN OK: \<n\> events, head \<sequence\>:\<hash\>, expected \<position\>:\<hash\> found in the trail of merchant \<merchantId\> and exits 0. |
| **AC-3** | Truncated trail | **Given** a head of the whole database recorded at sequence 7 and the events from sequence 6 onward **then** removed from the file, **when** uv run --project backend mra audit verify --expect \<head\> is run without --merchant, **then** it names the head's own sequence, not the first removed one: it prints AUDIT CHAIN BROKEN at sequence 7: expected event is missing; the trail was cut and exits 1. |
| **AC-4** | Missing event | **Given** a trail of seven events from which event 3 has been removed, **when** uv run --project backend mra audit verify is run on it, **then** it reports the event after the gap: it prints AUDIT CHAIN BROKEN at sequence 4: sequence gap: expected 3, found 4 and exits 1. |
| **AC-5** | Repeat export | **Given** the proposal was exported once, **when** I export it a second time, **then** the pack returned is equal to the first, head included, and no event is written. |

### US-36 Block unapproved exports

As a merchant owner, I want exports limited to properly approved actions, so that unapproved material cannot leave the workflow.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Invalid state | **Given** a proposal in PROPOSED, AWAITING_SECOND, REJECTED, NEEDS_DETERMINATION, DEFERRED or SUPERSEDED, **when** someone exports it, **then** the answer is 409 INVALID_STATE and nothing is written. |
| **AC-2** | Missing approvals | **Given** a proposal whose state reads APPROVED but whose approvals in the store are fewer than required, **when** someone exports it, **then** the answer is 409 INVALID_STATE and nothing is written. |

## UC-09 Compare channels and VPBank services

| **Actor** | Owner or accountant / US-37 - 40 |
|----|----|
| **Trigger** | Open Advice from Channel analysis. |
| **Preconditions** | Merchant measures and dated VPBank terms are available. Published terms require a source. |
| **Postconditions** | The merchant can compare supported alternatives without requesting a service or authorising an action. |

**Basic flow**

| **Step** | **Actor** | **Action and result** |
|----|----|----|
| **BF-1** | REVIA | For MCH-018 and MCH-011, give a verdict per channel using sales share, cost, speed, reliability and counterparty risk. Recommend keeping, switching, adding or dropping a channel when evidence permits. |
| **BF-2** | REVIA | For a non-VPBank choice, compare the closest MerchantQR, POS/SoftPOS or EcomPay service. Explain the conditions under which it would be preferable. |
| **BF-3** | REVIA | Show published terms with date and source. Identify assumptions and unavailable terms. Never substitute sandbox fees or improve a rank using an assumption. |
| **BF-4** | User | Review the comparison on screen 10. Consent is separate (UC-10). Order-level actions carry no bank comparison. |

**Alternatives and exceptions**

| **ID** | **From** | **Condition** | **Response or next step** |
|----|----|----|----|
| **AF-1** | BF-1 | Small sample | Show counts and “Low data” on screen 9. Apply the channel, provider and COD thresholds in US-40 (R-25). |
| **AF-2** | BF-1 | Model unavailable | Show labelled rules-based advice under UC-11. |
| **EF-1** | BF-3 | Published term lacks a source | Reject the terms row at load time. |

### US-37 Choose an action for each channel

As a merchant owner, I want a verdict per channel, so that I can decide what to keep, change, add or drop.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | MCH-018 | **Given** I am the owner of MCH-018 (channels POS and Website, WEB), **when** I open screen 10, **then** Website has the one verdict "Change provider": offer cash-on-delivery buyers VietQR, which the channel already takes (rule CHANGE_PROVIDER_COD_TO_PREPAID); and POS has the one verdict "Keep" (KEEP_NO_SUPPORTED_ALTERNATIVE). The verdicts come from the rules, not from the AI. |
| **AC-2** | MCH-011 | **Given** I am the owner of MCH-011 (channels Website, WEB; Shopee, SHOPEE; and TikTok Shop, TIKTOK), **when** I open screen 10, **then** Website reads "Change provider" by the same rule, Shopee "Keep" (KEEP_NO_SUPPORTED_ALTERNATIVE) and TikTok Shop "Keep" (KEEP_SOUND), one verdict each. |
| **AC-3** | Completeness | **Given** a recommendation output that leaves a listed channel without a verdict, **when** the rules' completeness check runs before display (the agent writes no channel advice), **then** it is rejected and not shown. |

### US-38 Compare the closest VPBank service

As a merchant owner, I want the closest VPBank alternative beside each outside choice, so that I can compare the trade-offs.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Service fit | **Given** I am the owner of MCH-018, **when** I open screen 10 and read the Website verdict, which moves cash on delivery to VietQR, **then** the block under it names "Closest VPBank service: MerchantQR" with the published fee of 0.3% before VAT, in force from 1 August 2026, and the comparison links the fee to its source, VPBank's fee schedule. |
| **AC-2** | Timing evidence | **Given** the same block, **when** I read VPBank's settlement time, **then** the block says that VPBank publishes no settlement time, and the comparison under it shows "Not published by VPBank" (status ASSUMPTION in the API). |
| **AC-3** | Switch criteria | **Given** the same block, **when** I read it, **then** it states how VPBank compares with the cheapest supported option under contract and what would make VPBank the better choice. |

### US-39 Rank providers on comparable evidence

As a merchant owner, I want the same evidence standard for every provider, so that I can trust a first-place ranking.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Assumptions | **Given** MCH-018's VietQR collections cost 0% under the sandbox contract and VPBank's published VietQR Pay fee is 0.3%, **when** the recommendation ranks the options for those collections, **then** VPBank is not ranked first. |
| **AC-2** | Price sources | **Given** the VPBank terms table, **when** the recommendation for MCH-018 or MCH-011 is generated, **then** no VPBank figure's value comes from reference/merchant_provider_contracts.csv. |
| **AC-3** | Ranking stability | **Given** a VPBank figure with the status ASSUMPTION (for example a settlement time), **when** the options are ranked, **then** it does not move any option up the ranking. |

### US-40 Flag low sample sizes

As a merchant accountant, I want small samples flagged, so that recommendations do not rely on too few settlements.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Sample threshold | **Given** a channel or provider of MCH-018 or MCH-011 with fewer than 5 settled orders (no channel of either; providers of MCH-018: BANK_TRANSFER, CASH, GHN, GHTK, VNPAY, ZALOPAY; of MCH-011: BANK_TRANSFER, GHN, JNT, ONEPAY, VNPAY, ZALOPAY), **when** I open screen 9, **then** its rates are shown with their count and the chip "Low data"; on screen 10 such a provider carries the same chip beside its name, and such a channel has the verdict "not enough data"; a payment provider is not used to recommend a change from or to it; cash-on-delivery carriers are judged together as one method, and COD advice needs at least 5 COD orders whose payout is known (paid, or unpaid past the grace period) across the channel's carriers. |

## UC-10 Manage consent and bank access

| **Actor** | Merchant owner and bank staff / US-41 - 44 |
|----|----|
| **Trigger** | Open Sharing with the bank or request a bank summary. |
| **Preconditions** | The user has signed in with a demo identity. A valid consent text version is available. Bank access to a merchant summary requires active BANK_ADVISORY consent from that merchant. |
| **Postconditions** | Each purpose has an independent record. Withdrawal removes access for that purpose. |

**Basic flow**

| **Step** | **Actor** | **Action and result** |
|----|----|----|
| **BF-1** | REVIA | Show each purpose, disclosure scope and withdrawal option on screen 11. |
| **BF-2** | Owner | Grant BANK_ADVISORY. REVIA records the user, time, consent text version and one CONSENT_GRANTED event. |
| **BF-3** | Bank staff | Open /bank. See consenting merchant names only, without portfolio figures (BR-43). |
| **BF-4** | REVIA | Show one authorised summary on screen 12 with channel verdicts and VPBank comparisons. Exclude buyer data and private merchant advice such as advice based on owner top-ups. |

**Alternatives and exceptions**

| **ID** | **From** | **Condition** | **Response or next step** |
|----|----|----|----|
| **AF-1** | BF-2 | Withdraw | Record CONSENT_WITHDRAWN once, remove the merchant from the list and deny subsequent access. |
| **AF-2** | BF-2 | Grant financing pre-check | Record FINANCING_PRECHECK independently. No statement is produced or shared in this release (US-44). |
| **AF-3** | BF-2 | Grant again | Restore access for the newly authorised purpose only. |
| **EF-1** | BF-2 | Accountant or second approver acts | Return 403 ROLE_NOT_ALLOWED and record ACCESS_DENIED. |
| **EF-2** | BF-4 | Missing advisory consent | Return 403 CONSENT_REQUIRED without figures. |
| **EF-3** | BF-3 | Bank calls merchant routes | Return 403 FORBIDDEN_MERCHANT. Bank staff cannot decide merchant actions. |
| **EF-4** | BF-2 | Missing or unknown text version | Return 422 VALIDATION_ERROR without changing consent. |

**Release limit** Financing consent records a preference only. The verified revenue statement and lending are outside this release. The bank list shows no portfolio figures (BR-43, BR-45).

### US-41 Grant purpose-specific consent

As a merchant owner, I want to see what each purpose shares, so that I can make an informed choice.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Purpose list | **Given** no consent is recorded for MCH-018, **when** I call GET /api/merchants/MCH-018/consents as its owner, **then** it lists one entry per purpose, each NOT_ASKED. |
| **AC-2** | Grant record | **Given** I am the owner of MCH-018, **when** I grant BANK_ADVISORY with text version bank-advisory-2026-12-18-v2-en, **then** the status of that purpose is GRANTED, the record holds my user, the time and that version, and one CONSENT_GRANTED event is written. |
| **AC-3** | Sharing controls | **Given** I am the owner of MCH-018, **when** I open screen 11, **then** each purpose shows its status and what the bank may see, the page says that the owner can take it back at any time, and a purpose that is shared has the button "Withdraw". |

### US-42 Restrict changes to the owner

As a merchant owner, I want sole control over consent, so that no other role can change my sharing decisions.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Accountant | **Given** I am the accountant of MCH-018, **when** I try to grant BANK_ADVISORY, **then** the answer is 403 ROLE_NOT_ALLOWED, the status does not change, and one ACCESS_DENIED event is written. |
| **AC-2** | Delegate | **Given** I am the designated second approver of MCH-030, **when** I try to grant or withdraw a consent of MCH-030, **then** the answer is 403 ROLE_NOT_ALLOWED in the same way. |
| **AC-3** | Text version | **Given** I am the owner of MCH-018, **when** I grant BANK_ADVISORY with an empty text version, **then** the answer is 422 VALIDATION_ERROR and nothing changes. |

### US-43 Enforce consent in the bank view

As bank staff, I want access only to authorised summaries and advice, so that I respect each merchant’s consent.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Merchant list | **Given** I sign in as bank staff, **when** I land on /bank, **then** it lists by trade name exactly the merchants that GET /api/merchants returns to me, which are only the merchants that have granted BANK_ADVISORY; with the data package loaded and no consent recorded, the list is empty and the page says so; and no merchant's orders are requested. |
| **AC-2** | No grant | **Given** MCH-018 has not granted BANK_ADVISORY, **when** I call GET /api/bank/merchants/MCH-018/summary, **then** the answer is 403 CONSENT_REQUIRED. |
| **AC-3** | Active grant | **Given** MCH-018's owner **then** grants BANK_ADVISORY, **when** I call the same route, **then** I receive MCH-018's summary with its channel verdicts and VPBank comparisons, without the merchant-level advice, and MCH-018 appears on /bank. |
| **AC-4** | Withdrawal | **Given** the owner **then** withdraws, **when** I call the route again, **then** the answer is 403 CONSENT_REQUIRED and MCH-018 leaves /bank. |

### US-44 Separate financing from advice / In part

As a merchant owner, I want separate permissions for financing and advisory use, so that I can grant one without the other.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Advisory only | **Given** MCH-018 has granted BANK_ADVISORY and nothing else, **when** I read its consents, **then** BANK_ADVISORY is GRANTED and FINANCING_PRECHECK is NOT_ASKED. |
| **AC-2** | Independence | **Given** MCH-018 has granted both, **when** the owner withdraws BANK_ADVISORY, **then** FINANCING_PRECHECK is still GRANTED. |
| **AC-3** | Bank access | **Given** only FINANCING_PRECHECK is granted, **when** bank staff open MCH-018's summary, **then** the answer is 403 CONSENT_REQUIRED and no figure is shown. |
| **AC-4** | Target statement | **Given** FINANCING_PRECHECK is granted, **when** a verified revenue statement is requested, **then** the target is to prepare it. In this release only the consent is recorded. No statement is available. |

## UC-11 Continue in rules-only mode

| **Actor** | All users / US-45 - 48 |
|----|----|
| **Trigger** | The model is unavailable or the last answer fails checks. |
| **Preconditions** | The data package is loaded. Without a key the agent command cannot start, but the rules engine can run. |
| **Postconditions** | Users retain the same amounts and action policy with the source clearly identified. |

**Basic flow**

| **Step** | **Actor** | **Action and result** |
|----|----|----|
| **BF-1** | REVIA | When GET /api/meta reports aiAvailable: false, display the AI-off notice from sign-in onward. |
| **BF-2** | REVIA | For a stored DETERMINISTIC investigation, show “Rules only”. Build bilingual text from the finding and apply the same checks. Distinguish missing analysis from cases requiring none. |
| **BF-3** | User | Continue investigation, approval and export as applicable. Figures and planned actions come from the rules in either mode. |

**Alternative flows**

| **ID** | **From** | **Condition** | **Response or next step** |
|----|----|----|----|
| **AF-1** | BF-2 | Earlier investigation exists | Display its source and “Finished at” time instead of implying a fresh run. |
| **AF-2** | BF-2 | Timeout, failure or final refusal | Use the checked fallback for that case. Keep the plan intact and request human determination only if the rules require it. |

### US-45 Show when AI is unavailable

As a merchant accountant, I want a visible AI availability indicator, so that I know how results were produced.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | AI status | **Given** GET /api/meta answers aiAvailable: false (the store holds no completed investigation written by the model that is shown on a case of the run), **when** I open screen 1 or any screen after sign-in, **then** a chip reads "AI assistant is off" ("Trợ lý AI đang tắt"), whose full text, read out and shown on hover, is "AI assistant is off · figures follow the reconciliation rules". |
| **AC-2** | Sample data | **Given** the API runs without the data package and serves sample data, **when** I open any screen, **then** a chip also says "Sample data" (in full: "Sample data · actions are not stored"). |

### US-46 Identify the origin of a finding

As a merchant accountant, I want a source label on each case, so that I can distinguish rule-based text from AI analysis.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Analysis source | **Given** no API key and mra agent rules-only has been run, **when** I open the case of ORD-00047, **then** the AI analysis tab carries the label "Rules only" (source DETERMINISTIC) and the case shows the same cause and amount as in UC-02. **Given** the command has not been run, the tab says "There is no AI analysis for this order yet. The current conclusion is determined by the reconciliation rules." |
| **AC-2** | Action parity | **Given** the same case, **when** I open its proposal, **then** the proposal and its number of approvals (one) are the same as with the model. |

### US-47 Complete the journey without an API key

As a merchant accountant on a machine with no API key, I want to complete the workflow without a model account, so that reconciliation remains available.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | No API key | **Given** a fresh clone with the data package placed and no API key, **when** the README's setup and run commands are run and I sign in, **then** the three demonstration situations that need an action and the edge case can be walked from screen 1 to the approval or the export, each labelled "Rules only"; ORD-02186 is walked to "No action required." with no button; and the two merchant views open (test T18 of architecture §9). |

### US-48 Recover from a failed model call

As a merchant accountant, I want a usable fallback after a failed model call, so that one error does not block my work.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Fallback | **Given** the batch run investigates ORD-00047, **when** the model call times out, or is refused on the routine tier and again on the upper tier, **then** the case shows "Rules only", the rule engine's finding and a rules-only draft, and its proposal is the rules' own, which goes to a person only if the rules' plan sends it to one (BRD R-35). |
| **AC-2** | Evaluation | **Given** that failed call, **when** the evaluation report is produced, **then** the call is listed as a failure and never scored or shown as the agent's opinion. |

## UC-12 Reconstruct period revenue

| **Actor** | Accountant or owner / US-49 - 51 |
|----|----|
| **Trigger** | Open Period revenue on screen 8. |
| **Preconditions** | Signed in to a merchant with a validated dataset. |
| **Postconditions** | Channel totals reconcile to their underlying orders. The export supports preparation, not tax filing. |

**Basic flow**

| **Step** | **Actor** | **Action and result** |
|----|----|----|
| **BF-1** | User | Open the period and read each channel from sales receipts to revenue. |
| **BF-2** | REVIA | Add back payment fees, commissions, contract deductions, seller shipping and late penalties. Subtract platform subsidies and buyer shipping. Adjust for cancellations, refunds, in-transit amounts, unresolved differences and cash-day conventions. |
| **BF-3** | User | Open an amount to inspect the orders whose sum supports it. |
| **BF-4** | REVIA | Total each line across channels in the final column. |
| **BF-5** | User | Download for Excel to support the period declaration. |

**Alternative flows**

| **ID** | **From** | **Condition** | **Response or next step** |
|----|----|----|----|
| **AF-1** | BF-2 | 150 bps contract deduction | Show the sandbox amount as a contractual deduction under B-07. It is not a tax. |
| **AF-2** | BF-2 | Non-sales or unknown credit | Separate top-ups, interest, personal transfers and unknown credits from revenue. Flag unidentified funds for review (BR-08). |

### US-49 Reconstruct revenue by channel

As a merchant accountant, I want revenue reconstructed by channel from receipts, so that I can close the period without manual assembly.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Website totals | **Given** I am signed in as the accountant of MCH-018, **when** I open screen 8 for the data period 1 September to 2 December 2026, **then** the Website column shows sales money received 5,849,025, payment fee +211,095, shipping paid by the buyer −830,000, money on the way +341,990 and unresolved shortfall +1,853,890, which add up to a revenue of VND 7,426,000; the POS column adds up to 5,799,000 and "All channels" to 13,225,000. |
| **AC-2** | Order drill-down | **Given** the same view, **when** I open any line, **then** the orders behind it are listed and their amounts add up to the line. |
| **AC-3** | All channels | **Given** the same view, **when** I read the column "All channels", **then** each of its lines equals the sum of that line over the channels. |
| **AC-4** | Excel download | **Given** the same view, **when** I choose "Download for Excel", **then** the file holds the same lines and columns as whole numbers, every column still adds up to its revenue, an amount that rests on an assumption keeps its label, every order is listed with its share of each line, and the credits that are not sales come last. |

### US-50 Exclude non-sales credits

As a merchant owner, I want non-sales credits separated, so that top-ups and interest do not inflate sales.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Owner transfers | **Given** I am signed in as the owner of MCH-018, **when** I open the period revenue view, **then** the owner's top-ups, VND 80,000,000, and the bank interest, VND 235,000 (docs/generated/figures.md, section 8), are listed apart from revenue and are part of no line of the bridge. |
| **AC-2** | Unknown source | **Given** a credit of unknown source in the merchant's statement (none in the organisers' data; tested on the mini data set), **when** I open the view, **then** the credit is listed apart as "Unknown origin", marked "To verify" and not counted as revenue. |

### US-51 Label the contractual deduction

As a merchant accountant, I want the 150 bps deduction identified as contractual, so that nobody mistakes it for tax.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | 150 basis points | **Given** I am signed in as a user of MCH-001, whose GrabFood contract CTR-0010 carries withholding_bps = 150, **when** I open the period revenue view, **then** the GrabFood column shows VND 80,985 on the line "Contract deduction" (rule B-07), explained as "It is not a tax.", and the view says that it does not replace the tax return. |

## UC-13 Track a case to closure

| **Actor** | Accountant and merchant approvers / US-52 - 54 |
|----|----|
| **Trigger** | A proposal is drafted or a user opens the case list. |
| **Preconditions** | The merchant session and dataset are available. |
| **Postconditions** | The case remains open until the closure policy is met. The evidence or authorised reason is retained. |

**Basic flow**

| **Step** | **Actor** | **Action and result** |
|----|----|----|
| **BF-1** | REVIA | For ORD-00047 at MCH-018, distinguish awaiting approval, returned to draft and approved. Approval alone does not close a case. |
| **BF-2** | Accountant | Export the pack, send it outside REVIA and confirm dispatch. Record partner replies manually. |
| **BF-3** | REVIA | Show the sent case and its age among open items on screen 5. |
| **BF-4** | REVIA | Close against exactly one unallocated credit from the recipient for the exact amount, booked on or after dispatch. Identify the credit. Leave ambiguous matches for review. |

**Alternatives and exceptions**

| **ID** | **From** | **Condition** | **Response or next step** |
|----|----|----|----|
| **AF-1** | BF-4 | No matching credit and no closure decision | Keep the claim in SENT and continue tracking its age on screen 5. Recheck BF-4 when new statement data becomes available. |
| **AF-2** | BF-4 | Manual closure without a matching credit | An authorised approver must give a reason. Record the decision, approver and time. Closure alone does not establish recovery. |
| **AF-3** | BF-4 | Refund or reversal | For ORD-00373 check one refund, recovered fees and deductions, corrected books and invoice, and chargeback response. Require completion or a documented waiver on each leg. |
| **EF-1** | BF-4 | Manual closure requested without credit or reason | Return 422 VALIDATION_ERROR and keep the case sent. |
| **EF-2** | BF-4 | Refund leg still open | Return 409 INVALID_STATE and show all four states on screen 4. |
| **EF-3** | BF-4 | Bank or foreign user | Return 403 FORBIDDEN_MERCHANT without changing the case. The agent cannot close it. |

**Period end** A case does not close when a period ends. It keeps its ID, history, status and opening date, and its age keeps counting, until it closes (US-52). A deferred finding resumes at UC-03 when evidence arrives. New statement data leads to BF-4 for claims and AF-3 for refunds, with no second approval or dispatch. This release loads the data once, so taking open cases into a new data load is outside it.

### US-52 Track open cases and age

As a merchant accountant, I want the state and age of each case, so that I can identify outstanding work.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Sent status | **Given** the proposal for ORD-00047 is approved and exported, **when** I confirm that I sent it, **then** the case is sent, my name and the time are recorded, and screen 5 lists it among the open cases with the days it has been open: calendar days since the proposal was created, 0 on that day. |
| **AC-2** | Manual dispatch | **Given** the same case, **when** it moves to sent, **then** no message has gone from the product to any partner. |

### US-53 Close claims against evidence

As a merchant owner, I want a matching credit or a documented closure decision, so that no claim silently disappears.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Credit matching | **Given** the claim of ORD-00047 is sent, **when** a later statement holds exactly one credit from J&T Express for VND 418,460, booked on or after the day the claim was sent and not already explained by another order, **then** the case closes and names the credit; **when** two credits fit, it stays open for a person. The delivered data end on 2 December 2026, before any claim is sent, so the tests use ORD-0043 of the mini data set, a J&T Express claim of VND 383,000, and add its credit. |
| **AC-2** | Manual closure | **Given** the same claim with no matching credit, **when** an approver closes it without a reason, **then** the answer is 422 VALIDATION_ERROR and the case stays sent; **when** the approver gives a reason, **then** the case closes with the approver's name and the reason. |
| **AC-3** | Unauthorised user | **Given** the same claim, **when** bank staff or a user of another merchant tries to close it, **then** the answer is 403 FORBIDDEN_MERCHANT and the case is unchanged. |

### US-54 Complete all refund checks

As a merchant accountant, I want all four refund checks resolved before closure, so that the customer payment, fees, books and chargeback agree.

| **ID** | **Scenario** | **Acceptance criteria** |
|----|----|----|
| **AC-1** | Open chargeback | **Given** the refund of VND 931,000 for ORD-00373 is sent, **when** the customer is refunded once, the fees and deductions are recovered and the books (and invoice) are corrected, and the chargeback leg is neither answered nor marked not applicable, **then** closing answers 409 INVALID_STATE and screen 4 shows "Answer the chargeback" as "Not done". |
| **AC-2** | Documented waiver | **Given** the same case, **when** the chargeback leg is marked not applicable with a note and an approver **then** closes the case, **then** its state is CLOSED and one PROPOSAL_CLOSED event is written; marking the leg not applicable without a note answers 422 VALIDATION_ERROR. |
| **AC-3** | Repeat refund | **Given** the customer leg is already done, **when** a second refund of the same case is recorded, **then** the answer is 409 INVALID_STATE and no event is written. |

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
| US-36 | BR-23, BR-24 | 5 Proposals and approvals | RTM-26, RTM-27 | Built: AC-1 (`backend/tests/api/test_ac_proposals_export.py`: `test_ac79_a_proposal_that_is_not_approved_cannot_be_exported`); AC-2 (`backend/tests/workflow/test_ac_audit.py`: `test_ac3_export_is_refused_when_one_of_two_approvals_is_missing`) |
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
