# REVIA: AI Merchant Revenue Assurance Agent. Business Requirements Document (BRD), Hack4Biz Round 2, Topic 2

## Document control

| Item | Detail |
|---|---|
| Version | 1.7 |
| Date | 22 December 2026 |
| Status | Final for submission. Version 1.5 was approved by the product owner on 21 December 2026; version 1.7 applies the team's review of 21 and 22 December and awaits the team's read-through |
| Version history | 1.7: the pains with their strongest market fact and REVIA's answer moved into section 1.5; market context widened, with two newly verified sources; the screens and the case follow-up described as built; appendices shortened to what the body cites. 1.6: no user interviews planned, so the planned user check is removed; market context written as paragraphs; Nhanh.vn and eight verified sources added; deliverable 3 is the business analyst's two BPMN diagrams. 1.5: the single BRD for submission; the problem restated as five merchant pains and a bank pain. Earlier versions are in the repository's history |
| Figures | From the rule engine on the data package (`docs/generated/figures.md`, `agent-eval.md`), frozen 18 December 2026 |
| Case sponsor | VPBank |
| Product name | REVIA, short for Revenue Intelligence Assistant |

**How statements are labelled.** A **market fact** is dated research with a source code, such as [S26], listed with its date and web address in Appendix H. A **dataset observation** comes from the organisers' synthetic data package; it describes the sandbox only and is never a market rate (Case §4). An **inference** is a conclusion no source states; an **assumption** is a choice no source settles, with an id (section 6.3). Money is in Vietnamese dong (VND).

