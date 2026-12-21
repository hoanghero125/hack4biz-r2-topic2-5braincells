# REVIA: AI Merchant Revenue Assurance Agent. Business Requirements Document (BRD), Hack4Biz Round 2, Topic 2

Submission edition. The detailed edition is in the GitHub repository, `docs/brd/brd.md`.

## Document control

| Item | Detail |
|---|---|
| Title | REVIA: AI Merchant Revenue Assurance Agent. Business Requirements Document (BRD), Hack4Biz Round 2, Topic 2 |
| Version | 1.5 |
| Date | 21 December 2026 |
| Status | For the product owner's approval |
| Edition | Submission edition, drawn from the detailed edition (`docs/brd/brd.md`, version 1.5), which holds the detail and the version history |
| Changes in 1.5 | Problem framed as five merchant pains and a bank pain; segment and primary user restated; all sections traced to the pains |
| Figures | Frozen on 18 December 2026, as in the detailed edition |
| Case sponsor | VPBank |
| Product name | REVIA, short for Revenue Intelligence Assistant (decided 17 December 2026) |

**Approvals**

| Role | Covers | Decision | Date |
|---|---|---|---|
| Product owner (project manager) | Version 1.5, submission edition | Pending | |

**How statements are labelled.** A **market fact** is dated research with its publisher and a source id, such as [S26]. A **dataset observation** comes from the organisers' synthetic data package; it describes the sandbox only and is never a market rate (Case §4). An **inference** is a conclusion drawn from sources where no source states it. An **assumption** is a choice where no source settles the point, with an id (section 6.3). Sources and terms: Appendices B and A of the detailed edition, which also lists the team's documents cited in section 5. Money is in whole Vietnamese dong (VND).

**Abbreviations.** COD: cash on delivery. CASA: current and savings account balances, the bank's low-cost deposits. SLA: the payout time a contract gives, in business days. FTE: the working time of one full-time person. Kinds of difference, with the screen terms: loss or money at risk (Thiếu hụt), excess (Thu thừa), bookkeeping issue (Sai lệch sổ sách); money inside its payout window is not yet due (Chưa đến hạn), never an exception. A proposal awaiting approval is shown as Chờ duyệt.

## Summary of the solution

REVIA takes a multi-channel seller from seeing a difference to settling it. It computes what each order should pay out, and when, under the contract in force, matches that both ways against payment, settlement, bank and book records, explains and sizes each exception, drafts the action for named approvers, and follows the case until money and books agree. It proposes and never executes (BR-23). It tells a partner's overcharge, which calls for a claim, from an old fee in the books, which calls for a correction.

## 1. Market context, target segment and problem statement

### 1.1 Market context

Desk research on 10, 15 and 21 December 2026. A survey figure describes those who answered it, not the whole market. All market facts, M1 to M79: detailed edition, section 1.2.

| # | Market fact | Source, date |
|---|---|---|
| M68 | TikTok Shop settles 1, 3, 8 or 15 days after delivery by shop tier; GHTK pays COD from three times a week to monthly | TikTok Shop [N45], 1 Jul 2026; GHTK [N46], 14 Oct 2025 |
| M70, M71 | Marketplace fees are netted before payout and changed three times in May 2026; a ministry draft puts reference fees at 25.5% to 34.3% of order value, advertising included | VietTimes [N51], 28 May 2026; [N44], 16 May 2026; Dân trí [N47], 8 Nov 2026 |
| M72, M73 | 61.2% of 150 northern SMEs work by hand for want of integration; a firm hires an accountant to match four marketplaces' payouts with bank statements | Tạp chí Kinh tế - Tài chính [N48], 26 Jun 2026; Halocom [N49], 19 Nov 2026 |
| M64, M65 | Households with 2026 revenue of VND 1bn or less notify actual revenue by 31 January 2027 (Form 01/TKN-CNKD); every channel counts toward the threshold, platform-withheld sales included. Press reports of the tax authority's guidance | Báo Pháp luật Việt Nam [N41], 29 Nov 2026; [N23], 3 Dec 2026 |
| M66 | Đắk Lắk: VND 487M of back tax and fines in 31 cases whose electronic receipts exceeded declared revenue | Thời báo Tài chính Việt Nam [N50], 25 Jun 2026 |
| M76 | Sapo and MISA eShop flag unpaid orders, wrong fees and unpaid refunds; Sapo reconciles withheld tax; VAR eCOM checks payouts against published fees | Sapo [N11], [N54]; MISA eShop [N53], 18 Nov 2026; VAR eCOM [N52], 23 Sep 2026 |
| M19, M20 | VPBank: about 200,000 SME customers, a 2026 merchant pillar and a household package, V20000 | VPBank Annual Report 2025 [S26], Mar 2026 |

