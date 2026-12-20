# REVIA: AI Merchant Revenue Assurance Agent. Business Requirements Document (BRD), Hack4Biz Round 2, Topic 2

Submission edition. The detailed edition is in the GitHub repository, `docs/brd/brd.md`.

## Document control

| Item | Detail |
|---|---|
| Title | REVIA: AI Merchant Revenue Assurance Agent. Business Requirements Document (BRD), Hack4Biz Round 2, Topic 2 |
| Version | 1.4 |
| Date | 20 December 2026 |
| Status | Approved |
| Edition | Submission edition, drawn from the detailed edition (`docs/brd/brd.md`, version 1.4), which holds the detail and the version history |
| Figures | Frozen on 18 December 2026, as in the detailed edition |
| Case sponsor | VPBank |
| Product name | REVIA, short for Revenue Intelligence Assistant (decided 17 December 2026) |

**Approvals**

| Role | Covers | Decision | Date |
|---|---|---|---|
| Product owner (project manager) | Version 1.4, submission edition | Approved | 20 December 2026 |

**How statements are labelled.** A **market fact** is dated research with its publisher and a source id, such as [S26]. A **dataset observation** comes from the organisers' synthetic data package; it describes the sandbox only and is never a market rate (Case §4). An **inference** is a conclusion drawn from sources where no source states it. An **assumption** is a choice where no source settles the point, with an id (section 6.3). Sources and terms: Appendices B and A of the detailed edition. Section 5 also cites the architecture document (`docs/proposal/architecture.md`), the solution proposal (`docs/proposal/proposal.md`) and research note RN10 (`docs/research/10-model-cost.md`). Money is in whole Vietnamese dong (VND).

**Abbreviations.** COD: cash on delivery. CASA: current and savings account balances, the bank's low-cost deposits. SLA: the payout time a contract gives, in business days. FTE: the working time of one full-time person. SME: small and medium-sized enterprise. Kinds of difference, with the screen terms: loss or money at risk (Thiếu hụt), excess (Thu thừa), bookkeeping issue (Sai lệch sổ sách); money inside its payout window is a receivable not yet due (Phải thu trong hạn), never an exception. A proposal awaiting approval is shown as Chờ duyệt.

## Summary of the solution

REVIA computes what each order should pay out, and when, under the merchant's contracts, and compares it with the payment, settlement, bank and book records. For each exception it names the cause, sizes the money and drafts the action for approval. It proposes and never executes (BR-23).


## 1. Market context, target segment and problem statement

### 1.1 Market context

Desk research on 10 and 15 December 2026. A survey figure describes those who answered it, not the whole market. All market facts, M1 to M63: detailed edition, section 1.2.