**Terms.** The **bookkeeper** is the primary user; the **rule engine** is code, without AI, that computes every figure; the **agent** is the AI that investigates and drafts; the **checker** is code that rejects unsafe agent output. Each order is **matched**, **not yet due** (the case's "delay") or an **exception**: a **loss**, an **excess** or a **bookkeeping issue**. #1 to #5 are the merchant's pains and PB the bank's (section 1.5). Every term and code is defined in Appendix G; "Case §n" is a section of the organisers' case; Appendix A maps each requirement of the case to this document.

## Summary of the solution

REVIA takes a multi-channel seller from seeing a difference to settling it. It computes what each order should pay out, and when, under the contract in force, matches that both ways against payment, settlement, bank and book records, explains and sizes each exception, drafts the action for named approvers, and follows the case until money and books agree. It proposes and never executes (BR-23). It separates a partner's overcharge, which needs a claim, from an outdated fee rate in the merchant's books, which needs a book correction.

## 1. Market context, target segment and problem statement

### 1.1 Market context

Desk research on 10, 15, 21 and 22 December 2026. A survey figure describes those who answered it, not the whole market. Each source code is listed with its date and web address in Appendix H; the strongest fact behind each pain is in section 1.5, and the rest in Appendix B.

**E-commerce and multi-channel selling.** E-commerce in Vietnam reached USD 38.5bn in 2025, up 21% [N03]. On the four large marketplaces, sales were about VND 442tn in the first nine months of 2026, up 44.47%, from 661,200 shops with orders [N33]; for 2025 another tracker counts VND 458.16tn, up 26%, while sellers with revenue fell 5.6% to about 672,000 [S55]. Sellers use several channels: of the enterprises VECOM surveyed, 52% sell on social networks, 46% have their own website and 25% sell on marketplaces; the shares add to 123%, so many use more than one (**inference**; the overlap is not measured) [N03]. Many shop owners say platform fees now take nearly a quarter of revenue and leave a net margin of 5% to 10% [N64].

**Household businesses.** Vietnam has about 5 million household businesses, about 3.6 million of them tax-managed (press, unattributed) [S59]; the Ministry of Finance counts more than 2.5 million households and individuals with revenue under VND 1bn a year [N65]. The tax authority holds e-commerce data on over 1 million households and individuals and over 104,000 enterprises [N23]. Of 838,753 enterprises with results at 31 December 2024, 67.1% are micro [N02]; since 1 July 2026 a micro enterprise may have relatives or an accounting service keep its books [N18].

**The 2026 tax change.** Lump-sum tax ended on 5 March 2026; households declare actual revenue [S15], and those with 2026 revenue of VND 1bn or less notify it by 31 January 2027, summing every channel, including revenue on which a platform withheld tax [N41, N23]. Platforms withhold tax for households and individuals, and neither report says they do so for enterprises [N23, N22]; e-commerce tax collected in the first ten months of 2026 was VND 241tn, up 42% [N23]. In Đắk Lắk, 31 cases whose electronic receipts exceeded declared revenue were charged VND 487M of back tax and fines; the cause of the gaps is not stated [N50].

**Payment rails and who holds the money.** Enterprises selling online take transfers (91%) and cash (85%) more than e-wallets (27%), and 77% of consumers surveyed pay cash on delivery [N03]. About 15 million VietQR transfers are made a day, and a personal transfer carries no order reference [S57]. Between the sale and the bank, someone else holds the money: TikTok Shop settles 1, 3, 8 or 15 days after delivery by shop tier [N45]; GHTK remits COD from three times a week to monthly [N46]; marketplaces net their fees before payout and changed them three times in May 2026 [N51, N44], and a ministry draft puts reference fees, advertising included, at 25.5% to 34.3% of order value [N47].

**Manual work.** 61.2% of 150 northern SMEs surveyed find their systems hard to integrate for lack of connection standards, which leaves data handled by hand [N48]. One firm advertises for an accountant to match four marketplaces' payouts with bank statements [N49]; an accounting service sells households the matching of orders, COD, platform fees and bank receipts each period [N68].

**The bank's interest.** VPBank reports about 200,000 SME customers, up 30%, a 2026 pillar on its merchant ecosystem and acquiring, and a household package (V20000) [S26]; on 6 March 2026 it signed a memorandum with the Tax Department to serve more than 5.4 million household businesses with digital tools [S50]. Its Shop Thịnh Vượng Pro reconciles the VPBank account by sales channel [N30]. Rivals court the same sellers: MB says it serves over 1.5 million multi-channel business customers and lends on sales revenue while marketplace money is on its way [N25]. Banks want to lend to households but lack reliable data; one household's loan application was returned because it could not prove revenue and cash flow [N66]. **Inference:** a bank that shows a seller where every channel's money is, and why it differs from the orders, gives the seller a reason to keep its business account there.

### 1.2 How far the evidence carries the focus

**It supports** three points, each sourced in section 1.1. A multi-channel seller faces several payout regimes, each with its own schedule and netted fees; most small firms reconcile by hand, and some hire for it. Household businesses must declare actual revenue summed over every channel, and gaps against electronic receipts are fined. Tools that flag a difference exist; **inference:** none found ties each difference to the contract term, the action, the approver and the close.

**Competitors** (Appendix C). Sapo, MISA eShop, Nhanh.vn, VAR eCOM and Đình Đại reconcile marketplace payouts and check fees or withheld tax; Nhanh.vn also reconciles COD for the orders it ships; SePay matches transfers to orders [N11, N52, N53, N54, N59, N61, N62, S63]. Banks reconcile their own accounts: VPBank's Shop Thịnh Vượng Pro [N30], OCB [N27]. Naming a cause per item, an approver, and following the case until money and books close were not seen in the public material read. **Inference:** REVIA's edge is the combination (BR-09 to BR-17, BR-24, BR-49), and distribution through a bank may make it harder to copy. For VPBank, REVIA is a layer on Shop Thịnh Vượng Pro, not a rival: it adds the money the other channels hold and the reason for each difference.

**Limits.** No user has been interviewed, and none is planned before submission; the pains rest on market evidence. No Vietnamese figure measures the time or money lost: the one time figure found is unattributed [N39], and the 6-hour default rests on an Australian vendor survey of 435 SMEs, for accounting and reconciliation together [S31]. No count of multi-channel households or micro enterprises was found, so the business case sizes reach within VPBank's SME base instead (section 7.4).

### 1.3 What the organisers' data package shows

Dataset observations, from 40 merchants (16 household businesses, 24 companies) and 2,400 orders, 1 September to 2 December 2026.

| Observation | Figure |
|---|---|
| Orders matched | 1,813 |
| Orders not yet due | 220: 219 inside their payout window, 1 COD order not yet delivered |
| Exceptions | 367: loss 181, excess 30, bookkeeping issue 156 |
| Money owed to merchants | VND 62,569,719: VND 43,483,557 by contract, VND 10,560,034 projected, VND 7,419,000 provisional (mis-linked pairs), VND 1,022,000 by the cash-drawer reporting convention and VND 85,128 on an assumed card rail |
| Money held that belongs to customers | VND 17,436,254 net, on 30 orders; the refund owed is what each customer paid, which is more |
| Unresolved differences by channel | In-store (POS) 171, own website (WEB) 95, marketplace 67, food delivery 34 |

### 1.4 Target segment and channel focus

- **Target customer:** multi-channel household businesses and micro enterprises selling on two to four channels: a marketplace (Shopee, TikTok Shop, Lazada), the own website with COD and e-wallets, a food-delivery app, a store.
- **Channel focus:** the channels where someone else holds the money and nets fees before paying it: marketplace escrow, COD carriers, e-wallets, gateways and food-delivery apps. That is where #2, #4 and #5 arise. Cash and bank transfers are processed too, because the books close only with every channel and because #3 sits in transfers.
- **Pain by sub-group:** a household declares actual revenue each period [S15]; for 2026, one of VND 1bn or less also notifies by 31 January 2027, summing every channel [N41, N23]. That date motivates the first season; the need recurs with every declaration. Micro enterprises have more orders, fees and money holders, so #2, #4 and #5 weigh most on them, and they account for platform revenue themselves (**inference:** [N23] reports platform withholding for households only). #3 falls on whoever collects by personal transfer.
- **Users:** primary, the bookkeeper (a micro enterprise may assign relatives or hire an accounting service [N18]); decision maker, the owner; payer (hypothesis), the merchant, or VPBank in a service package. VPBank distributes, and uses verified revenue only with consent.

**Why this segment.** Most small online sellers are household businesses (74.11% of 15,000 sellers in a vendor's survey of its own customers, low confidence [N04]), and they face a dated obligation [N41]. **Sizing:** the business case counts micro enterprises in VPBank's SME base, the one base that can be counted (section 7.4); household businesses are the launch wedge and uncounted upside. The business case's merchant earns VND 0.6bn to 2.4bn a year, around the VND 1bn household line; #1 applies on both sides of it, through the notification below and the declaration above. **Rejected:** SME retailers with an in-house accountant, because most enterprises are micro and may outsource their books [N02, N18]; households only, because micro enterprises carry more of #2, #4 and #5 and none of the three demonstration orders the case fixes is a household's.

### 1.5 Pain points and problem statement

**Inference:** data spread over many systems, each holding one part of the money, is the common root cause of these pains. No user has been interviewed; each pain rests on market evidence, and the table gives the strongest fact for each, with the rest, the counter-evidence and why today's tools miss it in Appendix B. "Partially validated" means a source documents how the problem arises; "weakly validated" means no source measures it on the seller's side. Sandbox figures (dataset observations) only illustrate.

| Pain: who, when, and what it costs | Strongest market fact | What REVIA does |
|---|---|---|
| **#1 Period close:** revenue to declare cannot be rebuilt from the money received. Household owner at each declaration, and by 31 January 2027 for the notification; a micro enterprise's bookkeeper at each filing. Wrong revenue declared, back tax and fines. Partially validated | Đắk Lắk: 31 cases whose electronic receipts exceeded declared revenue were charged VND 487M; 4,158 households were penalised in 2025, over VND 34.17bn; the cause of the gaps is not stated [N50] | Rebuilds the period's revenue from the money received, per channel and in total, non-sales credits apart; a view, not a tax return (BR-08, BR-48). Sandbox: VND 320,000,000 of owner top-ups kept out |
| **#2 Money not yet paid:** money sits with a carrier, platform or wallet; nobody flags it overdue. Bookkeeper at each lump-sum payout; worst when buying stock. Cash stuck, or lost if the holder fails. Partially validated | A carrier, GNN Express, stopped trading owing VND 5.5bn of COD to over 600 customers, mostly shops (2018; one small carrier) [N40] | Dates each order under its contract, shows who holds the money and for how long; an exception only after grace (BR-05, BR-07, BR-09, BR-11, BR-33). Sandbox: ORD-00047 unpaid 79 days past its date |
| **#3 Order matching:** money with no order; "paid" orders with no money. Cashier and bookkeeper, at day end. Goods shipped unpaid; a customer who paid is chased. Weakly validated | About 15 million VietQR transfers a day; a personal transfer carries no order reference [S57] | Matches both ways; suggests the order for an untied credit, which a person confirms; offers a per-order QR (BR-10, BR-19, BR-36). Sandbox: 8 payments linked to different orders, VND 7,419,000 |
| **#4 Deductions:** fees taken before payout go unchecked. Bookkeeper after each payout and fee change. Overcharges unseen, or a correct deduction disputed. Partially validated | Fees netted before payout changed three times in May 2026 [N51, N44]; a ministry draft puts reference fees at 25.5% to 34.3% of order value [N47]. Against: a vendor blames fees and tax, not platforms' errors [N52] | Applies the contract line to each fee; tells an overcharge (a claim) from an outdated book rate (a book correction, no claim) (BR-04, BR-09, BR-12, BR-14). Sandbox: 15 outdated book rates; 45 small deductions averaging VND 25,000 |
| **#5 Reversals:** cancellations, returns, refunds and chargebacks close before money and books do. Bookkeeper and customer service. Complaints while the payment-complaint clock runs [S20]; revenue over-declared. Weakly validated | Refunds were the largest group of consumer e-commerce complaints to the National Competition Commission in nine months of 2025: 31 of 144 [N57] | Customer money first; a reversal closes only when its four legs are done or not applicable (BR-18, BR-38, BR-49). Sandbox: 30 orders hold customers' money |
| **PB Bank view:** the bank sees the money, not the orders. VPBank merchant staff, when a merchant asks. Advice without evidence; no verified revenue to lend on. From the case; not checked with VPBank | Banks want to lend to households but lack reliable data; a household's loan application was returned for want of proof of revenue and cash flow (one case) [N66] | Compares each channel with the closest VPBank service on the same evidence; shows bank staff a consenting merchant's summary (BR-20 to BR-22, BR-27) |

**Problem statement.** Multi-channel household businesses and micro enterprises receive money net, late, mixed and spread across holders, yet must declare gross revenue and repay customers exactly. The bookkeeper sees a difference but cannot tell whether to claim, refund, correct the books or wait, and cannot follow it to close.

## 2. Stakeholders and user needs

### 2.1 Stakeholders

From Case §3 and Case Appendix C. **Bookkeeper:** "reconcile channels, correct books and prepare claims". **Owner or director:** "see what was earned versus received and what needs action"; names the second approver. **Household business owner:** "simple, trustworthy checks without accounting staff". **VPBank (PB):** shorter handling time per request, higher CASA balances, lower churn and cost to serve. **Bank staff (PB):** "understand a merchant's collection issues and recommend suitable services". **Providers and carriers:** "receive precise, evidenced claims". **Buyers:** refunds owed (#5) and data protection.

### 2.2 User needs

| ID | Need (pain) | Requirements |
|---|---|---|
| UN01 | What should have arrived, and what did (#2, #4) | BR-09, BR-10 |
| UN02 | What is not yet due; who holds the rest, for how long (#2) | BR-05, BR-07, BR-11, BR-33 |
| UN03 | Each exception's cause: claim, or correct the books (#4) | BR-04, BR-12, BR-13, BR-14, BR-35 |
| UN04 | What to handle first, customer money at the top (#5) | BR-06, BR-18, BR-38 |
| UN05 | Which order a credit belongs to, and a way to stop the problem (#3) | BR-10, BR-19, BR-36 |
| UN06 | Each case followed to close (#2, #4, #5) | BR-49 |
| UN07 | The period's revenue from the money received (#1) | BR-08, BR-48 |
| UN08 | A drafted action with evidence, owner and entries (all) | BR-14 to BR-17 |
| UN09 | Owner: approve, or return with a reason, with a plain explanation (all) | BR-16, BR-24 to BR-26, BR-32 |
| UN10 | Owner: an honest channel comparison (Case §2, question 5) | BR-03 to BR-05, BR-19 to BR-22 |
| UN11 | Owner: control sharing with the bank (PB) | BR-27 |
| UN12 | Bank: a consenting merchant's collection issues (PB) | BR-19, BR-20, BR-27 |
| UN13 | Bank: VPBank ranked on the same evidence (PB) | BR-21, BR-22 |
| UN14 | Bank and buyers: no leaks, no action without approval (all) | BR-23, BR-28, BR-29 |

**Roles.** The owner, the bookkeeper and the second approver the owner names (R-28) may each approve; two approvals need two different named people, checked by the workflow (BR-25). Only the owner grants consent; bank staff and the agent cannot approve.

## 3. As-Is and To-Be process

The Business Flow Diagram (Case §8, deliverable 3) is the business analyst's two BPMN diagrams, `REVIA-BPMN-as-is.pdf` and `REVIA-BPMN-to-be.pdf`, shown at full size in Appendix D with a note on where the MVP differs. The To-Be marks where the rule engine computes, where the AI agent investigates and explains, and where a person approves; the bookkeeper loads the data and carries out an approved action. The team's `REVIA-business-flow-as-is.pdf` and `-to-be.pdf` show the same journey from the AI's role.

### 3.1 As-Is

Today's journey against the eight stages of Case Appendix C: (1) sell and collect, (2) daily close, (3) reconcile, (4) detect differences, (5) find the cause, (6) remediate, (7) track and close, (8) report and tax. The diagram's lane "reconciliation accountant" is the bookkeeper. The last column says where money or hours are lost, with the pain.

| Step | Who | What they do (stage) | Where money or hours are lost |
|---|---|---|---|
| 1 | Customer | Places the order and chooses how to pay (1) | |
| 2 | Cashier or sales staff | Records the order and its payment status in the POS (1) | Each channel has its own records and order reference; a personal transfer carries no order (#3); the bank sees the money, not the order (PB) |
| 3 | Cashier; owner | Counts the cash, for cash and COD; checks the bank alerts, for transfer, card and e-wallet (2) | Only cash and instant transfers can be checked the same day |
| 4 | Owner | Reviews the day's receipts and flags discrepancies (2, 4) | COD money stays with the carrier, remitted on the carrier's own schedule, from three times a week to monthly [N46], so it cannot be checked at the daily close (#2) |
| 5 | Bookkeeper | Matches orders, payouts and bank statements in Excel (3) | Lump-sum payouts net of fees, without order detail; references differ; fee terms change (#3, #4). Hours are lost here |
| 6 | Bookkeeper | Decides whether there is a discrepancy; if not, confirms the result (4) | Money not yet due is taken for money lost; money that never comes leaves no bank line (#2) |
| 7 | Bookkeeper | Verifies the cause with the partner (5) | A partner's overcharge and an outdated book rate look alike, so the wrong party may be chased (#4). Hours are lost here |
| 8 | Bookkeeper | Prepares or revises a claim, a refund or a correction (6) | Nothing says what comes first, so customers' money waits (#5); evidence is gathered by hand; a small claim costs what it recovers (#4) |
| 9 | Owner | Approves by e-mail or chat, or sends it back (6) | No record of who decided what (#2, #4, #5) |
| 10 | Bookkeeper | Submits the claim, or applies the correction or the refund (6) | As step 8 |
| 11 | Bookkeeper | Follows up until the case is resolved, then closes it (7) | Cases are closed before the money is recovered (#2, #4); a reversal is closed with legs open (#5). Money is lost here |
| 12 | Bookkeeper; owner | Prepares the tax revenue declaration; the owner confirms and submits it (8) | Gross revenue rebuilt from net money by hand, with owner top-ups mixed in (#1) |

Choosing collection channels is not a stage of Case Appendix C; today it happens without a combined view of fees, speed and differences, which the channel recommendation answers (#3, PB).

### 3.2 To-Be

![To-Be overview of the reconciliation process (BP-01), from data intake through matching, investigation, approval and marking the action sent to following each case to close, and the period revenue view; BP-02 to BP-04 are not shown (see the table below and Appendix D)](../diagrams/to-be-overview-brd.png)

BP-01, revenue reconciliation and exception handling, as the MVP runs it, then BP-02 to BP-04. The MVP covers stages 3 to 7 and a view for stage 8 (BR-48). In "Who acts", **rule engine** means code decides, with no AI; **AI** means the agent investigates or drafts and decides nothing; **person** means a named person decides; **system** means the product records, checks or blocks.

| Step | What happens | Who acts | Requirements |
|---|---|---|---|
| 1 | Load the data package with no personal or free-text field; scope every record to one merchant | System | BR-02, BR-28, BR-29 |
| 2 | Compute each order's contractual net and expected payout date (section 5.1) | Rule engine | BR-09 |
| 3 | Match payment, payout, bank and books both ways; classify each order matched, not yet due or exception; a person confirms the order suggested for an untied credit (screen 7) | Rule engine; person confirms | BR-10, BR-11 |
| 4 | List orders not yet due with the date to look again; no action | Rule engine | BR-33, R-36 |
| 5 | Give each exception a root cause and size its exposure | Rule engine | BR-12, BR-13 |
| 6 | Investigate each exception with read-only tools, without the rule engine's answer; the checker rejects unsafe output; one re-run on a stronger model when needed | AI; checker | BR-35, R-32, R-34 |
| 7 | Hold conflicting evidence for a named person's determination; nothing is proposed until then | Person | BR-36, R-08 |
| 8 | Set the action, owner, amount, evidence and number of approvals; customer money first | Rule engine | BR-14 to BR-18, R-26, R-27 |
| 9 | Explain the case in plain language; where the agent still disagrees after the re-run, the rule engine's text is shown | AI, checked | BR-32, R-35 |
| 10 | Approve, or return with a reason, which sends the proposal back to drafting for the preparer to resubmit; two different named people above VND 1,000,000 or for any book change | Person; workflow checks | BR-24, BR-25 |
| 11 | Export the approved pack; REVIA sends and executes nothing; the person sends or applies the action outside REVIA and marks it sent; every step is audited | Person; system audits | BR-23, BR-26, BR-49 |
| 12 | Follow each case to close through the states draft, awaiting approval, approved, sent and closed, with days open shown. A claim closes by itself on exactly one bank credit of the claimed amount from the party claimed, booked on or after the day it was sent, or by an approver with a written reason; a reversal closes when each of its four legs, the customer refunded exactly once, fees and deductions recovered, books (and invoice) corrected, and the chargeback answered, is done or marked not applicable with a note. A person records each partner's reply | System tracks; person closes | BR-49 |
| 13 | Rebuild the period's revenue from the money received, non-sales credits apart | Rule engine | BR-08, BR-48 |
| BP-02 | One verdict per channel, with the VPBank alternative beside a non-VPBank service | Rule engine | BR-19 to BR-22 |
| BP-03 | The owner grants or withdraws consent for each purpose | Person | BR-27 |
| BP-04 | Bank staff see one consenting merchant's summary; without consent, nothing | System checks consent | BR-27, BR-29 |

**What only the agent does.** The rule engine computes but does not read a case. For each exception the agent gets the order and read-only tools, not the rule engine's answer; it gathers the records across payment, payout, bank and books, weighs at least two explanations against cited records, names the cause, and writes the explanation and the draft action in plain language for the approver. Working blind, its first answer named the rule engine's cause in 335 of the 360 it answered (93.06%), and its own text is what the user sees in 333 of the 367 exceptions (section 7.1, `docs/generated/agent-eval.md`). The checker is the safety net: no rejected text reached a user, because the case ran again on Claude Opus 5.5 or showed the rule engine's text. When the agent and the rule engine still disagree, nobody is asked to settle it; the approver always sees the rule engine's draft. The MVP runs once over the data package, so no new data starts a case; other differences from the diagrams are noted in Appendix D.

### 3.3 The four demonstration situations and the edge case

The case fixes ORD-00047, ORD-00373 and ORD-02186; the team chose ORD-02095, a household business whose books are wrong and money right, and the edge case ORD-01482 and ORD-01483. Each appears with its acceptance criterion and arithmetic in Appendix F.1 and its full working in Appendix F.2.

## 4. Business requirements and their priority

**Must:** required by the case, or the product fails without it. **Should:** expected by the case's assessment or by the team's design; the product works without it. **Could:** useful, not required, not built in this round. The case source is a section of the case. Use cases with user stories: `docs/requirements/use-cases.md` (deliverable 4); trace from each requirement to code and tests: `docs/requirements/rtm.md`. What is partial at this version is stated in section 6.2.

**Screens** (in brackets): 1 Sign in, 2 Overview (Tổng quan đối soát), 3 Orders (Đơn hàng), 4 Case file, 5 To do and proposals (Việc cần làm; Đề xuất và phê duyệt), 6 Receivables (Các khoản phải thu), 7 Untied credits (Ghi có chưa gắn đơn), 8 Period revenue (Doanh thu theo kỳ), 9 to 11 Channel analysis (Phân tích kênh: Measures, Advice, Sharing with the bank), 12 Businesses (bank staff), 13 Rules and method, 14 Ask (both not built).

| ID | Requirement (case source) | Priority (screen) |
|---|---|---|
| BR-01 | A UI runs the whole workflow end to end (§6.1) | Must (2 to 12) |
| BR-02 | Runs on the data package, with integrations simulated (§6.1) | Must (none) |
| BR-03 | Match rate per merchant and channel: money matched and fully matched (§6.2) | Must (9, 2) |
| BR-04 | Deductions and effective fee, as taken and as the contract says (§6.2) | Must (9) |
| BR-05 | Settlement speed: median days, maximum, on-time rate (§6.2) | Must (9) |
| BR-06 | Unresolved differences by kind (§6.2) | Must (2, 5) |
| BR-07 | Open exposure and ageing by holder, owed and held never netted (§6.2) | Must (2, 6, 9) |
| BR-08 | Non-sales credits separated, classified, never dropped; unknown ones flagged (§6.2) | Must (8) |
| BR-09 | Contractual net and expected payout date per order under Case Appendix A, with the contract line applied (§6.2) | Must (3, 4) |
| BR-10 | Compare expected with actual in payments, payouts, bank and books, both ways (§6.2) | Must (4, 5, 7) |
| BR-11 | Classify every order as matched, not yet due (never an exception) or exception, and each exception as loss, excess or bookkeeping issue (§6.2) | Must (2, 4, 6) |
| BR-12 | A root cause from `reference/root_causes.csv` for every exception; an overcharge told from an outdated book rate (§6.2) | Must (4) |
| BR-13 | Size each exception's exposure with an audit trail (§6.2) | Must (4) |
| BR-14 | Propose a proportionate action: claim, refund, book correction or waiting; "no claim" stated where only the books are wrong (§6.2) | Must (4, 5) |
| BR-15 | Name the accountable owner of each action (§6.2) | Must (4) |
| BR-16 | Show the approval path of each action (§6.2) | Must (4, 5) |
| BR-17 | Attach the evidence to each action (§6.2) | Must (4) |
| BR-18 | Customer-money cases first (§6.2) | Must (5, 2) |
| BR-19 | Per channel: keep, change provider, add or drop (§6.2) | Must (10) |
| BR-20 | Beside a non-VPBank service named or kept: the closest VPBank service, how it compares with the top choice, and what would make it the better choice (§6.3) | Must (10) |
| BR-21 | Every VPBank figure sourced and dated or labelled an assumption (§6.3) | Must (10) |
| BR-22 | VPBank ranked first only on the same kind of evidence (§6.3) | Must (10) |
| BR-23 | Propose, never execute (§6.4) | Must (none) |
| BR-24 | A named human approval for every action; an approver who does not approve returns the proposal with a reason, back to drafting (§6.4) | Must (5) |
| BR-25 | A second, different named approver above VND 1,000,000 or for any book change (§6.4) | Must (5) |
| BR-26 | A hash-chained audit trail to source records and approvers; refusals logged (§6.4) | Must (4) |
| BR-27 | Record the merchant's consent before verified revenue is used (§6.4) | Must (11, 12) |
| BR-28 | No buyer personal data in prompts, logs, screens or the video (§6.4) | Must (none) |
| BR-29 | Never show one merchant's data to another (§6.4) | Must (none) |
| BR-30 | Show the four demonstration situations (§7) | Must (4, 5, 6) |
| BR-31 | Merchant view and channel advice for MCH-018 and MCH-011 (§7) | Must (2, 9, 10) |
| BR-32 | Connect problem, records, method, finding and action (§7) | Must (4) |
| BR-33 | At least one "no action, wait" case, with the date to look again (§7) | Must (6) |
| BR-34 | No rule keyed to description wording, identifier shape or row order (Part C) | Must (none) |
| BR-35 | The agent works without the rule engine's answer; a checker blocks wrong output (Part C) | Must (4) |
| BR-36 | Conflicting evidence goes to a person; no customer contacted first (§7) | Must (4) |
| BR-37 | A labelled rules-only mode when the model is unavailable (Part C; §9) | Must (all) |
| BR-38 | The legal complaint clock and the refund target, each labelled (Case Appendix C) | Should (4) |
| BR-39 | Screens in Vietnamese with an English switch (Part C) | Should (all) |
| BR-40 | AI running cost per exception and per merchant (§8.2) | Should (none) |
| BR-41 | A plain-language question box, not built (Part C) | Could (14) |
| BR-48 | The period's revenue from the money received, per channel and in total; not a tax return (Case Appendix C, stage 8) | Should (8) |
| BR-49 | Follow each case to close through draft, awaiting approval, approved, sent (marked by a person) and closed: a claim on one matching bank credit from the party claimed, or by an approver with a written reason; a reversal when each of its four legs (customer refunded once, fees recovered, books corrected, chargeback answered) is done or not applicable with a note; days open shown (Case Appendix C, stage 7) | Should (4, 5) |

Also listed: BR-42, a rules and method screen (Could, not built; screen 13). Won't in this round: BR-43 the bank's portfolio view and a live re-run, BR-44 live connections, BR-45 lending on verified revenue, BR-46 grouping small claims, BR-47 a mobile app.

**Channel recommendation (BR-19 to BR-22, BR-31).** One verdict per channel under R-41 and, beside each verdict that keeps, changes or adds, the closest VPBank service: the service, how it compares, and what would make it the better choice. On the 40 merchants: 99 verdicts (keep 66, change provider 20, add 11, 10 of them a per-order QR (#3), drop 2) and 4 merchants advised to open a separate business account (#1); of 295 VPBank comparisons, VPBank is cheaper in 2, dearer in 45 and not ranked in 248, where the service is not a direct match, not every order could be priced, a term is an assumption or the volume is low. Both demonstration merchants' websites move from COD to prepaid, with VPBank's per-order QR beside it. The full breakdown and the verdicts of MCH-018 and MCH-011, with reasons: Appendix F.1.

**Trace to the case's five questions (Case §2).** What and when: BR-09. Which orders and which kind: BR-10, BR-11, BR-33. Cause, owner and money at stake: BR-12, BR-13, BR-15, BR-35, BR-36. What to do and with what approval: BR-14 to BR-18, BR-23 to BR-26, BR-33, BR-49. Which channels: BR-03 to BR-05, BR-19 to BR-22. **Trace to the pains** (the union of section 2.2): #1 BR-08, BR-48; #2 BR-05, BR-07, BR-09 to BR-11, BR-33, BR-49; #3 BR-10, BR-19, BR-36; #4 BR-04, BR-09, BR-10, BR-12 to BR-14, BR-35, BR-49; #5 BR-06, BR-18, BR-38, BR-49; PB BR-19 to BR-22, BR-27. Approvals, evidence and data protection (UN08, UN09, UN14) serve every pain.

**Key use cases.** UC-07 (no action, wait), UC-02 and UC-04 (loss), UC-05 (customer money), UC-02 (books wrong, money right), UC-03 (conflicting evidence), UC-04 to UC-06 and UC-08 (approve, return, export), UC-09 (channel advice), UC-10 (consent), UC-12 and UC-13 (revenue, follow-up): each with its acceptance criterion and arithmetic in Appendix F.1; user stories in `docs/requirements/use-cases.md`.

## 5. Business rules and parameters

### 5.1 Binding rules

The team's reading of Case Appendix A (Case §5.1) reproduces all 50 practice orders on net and date, counting one card order with an undetermined rail as blank, as the practice set does.

| ID | Rule | Value |
|---|---|---|
| B-01 | Reference cut-off | End of 2 December 2026 (23:59:59, Vietnam time) |
| B-02 | Business days | Monday to Friday, except 2 September 2026 |
| B-03 | Contract terms | `merchant_provider_contracts.csv`, applied by effective date; for marketplace sellers too, these contract rows are the terms checked (Case Appendix C) |
| B-04 to B-08 | Contractual net | Seller basis (`gmv_vnd` − `discount_merchant_vnd`) + platform subsidy + customer shipping − processing fee (`percent_bps` and, for marketplaces, `payment_fee_bps` of the amount the customer paid, plus `fixed_fee_vnd`) − commission and payout deduction (`commission_bps`, `withholding_bps` on the seller basis) − merchant shipping. Each fee rounded half up to the VND on its own. `withholding_bps` = 150 for household sellers on marketplaces is a sandbox contract term, not a tax rate |
| B-09 | Card rail | The rail whose fee equals a fee actually charged; otherwise domestic |
| B-10 | Expected payout date | From the transaction time; at or after the cut-off hour, or not a business day, move to the next business day; add the SLA in business days |
| B-11 | COD date | From the order time, a seven-business-day SLA (a sandbox contract term) |
| B-12 | No date | No date without a successful capture or carrier-confirmed COD collection |
| B-13 | Overdue | The cut-off date is later than the expected payout date plus one business day of grace |
| B-14 | COD claim amount | The net after the carrier fee |
| B-15 | Root causes | Every exception maps to a code of `reference/root_causes.csv` |
| B-16 | Second approver | Above VND 1,000,000 or any change to the books |

From Case §6.3, §6.4 and Part C: B-17, never execute; B-18, VPBank figures sourced and dated or labelled, never the sandbox fees; B-19, money not yet due is never a loss; B-20, no rule keyed to wording, identifiers or row order. Two narrow exceptions use non-structured data, and neither sets an amount or a cause: a chargeback's bank text may only choose among the candidates the structured fields give, and the case then goes to a person; a cash day's shortage sits on one order by the package's reporting convention.

### 5.2 The team's rules where the binding rules are silent

Left to each team by Case §5.2. The rules that decide findings and actions are in Appendix E.1, the thresholds of the channel verdict in E.2 and the other rules this document cites in E.3; every value, with its source or reason, is in `backend/src/mra/core/params.py` and `docs/generated/rules.md`. The key ones: an **amount tolerance** of 0 VND (R-19); a **transfer** matches an order 0 to 3 days after the payment started, same merchant and amount, and several pairings go to a person (R-15); an order is **not yet due** until one business day after its expected payout date and gets no proposal, only the date to look again (R-36, B-13); a **mis-linked payment** always goes to a person (R-08); the **work list** puts customer money first, then chargebacks, overdue COD, other losses, money owed or missing, and book corrections (R-26); **two approvals** above VND 1,000,000 or for any book change, never set by the model (R-27); one **re-run** on Claude Opus 5.5 when the first answer fails, and if the agent still disagrees the rule engine's finding stands (R-32, R-35); a **rate** needs at least 5 orders (R-25); a **channel verdict** follows the first named rule that holds (R-41).

### 5.3 Financial-model parameters

Case Appendix B defaults, unchanged: 3 years, a 12% discount rate, 1,760 productive hours per FTE a year (44 weeks), adoption of 20%, 50% and 80%, about 6 hours of reconciliation per merchant a week (the only survey found is Australian [S31]). The other inputs are assumptions, listed in Appendix E.4.

## 6. MVP scope, exclusions, assumptions and risks

### 6.1 In scope

- The whole journey on the data package: Analyze, Forecast, Evaluate, Recommend, act with approval, and follow each case to close (BR-49), with the money owed grouped by holder and age (BR-07) and the period's revenue from the money received, non-sales credits apart (BR-08, BR-48).
- An agent that investigates and drafts, with a checker and a labelled rules-only mode; one- and two-person approval, the audit trail, consent, and the channel recommendation with the VPBank alternative.
- The four situations, the edge case and the two merchant views, on screens 1 to 12; the bank sees one consent-gated merchant page.

### 6.2 Exclusions and limits

**Partial at this version:** counts of differences by kind per channel are served by the API, not shown on a screen (BR-06); the maximum settlement days likewise (BR-05); consent is recorded and enforced, but the verified revenue statement it unlocks is not built (BR-27); channel verdicts are the rule engine's, and the agent writes no channel advice; hard-case routing (Appendix E, R-31) is not built; screens 13 and 14 are not built.

| Excluded | Reason |
|---|---|
| Executing anything: no money moved, nothing sent, no book entry, no tax filing | Case §6.4 |
| Live connections to banks, providers, marketplaces, carriers or accounting software; bank statement upload; partners' replies | The case allows simulation |
| The bank's portfolio view of all consenting merchants; a page for relationship managers | Outside the MVP; one consent-gated merchant page is built |
| Lending on verified revenue; the tax return | Roadmap in the case; the consent gate is built |
| A payout-date forecast from each provider's observed behaviour | Roadmap; the contract date of Case Appendix A stays the basis of every finding |
| Chargeback response deadlines | The data gives chargebacks only as 15 bank debits, with no deadline; a deadline would come from the card scheme or the acquirer's terms. Chargebacks rank second in the work list (R-26) |
| Acquirer fraud signals (refund rate, card mismatch); bank staff handling card disputes | The acquirer's own monitoring and process, outside the merchant's reconciliation |
| Grouping small claims; a mobile app; an e-invoice deadline rule | Would merge almost nothing in this data; a web UI meets the case; no dated source |

### 6.3 Assumptions

**A-01 to A-06:** VPBank settlement times unknown; a VPBank QR carries an order reference; VPBank provides reconciliation data; undetermined card rails are domestic; re-priced cards are domestic debit; a COD buyer would accept QR or card. **A-07 to A-10:** real exception rate 5% in the base case (15.3% in the data); token use per investigation; 10% of routine cases run again; VND 26,000 to the US dollar. **A-11, A-17:** a household's books follow the same flows as a micro enterprise's, kept by the owner or a service (not tested with users); the owner gives consent and names the second approver. **A-12:** synthetic figures with no personal field may go to the model provider; real use needs a data agreement. **A-13:** the readings of R-05, R-06 and R-08 stand until the organisers answer. **A-14:** the business case inputs (Appendix E.4). A-15 and A-16 are withdrawn.

### 6.4 Top risks

| Risk | Response |
|---|---|
| The model is unavailable or no API key is set | The journey runs fully in rules-only mode |
| The agent often disagrees with the rule engine | Below 90% first-pass agreement triggers a review of the prompt; measured 93.06%, with a lower bound of 89.95% that a larger run must confirm |
| The pains are not confirmed with users | The pilot measures them on real periods before scale-up (section 7.2); if wrong deductions are rare, #4 narrows to the fee per channel |
| Fewer merchants than the base, or fewer who consent | Below about 14,600 merchants or 80% consent the base NPV turns negative; the pilot measures both before scale-up (section 7.4) |
| No data-sharing agreement with a provider, marketplace or carrier; personal data sent abroad to the model provider | Consent and an agreement per data route before live use, merchant files as fallback; buyer data never loaded (BR-28); a cross-border transfer assessment (A-12) |
| Partners ignore claims | Each claim carries its evidence and stays open with days shown (BR-49); escalation is the merchant's decision |
| The 31 January 2027 notification passes before a pilot | The need recurs with each declaration of actual revenue [S15]; the pilot targets the next period |
| VPBank already sells reconciliation of its own account [N30] | REVIA is a layer on it: it adds the other channels' money and the reason for each difference |

## 7. Success metrics and expected benefits

### 7.1 MVP results, measured on the data package

| Metric | Target | Measured |
|---|---|---|
| Practice set on net and date | 50 of 50 | 50 of 50 |
| Orders not yet due given an action | 0 | 0 |
| Every exception has a catalogue cause, and cause counts match the package's design | 367 of 367; each cause on the round count it was seeded with | 367 of 367; every cause on 15, 18, 20, 25 or 30 orders, or 16 for the 8 mis-linked pairs: the round counts the package was seeded with (`agent-eval.md`; `docs/research/08-dataset-study.md`) |
| Agent agrees with the rule engine, first answer (agreement, not accuracy) | At least 90% | 335 of 360 (93.06%, 95% interval 89.95% to 95.25%) |
| The checker on agent output | Every unsafe answer rejected | The checker rejected 130 of 367 first answers, most often for citing a record outside the evidence allowed (84) or typing a figure (37), and 11 of 140 re-runs; 140 cases (38.15%) re-ran on Claude Opus 5.5, 130 of them after a checker rejection (16 of these also disagreed) and 10 for a bad schema or no opinion; 34 cases are shown from the rule engine's text |
| The agent's own answer shown | Reported as measured | 333 of 367 (90.74%) |
| Unauthorised execution; leaks between merchants | 0 | 0 (by construction; tenant tests pass) |

Not yet measured: the 100 control orders (50 not yet due, 50 matched) that test false alarms, the comparison of models and repeated runs. Approval compliance and evidence traceability are 100% targets, checked by the workflow's tests and by `mra audit verify`, a command that recomputes the hash chain of the audit trail (`docs/requirements/rtm.md`).

### 7.2 Metrics for a pilot with VPBank

One metric per pain. #1: gap between verified and booked revenue per period. #2: days from a payout becoming overdue to its flag. #3: share of incoming money matched to an order without a search. #4: effective fee against contract fee, per channel. #5: days from a cancellation or return to its close. PB: handling time per merchant request. Also: hours a week (baseline 6; base 70% saved); money recovered; refunds within 7 days; collections moved to VPBank QR; consent rate; balances, churn and cost to serve.

### 7.3 Expected benefits

**Merchant:** for every order, what should arrive, when, and who holds it (#2); overcharges made visible and no claim where only the books are wrong (#4); credits matched (#3); reversals closed (#5); the period's revenue (#1). **Customers:** their money first (#5). **VPBank:** a reason for merchants to use its tools, an honest channel comparison and, with consent, verified revenue (PB). Time saved, revenue recovered and the bank's fee and balance income are sized in 7.4, all by assumption; churn, cost to serve and lending are not.

### 7.4 Business case

The model, with every input, formula and check: `docs/business/financial-model.md` and `financial-model.xlsx`. It counts micro enterprises in VPBank's SME base; household businesses are not counted, because no source counts VPBank's household customers, so its V20000 package [S26] is upside.

**Main inputs** (low, base, high; all in Appendix E.4): a target base of 5,000, 20,000 and 50,000 merchants, 2.5%, 10% and 25% of VPBank's about 200,000 SME customers [S26], an assumption about reach; 50%, 70% and 80% of reconciliation time saved, of 6 hours a week (Assumption A-14, unsourced; the pilot checks it); CapEx VND 3.0bn, 3.0bn and 3.5bn; OpEx VND 2.4bn, 3.0bn and 4.0bn a year; an hour valued at VND 25,500, the Region I minimum wage [S41], so benefits are understated; consent at 100%, a placeholder.

| Result over three years, in VND bn | Low | Base | High |
|---|---:|---:|---:|
| Value to merchants: time saved (#2, #3, #4) and revenue recovered (#2, #4), less the QR fee they pay | 26 | 174 | 782 |
| Bank income: QR fees and balances from collections moved (#3, PB) | 1.8 | 24.3 | 148.5 |
| Cost | 12.1 | 18.0 | 34.5 |
| ROI for the bank, in % | −85 | +35 | +331 |
| NPV at 12% | −8.8 | +3.8 | +85.9 |

ROI and NPV are computed from unrounded figures (high cost VND 34.475bn). Merchants gain about seven times what the bank earns (VND 174bn against VND 24.3bn). The low case loses money, shown on purpose.

**The base case is conditional.** Consent at 100% is a placeholder. Consent multiplies the collections moved, so the base NPV is positive only if at least about 80% of active merchants consent (the model's break-even moved share, 16%, against the base 20%); at 50% it is about −VND 5.5bn. The base NPV also turns negative below about 14,600 merchants, below a 27% bank share of the QR fee, below a 1.9% margin or below 14.4 days held. The pilot measures consent first. Without QR fee or balance income, VPBank would need a fee of about VND 645,000 per merchant a year to break even.

**AI running cost.** Measured USD 0.0293 per exception (38.15% re-ran on Claude Opus 5.5) against USD 0.022 estimated (`docs/research/10-model-cost.md`): about VND 72,000 per base merchant a year, VND 18,000 above the financial model's VND 54,000; the base NPV is then about +VND 3.4bn.

## Appendix A. Where this BRD answers the case

Every requirement of the organisers' case that the BRD or the business analysis has to cover, and where this document answers it. "§" is a section of the case.

| Case requirement | Where answered |
|---|---|
| §8.1: market context, target segment and problem statement | 1.1 to 1.5; Appendices B and C |
| §8.1: stakeholders and user needs | 2.1, 2.2 |
| §8.1: As-Is and To-Be process | 3.1, 3.2; Appendix D |
| §8.1: business requirements and their priority | 4 |
| §8.1: business rules and parameters: tolerances, thresholds and priorities, each with its value and rationale or source | 5.1, 5.2; Appendix E |
| §8.1: MVP scope, exclusions, assumptions and risks | 6.1 to 6.4 |
| §8.1: success metrics and expected benefits | 7.1 to 7.4 |
| §3: a focus on one segment, channel family or type of difference, justified | 1.4 (segment and channel focus) |
| §4: dataset kept apart from market evidence; external data documented with source and purpose | "How statements are labelled"; 1.3; Appendix H |
| §5.1: contract terms, calendar and Case Appendix A binding; another assumption labelled a market configuration | 5.1 (B-01 to B-16); R-05; A-04 |
| §5.2: own matching approach, tolerances, investigation, root causes, priorities, remediation and AI approach, justified | 3.2; 5.2; Appendix E |
| §6.1: an AI agent MVP with a UI running the whole workflow; integrations may be simulated | BR-01, BR-02; 3.2; 6.1 |
| §6.2 Analyze: match rate, deductions and effective fee, settlement speed, unresolved differences, open exposure and ageing per merchant and channel; sales apart from non-sales credits | BR-03 to BR-08; R-23, R-24, R-37 to R-39; Appendix E (R-40) |
| §6.2 Forecast: contractual net and expected payout date per order | BR-09; 5.1; Appendix F |
| §6.2 Evaluate: compare across records, decide exceptions, assign a root cause from `root_causes.csv`, size exposure with an audit trail | BR-10 to BR-13; B-15; R-20, R-21 |
| §6.2 Recommend: a proportionate action, owner, approval path and evidence, customer money first; a channel recommendation per merchant | BR-14 to BR-19; R-26, R-41; section 4, "Channel recommendation" |
| §6.3: the closest VPBank service, how it compares, what would make it better; VPBank figures sourced or labelled; honest ranking | BR-20 to BR-22; R-42; A-01 to A-03 |
| §6.4: propose, never execute; named approval and a second approver above VND 1,000,000 or for a book change; audit trail; consent before use of verified revenue; buyer data masked; no data across merchants | BR-23 to BR-29; B-16, B-17; R-27, R-28, R-44; Appendix E (R-43) |
| §7: the four situations, with problem, records, method, finding and action | 3.3; Appendix F.1 and F.2 |
| §7: merchant view and channel recommendation for MCH-018 and MCH-011, with the VPBank alternative | BR-31; section 4, "Channel recommendation"; Appendix F.1 (UC-09 and the verdicts table) |
| §8, deliverable 3: As-Is and To-Be, showing where AI acts and where people approve | 3.1, 3.2 ("Who acts"); the two BPMN diagrams, Appendix D |
| §8, deliverable 4: use cases with acceptance criteria, at least one "no action, wait" case | Section 4, "Key use cases"; Appendix F.1 (UC-07 is the wait case); `docs/requirements/use-cases.md` |
| §8.2 and Case Appendix B: CapEx, OpEx, benefits, ROI in low, base and high scenarios; defaults unless a dated source; changed values listed | 5.3; 7.4 |
| §9: no live demo; the organisers do not run the product | BR-37 |
| Part C: dated market research kept apart from dataset observations and assumptions | "How statements are labelled"; 1.1 to 1.3; 6.3; Appendices B and H |
| Part C: a clear segment and channel focus | 1.4; the business case's base, 7.4 |
| Part C: requirements traced from problems to what the MVP implements | 2.2; section 4, "Trace"; `docs/requirements/rtm.md` |
| Part C: meaningful AI with reliable, transparent outputs and handling of wrong or harmful ones | 3.2, "What only the agent does"; BR-35, BR-37; R-32, R-34, R-35; 7.1 |
| Part C: responsible operation: customer money first, approvals built in, data protected | BR-18, BR-23 to BR-29 |
| Part C: money in transit (not yet due) never a loss; no rule keyed to wording, identifiers or row order | B-19, B-20; BR-11, BR-34; R-21, R-36 |
| Case Appendix C: As-Is checked against the eight stages; MVP on stages 3 to 7; stage 8 in the roadmap | 3.1, 3.2; a view for stage 8 (BR-48); the tax return excluded (6.2) |
| Case Appendix C note: the value the bank measures | 2.1; 7.2; 7.4 |
| Case Appendix C note: data-sharing agreements and consent for order data | BR-27; A-12; 6.4 |
| Case Appendix C note: cash may be left out if explained | Cash is in scope: 1.3; Appendix F.2 (a cash shortage) |
| Case Appendix C note: virtual accounts or a dynamic VietQR per order | Section 4, "Channel recommendation" (10 per-order QR verdicts) |
| Case Appendix C note: cards handled by the bank as acquirer; e-wallets, marketplaces and carriers claimed by the merchant with evidence | BR-14, BR-15, BR-17 |
| Case Appendix C note: chargeback deadlines tracked | R-26 (chargebacks second); 6.2 (scheme deadlines excluded, with the reason) |
| Case Appendix C note: marketplace terms checked against | B-03 |
| Case Appendix C note: each intermediary's settlement cycle and its responsibility when late | BR-05, BR-15; R-37 to R-39 |
| Case Appendix C note: carriers unlicensed; early warning for overdue COD | R-26 (overdue COD third); 1.5, #2 |
| Case Appendix C note: unrefunded cancellations and duplicate charges first | BR-18; R-26 |
| Case Appendix C note: owner top-ups and transfers of unclear origin recorded and classified | BR-08; Appendix E (R-14) |
| Case Appendix C note: maker-checker with amount thresholds, logging, State Bank complaint deadlines | BR-24 to BR-26, BR-38; R-27, R-30 |
| Case Appendix C note: acquirer fraud signals | 6.2 (excluded, with the reason) |
| Case Appendix C note: personal and business money mixed; a separate business account | Section 4, "Channel recommendation" (4 merchants advised) |
| Case Appendix C note: buyer data masked under the Personal Data Protection Law | BR-28; Appendix E (R-43) |
| Case Appendix C note: verified revenue for lending as a roadmap idea | BR-45; 6.2 |

## Appendix B. Evidence behind the pains

### B.1 Further facts by pain

Market facts not already given in sections 1.1 and 1.5, each dated, with what it does and does not show. None measures how often a pain occurs.

| Pain | Fact | Source, date |
|---|---|---|
| #1 | The 2026 notification is made on Form 01/TKN-CNKD, which also lists the tax a platform withheld, to have it refunded or offset; sellers are told to keep order, return, refund and cancellation data to reconcile. Platform withholding rests on Law 108/2025/QH15, Art. 13, and Decree 252/2026/NĐ-CP, Art. 43. Press reports of the Tax Department's guidance; the legal texts were not read | [N41], 29 Nov 2026; [N42], 27 Nov 2026; [N23], 3 Dec 2026 |
| #1 | The tax authority does not treat all money into an account as revenue; it compares invoices, books and related data. Two household owners in Hanoi describe sales and personal money as mixed until they opened a separate business account. Two accounts, not a survey | [N43], 1 Dec 2026 |
| #2 | TikTok Shop may hold payouts up to 30 days on unusual activity; GHTK holds the COD of disputed orders | [N45], 1 Jul 2026; [N46], 14 Oct 2025 |
| #2 | No official marketplace payout period was found: Shopee's seller page says sellers withdraw after the order is completed and Shopee has paid, with no period | [N10], 22 Mar 2026 |
| #3 | Banks describe QR transfers as short of reconciliation data; many households still receive sales money in personal accounts (the article's statement, with no share) | [N58], 27 Oct 2025 |
| #3 | People used an app to show shop owners a fake "transfer successful" notice after scanning the shop's QR code; no number of victims or amount is given | [N55], 29 Jun 2026 |
| #4 | The draft's reference totals by marketplace: Shopee 33.3% to 34.3%, TikTok Shop 30.5% to 32%, Lazada 27% to 31%, Tiki 25.5% to 29%, advertising included. A reference total, not what every shop pays | [N47], 8 Nov 2026 |
| #4 | TikTok Shop added a VND 3,000 fee on every order from 27 October 2025; a seller says that on an order of a few tens of thousands of dong it leaves almost no profit. A seller's statement | [N67], 28 Oct 2025 |
| #4 | Sellers pay to have the matching done: an accounting service quotes a common set-up fee of VND 15M to 20M; a firm offers an accountant VND 10M to 14M a month to follow late or held money on four marketplaces. One service and one advertisement, not a statistic | [N68], 29 Jul 2026; [N49], 19 Nov 2026 |
| #5 | A return after the invoice was issued needs an adjustment invoice (Circular 91/2026/TT-BTC, Art. 10(5)(c.1)), and a platform offsets the tax it withheld on cancelled or returned transactions (Decree 252/2026/NĐ-CP, Art. 45(2)), as reported | [N56], 9 Dec 2026 |
| #5 | Circular 15/2024/TT-NHNN, Art. 6: a customer has at least 60 days to complain about a payment transaction, the provider resolves it within 30 working days and compensates within 5 working days of the result. Consumer Protection Law 19/2023/QH15, Art. 38: a 30-day refund applies when a consumer ends a distance contract over inaccurate seller information; not a general refund deadline | [S20], 30 Jun 2026; [S42], 20 Jun 2023 |

### B.2 Why today's tools miss each pain, and the counter-evidence

The problem in one sentence: the money in the account is not the revenue, and books that balance do not mean the money is all there. What REVIA does about each pain is in section 1.5.

| Pain | Why today's tools miss it | Counter-evidence kept |
|---|---|---|
| #1 | Money arrives net of fees, tax and refunds, mixed with owner top-ups; tools report orders or withheld tax [N54], not money back to revenue | Households of VND 1bn or less pay no tax on that revenue and the form is free, so the payer may be the bank, which holds the business account, more than the merchant; the Đắk Lắk gaps may not come from failing to reconcile [N50] |
| #2 | Each holder has its own schedule [N45, N46]; overdue and not-yet-due money look alike; missing money leaves no bank line; tools flag unpaid orders per platform [N11] | Platforms are shortening payout periods for good shops, so the pain shifts from waiting long to not knowing which order is late [N45]; no market total of money held overdue or lost exists |
| #3 | Personal transfers carry no order data [S57]; customers pay in lumps or short; per-order QR covers new orders only [S63] | Per-order QR is spreading [S63], so REVIA's lasting role here is to move merchants onto it |
| #4 | Fees are netted and change often [N51, N44]; books kept on money received still balance; tools check fees [N52, N53], but none found separates an overcharge from an outdated book rate | Wrong deductions at scale are not documented; a vendor writes that payout differences come from fees and withheld tax, not from platforms' errors [N52]. If a pilot finds few, the pain narrows to the effective fee per channel |
| #5 | Four legs (customer refunded once, fees and deductions recovered, books and invoice corrected [N56], chargeback answered) sit in different systems; tools flag unpaid refunds [N11, N53], none found follows all four | A merchant may not buy for this pain alone, because the refunds are not the merchant's money |
| PB | A credit shows no order, and money a carrier, wallet or platform holds is unseen (Case Appendix C); the bank's reconciliation covers its own account [N30] | Taken from the case; not checked with VPBank |

## Appendix C. Competitors

Capabilities as the public pages opened on 21 December 2026 describe them. "Not seen" means the capability was not seen in the material read; it does not mean the product lacks it. The REVIA column is the MVP scope.

| Capability | Sapo | MISA eShop | Nhanh.vn | VAR eCOM | Đình Đại | SePay | REVIA |
|---|---|---|---|---|---|---|---|
| Reconciles several sources | Marketplaces, its own software [N11] | Marketplaces, carriers [N53] | Marketplace payout files; COD of orders it ships [N61, N62] | Marketplace, bank, accounting software [N52] | Shopee, TikTok Shop [N59] | Bank and order [S63] | Payments, settlements, bank, books, COD (BR-10) |
| Checks against the contract or fee table | Platform-withheld tax [N54] | Flags fees charged wrongly [N53] | Carrier fees against the contract rates [N62] | Published fee tables [N52] | Monthly fee tables [N59] | Not seen | The contract line in force on the transaction date (BR-09) |
| Names the cause of each item | Separates fee types [N11] | Not seen | Not seen | Not seen | Not seen | Not seen | One root cause per exception (BR-12) |
| Proposes an action with evidence and an approver | Reminds the seller to claim [N11] | Not seen | Not seen | Not seen | Claim files [N59] | Not seen | BR-14 to BR-17, BR-24, BR-25 |
| Follows the case until money and books close | Not seen | Not seen | Not seen | Not seen | Not seen | Not seen | BR-49 |

**Nhanh.vn against the five pains.** It syncs orders and stock across Shopee, TikTok Shop, Lazada and stores, imports a platform's reconciliation file and shows the difference per order (#2 and #4, marketplaces) [N61]. For orders shipped through Nhanh, Nhanh itself checks weight, COD and carrier fees against the contract rates and then pays the merchant (#2 and #4, COD) [N62]. Not seen: matching bank statements, which its guide leaves to a manual transfer entry (#1, #3) [N61]; a reversal followed across refund, fees and books (#5); a cause, an action and an approver per difference.

**Why Đình Đại stays.** It checks Shopee and TikTok Shop deductions against monthly fee tables and prepares claim files for missing orders [N59]: of the tools read, the closest to #4.

**Banks.** VPBank advertises reconciliation with its own account [N30]; OCB and SeABank reconcile their own QR and POS payments [N27, N26]. **Adjacent.** KiotViet gives households free books and tax forms [N60]; MB lends against sales revenue while marketplace money is on its way [N25]; A2X splits payouts into revenue, fees, refunds and tax, and its page does not mention Shopee [N24]; BigSeller estimates each Shopee or TikTok Shop order's settlement, flags orders paid differently and exports them to raise with the platform, and its page mentions neither bank statements nor COD [N63].

**Inference** (from the table): each part of the journey exists somewhere, and none of the vendors read describes the whole of it. Each part can be copied, and Sapo and MISA hold order data and could move into it; what REVIA adds is the combination: data across every holder of the money, settlement rules by effective date, a cause tied to an action, approval with an audit trail, and the close. Distribution through a bank may make that harder to copy. Next to VPBank's own reconciliation, REVIA adds the money of the other channels and the reason for each difference.

## Appendix D. Process diagrams

The Business Flow Diagram (Case §8, deliverable 3): the business analyst's BPMN diagrams of the As-Is and the To-Be, at full size. Sources: `docs/diagrams/REVIA-BPMN-as-is.pdf` and `docs/diagrams/REVIA-BPMN-to-be.pdf`.

### D.1 As-Is

Today's sales payment reconciliation, from the order to the closed period, in two pools: the customer, and the merchant with the sales staff or cashier, the shop owner and the reconciliation accountant (the bookkeeper of this document). It describes today, so the MVP does not run it; section 3.1 marks where money or hours are lost.

![As-Is: the customer, and the merchant's sales staff or cashier, shop owner and reconciliation accountant, from the order to the closed period](../diagrams/REVIA-BPMN-as-is.png)

### D.2 To-Be

Merchant payment reconciliation and exception handling in four stages: record payments, reconcile by channel, verify and approve, review payment channels. The rule engine computes the expected amounts and dates, matches both ways, and computes each exception's cause, amount at stake and draft action with its owner; the AI agent investigates each exception and explains it; the bookkeeper checks the cause, and one named approver, or two above VND 1,000,000 or for any book change, approve or return the proposal with a reason (BR-24, BR-25). The diagram covers BP-01 and the channel and consent steps of BP-02 and BP-03.

Where the MVP differs: one batch run on the data package, so no schedule starts a run and an order not yet due is not re-checked automatically after grace (its date is shown on screen 6); the bookkeeper carries out an approved action outside REVIA and marks it sent, and REVIA follows each case until its closing condition and shows days open (BR-23, BR-49); the channel recommendation is computed once, the first time the product serves the merchant; the bank's access to one consenting merchant's summary (BP-04) is not drawn and is described in section 3.2.

![To-Be: the sales staff or cashier, approvers, bookkeeper, REVIA and shop owner, from the order through reconciliation, approval and follow-up to the channel review and consent](../diagrams/REVIA-BPMN-to-be.png)

## Appendix E. The team's rules and the business-case inputs

The rules that decide findings and actions (E.1, summarised in section 5.2), the thresholds of the channel verdict (E.2), the other rules this document cites (E.3) and the inputs of the business case (E.4). Each value is a parameter of the product with a test (`backend/src/mra/core/params.py`), so a clarification from the organisers changes one value. Every parameter, with its value and source, is in `docs/generated/rules.md` by parameter name, including those behind the register's other rules, which set how captures, payment links, clocks, chargebacks, penalties, references and ledger accounts are read. "Architecture" is `docs/proposal/architecture.md`.

### E.1 The rules that decide findings and actions

| ID | Rule: value | Reason or source |
|---|---|---|
| R-08 | **Mis-linked payment:** the exposure of one order per pair, held provisionally; always sent to a person | Conflicts on all 8 pairs |
| R-15 | **Transfer match window:** 0 to 3 days after the payment was started, same merchant and amount; several pairings go to a person | Observed delay 0 to 2 days; 25 of 25 matched uniquely |
| R-19 | **Amount tolerance:** 0 VND | Any tolerance would hide small overcharges |
| R-21 | **Kind of exception:** exposure below 0: excess; above 0: loss; 0 with a finding: bookkeeping issue. Money still due inside its window is not yet due, never an exception | Follows from the money |
| R-25 | **Minimum sample for a rate:** 5 orders; fewer is low volume, not used to recommend; every rate is shown with its counts | Fewer orders are too few for a rate to steer a choice |
| R-26 | **Work list order:** (1) customer money; (2) chargebacks; (3) overdue COD; (4) loss with a provider or marketplace; (5) owed by a customer, or missing; (6) book corrections; (7) not yet due. Within a level, larger amount first, then older | Case §6.2 and Case Appendix C: customer money first; chargeback deadlines; carriers unlicensed |
| R-27 | **Number of approvals:** two when the action amount is above VND 1,000,000 or any component changes the books, otherwise one; never set by the model; enforced by the workflow | Case §6.4 |
| R-32 | **Re-run on Claude Opus 5.5:** once, if the model declines, its answer fails the schema or the checker, or it does not fully agree with the rule engine | The stronger model costs about 21 times as much per run (USD 0.068 against 0.0032, `agent-eval.md`), so it runs only where the first answer failed |
| R-35 | **Agent and rule engine disagree:** one re-run (R-32); if they still differ, the rule engine's finding and draft stand and the agent's answer is not shown | Part C: handling wrong outputs |
| R-36 | **Orders not yet due:** listed with the date to look again, the day after grace ends; no proposal. Undelivered COD: no date, with a note | Before that day the money is not late (B-13) |
| R-37 to R-39 | **Measures:** match rate = orders whose money is right ÷ due orders (fully matched: clean orders), orders not yet due excluded; effective fee = (payment fee + commission) ÷ gross receivable, beside the contract rate; speed = median days to payout, count and maximum; on-time = paid by the expected date ÷ (paid + unpaid past grace) | Money not yet due enters no rate |
| R-41 | **Channel verdict:** keep, change provider, add or drop, each by a named rule; the first that holds decides. Change provider at a saving of 50 bps on a comparable rail, or after 2 provider-attributed exceptions; move COD to prepaid after 1 late COD order where COD is at least 20% of the channel's gross; keep as sound at 95% paid on time; drop below a 15% share with over 25% deducted and over 20% not right. Reasons: Appendix E.2 | The criteria of Case §6.2 and Case Appendix C: fee, speed, exceptions, a carrier's counterparty risk, lump-sum payouts |

### E.2 Thresholds of the channel verdict (R-41)

| Threshold | Value | Reason |
|---|---|---|
| Change provider for a cheaper comparable rail | Saving of at least 50 bps | Half a percent of the money moved is where asking buyers to pay another way is worth it |
| Change provider for fewer exceptions; add a per-order QR | At least 2 orders | One is an incident its finding handles; two are a pattern |
| Keep as sound | At least 95% paid on time | 19 payouts of 20, so a channel paid late is not called sound |
| COD rules apply | COD at least 20% of the channel's gross sales, and at least 5 COD orders with a known payout | A fifth is a material share; 5 is the minimum sample (R-25) |
| Move COD to prepaid | 1 COD order paid late or unpaid past grace | Case Appendix C: carriers are unlicensed and overdue COD needs early warning |
| Drop | Share of the merchant's gross sales below 15%, deductions above 25% of the channel's gross, and money not right on more than 20% of due orders | Small and costly; in this data only food-delivery channels exceed 25% |
| Separate business account | Any owner top-up or unexplained credit | Case Appendix C; bank interest is not counted |

### E.3 The other rules cited

| ID | Rule: value | Reason or source |
|---|---|---|
| R-05 | **Card order whose rail cannot be determined:** domestic rail (B-09), labelled as an assumption wherever the figure appears | Case Appendix A fallback. Dataset observation: 4 orders, VND 85,128 |
| R-06 | **Held payment:** projected date on the same clock and grace, no extra days; an exception once that date plus grace has passed; sized at the projected contractual net and labelled a projection | A hold is the provider's act and the case grants no extension (Architecture §3.2) |
| R-12 | **COD order not yet delivered:** not yet due, "awaiting delivery", with no payout date and no action | Nothing has been collected, so nothing is due |
| R-14 | **Bank lines that are not payouts:** classified by counterparty: interest or account fee (the merchant's own bank), owner top-up (the merchant's own account name), card-dispute debit (the provider of a captured card payment), a customer transfer to match (any other credit); otherwise flagged as unexplained. Never dropped | Structured fields, not wording (Architecture §3.4); Case Appendix C |
| R-20 | **Several findings on one order:** every signature tested on every order; one primary cause by precedence (`primary_precedence`: a conflict a person must settle, then money, then the books, then a delay); exposure = entitlement − money received; inside the window money still due counts as 0, excess counts at once | One problem must not hide another (Architecture §3.6) |
| R-23 | **Ageing bands:** 0 to 30, 31 to 60, 61 to 90, over 90 days, separately for money owed to the merchant and money held for customers | Standard receivables bands (Architecture §6) |
| R-24 | **Ageing start date:** the date the money should have arrived or left, by cause (expected payout date, payout date, debit date, cancellation date; otherwise the order date); an age below 0 counts as 0 | RN08 §F.1; Architecture §6 |
| R-28 | **Second approver, for every merchant:** a second person the owner names: a co-owner, the in-house accountant or the accounting service. The MVP seeds the accountant for companies and one named sample user per household; naming one in the product is not built | The owner may both prepare and approve, and the bookkeeper may be outside the firm (Architecture §5.1) |
| R-29, R-30 | **Refund target and legal clock:** a cancelled order's refund target is 7 calendar days, shown as "our target, not a legal deadline" (R-29). The payment-complaint clock (at least 60 days to complain; resolved within 30 working days; compensation within 5 working days) is shown on a double-charge refund, a claim to a payment provider and a chargeback response (R-30). Neither decides a cause, an exposure or an exception | No general legal refund deadline was found; Art. 38 of Law 19/2023/QH15 is narrower [S42]. Circular 15/2024/TT-NHNN, Art. 6 [S20] |
| R-31 | **Hard case (model routing):** two identifiers that disagree, an assumed card rail, a projected date, or more than VND 1,000,000 at stake. Not built: every case starts on `claude-haiku-5-5`, and only R-32 sends a case to `claude-opus-5-5` | Hard cases are where a wrong reading costs most; 49 of 367 exceptions (13.4%) are hard (RN10) |
| R-34 | **Checker on agent output:** rejects a typed figure, a record not given or another merchant's, money not yet due called a loss, an action not allowed for the cause, or buyer data. On rejection the rule engine's finding stands and a rule-based draft labelled "rules only" replaces the agent's text | Case Part C: handling wrong or harmful outputs |
| R-40 | **Open exposure:** owed to the merchant and held for customers, never netted; each split into contractual, projected, assumed card rail, conflicting evidence and reporting convention. The refund owed is what the customer paid; the net never reduces it | Netting hides customer money behind merchant money (Architecture §6) |
| R-42 | **VPBank terms and ranking:** each figure with source, date and status `PUBLISHED` or `ASSUMPTION`, excluding VAT; a range gives a low and a high result; a figure takes the weakest status of its inputs; options ranked only on contract or `PUBLISHED` figures | Case §6.3; Architecture §7.3 |
| R-43 | **Buyer personal data:** names, phone numbers, addresses and free-text fields are not loaded, so they are in no prompt, log or screen; nothing is held to unmask | Case §6.4 |
| R-44 | **Consent:** two purposes, bank advice (`BANK_ADVISORY`) and financing pre-check (`FINANCING_PRECHECK`), granted by the owner; each grant and withdrawal stores the user, the time and the version of the text shown | Case §6.4; Architecture §5.4 |

### E.4 Business-case inputs

The inputs of section 7.4; the model, with every formula and check, is `docs/business/financial-model.md` and `financial-model.xlsx`.

| Input (Assumption A-14 unless marked) | Low | Base | High |
|---|---:|---:|---:|
| Target base, merchants: 2.5%, 10% and 25% of VPBank's about 200,000 SME customers [S26] | 5,000 | 20,000 | 50,000 |
| Share of reconciliation time saved | 50% | 70% | 80% |
| Merchant's yearly revenue, VND bn | 0.6 | 1.2 | 2.4 |
| Revenue recovered | 0.05% | 0.15% | 0.30% |
| Collections moved to VPBank QR | 10% | 20% | 30% |
| Merchants consenting to bank advice (a placeholder, not measured) | 100% | 100% | 100% |
| Days moved collections stay in the account | 30.4 | 22.8 | 15.2 |
| CapEx, VND bn | 3.0 | 3.0 | 3.5 |
| OpEx per year, VND bn | 2.4 | 3.0 | 4.0 |
| Variable cost per active merchant per year, VND | 250,000 | 200,000 | 253,000 |

In all three cases the VPBank QR fee is 0.3% (published, excluding VAT [S27]), of which VPBank keeps 50%, with a 3% margin on balances. The variable cost is model use plus onboarding and support (VND 54,000 and 146,000 in the base). The base saves 70% of 6 hours a week: matching falls from 3.5 hours to 0.4, finding causes from 1.5 to 0.6, actions from 0.6 to 0.4, and follow-up stays at 0.4 (Assumption A-14, unsourced; the pilot checks it).

## Appendix F. Use cases and worked examples

### F.1 Key use cases and acceptance criteria

Each is run on the data package with the cut-off of 2 December 2026 (B-01); the ids are those of `docs/requirements/use-cases.md`.

| Use case | Given | Then (acceptance criterion), with the arithmetic |
|---|---|---|
| UC-07 No action, wait (BR-33) | ORD-02186, MCH-018: COD order placed Saturday 21 November 2026, delivered 22 November | Clock from Monday 23 November + 7 business days = 2 December; grace to 3 December, after the cut-off. Chưa đến hạn: 134,000 − 13,010 = VND 120,990 not yet due; look again on 4 December 2026; no proposal |
| UC-02, UC-04 Loss (BR-14) | ORD-00047, MCH-018: COD collected by the carrier, placed on the 2 September holiday | Clock from 3 September + 7 business days = 14 September; 79 days past it at the cut-off. Thiếu hụt: a claim to the carrier for 436,000 − 17,540 = VND 418,460; one approver |
| UC-05 Customer money (BR-18, BR-25) | ORD-00373, MCH-011: two captures of VND 931,000 for one order | Charged 2 × 931,000 = 1,862,000; owed back 931,000. Thu thừa, first in the work list: a refund of VND 931,000 and the book entry; two different named approvers |
| UC-02 Books wrong, money right (BR-14) | ORD-02095, MCH-030: VND 1,678,000; books at 110 bps, contract at 150 bps | 1,678,000 × (150 − 110) bps = VND 6,712. Sai lệch sổ sách: a book correction of VND 6,712, two approvers; no claim |
| UC-03 Conflicting evidence (BR-36) | ORD-01482 and ORD-01483, MCH-031: one payment of VND 1,918,000; two identifiers disagree; both orders worth VND 1,918,000 | Nothing proposed until a named person decides; VND 1,918,000 held provisionally on ORD-01482 (R-08) |
| UC-04 to UC-06, UC-08 Approve, return, export (BR-24 to BR-26) | Any proposal on screen 5 | A return needs a reason and sends the proposal back to drafting; a resubmission carries no approval over; export only with the approvals of R-27; every step audited; bank staff and the agent cannot approve |
| UC-09 Channel advice (BR-19 to BR-22, BR-31) | MCH-018 and MCH-011 on screen 10 | The verdicts in the table below, each with its rule; beside each, the VPBank block, every figure Published (dated, sourced) or Assumption |
| UC-10 Consent and the bank view (BR-27) | Any merchant's owner, then bank staff | Only the owner grants or withdraws each purpose; without consent the bank's request gets no data; each change recorded |
| UC-12, UC-13 Revenue and follow-up (BR-48, BR-49) | Any merchant | Revenue per channel and in total from the money received, credits apart; each case open until its closing condition, with days open |

**Channel verdicts of the two demonstration merchants** (dataset observations; VPBank fee published [S27]; thresholds in Appendix E.2):

| Merchant, channel | Verdict (rule) | Closest VPBank service | Why |
|---|---|---|---|
| MCH-018, own website | Change provider: COD to prepaid (`CHANGE_PROVIDER_COD_TO_PREPAID`) | MerchantQR with a QR per order, 0.3%; EcomPay at checkout | COD via JNT: 7.85%, a median 9 days, 1 of 6 unpaid past grace; MoMo: 1.23%, within 3 days. VPBank's QR wins only if the order reference comes back with the credit, which VPBank does not publish (A-02) |
| MCH-018, store | Keep (`KEEP_NO_SUPPORTED_ALTERNATIVE`) | POS, SmartPOS or SoftPOS | 0.77%, all 14 paid on time; no rule finds a better option |
| MCH-018, whole merchant | Add a separate business account (`ADD_SEPARATE_BUSINESS_ACCOUNT`) | None shown for merchant-level advice | Owner top-ups or unexplained credits mix business and personal money (#1) |
| MCH-011, own website | Change provider: COD to prepaid (`CHANGE_PROVIDER_COD_TO_PREPAID`) | MerchantQR with a QR per order, 0.3%; EcomPay at checkout | 1 of its 5 COD orders unpaid past grace; carriers 2.44% to 3.07%, paid in 11 days; e-wallets 1.20% to 1.50% |
| MCH-011, Shopee and TikTok Shop | Keep (Shopee `KEEP_NO_SUPPORTED_ALTERNATIVE`; TikTok Shop `KEEP_SOUND`) | None replaces marketplace escrow | TikTok Shop's 11.91% is the price of selling there, not of collecting; all 20 orders were paid on time |

### F.2 Worked examples

Dataset observations: records, amounts and dates from the data package, with the findings `mra assess` gives. Examples 1 to 4 are the four demonstration situations (BR-30) and example 5 the edge case; the channel view of BR-31 is the verdicts table of F.1.

**Cash in scope: a shortage at MCH-001 on 19 October 2026.** Expected cash VND 52,000, counted VND 42,000: a shortage of VND 10,000, which belongs to the merchant and the day, not to an order. To report it per order, it sits on the day's cash order, ORD-01335, labelled `REPORTING_CONVENTION` (the second exception to B-20); it says nothing about what caused the shortage.

**Example 1. Money at risk: ORD-00047, merchant MCH-018**

| Item | Value |
|---|---|
| Records | Order ORD-00047, cash on delivery, placed on 2 September 2026 and delivered on 3 September. Shipment SHP-000003, carrier JNT, remittance status `pending`, expected remittance 14 September 2026 |
| Amounts | Collected by the carrier VND 436,000; carrier fee VND 17,540; contractual net 436,000 − 17,540 = VND 418,460 |
| Expected date | 2 September is a holiday of the sandbox calendar, so the base day is Thursday 3 September; seven business days later is Monday 14 September 2026. Grace ends on 15 September |
| At the cut-off of 2 December 2026 | The money is 79 calendar days past its expected date |
| Finding | `COD_NOT_REMITTED`; open exposure VND 418,460 |
| Proposed action | A claim to the carrier for VND 418,460, the net after the carrier fee. One approver, because nothing in the books changes |

**Example 2. Customer money: ORD-00373, merchant MCH-011**

| Item | Value |
|---|---|
| Records | Payments PAY-000368 and PAY-000369, two successful `VNPAY` captures of VND 931,000 three minutes apart on 14 September 2026. Settlement STL-00203, paid on 15 September. Bank line BNK-000512, a credit of VND 1,845,614. No refund |
| Amounts | The customer payable is VND 931,000; the customer was charged VND 1,862,000. The fee is VND 8,193 on each capture (88 bps), VND 16,386 in all; the merchant received VND 1,845,614 |
| Exposure | Contractual net of one sale 931,000 − 8,193 = VND 922,807; open exposure 922,807 − 1,845,614 = −VND 922,807: the merchant holds that much too much |
| Owed to the customer | 1,862,000 − 931,000 = VND 931,000. The refund is the amount the customer paid, not the net held |
| Finding | `DUPLICATE_CAPTURE`, an excess; action amount VND 931,000 |
| Proposed action | A refund of VND 931,000 to the customer, first in the work list, and its book entry; two different approvers, because the books change; the payment-complaint clock shown (R-30). The fee of VND 8,193 on the second capture stays with the merchant unless the provider returns it |

**Example 3. No loss, no chase: ORD-02186, merchant MCH-018**

| Item | Value |
|---|---|
| Records | Order ORD-02186, cash on delivery, placed on Saturday 21 November 2026 and delivered on 22 November. Shipment SHP-000136, carrier GHTK, remittance status `pending`, expected remittance 2 December 2026 |
| Amounts | Collected by the carrier VND 134,000; carrier fee VND 13,010; contractual net 134,000 − 13,010 = VND 120,990 |
| Expected date | Placed on a Saturday, so the base day is Monday 23 November; seven business days later is Wednesday 2 December 2026. Grace ends on 3 December, after the cut-off |
| Finding | `IN_TRANSIT`; open exposure VND 0; VND 120,990 is not yet due |
| Proposed action | None: no claim, no approval. Look again on 4 December 2026, the day after grace ends. Only the date rule separates this order from example 1 |

**Example 4. Books wrong, money right: ORD-02095, merchant MCH-030**

| Item | Value |
|---|---|
| Records | Contract CTR-0343 (MoMo, 150 bps from 15 October 2026), settlement STL-01588, bank line BNK-001518 (a credit of VND 1,652,830 on 18 November 2026), journal JNL-02095. MCH-030 is a household business |
| Fees | On the transaction of VND 1,678,000: under the contract 1.5% = VND 25,170; in the books 1.1% = VND 18,458, the rate the contract replaced |
| Money and books | Received 1,678,000 − 25,170 = VND 1,652,830, equal to the entitlement; the books differ by 25,170 − 18,458 = VND 6,712 |
| Finding | `STALE_FEE_SCHEDULE`, a bookkeeping issue; open exposure VND 0 |
| Proposed action | A book correction: raise the payment-fee expense and lower the receivable by VND 6,712. Two different approvers, because the books change. No claim to the provider. It separates a gap in the money from a gap in the books, and tests the approval of a household business |

**Example 5. Two identifiers disagree: ORD-01482 and ORD-01483, merchant MCH-031**

| Item | Value |
|---|---|
| Records | Payment PAY-001484, one `MOMO` payment of VND 1,918,000. The merchant's system links it to ORD-01482. The gateway's order reference and the payout line name ORD-01483. Both orders are delivered and worth VND 1,918,000, so the amount does not say which customer still owes |
| Finding | `ORDER_MAPPING_ERROR`: one finding spanning both orders, labelled `CONFLICTING_EVIDENCE`. The exposure of VND 1,918,000 sits provisionally on ORD-01482, the order the merchant's system links, and ORD-01483 shows VND 0 |
| What happens | Nothing is proposed for either customer until a person answers (`AWAITING_DETERMINATION`). Screen 4 shows the two orders side by side and the agent's two readings with their evidence. The owner's or bookkeeper's answer creates a link correction and a book correction, which need two approvers (R-08) |

## Appendix G. Glossary

### G.1 Terms and acronyms

| Term or acronym | Meaning |
|---|---|
| Bookkeeper | The primary user: the person who does the books, whether the owner, an in-house accountant or an outside accounting service (người làm sổ sách). The diagrams' "reconciliation accountant" |
| Target customer | Multi-channel household businesses and micro enterprises selling on two to four channels (hộ kinh doanh và doanh nghiệp siêu nhỏ bán hàng đa kênh) |
| Micro, small and medium enterprise | For trade and services, under Decree 80/2021/NĐ-CP, Art. 5 [N01]: micro, no more than 10 insured employees and revenue of no more than VND 10bn or capital of no more than VND 3bn; small, no more than 50 and VND 100bn or VND 50bn; medium, no more than 100 and VND 300bn or VND 100bn |
| Payout | The money a payment provider, marketplace or carrier sends to the merchant's bank account for a batch of orders |
| Payout window | The time the contract gives the provider to pay (its SLA, in business days) plus one business day of grace. Money inside the window is not late |
| Grace | One business day added after the expected payout date before an order is overdue (ân hạn) |
| Cut-off | The end of 2 December 2026, the reference date of the data package. Distinct from the cut-off hour (`cutoff_hour`) of a contract |
| Contractual net | What the merchant should receive for an order under its contract, after fees and deductions (tiền được nhận) |
| Seller basis | The list price minus the merchant's own discount; commission is charged on it (cơ sở người bán) |
| Gross receivable | Seller basis + platform subsidy + customer shipping: the base of the effective fee |
| Rail | The route a payment takes, each with its own fee. For cards the rails are domestic and international |
| Untied credit | A customer's transfer on the bank statement not yet tied to an order (Ghi có chưa gắn đơn); REVIA suggests the orders that may fit, and a person confirms one |
| Exposure | The money at stake on an order: owed to the merchant when it is short, held by the merchant when it has received too much |
| Matched | An order with no difference (khớp) |
| Not yet due | The case's "delay": money still inside its payout window, or a COD order not yet delivered, which has no payout date yet. No action; the order is listed with the date to look again (Chưa đến hạn). The data's code is `IN_TRANSIT` |
| Exception | An order with a difference that needs an action (ngoại lệ), of one of three kinds |
| Loss | An exception where the merchant is short or money is at risk (Thiếu hụt) |
| Excess | An exception where the merchant holds money that is not its own, usually a customer's (Thu thừa) |
| Bookkeeping issue | An exception where the money is right and the books are wrong (Sai lệch sổ sách) |
| Root-cause catalogue | The organisers' list of 22 codes (`reference/root_causes.csv`): 21 causes and `NONE` |
| Projection | The payout date and net of a payment the provider holds, computed on the same clock as if there were no hold, with no extra days; labelled as such (R-06) |
| Reporting convention | The data package's rule that places a cash day's shortage on one order of that day |
| Action amount | The value put to approval: the exposure for a claim, the amount returned for a refund, the correction for a book entry. Within one finding the largest component counts; across findings the amounts are added (R-27) |
| Work list | The order in which exceptions are handled, customer money first (R-26) |
| Match rate, effective fee, on-time rate | The measures of R-37 to R-39 (Appendix E.1) |
| Rule engine | Code, without AI, that computes every amount, date, match, candidate cause and exposure |
| Agent | The AI that investigates each exception with read-only tools and drafts the explanation and the action; it decides nothing |
| Checker | Code that rejects unsafe agent output before a user sees it (R-34) |
| Rules-only mode | The product running without a model, labelled as such |
| Determination | A named person's record of which reading of conflicting evidence holds |
| Consent | The merchant owner's recorded permission for one stated purpose of sharing (R-44) |
| Verified revenue statement | Sales credits verified against payouts for a period, receivables not yet due and open differences, prepared for a financing conversation behind consent. Not built in the MVP |
| VPBank alternative | The closest VPBank service shown beside a recommendation that names or keeps a non-VPBank service (Case §6.3) |
| Business process (BP-01 to BP-04) | The four To-Be processes: reconciliation and exception handling; channel analysis and recommendations; merchant consent; bank access to a merchant's insights |
| Market fact, dataset observation, inference, assumption | The four labels of "How statements are labelled" at the start of the document |
| BPS | Basis points: 100 BPS are 1% |
| BRD | Business Requirements Document |
| CapEx | Capital expenditure: the one-off cost of building the product |
| CASA | Current account and savings account: the bank's low-cost deposit balances |
| COD | Cash on delivery |
| FTE | Full-time equivalent: the working time of one full-time person |
| MVP | Minimum viable product |
| NPV | Net present value, here at the case's 12% yearly discount rate |
| OpEx | Operating expenditure: the yearly cost of running the product |
| POS | Point of sale: the in-store channel |
| ROI | Return on investment: (income less cost) ÷ cost |
| SLA | Service level agreement: the payout time a contract gives, in business days |
| SME | Small and medium-sized enterprise |
| VAT | Value-added tax |
| VND | Vietnamese dong; all money in this document is whole VND |
| WEB | The merchant's own website, as a sales channel |

### G.2 Codes

| Code | Stands for | Where defined |
|---|---|---|
| #1 to #5, PB | Pain of the merchant (#1 to #5) and of the bank (PB) | Section 1.5 |
| UN | User need | Section 2.2 |
| BP- | Business process of the To-Be | Section 3.2; Appendix D.2 |
| BR- | Business requirement | Section 4 |
| UC- | Use case | `docs/requirements/use-cases.md` |
| B- | Binding rule, given by the case or the contract file | Section 5.1 |
| R- | Rule or parameter chosen by the team | Section 5.2; Appendix E |
| A- | Assumption | Section 6.3 |
| S, N | Market source | Appendix H |
| RN | Research note of the team: RN08 the dataset study, RN10 AI running cost | `docs/research/08-dataset-study.md`, `10-model-cost.md` |
| Case §n | Section n of the organisers' case; "Case Appendix A, B, C" are the case's appendices | The case |
| ORD-, MCH- | Order and merchant identifiers of the data package | The data package |

## Appendix H. Sources

### H.1 Market sources cited

S codes come from the team's market research of 10 December 2026 (`docs/research/09-market-research-sources.csv`) and N01 to N39 from that of 15 December 2026 (`docs/research/11-market-sme-multichannel-sources.csv`), where each row also records the access date and what the source supports. N40 to N68 were read on 21 December 2026; S50, N25 and N33 were opened again on 22 December 2026 to confirm the figures section 1.1 takes from them. Each web address leads to the page read; the titles of the S sources and of N01 to N39 are in those lists.

| Id | Publisher | Date | Web address |
|---|---|---|---|
| S15 | Thời báo Tài chính Việt Nam | 10 Mar 2026 | https://thoibaotaichinhvietnam.vn/nghi-dinh-682026nd-cp-buoc-chuyen-quan-trong-trong-quan-ly-thue-ho-kinh-doanh-193417.html |
| S20 | State Bank of Vietnam (consolidated text) | 30 Jun 2026 | https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/75-vbhn-nhnn.signed.pdf |
| S26 | VPBank | Mar 2026 | https://www.vpbank.com.vn/-/media/vpbank-latest/5nha-dau-tu/bao-cao-thuong-nien/2025/annual-report-2025.pdf |
| S27 | VPBank | 24 Jul 2026 | https://www.vpbank.com.vn/-/media/tin-tuc/2026/BIEU-PHI-CAC-DICH-VU-THANH-TOAN-CHAP-NHAN-THE.pdf |
| S31 | IT Brief Australia | 12 May 2025 | https://itbrief.com.au/story/australian-smes-lose-time-to-payment-inefficiencies-survey-finds |
| S41 | Hà Tĩnh provincial portal | 11 Nov 2025 | https://hatinh.gov.vn/vi/bai-viet/tang-luong-toi-thieu-vung-tu-112026 |
| S42 | Caselaw.vn (law text) | 20 Jun 2023 (law date) | https://caselaw.vn/van-ban-phap-luat/411464-luat-bao-ve-quyen-loi-nguoi-tieu-dung-so-19-2023-qh15-ngay-20-06-2023-cua-quoc-hoi |
| S50 | tapchitoaan.vn | 9 Mar 2026 | https://tapchitoaan.vn/index.php/vpbank-hop-tac-cuc-thue-ho-tro-54-trieu-ho-kinh-doanh-bang-giai-phap-so-%E2%80%9Call-in-one%E2%80%9D15124.html |
| S55 | VietnamNet (YouNet ECI) | 12 Feb 2026 | https://vietnamnet.vn/en/online-shopping-rises-26-but-easy-growth-is-over-2490039.html |
| S57 | VnEconomy | 24 Nov 2025 (print issue) | https://vneconomy.vn/tu-chuyen-khoan-ca-nhan-den-thanh-toan-thuong-mai-chuan-quoc-gia.htm |
| S59 | Stockbiz | 10 Jan 2026 | https://stockbiz.vn/tin-tuc/thue-chuyen-tu-quan-ly-thu-sang-ho-tro-tuan-thu-trong-nam-2026/37724312 |
| S63 | SePay (vendor) | undated | https://sepay.vn/en/tai-khoan-ao-theo-don-hang.html |
| N01 | Caselaw.vn (law text) | 26 Aug 2021 | https://caselaw.vn/van-ban-phap-luat/408197-nghi-dinh-so-80-2021-nd-cp-ngay-26-08-2021-cua-chinh-phu-huong-dan-luat-ho-tro-doanh-nghiep-nho-va-vua |
| N02 | Statistics Office | 6 Oct 2026 | https://www.nso.gov.vn/wp-content/uploads/2026/10/Sach-trang-doanh-nghiep-Viet-Nam-nam-2026.pdf |
| N03 | VECOM | 27 May 2026 | https://vecom.vn/bao-cao-chi-so-thuong-mai-dien-tu-viet-nam-2026 |
| N04 | Sapo (vendor) | 30 Jan 2026 | https://www.sapo.vn/blog/buc-tranh-kinh-doanh-2025 |
| N10 | Shopee | 22 Mar 2026 | https://shopee.vn/blog/so-du-tai-khoan-shopee-la-gi/ |
| N11 | Sapo (vendor) | 1 Apr 2025 (last updated) | https://www.sapo.vn/cap-nhat-tinh-nang/doi-soat-don-chua-thanh-toan |
| N18 | Hà Tĩnh provincial portal | 28 May 2026 | https://hatinh.gov.vn/vi/bai-viet/tu-17-doanh-nghiep-sieu-nho-duoc-bo-tri-nguoi-than-lam-ke-toan |
| N22 | Tạp chí Kinh tế - Tài chính | 5 Dec 2026 | https://thuehaiquan.tapchikinhtetaichinh.vn/xac-thuc-100-nguoi-ban-de-doi-chieu-dung-doanh-thu-tren-san-174524.html |
| N23 | Báo Pháp luật Việt Nam | 3 Dec 2026 | https://doanhnhan.baophapluat.vn/thu-thue-thuong-mai-dien-tu-dat-241-000-ty-dong-siet-doanh-thu-da-kenh-va-ngan-khau-tru-trung.html |
| N24 | A2X (vendor) | undated | https://www.a2xaccounting.com/ |
| N25 | Thị trường Tài chính Tiền tệ | 10 Dec 2026 | https://thitruongtaichinhtiente.vn/mb-mang-giai-phap-tai-chinh-chuyen-biet-den-cong-dong-nha-ban-hang-online-87663.html |
| N26 | Tạp chí Công Thương | 21 Apr 2026 | https://tapchicongthuong.vn/seabank-ra-mat-seapayment-nen-tang-quan-ly-thanh-toan-giup-chu-shop-kiem-soat-dong-tien-511860.htm |
| N27 | Vietnam Banks Association | 27 Feb 2026 | https://vnba.org.vn/vi/ocb-ra-mat-giai-phap-thanh-toan-cho-ho-kinh-doanh-va-doanh-nghiep-21006.htm |
| N30 | VPBank | 2 Jul 2026 | https://www.vpbank.com.vn/tin-tuc/tin-vpbank/2026/shop-thinh-vuong-pro-phien-ban-nang-cap-toan-dien-giup-toi-uu-moi-nhu-cau-quan-ly-van-hanh-cua-ho-kinh-doanh-tren-mot-nen-tang |
| N33 | Báo Pháp luật Việt Nam | 28 Oct 2026 | https://doanhnhan.baophapluat.vn/thuong-mai-dien-tu-viet-nam-dat-442-000-ty-dong-sau-9-thang-cuoc-dua-dang-chuyen-sang-hang-gia-tri-cao.html |
| N39 | VietnamNet | 21 Apr 2026 | https://vietnamnet.vn/en/tax-compliance-costs-put-vietnam-s-small-businesses-under-pressure-2508410.html |
| N40 | VietnamFinance | 4 Sep 2018 | https://vietnamfinance.vn/600-shop-nguy-co-mat-trang-55-ty-cho-cong-ty-giao-hang-gnn-dich-vu-ship-cod-tiem-an-nhieu-rui-ro-d24289.html |
| N41 | Báo Pháp luật Việt Nam | 29 Nov 2026 | https://doanhnhan.baophapluat.vn/ho-kinh-doanh-ra-soat-doanh-thu-cuoi-nam-2026-hoan-tat-thong-bao-truoc-ngay-31-1-2027.html |
| N42 | Báo Pháp luật Việt Nam | 27 Nov 2026 | https://baophapluat.vn/ho-kinh-doanh-dat-doanh-thu-tu-1-ty-dong-tro-xuong-duoc-hoan-bu-tru-thue-nop-qua-san-ngay-tren-mau-01-tkn-cnkd.html |
| N43 | VTV | 1 Dec 2026 | https://vtv.vn/tai-khoan-ca-nhan-nhan-tien-kinh-doanh-dau-la-lan-ranh-tron-thue-100261130233513597.htm |
| N44 | Thương hiệu & Công luận | 16 May 2026 | https://thuonghieucongluan.com.vn/shopee-va-tiktok-shop-dong-loat-tang-phi-nguoi-ban-chiu-ap-luc-lon-hon-a318526.html |
| N45 | TikTok Shop (seller guide) | 1 Jul 2026 (last updated) | https://seller-vn.tiktok.com/university/essay?knowledge_id=8831988245645057&lang=en |
| N46 | GHTK (carrier) | 14 Oct 2025 | https://ghtk.vn/blog/ship-cod-bao-lau-nhan-duoc-tien/ |
| N47 | Dân trí | 8 Nov 2026 | https://dantri.com.vn/kinh-doanh/phi-san-vuot-34-gia-tri-don-hang-cach-nao-giam-ganh-nang-cho-nguoi-ban-20261108185103976.htm |
| N48 | Tạp chí Kinh tế - Tài chính | 26 Jun 2026 | https://nghiencuu.tapchikinhtetaichinh.vn/ung-dung-cong-nghe-so-trong-to-chuc-cong-tac-ke-toan-va-khai-bao-thue-tai-doanh-nghiep-160150.html |
| N49 | freehire.me (job advertisement) | 19 Nov 2026 | https://freehire.me/jobs/ke-toan-doi-soat-san-halocom-n2sbfm5y |
| N50 | Thời báo Tài chính Việt Nam | 25 Jun 2026 | https://thoibaotaichinhvietnam.vn/thue-tinh-dak-lak-day-manh-thanh-toan-khong-dung-tien-mat-trong-ho-kinh-doanh-199628.html |
| N51 | VietTimes | 28 May 2026 | https://viettimes.vn/uy-ban-canh-tranh-quoc-gia-yeu-cau-shopee-khong-ap-dung-cac-loai-phi-moi-post200946.html |
| N52 | VAR eCOM (service) | 23 Sep 2026 | https://varecom.vn/bang-phi-shopee-2026/ |
| N53 | MISA eShop (vendor) | 18 Nov 2026 | https://www.misaeshop.vn/5519/phan-mem-quan-ly-don-hang-online-tot-nhat-hien-nay/ |
| N54 | Sapo (vendor help) | undated | https://help.sapo.vn/doi-soat-thue-san-tmdt-shopee-tiktokshop-tren-sapo-omniai |
| N55 | VOV | 29 Jun 2026 | https://vov.vn/phap-luat/dung-app-tao-thong-bao-chuyen-tien-gia-de-lua-nhieu-chu-cua-hang-post1310631.vov |
| N56 | Báo Pháp luật Việt Nam | 9 Dec 2026 | https://doanhnhan.baophapluat.vn/xu-ly-hoa-don-dieu-chinh-va-bu-tru-thue-khi-khach-hoan-tra-mot-phan-don-hang-thuong-mai-dien-tu.html |
| N57 | Doanh nghiệp Hội nhập | 21 Oct 2025 | https://doanhnghiephoinhap.vn/gia-tang-khieu-nai-trong-thuong-mai-dien-tu-hoan-tien-va-khoa-tai-khoan-chiem-ty-le-cao-nhat-119115.html |
| N58 | VnEconomy | 27 Oct 2025 | https://vneconomy.vn/hoan-thien-mat-xich-phan-luong-giao-dich-trong-thanh-toan-so.htm |
| N59 | Đình Đại (vendor) | undated | https://dinhdai.tech/nen-tang |
| N60 | VnExpress | 26 Sep 2025 | https://vnexpress.net/nen-tang-kiotviet-co-them-phan-mem-ke-toan-mien-phi-4944022.html |
| N61 | Nhanh.vn (vendor) | 23 Jun 2026 | https://nhanh.vn/cach-doi-soat-doanh-thu-shop-thoi-trang-tren-san-tmdt-n175240.html |
| N62 | Nhanh.vn (vendor) | undated | https://pos.manual.nhanh.vn/pos/don-hang/doi-soat/don-gui-qua-nhanh |
| N63 | BigSeller (vendor) | 5 Jan 2026 (last updated) | https://help.bigseller.com/vi/detailPage/intro-to-shopee-and-tiktok-shop-platform-reconciliation.3793 |
| N64 | Tạp chí Kinh tế - Tài chính | 19 May 2026 | https://tapchikinhtetaichinh.vn/nha-ban-hang-xoay-truc-truoc-lan-song-tang-phi-tren-san-online-156513.html |
| N65 | Thời báo Tài chính Việt Nam | 21 Dec 2026 | https://thoibaotaichinhvietnam.vn/chinh-sach-thue-moi-giam-ganh-nang-tiep-suc-ho-kinh-doanh-lon-manh-208714-208714.html |
| N66 | Thời báo Ngân hàng | 17 Mar 2026 | https://thoibaonganhang.vn/minh-bach-thue-chia-khoa-giup-ho-kinh-doanh-mo-cua-tin-dung-ngan-hang-178995.html |
| N67 | Dân trí | 28 Oct 2025 | https://dantri.com.vn/kinh-doanh/tiktok-shop-lien-tuc-tang-phi-nguoi-ban-than-tho-lao-dao-20251027233952581.htm |
| N68 | VAR eCOM (service) | 29 Jul 2026 | https://varecom.vn/ke-toan-ho-kinh-doanh-tmdt/ |

### H.2 Organisers' material and team documents

| Name | Document |
|---|---|
| Case | Official Round 2 case study, Topic 2: AI Merchant Revenue Assurance Agent (11 pages). Binding sources, in order: the published clarifications log, the case, the data package (Case §9) |
| Data package | The organisers' synthetic dataset: 40 merchants, 2,400 orders, contracts, root-cause catalogue, practice set of 50 orders, VPBank merchant-services snapshot |
| Team documents | `docs/proposal/architecture.md`, the design of the MVP ("Architecture"); `docs/generated/figures.md`, `rules.md` and `agent-eval.md`, every dataset figure, every parameter and the agent's measured results, produced by the product; research notes `docs/research/08-dataset-study.md` (RN08) and `10-model-cost.md` (RN10); the business case, `docs/business/financial-model.md` and `.xlsx` |
| Requirements | `docs/requirements/use-cases.md`, use cases and user stories with acceptance criteria (deliverable 4); `docs/requirements/rtm.md`, from each case requirement to features, screens, tests and owners |
| Diagrams | `docs/diagrams/`: the Business Flow Diagram (deliverable 3), `REVIA-BPMN-as-is.pdf` and `REVIA-BPMN-to-be.pdf`, shown in Appendix D; `REVIA-business-flow-as-is.pdf` and `-to-be.pdf`, the same journey from the AI's role |