### 1.2 How far the evidence carries the focus

**It supports** three points. A multi-channel seller faces several payout regimes, each with its own schedule and netted fees (M68, M10, M52, M70), and firms pay people to reconcile them by hand (M72, M73). Household businesses have a dated reason to act: they notify 2026 revenue, summed over every channel, by 31 January 2027 (M64, M65), and gaps against electronic receipts are fined (M66). Tools that flag a difference exist (M76); **inference:** none found ties each difference to the contract term, the action, the approver and the close.

**Limits.** No user has been interviewed, and no Vietnamese figure measures the time or money lost (M58). The segment is described, not sized (detailed edition, 1.3).

### 1.3 What the organisers' data package shows

Dataset observations, from 40 merchants (16 household businesses, 24 companies) and 2,400 orders, 1 September to 2 December 2026.

| Observation | Figure |
|---|---|
| Orders with no difference | 1,813 |
| Orders only waiting | 220: 219 inside their payout window, 1 COD order not yet delivered |
| Exceptions | 367: loss or money at risk 181, excess 30, bookkeeping issue 156 |
| Money owed to merchants | VND 62,569,719: VND 43,483,557 by contract, VND 10,560,034 projected, VND 7,419,000 provisional (mis-linked pairs), VND 1,022,000 by the cash-drawer reporting convention and VND 85,128 on an assumed card rail |
| Money held that belongs to customers | VND 17,436,254 net; customers paid VND 17,890,000, which is the refund owed |
| Unresolved differences by channel | In-store (POS) 171, own website (WEB) 95, marketplace 67, food delivery 34 |

### 1.4 Target segment and channel focus

- **Target customer:** multi-channel household businesses and micro enterprises, on two to four channels (a marketplace with COD, own website, social selling or a store). Any revenue band is a hypothesis.
- **Pain by sub-group:** households of VND 1bn or less face the 31 January 2027 notification and every household sums all channels for the threshold (M64, M65), so #1 weighs most on them. Larger households and micro enterprises have more orders, fees and money holders, and enterprises declare platform revenue themselves (M44): #2, #4 and #5 weigh most on them. #3 falls on whoever collects by personal transfer.
- **Users:** primary, the person who does the books: owner, in-house accountant or accounting service (M54); decision maker, the owner; payer (hypothesis), the merchant or VPBank in a service package. VPBank distributes and uses verified revenue only with consent.

Why: small sellers are mostly households (M48) and the deadline applies to them (M64); the base merchant earns VND 1.2bn a year (section 7.4). Every order of every channel is processed. Alternatives: detailed edition, 1.5.

### 1.5 Pain points and problem statement

Data spread over many systems is the common root cause of these pains. This is market evidence, not yet confirmed with users: no interview has taken place. Partially validated: the mechanism is documented; weakly validated: nothing is measured on the seller's side. Sandbox figures only illustrate.