| # | Market fact | Source, date |
|---|---|---|
| M36 | 363,585 active enterprises in "wholesale and retail; repair of motor vehicles and motorcycles" at 31 December 2025, of 1,017,056 in all. Retail is not shown separately | Statistics Office, Vietnam Enterprise White Book 2026 [N02], 6 Oct 2026 |
| M37 | SMEs are 97.4% of enterprises (computed from the White Book's counts); 67.1% are micro | Statistics Office [N02], 6 Oct 2026 |
| M38 | The tax authority manages e-commerce data on over 104,000 enterprises and over 1 million households and individuals | Báo Pháp luật Việt Nam, Tax Department figures [N23], 3 Dec 2026 |
| M39 to M41 | Of responding enterprises: 52% sell through social networks, 46% have their own website, 25% sell on platforms; 91% take internet-banking transfer, 85% cash; 88% use accounting software | VECOM, E-Business Index 2026 [N03], 27 May 2026 |
| M44 | As reported, platforms withhold tax for household and individual sellers; neither report says they do so for enterprises | Báo Pháp luật Việt Nam [N23], 3 Dec 2026; Tạp chí Kinh tế - Tài chính [N22], 5 Dec 2026 |
| M45 | From the amount transferred alone, a seller finds it hard to work out the gap against the order value | Tạp chí Kinh tế - Tài chính, Ministry of Finance [N22], 5 Dec 2026 |
| M60 | COD and e-wallet incidents are on record, for example VND 39,531,567 of COD appropriated by a carrier branch employee | Báo Thanh tra [N13], 22 Apr 2025, and others |
| M19 | VPBank reports about 200,000 SME customers and a 2026 merchant and acquiring pillar | VPBank, Annual Report 2025 [S26], Mar 2026 |
| M21, M22 | VPBank fees from 1 August 2026: VietQR Pay 0.3%; no VPBank page opened states a settlement time | VPBank fee schedule [S27], 24 Jul 2026; VPBank QR Payment page [N31], 1 Jan 2026; Thương hiệu & Công luận [S25], 4 Sep 2026 |
| M46, M56 | OCB, and VPBank itself, advertise reconciliation of the money that passes through their own accounts | VPBank [N30], 2 Jul 2026; Vietnam Banks Association, on OCB [N27], 27 Feb 2026 |
| M54 | From 1 July 2026 a micro enterprise needs no chief accountant and may hire an accounting service (Circular 58/2026/TT-BTC, as reported) | Hà Tĩnh provincial portal, reprint of VTV [N18], 28 May 2026 |
| M58 | The only Vietnamese time figure found: data entry, reconciliation and error handling "can take one to several hours each day" for busy household businesses; unattributed | [N39], 21 Apr 2026 |
| M29 | Australian vendor survey: about 6 hours a week lost on accounting and reconciliation together | IT Brief Australia, Adyen and YouGov survey [S31], 12 May 2025 |

### 1.2 How far the evidence carries the focus

**It supports** a focus on multi-channel SME retailers, with limits. Only a ceiling of the segment, the 363,585 enterprises of M36, can be stated; it is not a market size. **Inference:** an enterprise declares its platform revenue itself while the tax authority holds platform data on it (M38, M44); the pressure to reconcile is indirect. **Inference:** no tool found reconciles orders, marketplace payouts, carrier COD, gateway and e-wallet settlements and the bank statement together, per order, with an explanation of each difference.

**It does not support** three points. Small sellers are mostly households: 74.11% of the sellers Sapo surveyed (M48). Most enterprises are micro and may outsource their accounting (M37, M54), so a dedicated reconciliation accountant may be uncommon (inference). No measured Vietnamese figure for time or money lost exists; the one time figure is unattributed (M58). Detailed edition, sections 1.3 and 1.8.

### 1.3 What the organisers' data package shows

Dataset observations, from 40 merchants (16 household businesses, 24 companies) and 2,400 orders, 1 September to 2 December 2026.

| Observation | Figure |
|---|---|
| Orders with no difference | 1,813 |
| Orders only waiting | 220: 219 inside their payout window, 1 COD order not yet delivered |
| Exceptions | 367: loss or money at risk 181, excess 30, bookkeeping issue 156 |
| Money owed to merchants | VND 62,569,719: VND 43,483,557 by contract, VND 10,560,034 projected, VND 7,419,000 provisional (mis-linked pairs), VND 1,022,000 by the cash-drawer reporting convention and VND 85,128 on an assumed card rail |
| Money held that belongs to customers | VND 17,436,254 net; customers paid VND 17,890,000, which is the refund owed |
| Unresolved differences by channel | In-store (POS) 171, own website (WEB) 95, marketplace 67, food delivery 34 |

Four findings shape the requirements. Only the date rule tells a delay from a loss. The contract, not the bank statement, exposes an overcharge: on 15 orders the provider charged more than the contract while the books copied the bank. On 15 orders the books still use the old MoMo rate, and the right action is to correct the books. On 8 payments the merchant's system and the gateway name different orders.

### 1.4 Target segment and channel focus

Agreed on 14 December 2026:

- **Target customer:** small and medium-sized retail businesses (SME) that sell on several channels. **Secondary segment:** household businesses with a similar reconciliation process (Assumption A-11).
- **Primary user:** the accountant or staff member reconciling revenue (Assumption A-15). **Secondary:** the owner, director or finance manager. **Business stakeholder:** VPBank.
- **Channel focus:** direct online sales collected by COD and several payment providers, alongside marketplaces and possibly a store. The own website is one focus channel, not the only one; the four demonstration situations are on it. Every order is still processed.

Why: the case allows a focus (Case §3); VPBank reports about 200,000 SME customers (M19); exceptions occur on every channel family (section 1.3). Alternatives: detailed edition, section 1.5.

### 1.5 Pain points and problem statement

**Pain points,** the team's own analysis, not yet checked with users. **P01** Collecting and comparing data takes a long time. **P02** Hard to know exactly how much should have been received. **P03** Hard to tell receivables not yet due from money truly overdue. **P04** A difference is found but its cause is hard to establish. **P05** Hard to know what to handle first. **P06** Preparing the action and its evidence takes time. **P07** Hard to control approvals and follow results. **P08** Hard to judge how well each collection channel performs.

**Problem statement.** Small and medium-sized retail businesses that sell on several channels struggle to control the revenue they actually receive, because transaction data is fragmented, payment terms are complex and their systems disagree. The person in charge of reconciliation spends a long time working out how much should have arrived and when, telling late payments apart from real losses, investigating causes and choosing the right action. This raises operating cost, the risk of lost revenue and the risk of mishandling customers' money, and limits the business's ability to optimise its cash flow (the team's product proposal, translated). The evidence describes this difficulty in kind; it does not measure the time or money lost (detailed edition, section 1.7).

## 2. Stakeholders and user needs

### 2.1 Stakeholders

| Stakeholder | Need (Case §3 and Appendix C) |
|---|---|
| Reconciliation accountant | "Reconcile channels, correct books and prepare claims" |
| Owner or finance manager | "See what was earned versus received and what needs action" |
| Household business owner | "Simple, trustworthy checks without accounting staff" |
| VPBank | Shorter handling time per request, higher CASA balances, lower merchant churn, lower cost to serve |
| Bank staff | "Understand a merchant's collection issues and recommend suitable services" |
| Providers and carriers | "Receive precise, evidenced claims" |
| Buyers | Refunds owed; data protection |

### 2.2 User needs

| ID | Need (pain point) | Requirements |
|---|---|---|
| UN01 | What should have arrived, and what did (P01, P02) | BR-01, BR-09, BR-10 |
| UN02 | Which differences are only waiting (P03) | BR-11, BR-33 |
| UN03 | Each exception's cause and records (P04) | BR-12, BR-13, BR-35, BR-36 |
| UN04 | What to handle first, customer money at the top (P05) | BR-18, BR-06, BR-07 |
| UN05 | A drafted action with evidence, owner and entries (P06) | BR-14, BR-15, BR-17 |
| UN06 | Route actions to approvers; record steps (P07) | BR-16, BR-24, BR-25, BR-26 |
| UN07 | Compare channels on cost and speed (P08) | BR-03, BR-04, BR-05, BR-19 |
| UN08 | Owner: earned against received | BR-03, BR-06, BR-07 |
| UN09 | Owner: approve or reject with a plain explanation | BR-16, BR-24, BR-25 |
| UN10 | Owner: an honest channel comparison | BR-19, BR-20, BR-21, BR-22 |
| UN11 | Owner: control sharing with the bank | BR-27 |
| UN12 | Bank: a consenting merchant's collection issues | BR-19, BR-20, BR-27 |
| UN13 | Bank: VPBank ranked on the same evidence | BR-21, BR-22 |
| UN14 | Bank: no leaks, no action without approval | BR-23, BR-28, BR-29 |

**Roles.** The owner, the accountant and the designated second approver (R-28) may each approve; two approvals need two different named people. Only the owner grants consent; bank staff and the agent cannot approve.

## 3. As-Is and To-Be process

### 3.1 As-Is

Today the cashier records orders and counts cash, the owner checks bank alerts, and the accountant matches orders, payouts and bank statements in Excel, checks causes with partners, prepares claims, refunds or corrections, and follows them up. Payouts arrive as lump sums and fee terms change (P01, P02); money not yet due is confused with money lost (P03); causes are slow to find (P04); nothing says what to handle first (P05); evidence is gathered by hand (P06); approvals sit in e-mail or chat, and cases are dropped before the money is recovered (P07). In practice the carrier, not the cashier, holds COD money; Appendix A expects the remittance seven business days after the order (B-11), so a COD order cannot be checked at the daily close. Stages from Case Appendix C; step table: detailed edition, section 3.1.

![As-Is BPMN diagram: the customer, and the merchant's sales staff or cashier, shop owner and reconciliation accountant, from the order to the tax declaration. Full size: `docs/diagrams/as-is-bpmn.pdf`](../diagrams/as-is-bpmn.png)

### 3.2 To-Be

BP-01, reconciliation, as designed. **What the diagram draws that the MVP does not do:** masking (nothing personal is loaded); the automatic re-check the day after grace ends (the review date is computed and shown on screen 6); selecting an eligible approver, reassignment and the "no reply by the review date" timer; setting a review date (a person defers instead); "Revise proposal. Reset approvals" (a rejection, which must give a reason, ends the proposal); and the branch labelled "Valid" to the stronger model (the MVP re-runs under R-32 instead).

![BP-01, revenue reconciliation and exception handling, as designed. Full size: `docs/diagrams/to-be-bpmn.pdf`](../diagrams/to-be-bp-01.png)

The MVP covers stages 3 to 7. The rules compute every figure, the agent investigates and drafts, a checker guards its output, and people decide. BP-01 as the MVP runs it:

1. Load the data with no personal or free-text field; scope every record to one merchant.
2. Compute the net due and the due date under Appendix A (section 5.1).
3. Give each order a status: matched, waiting or exception (section 5.2).
4. The agent investigates each exception without the rules' answer (BR-35).
5. Conflicting evidence waits for a named person's determination (R-08).
6. The rules set the action, owner, amount and number of approvals (R-26, R-27).
7. Named people approve (R-27); only then can the pack be exported, as a JSON file, and nothing is sent; every step is audited (BR-26).

**What the MVP does differently.** It investigates in one batch run. Every case starts on Claude Haiku 5.5 (`claude-haiku-5-5`) and runs once on Claude Opus 5.5 (`claude-opus-5-5`) only under R-32; no rule routes hard cases. A disagreement is not sent to a person, and the draft put to approval is always the rules' draft.

**BP-02 to BP-04.** The rules give one verdict per channel with the VPBank alternative (BP-02); the owner grants or withdraws consent per purpose (BP-03); bank staff see a summary only with consent (BP-04).

### 3.3 The four demonstration situations and the edge case

Dataset observations. The case fixes the first three orders; the fourth is the team's choice. Arithmetic: detailed edition, Appendix E.1.

| Order | Finding | Proposed action |
|---|---|---|
| ORD-00047, MCH-018 | COD not remitted; expected 14 September 2026, 79 calendar days before the cut-off | Claim to the carrier for VND 418,460, the net after the carrier fee; one approver |
| ORD-00373, MCH-011 | Duplicate capture: VND 1,862,000 charged for VND 931,000 | Refund of VND 931,000 with its book correction, first in the work list; two approvers (the books change) |
| ORD-02186, MCH-018 | Receivable not yet due (Phải thu trong hạn): expected 2 December 2026, grace to 3 December | None. Look again on 4 December 2026 |
| ORD-02095, MCH-030, a household business (team's choice) | Stale fee schedule: the books use the old rate; the money is right | Book correction of VND 6,712; two approvers; no claim |
| Edge case: ORD-01482, ORD-01483, MCH-031 | One payment of VND 1,918,000; two identifiers disagree | Nothing proposed until a person decides |

## 4. Business requirements and their priority

**Must:** required by the case, or the product fails without it. **Should:** expected by the case's assessment or by the team's design; the product works without it. **Could:** useful, not required, not built in this round. Verification: detailed edition, section 4; key use cases and acceptance criteria: the table at the end of this section; full use cases in `docs/requirements/use-cases.md`; trace to tests in `docs/requirements/rtm.md`.

**Screens,** in brackets, with the product's Vietnamese names: 1 Sign in, 2 Overview (Tổng quan đối soát), 3 Orders (Đơn hàng), 4 Case file, 5 To do (Việc cần làm) and Proposals and approvals (Đề xuất và phê duyệt), 6 Receivables not yet due (Phải thu trong hạn), 7 to 9 Channel analysis (Phân tích kênh: Measures, Advice, Sharing with the bank), 10 Businesses (bank staff), 11 Rules and method (not built), 12 Ask (not built); "none": no screen.

| ID | Requirement (case source) | Priority (screen) |
|---|---|---|
| BR-01 | A UI runs the whole workflow end to end (§6.1) | Must (2 to 10) |
| BR-02 | Runs on the data package, with integrations simulated (§6.1) | Must (none) |
| BR-03 | Match rate per merchant and channel: money matched and fully matched (§6.2) | Must (7, 2) |
| BR-04 | Deductions and effective fee, as taken and as the contract says (§6.2) | Must (7) |
| BR-05 | Settlement speed: median days, maximum, on-time rate (§6.2) | Must (7) |
| BR-06 | Unresolved differences by kind (§6.2) | Must (2, 5) |
| BR-07 | Open exposure and ageing, owed and held never netted (§6.2) | Must (2, 7) |
| BR-08 | Separate sales from non-sales credits (§6.2) | Must (5, partly) |
| BR-09 | Contractual net and expected payout date per order under Appendix A (§6.2) | Must (3, 4) |
| BR-10 | Compare expected with actual across payment, payout, bank and books (§6.2) | Must (4) |
| BR-11 | Classify every order: matched, waiting (a delay: money inside its payout window, never an exception) or exception; classify each exception as loss, excess or bookkeeping issue (§6.2) | Must (2, 4, 6) |
| BR-12 | A root cause from `reference/root_causes.csv` for every exception (§6.2) | Must (4) |
| BR-13 | Size each exception's exposure with an audit trail (§6.2) | Must (4) |
| BR-14 | Propose a proportionate action: claim, refund, book correction or waiting (§6.2) | Must (4, 5) |
| BR-15 | Name the accountable owner of each action (§6.2) | Must (4) |
| BR-16 | Show the approval path of each action (§6.2) | Must (4, 5) |
| BR-17 | Attach the evidence to each action (§6.2) | Must (4) |
| BR-18 | Customer-money cases first (§6.2) | Must (5, 2) |
| BR-19 | Per channel: keep, change provider, add or drop (§6.2) | Must (8) |
| BR-20 | Show the closest VPBank service beside a non-VPBank one (§6.3) | Must (8) |
| BR-21 | Every VPBank figure sourced and dated or labelled an assumption (§6.3) | Must (8) |
| BR-22 | VPBank ranked first only on the same kind of evidence (§6.3) | Must (8) |
| BR-23 | Propose, never execute (§6.4) | Must (none) |
| BR-24 | A named human approval for every action (§6.4) | Must (5) |
| BR-25 | A second, different named approver above VND 1,000,000 or for any change to the books (§6.4) | Must (5) |
| BR-26 | An append-only, hash-chained audit trail to source records and approvers; refused actions are logged; `mra audit verify` checks the chain (§6.4) | Must (4) |
| BR-27 | Record the merchant's consent before verified revenue is used (§6.4) | Must (9, 10) |
| BR-28 | No buyer personal data in prompts, logs, screens or the video (§6.4) | Must (none) |
| BR-29 | Never show one merchant's data to another (§6.4) | Must (none) |
| BR-30 | Show the four demonstration situations (§7) | Must (4, 5, 6) |
| BR-31 | Merchant view and channel advice for MCH-018 and MCH-011 (§7) | Must (2, 7, 8) |
| BR-32 | Connect problem, records, method, finding and action (§7) | Must (4) |
| BR-33 | At least one "no action, wait" case, with its re-check date (§7) | Must (6) |
| BR-34 | No rule keyed to description wording, identifier shape or row order (Part C) | Must (none) |
| BR-35 | The agent works without the rules' answer; a checker blocks wrong output (Part C) | Must (4) |
| BR-36 | Conflicting evidence goes to a person; no customer contacted first (§7) | Must (4) |
| BR-37 | A labelled rules-only mode when the model is unavailable (Part C: reliable outputs; §9: the organisers do not run the product) | Must (all) |
| BR-38 | The legal complaint clock and the refund target, each labelled (Appendix C) | Should (4) |
| BR-39 | Screens in Vietnamese with an English switch (Part C) | Should (all) |
| BR-40 | AI running cost per exception and per merchant (§8.2) | Should (none) |
| BR-41 | A plain-language question box, not built (Part C) | Could (12) |

Also listed: BR-42, a rules and method screen (Could, not built; screen 11); Won't in this round: BR-43 the bank's portfolio view and a live re-run, BR-44 live connections, BR-45 lending on verified revenue, BR-46 grouping small claims, BR-47 a mobile app.

**Limits.** The maximum days of BR-05 and the ageing of BR-07 are computed and available through the interface, but no screen shows them; the credit classes of BR-08 are computed, and non-sales credits appear only as records of the whole business (Ghi nhận của cả doanh nghiệp) on screen 5. BR-19 and BR-20 are built with the rules only: 99 channel verdicts (keep 66, of which 45 for want of a supported alternative; change provider 20; add 11, of which 10 a QR code per order so payments reconcile on arrival; drop 2), and 4 merchants advised to open a separate business account. Cash-drawer shortages (15 orders, VND 1,022,000) and owner top-ups are handled; top-ups are recorded as non-sales credits, and chargebacks have their own action, tier 2 of the work list. Of 295 comparisons with VPBank, computed by the product, 2 show VPBank cheaper, 45 dearer and 248 are not ranked.

**Trace to the case's five questions (Case §2).** What and when: BR-09. Which orders and which kind: BR-10, BR-11, BR-33. Cause, owner and money at stake: BR-12, BR-13, BR-15, BR-35, BR-36. What to do and with what approval: BR-14 to BR-18, BR-23 to BR-26, BR-33. Which channels: BR-03 to BR-05, BR-19 to BR-22.

**Key use cases and acceptance criteria.** Each is run on the data package with the cut-off of 2 December 2026 (B-01); the full set, with user stories, is in `docs/requirements/use-cases.md`.

| Use case | Given | Then (acceptance criterion) |
|---|---|---|
| UC-WAIT, no action, wait (BR-33) | ORD-02186, MCH-018: COD collected on Saturday 21 November 2026, expected payout 2 December, grace to 3 December | Shown under Phải thu trong hạn with review date 4 December 2026; no proposal and no amount at risk |
| UC-COD (BR-14) | ORD-00047, MCH-018: COD collected by the carrier, expected 14 September 2026, nothing remitted by the cut-off | Thiếu hụt, cause COD not remitted; a claim to the carrier for VND 418,460, the net after the carrier fee, shown as Chờ duyệt; one approver |
| UC-DUP (BR-18, BR-25) | ORD-00373, MCH-011: two captures of VND 931,000 for one order of VND 931,000 | Thu thừa, first in the work list; a refund of VND 931,000 with its book correction; export only after two different named approvers |
| UC-BOOK (BR-14) | ORD-02095, MCH-030: the books use 110 bps while 150 bps is in force; the money received is right | Sai lệch sổ sách; a book correction of VND 6,712, two approvers; no claim |
| UC-CONFLICT (BR-36) | ORD-01482 and ORD-01483, MCH-031: one payment of VND 1,918,000; two identifiers disagree | Nothing proposed and nobody contacted until a named person decides; the exposure is held provisionally (R-08) |
| UC-APPROVE (BR-24 to BR-26) | Any proposal; a person approves or rejects it on screen 5 | Rejection needs a reason and ends the proposal; the JSON pack exports only when the approvals R-27 requires are on record; every step is in the audit trail; bank staff and the agent cannot approve |

## 5. Business rules and parameters

### 5.1 Binding rules

The team's reading of Appendix A (Case §5.1) reproduces all 50 practice orders on net and date, counting one card order with an undetermined rail as blank, as the practice set does.

| ID | Rule | Value |
|---|---|---|
| B-01 | Reference cut-off | End of 2 December 2026 (23:59:59, Vietnam time) |
| B-02 | Business days | Monday to Friday, except 2 September 2026 |
| B-03 | Contract terms | `merchant_provider_contracts.csv`, applied by effective date |
| B-04 | Seller basis | `gmv_vnd` − `discount_merchant_vnd` |
| B-05 | Contractual net | Seller basis + platform subsidy + customer shipping − processing fee − commission − payout deduction − merchant shipping |
| B-06 | Processing fee | `percent_bps` and, for marketplaces, `payment_fee_bps` of the amount the customer paid, plus `fixed_fee_vnd` |
| B-07 | Commission and payout deduction | `commission_bps` and `withholding_bps` on the seller basis; `withholding_bps` = 150 for household sellers on marketplaces is a sandbox contract term, not a tax rate |
| B-08 | Rounding | Fees rounded to the nearest VND, half up; each percentage of an amount is rounded on its own |
| B-09 | Card rail | The rail whose fee equals a fee actually charged; otherwise domestic |
| B-10 | Expected payout date | From the transaction time; at or after the cut-off hour, or not a business day, move to the next business day; add the SLA in business days |
| B-11 | COD date | From the order time, a seven-business-day SLA |
| B-12 | No date | No date without a successful capture or carrier-confirmed COD collection |
| B-13 | Overdue | The cut-off date is later than the expected payout date plus one business day of grace |
| B-14 | COD claim amount | The net after the carrier fee |
| B-15 | Root causes | Every exception maps to a code of `reference/root_causes.csv` |
| B-16 | Second approver | Above VND 1,000,000 or any change to the books |

B-17 to B-20: never execute; VPBank figures sourced or labelled; money in transit never a loss; no rule keyed to wording, identifiers or row order. Two narrow exceptions to B-20 decide no amount or cause: for a chargeback, where the structured fields leave several candidates, the text may only choose among them, and the case goes to a person; a cash day's shortage is shown on one order by the data package's reporting convention. Detailed edition, section 5.1.

### 5.2 The team's rules where the binding rules are silent

Left to each team by Case §5.2; each is a tested parameter. Full list: detailed edition, 5.2.

| ID | Rule: value | Reason or source |
|---|---|---|
| R-01 | **What counts as a capture:** status `success`, or `collected_by_carrier` for COD | Appendix A: no date without a successful capture or carrier-confirmed COD collection; it also reproduces all 50 practice orders |
| R-05 | **Card rail unknown:** domestic rail, labelled an assumption | Appendix A fallback; 4 orders |
| R-06 | **Held payment:** projected date and grace; labelled a projection | No extension in the case |
| R-08 | **Mis-linked payment:** the exposure of one order per pair, held provisionally; always sent to a person | Conflicts on all 8 pairs |
| R-15 | **Transfer match window:** 0 to 3 days after the payment was started, same merchant and amount; several pairings go to a person | Observed delay is 0 to 2 days; the window matches 25 of 25 uniquely |
| R-19 | **Amount tolerance:** 0 VND | Would hide small overcharges |
| R-20 | **Several findings on one order:** one primary cause by a precedence list; exposure = entitlement − money received | One problem must not hide another |
| R-21 | **Kind of exception:** exposure below 0: excess; above 0: loss; 0 with a finding: bookkeeping issue. Money still due inside its window is a delay and goes to the watch list (R-36), not to the exceptions | Follows from the money |
| R-23 | **Ageing bands:** 0 to 30, 31 to 60, 61 to 90, over 90 days; owed and held apart | Standard receivables bands |
| R-25 | **Minimum sample for a rate:** 5 orders; fewer is low volume, not used to recommend; every rate is shown with its counts | Architecture document, sections 3.2, 6 and 7.1 |
| R-26 | **Work list order:** (1) customer money; (2) chargebacks; (3) overdue COD; (4) money at risk with a provider; (5) owed by a customer or missing; (6) book corrections; (7) in transit | Customer money first (Case §6.2) |
| R-27 | **Number of approvals:** two when the action amount is above VND 1,000,000 or any component changes the books, otherwise one; never set by the model | Case §6.4 |
| R-28 | **Household second approver:** a person the owner names (the MVP uses one named sample user per household; naming one is not built) | May have no accountant |
| R-29 | **Refund target, cancelled order:** 7 calendar days, "our target, not a legal deadline" | No general legal deadline found (Caselaw.vn [S42]) |
| R-30 | **Legal payment-complaint clock:** at least 60 days to complain; resolved in 30 working days; compensation in 5 | Circular 15/2024/TT-NHNN, Art. 6 (State Bank of Vietnam [S20], 30 Jun 2026) |
| R-32 | **Re-run on Claude Opus 5.5:** once, if the model declines, its answer fails the schema or the checker, or it does not fully agree with the rule engine | Solution proposal, section 7; research note RN10. Measured: 140 of 367 run again (38.15%) |
| R-34 | **Checker on agent output:** rejects typed figures, records not given or of another merchant, waiting money called a loss, actions not allowed for the cause, buyer data | Case Part C |
| R-36 | **Waiting orders:** watch list; re-check the day after grace ends; no proposal. Undelivered COD: no date, with a note | Architecture document, section 5.2 |

### 5.3 Financial-model parameters

Case Appendix B defaults, unchanged: 3 years, a 12% discount rate, 1,760 productive hours per FTE a year (44 weeks), adoption of 20%, 50% and 80%, about 6 hours of reconciliation per merchant a week.

## 6. MVP scope, exclusions, assumptions and risks

### 6.1 In scope

- The whole journey on the data package: Analyze, Forecast, Evaluate, Recommend, and act with approval.
- An agent that investigates and drafts, with a checker and a labelled rules-only mode; one- and two-person approval, the audit trail, consent, and the channel recommendation with the VPBank alternative.
- The four situations, the edge case and the two merchant views, on screens 1 to 10; the bank sees one consent-gated merchant page.

### 6.2 Exclusions and limits

| Excluded | Reason |
|---|---|
| Executing anything: no money moved, no book entry, nothing sent | Case §6.4 |
| Live connections to banks, providers, marketplaces, carriers or accounting software; bank statement upload | The case allows simulation |
| The bank's portfolio view of all consenting merchants; a page for relationship managers | Outside the MVP; one consent-gated merchant page is built |
| Lending on verified revenue; report and tax | Roadmap in the case; the consent gate is built |
| Grouping small claims; a mobile app; an e-invoice deadline rule | Would merge almost nothing in this data; a web UI meets the case; no dated source |

Further exclusions, such as a payout forecast from provider behaviour: detailed edition, section 6.2.

### 6.3 Assumptions

- **A-01 to A-03:** VPBank settlement times are treated as unknown; a VPBank QR can carry an order reference; VPBank provides reconciliation data.
- **A-04 to A-06:** undetermined card rails are domestic; re-priced cards are domestic debit; a buyer who pays by COD would accept QR or online card.
- **A-07 to A-10:** real exception rate 5% in the base case, against 15.3% in the data package; token use per investigation; 10% of routine cases run again; VND 26,000 to the US dollar.
- **A-11, A-15 to A-17:** household businesses reconcile like SMEs; the target customer has an in-house reconciliation accountant; every enterprise selling online is in the tax authority's e-commerce data; the owner normally gives the second approval and consent.
- **A-12:** synthetic figures with no personal field may go to the model provider; real use needs a data agreement.
- **A-13:** the readings of R-05, R-06 and R-08 stand until the organisers answer. **A-14:** the business case inputs (section 7.4).

Reasons: detailed edition, section 6.5.

### 6.4 Top risks

| Risk | Response |
|---|---|
| The model is unavailable or no API key is set | The journey runs fully in rules-only mode |
| The agent often disagrees with the rules | Below 90% agreement on the first pass triggers a review; measured 93.06% |
| Money inside its window is given an action | The checker rejects it; before a prompt is used, an evaluation run must give no such order an action |
| The bank sees payouts, not the orders behind them | REVIA helps win merchants and move collections onto channels the bank sees |
| The segment is not sized; the primary user may be rare | Low, base and high scenarios; the owner can act as the user |
| Banks already advertise reconciliation of their own money (M46, M56) | REVIA adds the other channels' money and the reason for each difference |

Full list: detailed edition, section 6.6.

## 7. Success metrics and expected benefits

### 7.1 MVP results, measured on the data package

| Metric | Target | Measured |
|---|---|---|
| Practice set on net and date | 50 of 50 | 50 of 50 |
| Waiting orders given an action | 0 | 0 |
| Agent agrees with the rule engine (agreement, not accuracy) | Reported as measured | First answer: 335 of the 360 cases with a first answer (93.06%, 95% interval 89.95% to 95.25%). After the R-32 re-run, which is triggered by disagreement, every latest answer names the rules' cause; this is not an independent measure. 11 of those answers were rejected by the checker and are shown from the rules |
| The agent's own answer shown | Reported as measured | 333 of 367 (90.74%); 34 from the rules |
| Unauthorised execution; leaks between merchants | 0 | 0 (by construction; tenant tests pass) |

Not measured: the 100 control orders, the comparison of models and repeated runs. Approval compliance and evidence traceability are 100% targets; checks: detailed edition, section 7.1.

### 7.2 Metrics for a pilot with VPBank

Methods: detailed edition, section 7.1. **Merchant:** hours a week reconciling (baseline about 6; base 70% saved); days from overdue to flagged; claimed money recovered. **Customer:** refunds proposed within the 7-day target. **Bank:** collections moved to VPBank QR (base 20%); extra average balance per merchant (base VND 15M); active merchants; share of merchants consenting to bank advice; handling time, churn and cost to serve, set with VPBank.

### 7.3 Expected benefits

**Merchant:** for every order, what should have arrived, by when, and what did; money in transit never chased; overcharges the bank statement hides made visible. **Customers:** their money first, never netted. **VPBank:** a reason for SMEs to use its tools, an honest channel comparison, and, with consent, verified revenue for a financing conversation. Only the first is sized, and only by assumption.

### 7.4 Business case

| Input (Assumption A-14) | Low | Base | High |
|---|---:|---:|---:|
| Target base (merchants) | 5,000 | 20,000 | 50,000 |
| Share of reconciliation time saved | 50% | 70% | 80% |
| Merchant's yearly revenue | VND 600M | VND 1.2bn | VND 2.4bn |
| Revenue recovered | 0.05% | 0.15% | 0.30% |
| Collections moved to VPBank QR | 10% | 20% | 30% |
| Merchants consenting to bank advice (placeholder, not measured) | 100% | 100% | 100% |
| CapEx | VND 3.0bn | VND 3.0bn | VND 3.5bn |
| OpEx per year | VND 2.4bn | VND 3.0bn | VND 4.0bn |
| Variable cost per active merchant per year | VND 250,000 | VND 200,000 | VND 253,000 |

Variable cost = model use (VND 27,000 / 54,000 / 107,000) + onboarding and support (VND 223,000 / 146,000 / 146,000); the high case claims no economy of scale.

| Result over three years | Low | Base | High |
|---|---:|---:|---:|
| Value to merchants | VND 26bn | VND 174bn | VND 782bn |
| Bank income | VND 1.8bn | VND 24.3bn | VND 148.5bn |
| Cost | VND 12.1bn | VND 18.0bn | VND 34.5bn |
| ROI for the bank | −85% | +35% | +331% |
| NPV at 12% | −VND 8.8bn | +VND 3.8bn | +VND 85.9bn |

ROI and NPV are computed from unrounded figures (high cost VND 34.475bn). The base result assumes every active merchant consents to bank advice, a placeholder with no source; consent is the input the base case is most sensitive to (half consenting: about −VND 5.5bn), and the pilot measures it first (section 7.2).

An hour is valued at VND 25,500, the Region I minimum wage (Decree 293/2025/NĐ-CP; Hà Tĩnh provincial portal [S41], 11 Nov 2025), so benefits are understated. The low case loses money, shown on purpose. The base NPV turns negative if VPBank's share of the QR fee is below about 27% or its margin on SME deposits below about 1.9%. With half of merchants consenting to advice it is about −VND 5.5bn, and with a merchant revenue 20% lower about +VND 0.07bn. Other inputs: detailed edition, section 7.3.

**AI running cost.** The pass over the 367 exceptions cost USD 10.75 for the latest run of each case (USD 10.85 with earlier attempts), USD 0.0293 each against an estimate of USD 0.022: every case started on Claude Haiku 5.5, and 140 of 367 (38.15%) were run again on Claude Opus 5.5, against the 22% planned. Over the base merchant's assumed 94 exceptions a year that is about VND 72,000, a projection, not a measurement: VND 18,000 above the VND 54,000 of AI use in the model, so the VND 200,000 of variable cost per merchant holds only if onboarding and support take VND 128,000 instead of 146,000. At VND 72,000 of AI use and VND 146,000 of onboarding and support (VND 218,000 in all) the base NPV is about +VND 3.4bn, still positive.