| Pain | Who and when | Why today's tools miss it | Consequence | Evidence: market; sandbox |
|---|---|---|---|---|
| **#1 Period close:** revenue to declare cannot be rebuilt from the money received. Partially validated | Household owner by 31 January 2027; a micro enterprise's accountant each filing | Money arrives net of fees, tax and refunds, mixed with owner top-ups; tools report orders or withheld tax (M76), not money back to revenue | Revenue declared wrongly; the VND 1bn threshold misjudged; fines | Deadline and all-channel sum (M64, M65); VND 487M fined (M66). Sandbox: VND 320,000,000 of owner top-ups on 4 bank lines |
| **#2 Money in waiting:** money sits with a carrier, platform or wallet; nobody flags it overdue. Partially validated | Bookkeeper at each lump-sum payout; worst when buying stock | Each holder has its own schedule (M68); overdue and in-window money look alike, and missing money leaves no bank line; tools flag unpaid orders per platform (M76) | Cash stuck, or lost if the holder fails; money in transit chased | A carrier failed in 2018 owing VND 5.5bn of COD to over 600 customers (M69). Sandbox: ORD-00047 unpaid 79 days after due; 220 of 451 open receivables only waiting |
| **#3 Order matching:** money with no order; "paid" orders with no money. Weakly validated | Cashier and bookkeeper, at day end | Personal transfers carry no order data (M74); customers pay in lumps or short; per-order QR covers new orders only (M27) | Goods shipped unpaid; a customer who paid is chased; hours on statements | Fake transfer notices shown to shop owners (M75). Sandbox: 8 payments two systems link to different orders, VND 7,419,000 |
| **#4 Deductions:** fees taken before payout go unchecked. Partially validated | Accountant after each payout and fee change | Fees are netted and change often (M70); books kept on money received still balance; tools check fees (M76) but none found separates an overcharge from a stale book rate | Overcharges unseen, or a correct deduction disputed; a small claim costs what it recovers | Fees 25.5% to 34.3% (M71); against: a vendor says gaps come from fees and tax, not errors (M77). Sandbox: 15 overcharges, 15 stale book rates; 45 small cases average VND 25,000, an hour of minimum wage (M30) |
| **#5 Reversals:** cancellations, returns, refunds and chargebacks close before money and books do. Weakly validated | Accountant and customer service, at each reversal | Four legs (refund once, fees, books and invoice (M78), chargeback) sit in different systems; tools flag unpaid refunds (M76), none found follows all four | Complaints while the payment-complaint clock runs (M31); revenue over-declared | Refunds were 31 of 144 consumer e-commerce complaints in nine months of 2025, the largest group (M79). Sandbox: VND 17,890,000 owed back on 30 orders |
| **PB Bank view:** the bank sees the money, not the orders. From the case; not checked with VPBank | VPBank merchant staff, when a merchant asks | A credit shows no order, and money a carrier, wallet or platform holds is unseen (Case Appendix C); bank reconciliation covers its own accounts (M46) | Advice without evidence; manual handling; no verified revenue to lend on | VPBank's 2026 merchant pillar (M19) |

**Planned user check:** talks with 3 to 5 bookkeepers, six questions on past events (detailed edition, 1.6).

**Problem statement.** Multi-channel household businesses and micro enterprises receive money net, late, mixed and spread across holders, yet must declare gross revenue and repay customers exactly. The person who does the books sees a difference but cannot tell whether to claim, refund, correct the books or wait, and cannot follow it to close.

## 2. Stakeholders and user needs

### 2.1 Stakeholders

| Stakeholder | Need (Case §3 and Appendix C) |
|---|---|
| Person who does the books | "Reconcile channels, correct books and prepare claims" |
| Owner or director | "See what was earned versus received and what needs action"; names the second approver |
| Household business owner | "Simple, trustworthy checks without accounting staff" |
| VPBank (PB) | Shorter handling time per request, higher CASA balances, lower churn and cost to serve |
| Bank staff (PB) | "Understand a merchant's collection issues and recommend suitable services" |
| Providers and carriers | "Receive precise, evidenced claims" |
| Buyers | Refunds owed (#5); data protection |

### 2.2 User needs

| ID | Need (pain) | Requirements |
|---|---|---|
| UN01 | What should have arrived, and what did (#2, #4) | BR-01, BR-09, BR-10 |
| UN02 | What is only waiting; who holds the rest, for how long (#2) | BR-07, BR-11, BR-33 |
| UN03 | Each exception's cause: claim or correct the books (#4) | BR-12, BR-13, BR-35, BR-36 |
| UN04 | What to handle first, customer money at the top (#5) | BR-18, BR-06, BR-07 |
| UN05 | Which order a credit belongs to (#3) | BR-10, BR-36 |
| UN06 | A drafted action with evidence, owner and entries (#2, #4, #5) | BR-14, BR-15, BR-17 |
| UN07 | Approvals, and each case followed to close (#2, #4, #5) | BR-16, BR-24 to BR-26, BR-49 |
| UN08 | The period's revenue from the money received (#1) | BR-08, BR-48 |
| UN09 | Owner: approve or reject with a plain explanation | BR-16, BR-24, BR-25 |
| UN10 | Owner: an honest channel comparison (#3) | BR-03 to BR-05, BR-19 to BR-22 |
| UN11 | Owner: control sharing with the bank | BR-27 |
| UN12 | Bank: a consenting merchant's collection issues (PB) | BR-19, BR-20, BR-27 |
| UN13 | Bank: VPBank ranked on the same evidence (PB) | BR-21, BR-22 |
| UN14 | Bank: no leaks, no action without approval | BR-23, BR-28, BR-29 |

**Roles.** The owner, the accountant and the second approver the owner names (R-28) may each approve; two approvals need two different named people, checked by the workflow (BR-25). Only the owner grants consent; bank staff and the agent cannot approve.

## 3. As-Is and To-Be process

### 3.1 As-Is

Today the cashier records orders and counts cash, the owner checks bank alerts, and the person who does the books matches orders, payouts and statements in Excel, checks causes with partners, prepares claims, refunds or corrections, follows them up and prepares the tax declaration. Where money or hours are lost: transfers recorded without an order (step 2, #3); COD held by the carrier, expected seven business days after the order (B-11), so not checkable at the daily close (steps 3 to 5, #2); lump-sum payouts net of fees matched by hand (step 6, #3, #4); money in transit taken for money lost (step 7, #2); a wrong deduction and a stale book rate that look alike (step 8, #4); evidence gathered by hand, approval in chat (steps 9 to 11); cases and reversals closed before the money (step 12, #5); gross revenue rebuilt from net money (steps 13, 14, #1). Step table: detailed edition, 3.1.

![As-Is BPMN diagram: the customer, and the merchant's sales staff or cashier, shop owner and reconciliation accountant, from the order to the tax declaration. Full size: `docs/diagrams/as-is-bpmn.pdf`](../diagrams/as-is-bpmn.png)

### 3.2 To-Be

BP-01, reconciliation, as designed. Where the MVP departs from the diagram: detailed edition, section 3.2.

![BP-01, revenue reconciliation and exception handling, as designed. Full size: `docs/diagrams/to-be-bpmn.pdf`](../diagrams/to-be-bp-01.png)

The MVP covers stages 3 to 7. The rules compute every figure, the agent investigates and drafts, a checker guards its output, and people decide. BP-01 as the MVP runs it:

1. Load the data with no personal or free-text field; scope every record to one merchant.
2. Compute the net due and the due date under Appendix A (section 5.1).
3. Give each order a status: matched, waiting or exception (section 5.2), matching both ways; a person confirms the order suggested for an unmatched credit.
4. The agent investigates each exception without the rules' answer (BR-35).
5. Conflicting evidence waits for a named person's determination (R-08).
6. The rules set the action, owner, amount and number of approvals (R-26, R-27).
7. Named people approve (R-27, checked by the workflow); only then can the pack be exported, as a JSON file; nothing is sent, and every step is audited (BR-26).
8. The case stays open until the money and the books close it (BR-49); partners' replies are simulated.

**What the MVP does differently.** One batch run; every case starts on Claude Haiku 5.5 (`claude-haiku-5-5`) and runs once on Claude Opus 5.5 (`claude-opus-5-5`) only under R-32. A disagreement is not sent to a person; the draft put to approval is always the rules'.

**BP-02 to BP-04.** The rules give one verdict per channel with the VPBank alternative (BP-02); the owner grants or withdraws consent per purpose (BP-03); bank staff see a summary only with consent (BP-04).

### 3.3 The four demonstration situations and the edge case

The case fixes ORD-00047, ORD-00373 and ORD-02186; the team chose ORD-02095, a household business, and the edge case ORD-01482 and ORD-01483. Each is a use case with its acceptance criterion at the end of section 4; arithmetic in the detailed edition, Appendix E.1.

## 4. Business requirements and their priority

**Must:** required by the case, or the product fails without it. **Should:** expected by the case's assessment or by the team's design; the product works without it. **Could:** useful, not required, not built in this round. Verification: detailed edition, section 4; key use cases and acceptance criteria: the table at the end of this section; full use cases in `docs/requirements/use-cases.md`; trace to tests in `docs/requirements/rtm.md`.

**Screens,** in brackets, with the product's Vietnamese names: 1 Sign in, 2 Overview (Tổng quan đối soát), 3 Orders (Đơn hàng), 4 Case file, 5 To do (Việc cần làm) and Proposals and approvals (Đề xuất và phê duyệt), 6 Receivables (Các khoản phải thu), 7 to 9 Channel analysis (Phân tích kênh: Measures, Advice, Sharing with the bank), 10 Businesses (bank staff), 11 Rules and method (not built), 12 Ask (not built); "none": no screen.

| ID | Requirement (case source) | Priority (screen) |
|---|---|---|
| BR-01 | A UI runs the whole workflow end to end (§6.1) | Must (2 to 10) |
| BR-02 | Runs on the data package, with integrations simulated (§6.1) | Must (none) |
| BR-03 | Match rate per merchant and channel: money matched and fully matched (§6.2) | Must (7, 2) |
| BR-04 | Deductions and effective fee, as taken and as the contract says (§6.2) | Must (7) |
| BR-05 | Settlement speed: median days, maximum, on-time rate (§6.2) | Must (7; the maximum through the API only) |
| BR-06 | Unresolved differences by kind (§6.2) | Must (2, 5) |
| BR-07 | Open exposure and ageing, owed and held never netted; money owed grouped by who holds it, with age bands (§6.2) | Must (2, 6, 7) |
| BR-08 | Separate sales from non-sales credits; record and classify them, never drop them; flag unknown ones for checking (§6.2) | Must (5, 7) |
| BR-09 | Contractual net and expected payout date per order under Appendix A, with the contract line applied (§6.2) | Must (3, 4) |
| BR-10 | Compare expected with actual across payment, payout, bank and books, both ways; suggest orders for an unmatched credit, which a person confirms (§6.2) | Must (4, 5) |
| BR-11 | Classify every order: matched, waiting (a delay: money inside its payout window, never an exception) or exception; classify each exception as loss, excess or bookkeeping issue (§6.2) | Must (2, 4, 6) |
| BR-12 | A root cause from `reference/root_causes.csv` for every exception; an overcharge told from a stale book rate (§6.2) | Must (4) |
| BR-13 | Size each exception's exposure with an audit trail (§6.2) | Must (4) |
| BR-14 | Propose a proportionate action: claim, refund, book correction or waiting; "no claim" stated where only the books are wrong (§6.2) | Must (4, 5) |
| BR-15 | Name the accountable owner of each action (§6.2) | Must (4) |
| BR-16 | Show the approval path of each action (§6.2) | Must (4, 5) |
| BR-17 | Attach the evidence to each action (§6.2) | Must (4) |
| BR-18 | Customer-money cases first (§6.2) | Must (5, 2) |
| BR-19 | Per channel: keep, change provider, add or drop (§6.2) | Must (8) |
| BR-20 | Show the closest VPBank service beside a non-VPBank one (§6.3) | Must (8) |
| BR-21 | Every VPBank figure sourced and dated or labelled an assumption (§6.3) | Must (8) |
| BR-22 | VPBank ranked first only on the same kind of evidence (§6.3) | Must (8) |
| BR-23 | Propose, never execute (§6.4) | Must (none) |
| BR-24 | A named human approval for every action (§6.4) | Must (5) |
| BR-25 | A second, different named approver above VND 1,000,000 or for any change to the books, checked by the workflow (test T13) (§6.4) | Must (5) |
| BR-26 | An append-only, hash-chained audit trail to source records and approvers; refused actions are logged; `mra audit verify` checks the chain (§6.4) | Must (4) |
| BR-27 | Record the merchant's consent before verified revenue is used (§6.4) | Must (9, 10) |
| BR-28 | No buyer personal data in prompts, logs, screens or the video (§6.4) | Must (none) |
| BR-29 | Never show one merchant's data to another (§6.4) | Must (none) |
| BR-30 | Show the four demonstration situations (§7) | Must (4, 5, 6) |
| BR-31 | Merchant view and channel advice for MCH-018 and MCH-011 (§7) | Must (2, 7, 8) |
| BR-32 | Connect problem, records, method, finding and action (§7) | Must (4) |
| BR-33 | At least one "no action, wait" case, with its re-check date (§7) | Must (6) |
| BR-34 | No rule keyed to description wording, identifier shape or row order (Part C) | Must (none) |
| BR-35 | The agent works without the rules' answer; a checker blocks wrong output (Part C) | Must (4) |
| BR-36 | Conflicting evidence goes to a person; no customer contacted first (§7) | Must (4) |
| BR-37 | A labelled rules-only mode when the model is unavailable (Part C: reliable outputs; §9: the organisers do not run the product) | Must (all) |
| BR-38 | The legal complaint clock and the refund target, each labelled (Appendix C) | Should (4) |
| BR-39 | Screens in Vietnamese with an English switch (Part C) | Should (all) |
| BR-40 | AI running cost per exception and per merchant (§8.2) | Should (none) |
| BR-41 | A plain-language question box, not built (Part C) | Could (12) |
| BR-48 | The period's revenue rebuilt from the money received, per channel and in total, non-sales credits apart; a view, not a tax return (Appendix C, stage 8) | Should (7) |
| BR-49 | Follow each case to close: a claim on a matching credit or an approver's reasoned close, a reversal when its four legs are settled; days open shown (Appendix C, stage 7) | Should (4, 5) |

Also listed: BR-42, a rules and method screen (Could, not built; screen 11); Won't in this round: BR-43 the bank's portfolio view and a live re-run, BR-44 live connections, BR-45 lending on verified revenue, BR-46 grouping small claims, BR-47 a mobile app.

**Channel recommendation (BR-19, BR-20).** Channels differ widely: MCH-011 pays an effective fee of 1.23% on its website and 11.91% on TikTok Shop; MCH-018 pays 7.85% on COD through one carrier, paid a median 9 days later, against 0.77% in store (dataset observations). The rules give 99 verdicts (keep 66, change provider 20, add 11, of which 10 a per-order QR (#3), drop 2) and advise 4 merchants to open a business account (#1). Of 295 comparisons, VPBank is cheaper in 2, dearer in 45 and not ranked in 248.

**Trace to the case's five questions (Case §2).** What and when: BR-09. Which orders and which kind: BR-10, BR-11, BR-33. Cause, owner and money at stake: BR-12, BR-13, BR-15, BR-35, BR-36. What to do and with what approval: BR-14 to BR-18, BR-23 to BR-26, BR-33, BR-49. Which channels: BR-03 to BR-05, BR-19 to BR-22. **Trace to the pains:** #1 BR-08, BR-48; #2 BR-07, BR-11, BR-33, BR-49; #3 BR-10, BR-19, BR-36; #4 BR-04, BR-09, BR-12, BR-14; #5 BR-18, BR-25, BR-49; PB BR-20, BR-27.

**Key use cases and acceptance criteria.** Each is run on the data package with the cut-off of 2 December 2026 (B-01); the full set, with user stories, is in `docs/requirements/use-cases.md`.

| Use case | Given | Then (acceptance criterion) |
|---|---|---|
| UC-WAIT, no action, wait (BR-33) | ORD-02186, MCH-018: COD collected Saturday 21 November 2026, expected 2 December, grace to 3 December | Chưa đến hạn, review on 4 December 2026; no proposal, nothing at risk |
| UC-COD (BR-14) | ORD-00047, MCH-018: COD collected by the carrier, expected 14 September 2026, nothing remitted 79 days later at the cut-off | Thiếu hụt, COD not remitted; a claim to the carrier for VND 418,460, the net after its fee, Chờ duyệt; one approver |
| UC-DUP (BR-18, BR-25) | ORD-00373, MCH-011: two captures of VND 931,000 for one order of VND 931,000 | Thu thừa, first in the work list; a refund of VND 931,000 with its book correction; export only after two different named approvers |
| UC-BOOK (BR-14) | ORD-02095, MCH-030: the books use 110 bps while 150 bps is in force; the money received is right | Sai lệch sổ sách; a book correction of VND 6,712, two approvers; no claim |
| UC-CONFLICT (BR-36) | ORD-01482 and ORD-01483, MCH-031: one payment of VND 1,918,000; two identifiers disagree | Nothing proposed or sent until a named person decides; exposure held provisionally (R-08) |
| UC-APPROVE (BR-24 to BR-26) | Any proposal; a person approves or rejects it on screen 5 | Rejection needs a reason; the JSON pack exports only when the approvals R-27 requires are on record; every step is audited; bank staff and the agent cannot approve |

## 5. Business rules and parameters

### 5.1 Binding rules

The team's reading of Appendix A (Case §5.1) reproduces all 50 practice orders on net and date, counting one card order with an undetermined rail as blank, as the practice set does.

| ID | Rule | Value |
|---|---|---|
| B-01 | Reference cut-off | End of 2 December 2026 (23:59:59, Vietnam time) |
| B-02 | Business days | Monday to Friday, except 2 September 2026 |
| B-03 | Contract terms | `merchant_provider_contracts.csv`, applied by effective date; for marketplace sellers too, these contract rows are the terms checked (Case Appendix C) |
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
| B-16 | Second approver | Above VND 1,000,000 or any change to the books |

B-17 to B-20: never execute; VPBank figures sourced or labelled; money in transit never a loss; no rule keyed to wording, identifiers or row order. Two narrow exceptions decide no amount or cause: a chargeback's text may only choose among structural candidates, and the case goes to a person; a cash day's shortage sits on one order by the package's reporting convention. Detailed edition, 5.1.

### 5.2 The team's rules where the binding rules are silent

Left to each team by Case §5.2; each is a tested parameter. Full list: detailed edition, 5.2.

| ID | Rule: value | Reason or source |
|---|---|---|
| R-01 | **What counts as a capture:** status `success`, or `collected_by_carrier` for COD | Appendix A; reproduces all 50 practice orders |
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
| R-27 | **Number of approvals:** two when the action amount is above VND 1,000,000 or any component changes the books, otherwise one; never set by the model; enforced by the workflow | Case §6.4 |
| R-28 | **Second approver:** a person the owner names (co-owner, accountant or accounting service), for every merchant; the MVP seeds one per merchant | The owner may both prepare and approve |
| R-29 | **Refund target, cancelled order:** 7 calendar days, "our target, not a legal deadline" | No general legal deadline found (Caselaw.vn [S42]) |
| R-30 | **Legal payment-complaint clock:** at least 60 days to complain; resolved in 30 working days; compensation in 5 | Circular 15/2024/TT-NHNN, Art. 6 (State Bank of Vietnam [S20], 30 Jun 2026) |
| R-32 | **Re-run on Claude Opus 5.5:** once, if the model declines, its answer fails the schema or the checker, or it does not fully agree with the rule engine | Solution proposal, section 7; research note RN10 |
| R-34 | **Checker on agent output:** rejects typed figures, records not given or of another merchant, waiting money called a loss, actions not allowed for the cause, buyer data | Case Part C |
| R-36 | **Waiting orders:** watch list; re-check the day after grace ends; no proposal. Undelivered COD: no date, with a note | Architecture document, section 5.2 |

### 5.3 Financial-model parameters

Case Appendix B defaults, unchanged: 3 years, a 12% discount rate, 1,760 productive hours per FTE a year (44 weeks), adoption of 20%, 50% and 80%, about 6 hours of reconciliation per merchant a week (the only survey found is Australian, M29).

## 6. MVP scope, exclusions, assumptions and risks

### 6.1 In scope

- The whole journey on the data package: Analyze, Forecast, Evaluate, Recommend, act with approval, and follow each case to close.
- An agent that investigates and drafts, with a checker and a labelled rules-only mode; one- and two-person approval, the audit trail, consent, the channel recommendation with the VPBank alternative, and the period revenue view.
- The four situations, the edge case and the two merchant views, on screens 1 to 10; the bank sees one consent-gated merchant page.

### 6.2 Exclusions and limits

| Excluded | Reason |
|---|---|
| Executing anything: no money moved, nothing sent, no book entry, no tax filing | Case §6.4 |
| Live connections to banks, providers, marketplaces, carriers or accounting software; bank statement upload; partners' replies | The case allows simulation |
| The bank's portfolio view of all consenting merchants; a page for relationship managers | Outside the MVP; one consent-gated merchant page is built |
| Lending on verified revenue; the tax return | Roadmap in the case; the consent gate is built |
| Grouping small claims; a mobile app; an e-invoice deadline rule | Would merge almost nothing in this data; a web UI meets the case; no dated source |

Further exclusions, such as a payout forecast from provider behaviour: detailed edition, section 6.2.

### 6.3 Assumptions

- **A-01 to A-06:** VPBank settlement times unknown; a VPBank QR carries an order reference; VPBank provides reconciliation data; undetermined card rails are domestic; re-priced cards are domestic debit; a COD buyer would accept QR or card.
- **A-07 to A-10:** real exception rate 5% in the base case (15.3% in the data); token use per investigation; 10% of routine cases run again; VND 26,000 to the US dollar.
- **A-11, A-17:** a household's books follow the same flows as a micro enterprise's, kept by the owner or a service (the user talks check it); the owner gives consent and names the second approver. **A-16:** every enterprise selling online is in the tax authority's data, used only for the ceiling of the segment.
- **A-12:** synthetic figures with no personal field may go to the model provider; real use needs a data agreement.
- **A-13:** the readings of R-05, R-06 and R-08 stand until the organisers answer. **A-14:** the business case inputs (section 7.4).

Reasons: detailed edition, section 6.5.

### 6.4 Top risks

| Risk | Response |
|---|---|
| The model is unavailable or no API key is set | The journey runs fully in rules-only mode |
| The agent often disagrees with the rules | Below 90% agreement on the first pass triggers a review; measured 93.06% |
| Money inside its window is given an action | The checker rejects it; an evaluation run must show none before a prompt is used |
| The pains are not confirmed with users | Talks with 3 to 5 bookkeepers first; if wrong deductions are rare, #4 narrows to the fee per channel |
| The segment is not sized | Low, base and high scenarios |
| Banks already advertise reconciliation of their own money (M46, M56) | REVIA adds the other channels' money and the reason for each difference |

Full list: detailed edition, section 6.6.

## 7. Success metrics and expected benefits

### 7.1 MVP results, measured on the data package

| Metric | Target | Measured |
|---|---|---|
| Practice set on net and date | 50 of 50 | 50 of 50 |
| Waiting orders given an action | 0 | 0 |
| Agent agrees with the rule engine (agreement, not accuracy) | Reported as measured | First answer: 335 of 360 (93.06%, 95% interval 89.95% to 95.25%). After the R-32 re-run, which disagreement triggers, every latest answer names the rules' cause, so it is not an independent measure; 11 were rejected by the checker |
| The agent's own answer shown | Reported as measured | 333 of 367 (90.74%); 34 from the rules |
| Unauthorised execution; leaks between merchants | 0 | 0 (by construction; tenant tests pass) |

Not measured: the 100 control orders, the comparison of models and repeated runs. Approval compliance and evidence traceability are 100% targets; checks: detailed edition, section 7.1.

### 7.2 Metrics for a pilot with VPBank

One metric per pain (methods: detailed edition, 7.1). #1: gap between verified and booked revenue per period. #2: days from a payout becoming overdue to its flag. #3: share of incoming money matched to an order without a search. #4: effective fee against contract fee, per channel. #5: days from a cancellation or return to its close. PB: handling time per merchant request. Also: hours a week (baseline 6; base 70% saved); money recovered; refunds within 7 days; collections moved to VPBank QR; consent; balances, churn and cost to serve.

### 7.3 Expected benefits

**Merchant:** for every order, what should arrive, when, who holds it (#2); overcharges made visible and no claim where only the books are wrong (#4); credits matched (#3); reversals closed (#5); the period's revenue (#1). **Customers:** their money first (#5). **VPBank:** a reason for merchants to use its tools, an honest channel comparison and, with consent, verified revenue (PB). Only the first is sized, by assumption.

### 7.4 Business case

| Input (Assumption A-14) | Low | Base | High |
|---|---:|---:|---:|
| Target base (merchants) | 5,000 | 20,000 | 50,000 |
| Share of reconciliation time saved | 50% | 70% | 80% |
| Merchant's yearly revenue | VND 600M | VND 1.2bn | VND 2.4bn |
| Revenue recovered | 0.05% | 0.15% | 0.30% |
| Collections moved to VPBank QR | 10% | 20% | 30% |
| Merchants consenting to bank advice (placeholder, not measured) | 100% | 100% | 100% |
| CapEx | VND 3.0bn | VND 3.0bn | VND 3.5bn |
| OpEx per year | VND 2.4bn | VND 3.0bn | VND 4.0bn |
| Variable cost per active merchant per year | VND 250,000 | VND 200,000 | VND 253,000 |

Variable cost = model use (VND 27,000 / 54,000 / 107,000) + onboarding and support (VND 223,000 / 146,000 / 146,000); the high case claims no economy of scale.

**Time saved by step (Assumption A-14, unsourced; the pilot checks it).** Of 6 hours a week: matching (As-Is steps 6, 7) 3.5 hours, 0.4 left; causes (step 8) 1.5, 0.6 left; actions (steps 9 to 11) 0.6, 0.4 left; follow-up (step 12) 0.4, all left; 1.8 hours remain, 70% saved.

| Result over three years | Low | Base | High |
|---|---:|---:|---:|
| Value to merchants: time saved (#2, #3, #4) and revenue recovered (#2, #4) | VND 26bn | VND 174bn | VND 782bn |
| Bank income: QR fees and balances from collections moved (#3, PB) | VND 1.8bn | VND 24.3bn | VND 148.5bn |
| Cost | VND 12.1bn | VND 18.0bn | VND 34.5bn |
| ROI for the bank | −85% | +35% | +331% |
| NPV at 12% | −VND 8.8bn | +VND 3.8bn | +VND 85.9bn |

ROI and NPV are computed from unrounded figures (high cost VND 34.475bn). Merchants gain about seven times what the bank earns (VND 174bn against VND 24.3bn), so the bank can earn through collections moved to VPBank or a small fee; with neither QR fee nor balances, the base breaks even at about VND 645,000 per merchant a year. Household businesses are not counted in the target base: no source counts VPBank's household customers, and its V20000 package (M20) makes them uncounted upside.

The base assumes every active merchant consents to bank advice, a placeholder; at half consenting the base NPV is about −VND 5.5bn, so the pilot measures consent first. An hour is valued at VND 25,500, the Region I minimum wage [S41], so benefits are understated; the low case loses money, shown on purpose. The base NPV turns negative if VPBank's share of the QR fee is below about 27% or its deposit margin below about 1.9%. Detailed edition, 7.3.

**AI running cost.** Measured USD 0.0293 per exception against USD 0.022 estimated (38.15% re-ran on Claude Opus 5.5): about VND 72,000 per base merchant a year, VND 18,000 above the model; base NPV then about +VND 3.4bn (detailed edition, 7.4).
