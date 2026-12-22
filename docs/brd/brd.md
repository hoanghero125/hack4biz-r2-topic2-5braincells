# REVIA: AI Merchant Revenue Assurance Agent. Business Requirements Document (BRD), Hack4Biz Round 2, Topic 2

## Document control

| Item | Detail |
|---|---|
| Version | 1.10 |
| Date | 22 December 2026 |
| Status | Final for submission, version 1.10, 22 December 2026 |
| Version history | 1.10: a card dispute shows an estimated day to send its documents, not the payment-complaint clock (R-30, two sources added); the offer to merchants, an example of the agent's work and household figures added; no dataset figure changed. 1.9: sources, wording, definitions and stated limits corrected; no dataset figure changed. 1.8: restructured to the business analyst's outline; demonstration situations moved to Appendix F; no figure changed. 1.7: pains and market context in the body; screens and case follow-up as built. 1.5: the single BRD for submission. Earlier: the repository's history |
| Figures | From the rule engine on the data package (`docs/generated/figures.md`, `agent-eval.md`), frozen 18 December 2026 |
| Case sponsor | VPBank |
| Product name | REVIA, short for Revenue Intelligence Assistant |

**Labels.** A **market fact** has a source code, such as [S26], dated in Appendix H; a **dataset observation** comes from the organisers' synthetic data and is never a market rate (Case §4); an **inference** is a conclusion no source states; an **assumption** has an A- id. Money is in VND. **Terms.** The **bookkeeper** is the primary user; the **rule engine** is code, without AI, that computes every figure; the **agent** is the AI that investigates and explains. An order is **matched**, **not yet due** (the case's "delay") or an **exception**. Glossary: Appendix G; "Case §n": a section of the case; Appendix A maps the case to this document.

## 0. Executive summary

**Situation.** Multi-channel household businesses and micro enterprises in Vietnam sell on marketplaces, their own website, food-delivery apps and in store, and are paid through carriers, wallets, gateways, marketplace escrow, transfers and cash. Each holder of the money deducts its fees and pays on its own schedule. Since 2026, households declare actual revenue.

**Complication.** The money reaching the bank account is net, late, mixed with non-sales credits and often without an order reference. The bookkeeper sees that totals differ but cannot tell which orders are affected, whether money is late or lost, whom to claim from, or whether only the books are wrong. Current tools reconcile one platform, carrier or account and stop at flagging the difference. VPBank sees the money, not the orders and fees behind it.

**Resolution.** REVIA works out what each order should pay and when under the contract in force, finds each difference and its cause, sizes what is at stake, and drafts a proportionate action, a claim, a refund, a book correction or waiting, for named people to approve; it then follows each case until money and books agree. Rules compute every amount; the AI agent investigates and explains; REVIA never executes, books or sends anything. Unlike current tools, it covers the whole chain from contract line to closed case, across every holder of the money. The merchant recovers money, repays customers once and traces its revenue; VPBank gains a reason for merchants to keep their account and collections with it and, with consent, verified revenue. The MVP runs end to end on the organisers' 40 merchants and 2,400 orders, with integrations simulated.

## 1. Market context, target segment and problem statement

### 1.1 Market context

Desk research of 10 to 22 December 2026; further facts and counter-evidence: Appendix B. A survey figure describes its respondents only.

#### 1.1.1 Multi-channel commerce and payment landscape in Vietnam

E-commerce reached USD 38.5bn in 2025, up 21% [N03]; the four large marketplaces sold about VND 442tn in the first nine months of 2026, up 44.47% [N33]. Of enterprises VECOM surveyed, 52% sell on social networks, 46% on their own website and 25% on marketplaces, so many use several channels (**inference**); they take transfers (91%) and cash (85%) more than e-wallets (27%), and 77% of online consumers use cash on delivery [N03]. Someone else holds the money between sale and bank: TikTok Shop settles 1 to 15 days after delivery [N45]; GHTK remits COD three times a week to monthly [N46]; a personal VietQR transfer carries no order reference [N58].

#### 1.1.2 Revenue reconciliation challenges

Data is spread over systems: 61.2% of 150 northern SMEs find theirs hard to integrate [N48]. Each holder pays on its own cycle and nets deductions first; Shopee (card payments), TikTok Shop and Lazada announced transaction fees of 6% from 1, 9 and 26 May 2026 [N44, N06, N08], a further new Shopee fee was put off after the competition authority objected [N51], and a ministry draft puts reference fees at 25.5% to 34.3% of order value [N47]. The matching is done by hand or bought: a firm advertises for an accountant to match four marketplaces' payouts with bank statements [N49]; a service sells it to households [N68]. Control now has dates: households declare actual revenue since lump-sum tax ended on 1 January 2026 [N41], under Decree 68/2026 of 5 March [S15], and those of VND 1bn or less notify 2026 revenue by 31 January 2027, summing every channel [N41, N23].

#### 1.1.3 Relevance to VPBank

A statement line shows a credit, not the order or fee behind it, and money a carrier, wallet or platform holds is not on it (Case Appendix C). Banks want to lend to households but lack reliable data [N66]. VPBank reports about 200,000 SME customers, a 2026 pillar on its merchant ecosystem and a household package [S26], and a memorandum with the Tax Department to serve over 5.4 million household businesses [S50]; MB lends on sales revenue in transit [N25]. **Inference:** showing where every channel's money is gives the seller a reason to keep its account at the bank (section 7.3).

### 1.2 Target segment and selection rationale

#### 1.2.1 Target segment profile

| Dimension | Target segment |
|---|---|
| Business type | Household businesses and micro enterprises (at most 10 insured staff and VND 10bn revenue in trade [N01]); over 1 million households and individuals and over 104,000 enterprises trade online [N23]; 67.1% of 838,753 enterprises are micro [N02] |
| Sales channels | Two to four of: a marketplace, the own website, a food-delivery app, a store |
| Payment methods | Focus where a third party holds the money and nets fees: escrow, COD, e-wallets, gateways, food delivery; cash and transfers too, as the books close only with every channel |
| Operational characteristics | No finance team; books kept by the owner, relatives or a service [N18]; VND 0.6bn to 2.4bn revenue a year in the business case |
| Current reconciliation practices | Spreadsheets each period; bank alerts and cash checked daily (section 3.1) |
| Key challenges | PP01 to PP05 (section 1.3) |

#### 1.2.2 Segment selection rationale

**Severity:** households declare actual revenue [S15], and the tax authority holds e-commerce data on over 1 million of them [N23]; micro enterprises have more orders, fees and holders (**inference**). **Limited resources:** most enterprises are micro and may outsource their books [N02, N18]; 74.11% of a vendor's 15,000 sellers are households (low confidence) [N04]. **Dataset fit:** 16 households (12 of them micro); the 24 companies are small or medium, so they test the flow, not the segment; among households 82 of 152 exceptions (54%) are errors in the books only, against 34% among companies (B.3), and the team's own situation, ORD-02095, is a household's. **VPBank's reach:** its SME base and household package [S26, S50]. **MVP feasibility:** one reconciliation serves both; the business case counts micro enterprises (section 7.4). **Rejected:** retailers with an accountant (most enterprises are micro [N02]); households only (more than 2.5 million earn under VND 1bn a year [N65], a thin paying base alone, and no source counts VPBank's household customers).

### 1.3 Key pain points and supporting evidence

**Inference:** data spread over systems is the common root cause. No user has been interviewed; "partially validated" means a source shows how a pain arises, "weakly validated" that no source measures it for sellers. No Vietnamese measure of the money lost was found; an unattributed press estimate puts this work at one to several hours a day for busy shops [N39]. Dataset evidence illustrates (Appendix B.3).

| ID | Pain point | Root cause | Market evidence | Dataset evidence | Business impact |
|---|---|---|---|---|---|
| PP01 | **Revenue must be declared per channel but cannot be rebuilt from net, mixed receipts, and gaps cost back tax and fines** | Money arrives net, mixed with owner top-ups | Đắk Lắk, 2025: 4,158 households charged over VND 34.17bn in back tax and fines; of these checks, 31 cases of e-payments above declared revenue came to VND 487M [N50]. Partially validated | VND 320,000,000 of owner top-ups beside VND 1,186,712,039 of sales credits | Wrong declaration; back tax and fines |
| PP02 | **Money sits with carriers, platforms and wallets for up to a month, and no single view shows what is overdue** | Each holder has its own cycle; late and not-yet-due money look alike | A carrier failed owing VND 5.5bn of COD to over 600 customers, mostly shops (2018) [N40]. Partially validated | ORD-00047 79 days late; 65 orders overdue, 220 not yet due | Cash stuck, or lost if the holder fails |
| PP03 | **A personal VietQR transfer carries no order data, so money cannot be tied to sales** | Personal transfers, lump or short payments, differing references | About 15 million VietQR transfers a day, of all kinds [S57]; unlike VietQRPay, a personal one shows no order data [N58]. Weakly validated | 25 transfers that arrived without an order code and stand unpaid in the books (REVIA ties all 25); 8 mis-linked pairs, VND 7,419,000 | Goods shipped unpaid, or a paying customer chased |
| PP04 | **Fees are deducted before payout and changed on three dates in May 2026, so deductions go unchecked** | Netted deductions; changing terms; books still balance | [N44, N06, N08, N51]; reference fees 25.5% to 34.3% of order value [N47]. Against: [N52]. Partially validated | 45 shortfalls averaging VND 25,000; 15 outdated book rates, no claim due | Overcharges unseen, or correct ones disputed |
| PP05 | **A cancellation or return spans four records, so refunds go wrong** | Refund, fees, books and chargeback in different systems | Refunds led consumers' e-commerce complaints to the competition authority, 31 of 144 in January to September 2025 [N57]; complaint clock [S20]. Weakly validated | 30 orders hold VND 17,436,254 of customers' money | Complaints; revenue over-declared |

**PB, the bank's pain:** the bank sees the money, not the orders, so it advises without evidence and has no verified revenue to lend on [N66]; from the case, not checked with VPBank.

### 1.4 Current solutions and market gaps

| Pain point | Current solutions | Gap | Desired state |
|---|---|---|---|
| PP01 | Sapo reconciles withheld tax [N54]; KiotViet free books [N60]; A2X splits payouts [N24] | From orders or tax; A2X works from payouts, but its page does not mention Shopee | Period revenue per channel from money received |
| PP02 | Sapo and MISA eShop flag delivered orders not yet paid [N11, N53]; Nhanh.vn its own COD [N62]; BigSeller estimates settlement [N63] | Marketplaces and carriers only; wallets and gateways not seen, nor the merchant's own contract date with grace | Each order's amount, date and holder; alert after grace |
| PP03 | SePay per-order virtual accounts [S63]; SeABank a QR per order [N26]; VPBank reconciles its own account [N30] | New orders only; untied credits left to a person | Each credit tied, or shortlisted for a person |
| PP04 | VAR eCOM, Đình Đại check fee tables; MISA's page says order software flags wrong fees [N52, N59, N53] | Public tables, not the contract in force; overcharge not told from outdated book rate | Each deduction against its contract line |
| PP05 | MISA's page says order software flags unpaid refunds [N53] | No tool found follows the four legs to close [N56] | Customer first; closed when all four legs are done |

**Inference:** tools exist for each part, but we saw none that gives each item a cause, an approver and a close (Appendix C). For VPBank, REVIA is a layer on Shop Thịnh Vượng Pro [N30].

### 1.5 Problem statement

Multi-channel household businesses and micro enterprises are paid through marketplaces, carriers, wallets, gateways and their own till, each holder deducting fees and paying on its own schedule. The money reaching the bank is net, late, mixed with non-sales credits and often without an order reference, yet the seller must declare gross revenue and repay customers exactly. Whoever keeps the books sees that totals differ but cannot tell which orders are affected, whether money is late or lost, whom to claim from, or whether only the books are wrong. Money goes unrecovered, customers are repaid late or twice, and revenue is declared wrongly. Current tools stop at the difference. The unmet need is one view across every holder of the money that explains each difference, proposes an action for a named person to approve, and follows it until money and books agree.

## 2. Stakeholders and user needs

### 2.1 Stakeholder identification

| Stakeholder | Stakeholder type | Role and responsibility | Main concern |
|---|---|---|---|
| Merchant owner | Primary user | Approves; names the second approver; alone grants consent | Earned against received; what needs action |
| Bookkeeper | Primary user | Reconciles, corrects books, prepares claims; owner, accountant or service | Which orders differ, why, what to do |
| Sales staff / cashier | Operational stakeholder | Records orders and payments; not a REVIA user | Each payment against its order |
| Approver | Operational role | Owner, bookkeeper or named second approver; two above VND 1,000,000 or for a book change | Deciding on evidence, on record |
| VPBank | Business stakeholder | Pays for REVIA and offers it to merchants; uses revenue only with consent | Handling time, deposits, churn, cost to serve |
| Bank RM | Potential secondary user | Relationship manager; sees one consenting merchant's summary; cannot approve | Collection issues; suitable service |
| Customer | External stakeholder | Pays; is owed refunds | Repaid once, on time; data protected |
| Payment providers | External stakeholder | Settle card, wallet, QR net of fees | Precise, evidenced claims |
| Marketplaces | External stakeholder | Hold escrow; net commission and penalties | Claims citing order and term |
| Logistics providers | External stakeholder | Collect and remit COD | Claims citing the shipment |

### 2.2 User needs

Twelve needs, stated without solutions; requirements per need in section 4.

| User need ID | Stakeholder | User need | Related pain point |
|---|---|---|---|
| UN01 | Bookkeeper | Know which order each credit belongs to | PP03 |
| UN02 | Bookkeeper | Know what each order should pay, when, and who holds it | PP02, PP04 |
| UN03 | Bookkeeper | Tell money not yet due from money overdue | PP02 |
| UN04 | Bookkeeper | Know each exception's cause, money at stake and whether to claim, refund, correct or wait | PP02, PP04 |
| UN05 | Bookkeeper | Handle customers' money first | PP05 |
| UN06 | Bookkeeper | Follow each case until money and books agree | PP02, PP04, PP05 |
| UN07 | Owner, bookkeeper | Understand revenue against actual receipts for a period | PP01 |
| UN08 | Owner, approver | Approve or return each action on evidence and a plain explanation | Governance |
| UN09 | Owner | Evaluate collection channels on fee, speed and differences | PP02 to PP04 |
| UN10 | Owner | Control what is shared with the bank, for which purpose | Governance; PB |
| UN11 | Bank RM | See a consenting merchant's issues, VPBank ranked on equal evidence | PB |
| UN12 | Customer, merchant, VPBank | No personal data exposed, no cross-merchant data, nothing executed unapproved | Governance |

## 3. As-Is and To-Be process

The Business Flow Diagram (Case §8, deliverable 3) is the business analyst's two BPMN diagrams in Appendix D, whose "accountant" is the bookkeeper.

### 3.1 As-Is business process

| Process | Trigger | Main activities | Output | Current limitations |
|---|---|---|---|---|
| Order and payment recording | An order is placed | Record order and amount due; check money five ways: cash counted, transfer or VietQR by bank alert, card or wallet by transaction id, COD by waybill, marketplace by order status. Owner top-ups land in the same account | Orders marked paid | No order on a personal transfer; COD and escrow confirmed later (PP02, PP03) |
| Periodic reconciliation | Reconciliation date | Compile orders, payouts and statements in Excel; set non-sales credits apart; check against contracts and books; mark matched, pending or exception; watch pending money until grace ends | Status per order | Net lump-sum payouts; changing fees; late taken for lost; revenue rebuilt by hand (PP01 to PP04) |
| Exception handling | Exception, or pending past grace | Customer money first; check the cause with the partner; propose a refund, book adjustment or claim; owner approves, or rejects with a reason for rework and resubmission; apply, verify, carry open cases forward | Actions; report | Overcharge and book error look alike; no approval record; cases closed before money returns (PP04, PP05) |

### 3.2 To-Be business process

#### 3.2.1 Proposed solution overview

REVIA takes the bookkeeper from seeing a difference to settling it, through the case's four capabilities, and never executes (BR-23).

| Capability | Purpose |
|---|---|
| Analyze | Match rate, deductions, effective fee, settlement speed, open differences, exposure and ageing per merchant and channel; period revenue from money received |
| Forecast | Contractual net and expected payout date per order; money not yet due with the date to look again |
| Evaluate | Match both ways, classify, give each exception a cause and exposure, and explain it |
| Recommend | A proportionate action with owner, evidence and approvers, followed to close; a verdict per channel with the VPBank alternative |

#### 3.2.2 To-Be process description

**System:** code; the rule engine computes, the product records, checks and blocks. **AI:** the agent investigates and writes, and decides nothing. **Human:** a named person decides. Processes BP-01 to BP-04: Appendix D.2.

| Process | System responsibility | AI responsibility | Human responsibility | Output |
|---|---|---|---|---|
| Data preparation | Load data without personal fields; scope to one merchant | None | Provide the data | Scoped records |
| Reconciliation | Compute net and date; match both ways; classify; date not-yet-due money; suggest orders for untied credits | None | Confirm a suggested order | Status per order |
| Exception investigation | Cause and exposure; checker rejects unsafe output | Investigate with read-only tools, blind to the rule engine; weigh explanations against records | Settle conflicting evidence | Cause, exposure, evidence |
| Resolution and approval | Draft action, owner, amount, evidence, approvers; customer money first; enforce two approvers; audit | Explain the case; draft the letter to the partner | Approve, or return with a reason; export, send outside REVIA, mark sent | Approved action |
| Case monitoring | Track states and days open; close a claim on its bank credit; hold a reversal to four legs | None | Record replies; close with a reason; mark legs | Closed case |
| Reporting and recommendation | Period revenue; channel verdicts, VPBank beside; bank view only with consent | None in the MVP | Review channels; grant or withdraw consent | Revenue; verdicts |

**What the agent adds to the rules.** The rules compute every amount and name a cause. The agent, not told that cause, reads payment, payout, bank and books, weighs the rival causes and tells the approver why the difference arose. On ORD-02095 the rules' text opens "The records point to a fee table that no longer matches the contract on this order"; the agent writes "MoMo charged a fee of 25.170 ₫ for order ORD-02095, exactly as the new contract CTR-0343 says", while the books used the old contract CTR-0342. If it still disagrees with the rule engine after one re-run, the rule engine's draft stands (R-35); without a model the product runs rules-only (BR-37). Seven cases: `docs/generated/agent-cases.md`. Results: section 7.1.

### 3.3 Key process improvements

| Business activity | As-Is | To-Be | Expected improvement | Related pain point |
|---|---|---|---|---|
| Payment matching | By hand from bank alerts | Both ways by reference; untied credits shortlisted | No paying customer chased | PP03 |
| Settlement tracking | Payouts checked on arrival | Date per order from contract; holder and age; exception after grace | Overdue flagged the day after grace | PP02 |
| Fee verification | Accepted as netted | Each fee from the contract line in force | Overcharge claimed; book rate corrected, no claim | PP04 |
| Exception investigation | Partner called | Catalogue cause, exposure, agent's explanation | Cause, owner, amount before contact | PP02, PP04 |
| Refund management | On complaint | Customer money first; four legs to close | Repaid once, the amount paid | PP05 |
| Revenue reconciliation | Rebuilt by hand | Revenue from money received, non-sales apart | Revenue traced to orders | PP01 |
| Channel evaluation | No combined view | One verdict per channel, VPBank beside | Choice on own evidence | PP03, PB |

## 4. Business requirements and their priority

### 4.1 Requirement prioritisation method

| Priority | Definition | MVP treatment |
|---|---|---|
| Must have | Required by the case, or core reconciliation fails without it | Built; feature priority P1 |
| Should have | Expected by the assessment or the team's design | Built within agreed scope (P1) |
| Could have | Useful, not required | Not built this round |
| Won't have | Not this round | Roadmap; P2 features F18, F19 |

Case source in brackets; use cases: `docs/requirements/use-cases.md` and Appendix F.1; trace to code and tests: `docs/requirements/rtm.md`; partial items: section 6.2. **Screens:** 1 Sign in, 2 Overview, 3 Orders, 4 Case file, 5 To do and proposals, 6 Receivables, 7 Untied credits, 8 Period revenue, 9 to 11 Channel analysis, 12 Businesses (bank staff); 13 Rules and 14 Ask not built.

### 4.2 Functional business requirements

| BR ID | Business requirement | Related user need | Priority | Feature ID |
|---|---|---|---|---|
| | **4.2.1 Data intake and preparation** | | | |
| BR-01 | A UI runs the whole workflow end to end (§6.1) | All | Must | All |
| BR-02 | Runs on the data package, integrations simulated (§6.1) | All | Must | F01 |
| BR-08 | Non-sales credits classified, never dropped; unknown flagged (§6.2) | UN07 | Must | F13 |
| BR-39 | Screens in Vietnamese with an English switch (Part C) | All | Should | All |
| | **4.2.2 Analyze: reconciliation and performance analysis** | | | |
| BR-03 | Match rate per merchant and channel (§6.2) | UN09 | Must | F14 |
| BR-04 | Deductions and effective fee, taken and contractual (§6.2) | UN04, UN09 | Must | F14 |
| BR-05 | Settlement speed: median, maximum, on-time rate (§6.2) | UN02, UN09 | Must | F14 |
| BR-06 | Unresolved differences by kind (§6.2) | UN04 | Must | F14 |
| BR-07 | Open exposure and ageing by holder, never netted (§6.2) | UN02 | Must | F14 |
| BR-48 | Period revenue from money received; not a tax return (App. C) | UN07 | Should | F14 |
| | **4.2.3 Forecast: expected receipts and settlement dates** | | | |
| BR-09 | Contractual net and payout date per order, contract line shown (§6.2) | UN02 | Must | F04, F05 |
| | **4.2.4 Evaluate: transaction matching and exception detection** | | | |
| BR-10 | Expected against payments, payouts, bank, books, both ways (§6.2) | UN01, UN02 | Must | F06 |
| BR-11 | Each order matched, not yet due or exception; each exception loss, excess or bookkeeping issue (§6.2) | UN03, UN04 | Must | F06, F08 |
| BR-33 | At least one "no action, wait" case, with its re-check date (§7) | UN03 | Must | F07 |
| | **4.2.5 Evaluate: root cause investigation** | | | |
| BR-12 | A catalogue root cause per exception; overcharge told from outdated book rate (§6.2) | UN04 | Must | F09 |
| BR-13 | Exposure sized with an audit trail (§6.2) | UN04 | Must | F09 |
| BR-36 | Conflicting evidence to a person; no customer contacted first (§7) | UN01, UN08 | Must | F09 |
| | **4.2.6 Recommend: resolution and evidence preparation** | | | |
| BR-14 | Proportionate action; "no claim" where only books are wrong (§6.2) | UN04 | Must | F10 |
| BR-15 | The accountable owner of each action (§6.2) | UN04 | Must | F10 |
| BR-17 | The evidence attached to each action (§6.2) | UN08 | Must | F10 |
| BR-18 | Customer-money cases first (§6.2) | UN05 | Must | F08, F10 |
| BR-38 | Legal complaint clock and refund target, labelled (App. C) | UN05 | Should | F10 |
| | **4.2.7 Approval and case management** | | | |
| BR-16 | The approval path of each action (§6.2) | UN08 | Must | F11 |
| BR-24 | Named approval per action; non-approval returns it with a reason (§6.4) | UN08 | Must | F11 |
| BR-25 | Second, different approver above VND 1,000,000 or for book changes (§6.4) | UN08 | Must | F11 |
| BR-49 | Each case followed to close, sent marked by a person, days open (App. C) | UN06 | Should | F20 |
| | **4.2.8 Recommend: channel optimisation and VPBank alternative** | | | |
| BR-19 | Per channel: keep, change provider, add or drop (§6.2) | UN09 | Must | F15 |
| BR-20 | Closest VPBank service beside any other, compared, with what would make it better (§6.3) | UN09, UN11 | Must | F16 |
| BR-21 | Every VPBank figure sourced and dated, or an assumption (§6.3) | UN11 | Must | F16 |
| BR-22 | VPBank ranked first only on equal evidence (§6.3) | UN11 | Must | F16 |

**Could:** BR-41 question box; BR-42 rules screen. **Won't:** BR-43 bank portfolio view (F19), BR-44 live connections (F18), BR-45 lending, BR-46 grouped small claims, BR-47 mobile app. **Case §2 questions:** what and when, BR-09; which orders, BR-10, BR-11, BR-33; cause, owner, money, BR-12, BR-13, BR-15, BR-36; action and approval, BR-14 to BR-18, BR-23 to BR-26, BR-49; channels, BR-03 to BR-05, BR-19 to BR-22.

### 4.3 Non-functional requirements and business controls

| Requirement group | Requirement (all Must) | BR ID | Feature ID |
|---|---|---|---|
| Data privacy (UN12) | No buyer personal data in prompts, logs, screens or the video (§6.4) | BR-28 | F03 |
| Access control (UN12) | Never show one merchant's data to another (§6.4) | BR-29 | F02 |
| Auditability (UN08, UN12) | A hash-chained audit trail to source records and approvers; refusals logged (§6.4) | BR-26 | F12 |
| Explainability (UN08) | The agent works without the rule engine's answer; a checker blocks wrong output; no rule keyed to wording, identifier shape or row order (Part C) | BR-35, BR-34 | F09 |
| Reliability (UN04) | A labelled rules-only mode when the model is unavailable (Part C; §9) | BR-37 | All |
| Consent management (UN10) | Record consent before verified revenue is used (§6.4) | BR-27 | F17 |
| Human oversight (UN12) | Propose, never execute (§6.4) | BR-23 | F10, F11 |

**Submission and demonstration requirements,** apart from the product: BR-30 the four demonstration situations (§7; Appendix F.2); BR-31 merchant view and channel advice for MCH-018 and MCH-011 (§7; Appendix F.1); BR-32 problem, records, method, finding and action connected (§7); BR-40 AI running cost (§8.2, Should; section 7.4).

## 5. Business rules and parameters

**B-** rules are binding (the case, its Appendix A, the contract file); **R-** rules are the team's where those are silent (Case §5.2), with the reason in the last column; assumptions carry A- ids. "App." is an appendix of the case, "§" a section. Each value is a parameter with its source in `docs/generated/rules.md`. The rules reproduce all 50 practice orders on net and date.

### 5.1 Settlement and calculation rules

| Rule ID | Business rule | Value / condition | Rationale / source |
|---|---|---|---|
| B-01 | Cut-off | End of 2 December 2026, Vietnam time | App. A |
| B-02 | Business calendar | Monday to Friday, except 2 September 2026 | App. A |
| B-03 | Contract effective date | The contract row in force on the transaction date, marketplaces included | App. A, C |
| B-04 | Seller basis | `gmv_vnd` − `discount_merchant_vnd` | App. A |
| B-05 | Contractual net | Seller basis + platform subsidy + customer shipping − processing fee − commission − payout deduction − merchant shipping | App. A |
| B-06 | Processing fee | `percent_bps` (and `payment_fee_bps` on marketplaces) of the amount paid, plus `fixed_fee_vnd` | App. A |
| B-07 | Commission, payout deduction | `commission_bps`, `withholding_bps` on the seller basis; 150 bps (1.5%) for households on marketplaces is a sandbox term, not tax | App. A |
| R-13 | Penalty | Late order: penalty valid; on time: claim back | On time, no penalty is due; all 15 in the data are |
| B-08 | Rounding | Each fee half up to the VND | App. A |
| B-09 | Card rail | The rail whose fee equals the fee charged; else domestic | App. A |
| R-05 | Rail unknown | Domestic, labelled wherever shown | Assumption A-04. 4 orders |
| R-01 | Capture | Status `success`; `collected_by_carrier` for COD | Only reading scoring 50 of 50 |
| R-04 | Clock | Payment completion, else initiation; order time for COD | Package guidance |
| B-10 | Expected payout date | From the clock; at or after cut-off hour or on a non-business day, next business day; plus SLA business days | App. A |
| B-11 | COD settlement | Order time plus seven business days | Sandbox contract term |
| B-12 | No date | Without a capture or confirmed COD collection | App. A |
| R-12 | COD undelivered | Not yet due, no date, no action | Nothing collected |
| B-13 | Grace period | Overdue once the cut-off passes expected date plus one business day | App. A |
| R-06 | Held payment | Projected on the same clock and grace; labelled a projection | The case grants no extension |

### 5.2 Transaction matching and reconciliation rules

Matching runs order to money and money to order across payment, settlement, bank and books (BR-10); only a bank credit proves money arrived.

| Rule ID | Business rule | Value / condition | Rationale / source |
|---|---|---|---|
| R-02 | Reference | Gateway order reference equal to `channel_order_ref`, before the merchant's own link | Other reading scores 48 of 50 |
| R-03 | Many-to-one | Two captures on one order: the earliest drives the date; all payouts count | Shows a double charge |
| R-19 | Amount tolerance | 0 VND | Hides no overcharge |
| R-15 | Date tolerance | Transfer of equal amount 0 to 3 days after initiation; several fits go to a person | Observed 0 to 2 days |
| R-45 | Untied credit | Up to 5 transfer or VietQR orders from the 7 days before, within VND 1,000; a person confirms | Late payers, rounded sums; 25 of 25 exact |
| R-08 | One-to-many | One payment tied to two orders: one exposure, provisional on the merchant's link; to a person | All 8 pairs conflict |
| R-14 | Non-sales, unidentified credits | By counterparty: interest, fee, owner top-up, card-dispute debit, customer transfer; else flagged. Never dropped | Structured fields only |
| R-10, R-11 | Card dispute | Tied by the VND 100,000 charge within 120 days; text-only ties to a person | 15 of 15 debits |
| B-20 | Evidence; cash drawer | No rule on wording, identifiers or row order. Exceptions: a chargeback's text only chooses among structural candidates, then a person decides; a cash shortage sits on one order of the day by the package's convention | Part C |
| R-36 | Not yet due (pending) after grace | Date to look again: the day after grace; no proposal; shown, not re-run | Not late before then |

### 5.3 Discrepancy classification and resolution rules

#### 5.3.1 Discrepancy classification

**B-15:** every exception maps to a code of `root_causes.csv`, whose loss stage is the financial classification (binding). **B-19:** money not yet due is never a loss (binding). **R-21:** the kind shown follows exposure: above 0 loss, below 0 excess, 0 bookkeeping issue (team). Orders are dataset observations.

| Reconciliation status | Financial classification |
|---|---|
| Matched | None: 1,813 |
| Not yet due (pending) | In transit: 220 |
| Exception | At risk (loss): 143 |
| Exception | Realized (loss): 30 |
| Exception | Excess: 30 |
| Exception | Accounting (bookkeeping issue): 123 |
| Exception | Unapplied (bookkeeping issue): 25 |
| Exception | Allocation: 8 pairs, one side loss, the other bookkeeping |

#### 5.3.2 Root cause and resolution matrix

The 20 exception codes, grouped; owner from the catalogue, allowed actions per code in `core/policy_table.py`.

| Root cause | Financial impact | Accountable owner | Recommended action | Required evidence |
|---|---|---|---|---|
| `SETTLEMENT_LATE`, `PROVIDER_HOLD` | At risk: net past grace | Payment ops | Claim; documents for a hold | Contract, date, capture |
| `COD_NOT_REMITTED` | At risk: COD after carrier fee | Carrier ops | Claim from carrier | Shipment, fee, date |
| `FEE_OVERCHARGE`, `SHIPPING_OMITTED`, `PAYOUT_NETTING` | At risk: excess fee, missing shipping, undue penalty | Payment or marketplace ops | Claim the difference | Contract line, payout, delivery |
| `DUPLICATE_CAPTURE`, `CANCEL_NOT_REFUNDED` | Excess: customer money | Payment ops; finance | Refund what was paid, first | Captures or cancellation |
| `CHARGEBACK` | Realized: debit and charge | Payment ops | Answer; book the debit | Debit, delivery proof |
| `PARTIAL_PAYMENT`, `FALSE_PAYMENT_SUCCESS` | At risk: payable owed | Finance; payment ops | Collect, or correct books | Order, payment status |
| `CASH_DRAWER_SHORT` | Realized: shortage | Store ops | Review; book it | Cash count |
| `TRANSFER_UNMATCHED` | Unapplied: none | Bank reconciliation | Apply to the confirmed order | Credit, order |
| `ORDER_MAPPING_ERROR` | Allocation: provisional | Payment ops | Nothing until a person decides | Both orders, references |
| `FEE_NOT_ACCRUED`, `COMMISSION_NOT_ACCRUED`, `WITHHOLDING_NOT_ACCRUED`, `PLATFORM_SUBSIDY_MISSING`, `STALE_FEE_SCHEDULE`, `REFUND_NOT_SYNCED` | Accounting: books only | Finance | Book correction, no claim | Payout, contract, journal |

#### 5.3.3 Open exposure and prioritisation

| Rule ID | Business rule | Value / condition | Rationale / source |
|---|---|---|---|
| R-20 | Affected amount; no double count | Exposure = entitlement − money received; one primary cause per order by precedence; money in its window counts 0 | The same money is never claimed twice |
| B-14 | COD claim | Net after carrier fee | App. A |
| R-07, R-09 | Unpaid order; chargeback | The customer payable; the full debit | Package examples |
| R-40 | Open exposure | Owed and held never netted; refund owed is what the customer paid | Protects customer money |
| R-23, R-24 | Ageing | 0–30, 31–60, 61–90, over 90 days, from when money was due | Money in its window does not age |
| R-26 | Priority | Customer money; chargebacks; overdue COD; provider money at risk; customer debt or missing money; books; not yet due. Then amount, age | Case §6.2, Appendix C |
| R-29, R-30 | Refund target; legal clock; dispute documents | 7 days, "our target"; complaint clock 60 days, 30 and 5 working days; dispute documents 5 working days from the debit, estimated | Team target [S42]; Circular 15/2024 [S20]; two banks' terms [S67, S68] |
| R-22 | Small claims | One line each, not grouped | 45 cases, 44 groups |

#### 5.3.4 Case lifecycle and closure conditions

| Rule ID | Business rule | Value / condition | Rationale / source |
|---|---|---|---|
| R-46 | Opening; states | An action is drafted for each exception; on conflicting or thin evidence, no action until a person decides (may defer). Draft, awaiting approval, approved, sent, closed; a returned proposal goes back to draft (R-49); days open | A person settles conflicts |
| R-47 | Awaiting response; recovery | A person marks sent and records replies. A claim closes on one bank credit of the claimed amount from the party, on or after sending, or by an approver's reason | Only a bank credit proves money |
| R-48 | Refund and reversal | Closes when four legs are done or not applicable with a note: refunded once; fees recovered; books and invoice corrected; chargeback answered. A leg is done once; the books leg needs a second named person if only one approved | PP05, F20 |

### 5.4 Approval and governance rules

| Rule ID | Business rule | Value / condition | Rationale / source |
|---|---|---|---|
| B-16, R-27 | Single and dual approval | One named approver; two different ones above VND 1,000,000 or for a book change; never set by the model | §6.4 |
| R-28 | Named human approval | Owner, bookkeeper or a named second person; not bank staff or the agent | Owner may prepare |
| R-49 | Return with a reason and resubmission | There is no reject: an approver returns the proposal with a written reason to draft; the preparer resubmits; no approval carries over | §6.4 |
| B-17 | AI execution restrictions | Never executes, books or sends; a person exports and marks sent | §6.4 |
| R-34, R-32, R-35 | AI output control | Checker rejects AI-typed figures, records not given, buyer data; one re-run on Claude Opus 5.5; then the rule engine stands | Part C |
| R-31 | Hard-case routing | Not built; every case starts on Claude Haiku 5.5 | 49 of 367 would be hard (RN10) |
| R-50 | Audit trail | Every step hash-chained with person and time; `mra audit verify` | §6.4 |
| R-44 | Merchant consent | Two purposes; owner grants or withdraws; each change recorded | §6.4 |
| R-43, R-51 | Data privacy and isolation | Buyer data never loaded; records scoped to one merchant | §6.4 |

### 5.5 Channel recommendation and VPBank alternative rules

| Rule ID | Business rule | Value / condition | Rationale / source |
|---|---|---|---|
| R-37 to R-39 | Channel measures | Match rate over due orders; effective fee over gross receivable beside contract; median days; on-time over paid plus unpaid past grace | Not-yet-due excluded |
| R-25 | Minimum sample | 5 orders; below it, low volume, no advice | Under 5, one order is 25% or more |
| R-41 | Keep, change, add, drop | First named rule that holds; thresholds Appendix E.1 | Case §6.2, Appendix C |
| B-18 | VPBank data source | Sourced and dated or labelled; never sandbox fees | §6.3 |
| R-42 | VPBank option | Beside each keep, change or add naming another service; how it compares; what would make it better; ranked only on published figures | §6.3; A-01–03 |

## 6. MVP scope, exclusions, assumptions and risks

### 6.1 MVP scope

| Dimension | Scope |
|---|---|
| Target users | Bookkeeper, owner, second approver; bank staff on one consenting merchant |
| Dataset coverage | 40 merchants, 2,400 orders, 1 September to 2 December 2026 |
| Sales channels | POS, Website, Marketplace (Shopee, TikTok Shop, Lazada), food delivery |
| Payment methods | Cash, transfer, VietQR, card, e-wallet, gateway, COD, escrow |
| Functional coverage | Analyze, Forecast, Evaluate, Recommend; approval; follow-up; untied credits; money holders; period revenue; channel verdicts; consent |
| Integration scope | Data package loaded once; every integration simulated |
| AI capabilities | Investigates, names the cause, explains; computes and decides nothing |
| Human involvement | Confirm orders; settle conflicts; approve or return; send and mark; close; consent |

### 6.2 Exclusions and limitations

| Category | Content |
|---|---|
| Out of scope | Executing transactions; booking entries; replacing accounting software; tax returns; credit decisions; the bank's portfolio view; acquirer fraud signals |
| MVP limitations | One batch run: no statement upload, live feeds or re-check after grace; replies typed in; maximum payout days on no screen (API only); not built: verified revenue statement, hard-case routing, screens 13 and 14; no bank request dates for chargebacks in the data (R-30). Every credit is tied, so Untied credits lists none; a sent claim closes on its bank credit when new statement lines load (the data ends on 2 December 2026) |
| Future enhancements | Live connections (F18); RM page (F19); provider-behaviour forecasts; lending on verified revenue; grouped small claims; mobile app |

### 6.3 Assumptions and dependencies

**Data availability:** a data agreement per route for real use; synthetic data may go to the model provider (A-12). **Data quality:** real exception rate 5% against 15.3% in the data (A-07); readings of R-05, R-06, R-08 stand until the organisers answer (A-13). **Contract availability:** contract rows by effective date (B-03); unknown card rails domestic (A-04), re-priced cards domestic debit (A-05). **Merchant participation:** the owner consents and names the second approver (A-17); household books follow the same flows (A-11); COD buyers accept QR or card (A-06). **Third-party responses:** partners answer evidenced claims; VPBank settlement times unknown (A-01), its QR carries an order reference (A-02), it provides reconciliation data (A-03). **Integration availability:** none assumed; all simulated. **Unverified operating assumptions:** tokens per investigation (A-08); 10% re-runs (A-09); VND 26,000 per USD (A-10); business-case inputs (A-14). A-15, A-16 withdrawn.

### 6.4 Risks and mitigation

| Risk ID | Risk | Business impact | Mitigation |
|---|---|---|---|
| RK-01 | Incorrect matching | Paying customer chased; loss missed | Zero tolerance; ambiguous fits to a person (R-15, R-45) |
| RK-02 | AI hallucination | Wrong cause reaches approver | Rules compute figures; checker; rule engine stands (R-34, R-35) |
| RK-03 | Missing or conflicting evidence | Wrong party contacted | Nothing proposed until a person decides (R-08, R-46) |
| RK-04 | Incorrect fee configuration | Overcharge missed | Contract line in force applied; practice set 50 of 50 |
| RK-05 | Data leakage | Legal breach; lost trust | Buyer data never loaded; tenant scope (R-43, R-51) |
| RK-06 | Unauthorised action | Money or books changed unapproved | Never executes; dual approval; audit (B-17, R-27, R-50) |
| RK-07 | Low merchant adoption | Negative business case | Pilot measures consent first (7.4) |
| RK-08 | Model unavailable | Investigation stops | Rules-only mode (BR-37) |

## 7. Success metrics and expected benefits

### 7.1 MVP success metrics

Measured on the data. Control test (`docs/generated/agent-controls.md`): on 220 orders not yet due and 100 clean look-alikes of exceptions, the agent proposed chasing money on none. Repeat test, 60 exceptions (three per cause), three times each on the small model: 161 of 180 answers valid, 159 naming the rules' cause; an invalid one goes to the larger model. Models were not compared.

| Metric | Definition | Target | Actual result | Measurement method |
|---|---|---|---|---|
| Contractual net accuracy | Practice orders with the organisers' net | 50 of 50 | 50 of 50 | Practice set |
| Expected payout date accuracy | Practice orders with the organisers' date | 50 of 50 | 50 of 50 | Practice set |
| Exception detection and classification | Exceptions with a catalogue cause | 367 of 367 | 367 of 367; as in the dataset study (RN08) | Rule run |
| Root cause identification | Agent's first answer agrees with the rule engine | ≥ 90% | 335/360, 93.06% (CI 89.95–95.25%); 7 off schema | Agent evaluation |
| No-action correctness | Not-yet-due orders given an action | 0 | 0 of 220 | Rule run |
| Evidence completeness | Exceptions that name their source records | 100% | 367 of 367 | Rule run |
| Approval compliance | Exports without required approvals | 0 | 0 by construction; an unapproved export is refused | Tests |
| AI output reliability | Unsafe agent text shown | 0 | 0; 130 first answers rejected; agent's text in 333 of 367 | Agent evaluation |
| Data protection compliance | Buyer data shown; cross-merchant leaks | 0 | 0 by construction | Tests |

### 7.2 Expected benefits for merchants

Measured in a pilot against each merchant's first month; until then, assumptions only (E.2).

| Business benefit | Related pain point | KPI | Measurement method |
|---|---|---|---|
| Reduced reconciliation time | PP01–PP05 | Hours saved | Weekly log against 6 hours [S31]; base 70% (A-14) |
| Improved settlement visibility | PP02 | Days to detect overdue (target: 1 after grace, R-36) | Grace end to flag |
| Reduced matching errors | PP03 | Wrong-match rate (baseline: first pilot month) | Overturned ÷ matched credits |
| Improved revenue recovery | PP02, PP04 | Amount recovered (assumed 0.15% of revenue, A-14) | Claims closed on a credit (R-47) |
| Improved refund management | PP05 | Days to resolve (refund target 7, R-29) | Cancellation to four legs closed |

### 7.3 Expected benefits for VPBank

**Offer (the team's proposal):** REVIA is free for the merchant. VPBank pays for it and earns only on collections a merchant moves to it: its share of the 0.3% QR fee, which the merchant pays, and the margin on balances. **Inference,** not checked with VPBank; only QR fees and balances are sized (7.4).

| REVIA capability | Merchant behaviour / operational change | VPBank benefit | KPI |
|---|---|---|---|
| Payment matching analysis | Takes a QR per order instead of COD or a plain transfer | Collections | Adoption; such orders are 50 of the 367 exceptions here (25 COD, 25 transfers) and 31% of the money owed |
| Channel recommendation | Moves COD to prepaid, VPBank beside | Acquiring | Conversion rate |
| Cash flow visibility | Keeps collections at VPBank | Deposits (CASA) | Added balance |
| Evidence preparation | Brings evidenced claims | Lower cost | Handling time |
| Verified revenue with consent | Shares revenue for a purpose | Financing | Qualified leads |

### 7.4 Financial feasibility summary

Bank view over three years, VND bn (`docs/business/financial-model.md`; inputs Appendix E.2).

| Financial metric | Low | Base | High |
|---|---:|---:|---:|
| CapEx | 3.0 | 3.0 | 3.5 |
| OpEx, three years (fixed plus variable cost per active merchant) | 9.1 | 15.0 | 31.0 |
| Expected benefits (bank income) | 1.8 | 24.3 | 148.5 |
| Net benefits | −10.3 | +6.3 | +114.0 |
| ROI, % | −85 | +35 | +331 |
| NPV at 12%, VND bn | −8.8 | +3.8 | +85.9 |

**Feasibility.** On these assumptions merchants would gain about seven times what the bank earns (VND 174bn in the base, after QR fees); the low case loses money. The base NPV, +VND 3.8bn at 12%, needs about 80% merchant consent and about 14,600 merchants; the pilot the team proposes, 200 merchants over 90 days, stops if fewer than 80% consent. Measured AI cost (USD 0.0293 per exception) lowers it to about +VND 3.4bn. Cache writes are priced at the input rate; at the published rate the run costs about 4.5% more. VPBank's 2026 Zero Fee QR offer [N31] is not modelled (E.2).

## Appendix A. Where this BRD answers the case

Every requirement of the organisers' case that the BRD or the business analysis has to cover, and where this document answers it. "§" is a section of the case.

| Case requirement | Where answered |
|---|---|
| §8.1: market context, target segment and problem statement | 1.1 to 1.5; Appendices B and C |
| §8.1: stakeholders and user needs | 2.1, 2.2 |
| §8.1: As-Is and To-Be process | 3.1 to 3.3; Appendix D |
| §8.1: business requirements and their priority | 4.1 to 4.3 |
| §8.1: business rules and parameters: tolerances, thresholds and priorities, each with its value and rationale or source | 5.1 to 5.5; Appendix E.1 |
| §8.1: MVP scope, exclusions, assumptions and risks | 6.1 to 6.4 |
| §8.1: success metrics and expected benefits | 7.1 to 7.4 |
| §3: a focus on one segment, channel family or type of difference, justified | 1.2.1 (segment and payment-method focus), 1.2.2 |
| §4: dataset kept apart from market evidence; external data documented with source and purpose | "Labels", in Document control; 1.3; Appendices B.3 and H |
| §5.1: contract terms, calendar and Case Appendix A binding; another assumption labelled a market configuration | 5.1 (B-01 to B-13); R-05; A-04 |
| §5.2: own matching approach, tolerances, investigation, root causes, priorities, remediation and AI approach, justified | 3.2.2; 5.2 to 5.4 |
| §6.1: an AI agent MVP with a UI running the whole workflow; integrations may be simulated | BR-01, BR-02; 3.2; 6.1 |
| §6.2 Analyze: match rate, deductions and effective fee, settlement speed, unresolved differences, open exposure and ageing per merchant and channel; sales apart from non-sales credits | BR-03 to BR-08; R-14, R-23, R-24, R-37 to R-40 |
| §6.2 Forecast: contractual net and expected payout date per order | BR-09; 5.1; Appendix F.2 |
| §6.2 Evaluate: compare across records, decide exceptions, assign a root cause from `root_causes.csv`, size exposure with an audit trail | BR-10 to BR-13; 5.2; 5.3.1 to 5.3.3 |
| §6.2 Recommend: a proportionate action, owner, approval path and evidence, customer money first; a channel recommendation per merchant | BR-14 to BR-19; 5.3.2; R-26, R-41; Appendix F.1 |
| §6.3: the closest VPBank service, how it compares, what would make it better; VPBank figures sourced or labelled; honest ranking | BR-20 to BR-22; B-18, R-42; A-01 to A-03 |
| §6.4: propose, never execute; named approval and a second approver above VND 1,000,000 or for a book change; audit trail; consent before use of verified revenue; buyer data masked; no data across merchants | 4.3; BR-23 to BR-29; 5.4 |
| §7: the four situations, with problem, records, method, finding and action | BR-30, BR-32; Appendix F.2 |
| §7: merchant view and channel recommendation for MCH-018 and MCH-011, with the VPBank alternative | BR-31; Appendix F.1 (UC-09 and the verdicts table) |
| §8, deliverable 3: As-Is and To-Be, showing where AI acts and where people approve | 3.1, 3.2.2 (System, AI and Human responsibilities); the two BPMN diagrams, Appendix D |
| §8, deliverable 4: use cases with acceptance criteria, at least one "no action, wait" case | 4.1; Appendix F.1 (UC-07 is the wait case); `docs/requirements/use-cases.md` |
| §8.2 and Case Appendix B: CapEx, OpEx, benefits, ROI in low, base and high scenarios; defaults unless a dated source; changed values listed | 7.4; Appendix E.2 |
| §9: no live demo; the organisers do not run the product | BR-37 |
| Part C: dated market research kept apart from dataset observations and assumptions | "Labels", in Document control; 1.1, 1.3; 6.3; Appendices B and H |
| Part C: a clear segment and channel focus | 1.2; the business case's base, 7.4 |
| Part C: requirements traced from problems to what the MVP implements | 1.3 to 2.2 (pains to user needs); 4.2, 4.3 (user needs to requirements and features); the table at the end of this appendix; `docs/requirements/rtm.md` |
| Part C: meaningful AI with reliable, transparent outputs and handling of wrong or harmful ones | 3.2.2, "What the agent adds to the rules"; BR-35, BR-37; R-32, R-34, R-35; 7.1 |
| Part C: responsible operation: customer money first, approvals built in, data protected | BR-18, BR-23 to BR-29; 5.4 |
| Part C: money in transit (not yet due) never a loss; no rule keyed to wording, identifiers or row order | B-19, B-20; BR-11, BR-34; R-21, R-36 |
| Case Appendix C: As-Is checked against the eight stages; MVP on stages 3 to 7; stage 8 in the roadmap | 3.1, 3.2; a view for stage 8 (BR-48); the tax return excluded (6.2) |
| Case Appendix C note: the value the bank measures | 2.1; 7.3; 7.4 |
| Case Appendix C note: data-sharing agreements and consent for order data | BR-27; R-44; A-12; 6.3 |
| Case Appendix C note: cash may be left out if explained | Cash is in scope: B-20; Appendix F.2 (a cash shortage) |
| Case Appendix C note: virtual accounts or a dynamic VietQR per order | R-41; Appendix F.1 (10 per-order QR verdicts) |
| Case Appendix C note: cards handled by the bank as acquirer; e-wallets, marketplaces and carriers claimed by the merchant with evidence | BR-14, BR-15, BR-17; 5.3.2 |
| Case Appendix C note: chargeback deadlines tracked | R-26 (chargebacks second); R-30 (an estimated day to send the dispute documents); 6.2 |
| Case Appendix C note: marketplace terms checked against | B-03 |
| Case Appendix C note: each intermediary's settlement cycle and its responsibility when late | BR-05, BR-15; R-37 to R-39; 5.3.2 |
| Case Appendix C note: carriers unlicensed; early warning for overdue COD | R-26 (overdue COD third); PP02 (1.3) |
| Case Appendix C note: unrefunded cancellations and duplicate charges first | BR-18; R-26 |
| Case Appendix C note: owner top-ups and transfers of unclear origin recorded and classified | BR-08; R-14 |
| Case Appendix C note: maker-checker with amount thresholds, logging, State Bank complaint deadlines | BR-24 to BR-26, BR-38; B-16, R-27, R-30, R-50 |
| Case Appendix C note: acquirer fraud signals | 6.2 (out of scope, with the reason) |
| Case Appendix C note: personal and business money mixed; a separate business account | R-41; Appendix F.1 (4 merchants advised) |
| Case Appendix C note: buyer data masked under the Personal Data Protection Law | BR-28; R-43 |
| Case Appendix C note: verified revenue for lending as a roadmap idea | BR-45; 6.2 |

**From each pain to the screen that answers it.** Pains are those of section 1.3, needs of 2.2, requirements of 4.2 and 4.3, screens of 4.1. "The four" are the demonstration situations of Appendix F.2: ORD-00047, ORD-00373, ORD-02186 and the team's ORD-02095.

| Pain | User need | BRD requirements | Screen of the product | Demonstration order or merchant |
|---|---|---|---|---|
| PP01 Revenue cannot be rebuilt from net, mixed receipts | UN07 | BR-08, BR-48 | 8 Period revenue | None of the four. MCH-018: an owner top-up of VND 80,000,000 kept apart from VND 8,993,640 of sales credits |
| PP02 No single view shows what is overdue | UN02, UN03, UN04, UN06, UN09 | BR-05, BR-07, BR-09 to BR-11, BR-33, BR-49 | 6 Receivables; 4 Case file | ORD-00047: 79 days late, a claim to the carrier. ORD-02186: not yet due, no action |
| PP03 A transfer carries no order data | UN01, UN09 | BR-10, BR-19, BR-36 | 7 Untied credits (empty on this data, where every credit is tied); 4 Case file; 10 Channel analysis, advice (a QR per order) | None of the four. The edge case ORD-01482 and ORD-01483: one payment, two orders named |
| PP04 Deductions go unchecked | UN02, UN04, UN06, UN09 | BR-04, BR-09, BR-10, BR-12 to BR-14, BR-35, BR-49 | 4 Case file; 9 Channel analysis, measures | ORD-02095: the fee taken is right and the books hold the old rate, so no claim |
| PP05 Refunds go wrong across four records | UN05, UN06 | BR-06, BR-18, BR-38, BR-49 | 5 To do and proposals; 4 Case file | ORD-00373: a double charge, not a return; the refund comes first and the case closes by the same four legs (R-48) |
| PB The bank sees the money, not the orders | UN10, UN11 | BR-19 to BR-22, BR-27 | 10 and 11 Channel analysis, advice and sharing with the bank; 12 Businesses | None of the four. MCH-018 and MCH-011: the advice for each website, with the closest VPBank service beside it |

## Appendix B. Evidence behind the pains

### B.1 Further facts by pain

Market facts not already given in section 1, each dated, with what it does and does not show. None measures how often a pain occurs.

| Pain | Fact | Source, date |
|---|---|---|
| Market | For 2025 another tracker counts VND 458.16tn on marketplaces, up 26%, while sellers with revenue fell 5.6% to about 672,000 | [S55], 12 Feb 2026 |
| Market | The trade ministry's projection for 2025 was about USD 31bn of e-commerce, up 25.5%; VECOM's USD 38.5bn (section 1.1.1) uses another method | [S01], 30 Dec 2025 |
| PP01 | The Ministry of Finance counts more than 2.5 million households and individuals with revenue under VND 1bn a year; e-commerce tax collected in the first ten months of 2026 was VND 241tn, up 42%, and the 2026 notification includes revenue on which a platform withheld tax | [N65], 21 Dec 2026; [N23], 3 Dec 2026 |
| PP01 | The 2026 notification is made on Form 01/TKN-CNKD, which also lists the tax a platform withheld, to have it refunded or offset; sellers are told to keep order, return, refund and cancellation data to reconcile. Platform withholding rests on Law 108/2025/QH15, Art. 13, and Decree 252/2026/NĐ-CP, Art. 43. Press reports of the Tax Department's guidance; the legal texts were not read | [N41], 29 Nov 2026; [N42], 27 Nov 2026; [N23], 3 Dec 2026 |
| PP01 | The tax authority does not treat all money into an account as revenue; it compares invoices, books and related data. Two household owners in Hanoi describe sales and personal money as mixed until they opened a separate business account. Two accounts, not a survey | [N43], 1 Dec 2026 |
| PP01 | Platforms withhold tax for households and individuals; neither report says they do so for enterprises | [N23, N22], 3 and 5 Dec 2026 |
| PP02 | TikTok Shop may hold payouts up to 30 days on unusual activity; GHTK holds the COD of disputed orders | [N45], 1 Jul 2026; [N46], 14 Oct 2025 |
| PP02 | No official Shopee payout period was found: its seller page says sellers withdraw after the order is completed and Shopee has paid, with no period | [N10], 22 Mar 2026 |
| PP03 | NAPAS and BIDV describe QR transfers as short of order and reconciliation data; many households still receive sales money in personal accounts (the article's statement, with no share) | [N58], 27 Oct 2025; [S57], 24 Nov 2025 |
| PP03 | People used an app to show shop owners a fake "transfer successful" notice after scanning the shop's QR code; no number of victims or amount is given | [N55], 29 Jun 2026 |
| PP04 | The draft's reference totals by marketplace: Shopee 33.3% to 34.3%, TikTok Shop 30.5% to 32%, Lazada 27% to 31%, Tiki 25.5% to 29%, advertising included. A reference total, not what every shop pays | [N47], 8 Nov 2026 |
| PP04 | TikTok Shop added a VND 3,000 fee on every order from 27 October 2025; a seller says that on an order of a few tens of thousands of dong it leaves almost no profit. A seller's statement | [N67], 28 Oct 2025 |
| PP04 | Many shop owners say platform fees now take nearly a quarter of revenue and leave a net margin of 5% to 10% | [N64], 19 May 2026 |
| PP04 | Sellers pay to have the matching done: an accounting service quotes a common set-up fee of VND 15M to 20M; a firm offers an accountant VND 10M to 14M a month to follow late or held money on four marketplaces. One service and one advertisement, not a statistic | [N68], 29 Jul 2026; [N49], 19 Nov 2026 |
| PP05 | A return after the invoice was issued needs an adjustment invoice (Circular 91/2026/TT-BTC, Art. 10(5)(c.1)), and a platform offsets the tax it withheld on cancelled or returned transactions (Decree 252/2026/NĐ-CP, Art. 45(2)), as reported | [N56], 9 Dec 2026 |
| PP05 | Circular 15/2024/TT-NHNN, Art. 6: a customer has at least 60 days to complain about a payment transaction, the provider resolves it within 30 working days and compensates within 5 working days of the result. Consumer Protection Law 19/2023/QH15, Art. 38: a 30-day refund applies when a consumer ends a distance contract over inaccurate seller information; not a general refund deadline | [S20], 30 Jun 2026; [S42], 20 Jun 2023 |

### B.2 Counter-evidence kept

What would weaken each pain, kept beside it. Why current tools miss each pain is in section 1.4.

| Pain | Counter-evidence |
|---|---|
| PP01 | Households of VND 1bn or less pay no tax on that revenue and the form is free, so the payer may be the bank, which holds the business account, more than the merchant; the Đắk Lắk gaps may not come from failing to reconcile [N50] |
| PP02 | Platforms are shortening payout periods for good shops, so the pain shifts from waiting long to not knowing which order is late [N45]; no market total of money held overdue or lost exists; COD may be shrinking, and counts of its share disagree [S09] |
| PP03 | Per-order QR is spreading [S63], so REVIA's lasting role here is to move merchants onto it |
| PP04 | Wrong deductions at scale are not documented; a vendor writes that payout differences come from fees and withheld tax, not from platforms' errors [N52]. If a pilot finds few, the pain narrows to the effective fee per channel |
| PP05 | A merchant may not buy for this pain alone, because the refunds are not the merchant's money |
| PB | Taken from the case; not checked with VPBank |

### B.3 What the organisers' data package shows

Dataset observations, from 40 merchants (16 household businesses, 24 companies) and 2,400 orders, 1 September to 2 December 2026.

| Observation | Figure |
|---|---|
| Orders matched | 1,813 |
| Orders not yet due | 220: 219 inside their payout window, 1 COD order not yet delivered |
| Exceptions | 367: loss 181, excess 30, bookkeeping issue 156 |
| Target segment only: the 16 household businesses | 965 orders: 725 matched, 88 not yet due, 152 exceptions (loss 60, excess 10, bookkeeping issue 82); VND 18,379,407 owed to them, VND 3,021,763 held that belongs to customers. MCH-018 and MCH-011, the merchants the case names, are companies |
| Money owed to merchants | VND 62,569,719: VND 43,483,557 by contract, VND 10,560,034 projected, VND 7,419,000 provisional (mis-linked pairs), VND 1,022,000 by the cash-drawer reporting convention and VND 85,128 on an assumed card rail |
| Money held that belongs to customers | VND 17,436,254 net, on 30 orders; the refund owed is what each customer paid, which is more |
| Unresolved differences by channel | In-store (POS) 171, own website (WEB) 95, marketplace 67, food delivery 34 |

## Appendix C. Competitors

Capabilities as the public pages opened on 21 December 2026 describe them. "Not seen" means the capability was not seen in the material read; it does not mean the product lacks it. The REVIA column is the MVP scope.

| Capability | Sapo | MISA eShop | Nhanh.vn | VAR eCOM | Đình Đại | SePay | REVIA |
|---|---|---|---|---|---|---|---|
| Reconciles several sources | Marketplaces, its own software [N11] | Marketplaces, carriers [N53] | Marketplace payout files; COD of orders it ships [N61, N62] | Marketplace, bank, accounting software [N52] | Shopee, TikTok Shop [N59] | Bank and order [S63] | Payments, settlements, bank, books, COD (BR-10) |
| Checks against the contract or fee table | Platform-withheld tax [N54] | Says order software flags wrong fees [N53] | Carrier fees against the contract rates [N62] | Published fee tables [N52] | Monthly fee tables [N59] | Not seen | The contract line in force on the transaction date (BR-09) |
| Names the cause of each item | Separates fee types [N69] | Not seen | Not seen | Not seen | Not seen | Not seen | One root cause per exception (BR-12) |
| Proposes an action with evidence and an approver | Reminds the seller to claim [N11] | Not seen | Not seen | Not seen | Claim files [N59] | Not seen | BR-14 to BR-17, BR-24, BR-25 |
| Follows the case until money and books close | Not seen | Not seen | Not seen | Not seen | Not seen | Not seen | BR-49 |

**Nhanh.vn against the five pains.** It syncs orders and stock across Shopee, TikTok Shop, Lazada and stores, imports a platform's reconciliation file and shows the difference per order (PP02 and PP04, marketplaces) [N61]. For orders shipped through Nhanh, Nhanh itself checks weight, COD and carrier fees against the contract rates and then pays the merchant (PP02 and PP04, COD) [N62]. Not seen: matching bank statements, which its guide leaves to a manual transfer entry (PP01, PP03) [N61]; a reversal followed across refund, fees and books (PP05); a cause, an action and an approver per difference.

**Why Đình Đại stays.** It checks Shopee and TikTok Shop deductions against monthly fee tables and prepares claim files for missing orders [N59]: of the tools read, the closest to PP04.

**Banks.** VPBank advertises reconciliation with its own account [N30]; OCB reports its own transfer, card and wallet payments [N27]; SeABank issues a QR per order with multi-store reports [N26]. **Adjacent.** KiotViet gives households free books and tax forms [N60]; MB lends against sales revenue while marketplace money is on its way [N25]; A2X splits payouts into revenue, fees, refunds and tax, and its page does not mention Shopee [N24]; BigSeller estimates each Shopee or TikTok Shop order's settlement, flags orders paid differently and exports them to raise with the platform, and its page mentions neither bank statements nor COD [N63].

**Inference** (from the table): each part can be copied, and Sapo and MISA hold order data and could move into it; what REVIA adds is the combination: data across every holder of the money, settlement rules by effective date, a cause tied to an action, approval with an audit trail, and the close. The conclusion per pain is in section 1.4.

## Appendix D. Process diagrams

The Business Flow Diagram (Case §8, deliverable 3): the business analyst's BPMN diagrams of the As-Is and the To-Be, reduced to fit the page; the full-size files are `docs/diagrams/REVIA-BPMN-as-is.pdf` and `docs/diagrams/REVIA-BPMN-to-be.pdf`.

### D.1 As-Is

Today's sales payment reconciliation, from the order to the closed period, in two pools: the customer, and the merchant with the sales staff or cashier, the shop owner and the reconciliation accountant (the bookkeeper of this document). It describes today, so the MVP does not run it; section 3.1 gives the limitations of each process.

![As-Is: the customer, and the merchant's sales staff or cashier, shop owner and reconciliation accountant, from the order to the closed period](../diagrams/REVIA-BPMN-as-is.png)

### D.2 To-Be

Merchant payment reconciliation and exception handling in four stages: record payments, reconcile by channel, verify and approve, review payment channels. The rule engine computes the expected amounts and dates, matches both ways, and computes each exception's cause, amount at stake and draft action with its owner; the AI agent investigates each exception and explains it; the bookkeeper checks the cause, and one named approver, or two above VND 1,000,000 or for any book change, approve or return the proposal with a reason (BR-24, BR-25). A proposal addressed to a partner or a customer shows its letter to the approver: the AI's draft where it passed the checker, otherwise the rule engine's, with the references, the calculation and the due date added by the rules. It can be printed or copied once approved, and a person sends it. The diagram covers BP-01 and the channel and consent steps of BP-02 and BP-03.

Where the MVP differs: the data package is loaded once, not per run; one batch run on the data package, so no schedule starts a run and an order not yet due is not re-checked automatically after grace (its date is shown on screen 6); the bookkeeper carries out an approved action outside REVIA and marks it sent, and REVIA follows each case until its closing condition and shows days open (BR-23, BR-49); the channel recommendation is computed once, the first time the product serves the merchant; the bank's access to one consenting merchant's summary (BP-04) is not drawn and is described in section 3.2.2.

![To-Be: the sales staff or cashier, approvers, bookkeeper, REVIA and shop owner, from the order through reconciliation, approval and follow-up to the channel review and consent](../diagrams/REVIA-BPMN-to-be.png)

## Appendix E. Rule parameters and business-case inputs

The thresholds behind rule R-41 (E.1) and the inputs of the business case (E.2). Each rule is stated once, in section 5; every parameter, with its value and source, is in `docs/generated/rules.md` by parameter name.

### E.1 Thresholds of the channel verdict (R-41)

| Threshold | Value | Reason |
|---|---|---|
| Change provider for a cheaper comparable rail | Saving of at least 50 bps | Half a percent of the money moved is where asking buyers to pay another way is worth it |
| Change provider for fewer exceptions; add a per-order QR | At least 2 orders | One is an incident its finding handles; two are a pattern |
| Keep as sound | At least 95% paid on time | 19 payouts of 20, so a channel paid late is not called sound |
| COD rules apply | COD at least 20% of the channel's gross sales, and at least 5 COD orders with a known payout | A fifth is a material share; 5 is the minimum sample (R-25) |
| Move COD to prepaid | 1 COD order paid late or unpaid past grace | Case Appendix C: carriers are unlicensed and overdue COD needs early warning |
| Drop | Share of the merchant's gross sales below 15%, deductions above 25% of the channel's gross, and money not right on more than 20% of due orders | Small and costly; in this data only food-delivery channels exceed 25% |
| Separate business account | Any owner top-up or unexplained credit | Case Appendix C; bank interest is not counted |
| Per-order QR for untied credits, whole merchant | At least 3 customer credits in the period tied to no order | Two make a pattern on a channel; a whole merchant may have a harmless untied credit, so three. In the data every credit is tied, so the rule holds for no merchant |

### E.2 Business-case inputs

The inputs of section 7.4; the model, with every formula and check, is `docs/business/financial-model.md` and `financial-model.xlsx`. Case Appendix B defaults, unchanged: 3 years, a 12% discount rate, 1,760 productive hours per FTE a year (44 weeks), adoption of 20%, 50% and 80%, about 6 hours of reconciliation per merchant a week (the only survey found is Australian [S31]; a Vietnamese press estimate is one to several hours a day for busy shops [N39]). The target base counts micro enterprises in VPBank's SME base; household businesses are not counted, because no source counts VPBank's household customers, so its V20000 package [S26] is upside. An hour is valued at VND 25,500, the Region I minimum wage [S41], so benefits are understated.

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

**Basis.** CapEx: a team of six for six months, plus security and integration. OpEx: a share of the build's VND 0.5bn a month kept running for a year, half in the base, 40% in the low case and 67% in the high. Yearly revenue: around the VND 1bn household tax line and far below the VND 10bn micro ceiling [N01]. Revenue recovered: only money that would not arrive without a claim; the data's rates are not used. Fee share: half, because VPBank does not publish the split. Margin: below the lowest VPBank lending rate we found published, 3.99% [S26]. **Break-even,** one input at a time: the base NPV stays positive down to about 16% of collections moved, a 27% fee share, a 1.9% margin and 14.4 days in the account, and up to about VND 4.6bn of OpEx a year.

The days are set so that the extra balance is VND 5m, 15m and 30m a merchant; the balance is the scenario, not the days. The high case costs more per merchant because more orders mean more AI use (VND 107,000 against 54,000). The moved share has two sources: cash on delivery, where the merchant pays the carrier's fee and waits seven business days or more, and plain transfers, which carry no order reference (PP03). No source gives either share for these merchants: one article puts COD at about 67% of online transactions in 2024, down from over 80% in 2022 [S09], other counts of that share are lower, and marketplace payouts cannot move, so 20% is an assumption the pilot tests (section 7.4). A transfer that already reaches a VPBank account adds the fee but no new balance. Against a 0% QR provider VPBank does not win on price (Appendix F.1). Consent, fee share and margin are the same in all three cases because nothing measures them, so the low case does not test them. Changing one at a time in the base: half the merchants consenting, NPV −VND 5.5bn; merchant revenue 20% lower, +VND 0.07bn; no margin on balances, −VND 6.5bn.

VPBank offers a Zero Fee programme to merchants registering for QR Payment in 2026 (1 January to 31 December 2026); its page does not say which fees it covers or for how long [N31]. It is not modelled. If VPBank earned no QR fee in year 1, the base NPV would be about +VND 2.5bn; with none in any year, about −VND 4.5bn, and the case would rest on balances alone.

In all three cases the VPBank QR fee is 0.3% (published, excluding VAT [S27]), of which VPBank keeps 50%, with a 3% margin on balances. The variable cost is model use plus onboarding and support (VND 54,000 and 146,000 in the base). The base saves 70% of 6 hours a week: matching falls from 3.5 hours to 0.4, finding causes from 1.5 to 0.6, actions from 0.6 to 0.4, and follow-up stays at 0.4 (Assumption A-14, unsourced; the pilot checks it).

## Appendix F. Use cases and worked examples

### F.1 Key use cases and acceptance criteria

Each is run on the data package with the cut-off of 2 December 2026 (B-01); the ids are those of `docs/requirements/use-cases.md`. The demonstration situations of Case §7 are the first five rows; their full working is in F.2.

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
| UC-12, UC-13 Revenue and follow-up (BR-48, BR-49) | Any merchant | Revenue per channel and in total from the money received, credits apart; every amount opens the orders that add up to it, and the table downloads for Excel; each case open until its closing condition, with days open |

**Channel recommendation on the 40 merchants** (BR-19 to BR-22, BR-31; dataset observations). 99 verdicts: keep 66, change provider 20, add 11 (10 of them a per-order QR, PP03), drop 2; and 4 merchants advised to open a separate business account (PP01). Of 295 VPBank comparisons, each against the cheapest supported option the merchant already has under contract, VPBank is cheaper in 2, dearer in 45 and not ranked in 248, where the service is not a direct match, not every order could be priced, a term is an assumption or the volume is low. In 22 of the 45 it still costs less than what the merchant pays under contract today, as on both demonstration merchants' websites (MCH-018: VND 5,139 against 92,570 on the same 9 orders). Both demonstration merchants' websites move from COD to prepaid, with VPBank's per-order QR beside it.

**Channel verdicts of the two demonstration merchants** (dataset observations; VPBank fee published [S27]; thresholds in Appendix E.1):

| Merchant, channel | Verdict (rule) | Closest VPBank service | Why |
|---|---|---|---|
| MCH-018, own website | Change provider: offer COD buyers VietQR, which the channel already takes (`CHANGE_PROVIDER_COD_TO_PREPAID`) | MerchantQR with a QR per order, published 0.30% before VAT; EcomPay at checkout | COD via JNT: 7.85%, a median 9 days, 1 of 6 unpaid past grace; MoMo: 1.23%, within 3 days. VPBank's QR costs more than VietQR; it wins only if it pays out within 1 business day and carries the order reference (A-02), and VPBank publishes no settlement time |
| MCH-018, store | Keep (`KEEP_NO_SUPPORTED_ALTERNATIVE`) | POS, SmartPOS or SoftPOS | 0.77%, all 14 paid on time; no rule finds a better option |
| MCH-018, whole merchant | Add a separate business account (`ADD_SEPARATE_BUSINESS_ACCOUNT`) | None shown for merchant-level advice | Owner top-ups or unexplained credits mix business and personal money (PP01) |
| MCH-011, own website | Change provider: offer COD buyers VietQR, which the channel already takes (`CHANGE_PROVIDER_COD_TO_PREPAID`) | MerchantQR with a QR per order, published 0.30% before VAT; EcomPay at checkout | 1 of its 5 COD orders unpaid past grace; carriers 2.44% to 3.07%, paid in 11 days; e-wallets 1.20% to 1.50%. VPBank's QR costs more than VietQR; it wins only if it pays out within 1 business day and carries the order reference (A-02), and VPBank publishes no settlement time |
| MCH-011, Shopee and TikTok Shop | Keep (Shopee `KEEP_NO_SUPPORTED_ALTERNATIVE`; TikTok Shop `KEEP_SOUND`) | None replaces marketplace escrow | TikTok Shop's 11.91% is the price of selling there, not of collecting; all 20 orders were paid on time |

### F.2 Worked examples

Dataset observations: records, amounts and dates from the data package, with the findings `mra assess` gives. The case fixes ORD-00047, ORD-00373 and ORD-02186; the team chose ORD-02095, a household business whose books are wrong and money right, and the edge case ORD-01482 and ORD-01483. Examples 1 to 4 are the four demonstration situations (BR-30) and example 5 the edge case; the channel view of BR-31 is the verdicts table of F.1.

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
| Bookkeeper | The primary user: the person who does the books, whether the owner, an in-house accountant or an outside accounting service (người làm sổ sách). The diagrams' "reconciliation accountant"; called "accountant" in the product, the use cases and the API |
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
| Loss | An exception where the merchant is short or money is at risk (Thiếu hụt; Shortfall on the English screens) |
| Excess | An exception where the merchant holds money that is not its own, usually a customer's (Thu thừa; Overpayment) |
| Bookkeeping issue | An exception where the money is right and the books are wrong (Sai lệch sổ sách; Ledger mismatch) |
| Root-cause catalogue | The organisers' list of 22 codes (`reference/root_causes.csv`): 21 causes and `NONE` |
| Projection | The payout date and net of a payment the provider holds, computed on the same clock as if there were no hold, with no extra days; labelled as such (R-06) |
| Reporting convention | The data package's rule that places a cash day's shortage on one order of that day |
| Action amount | The value put to approval: the exposure for a claim, the amount returned for a refund, the correction for a book entry. Within one finding the largest component counts; across findings the amounts are added (R-27) |
| Work list | The order in which exceptions are handled, customer money first (R-26) |
| Match rate, effective fee, on-time rate | The measures of R-37 to R-39 (section 5.5) |
| Rule engine | Code, without AI, that computes every amount, date, match, candidate cause and exposure |
| Agent | The AI that investigates each exception with read-only tools, names the cause it finds, explains it and drafts the letter to the partner or customer; the action and the amount put to approval are the rule engine's, and it decides nothing |
| Checker | Code that rejects unsafe agent output before a user sees it (R-34) |
| Rules-only mode | The product running without a model, labelled as such |
| Determination | A named person's record of which reading of conflicting evidence holds |
| Consent | The merchant owner's recorded permission for one stated purpose of sharing (R-44) |
| Verified revenue statement | Sales credits verified against payouts for a period, receivables not yet due and open differences, prepared for a financing conversation behind consent. Not built in the MVP |
| VPBank alternative | The closest VPBank service shown beside a recommendation that names or keeps a non-VPBank service (Case §6.3) |
| Business process (BP-01 to BP-04) | The four To-Be processes: reconciliation and exception handling; channel analysis and recommendations; merchant consent; bank access to a merchant's insights |
| Market fact, dataset observation, inference, assumption | The four labels of the paragraph "Labels" in Document control |
| BPS | Basis points: 100 BPS are 1% |
| BRD | Business Requirements Document |
| CapEx | Capital expenditure: the one-off cost of building the product |
| CASA | Current account and savings account: the bank's low-cost deposit balances |
| COD | Cash on delivery |
| FTE | Full-time equivalent: the working time of one full-time person |
| MVP | Minimum viable product |
| NPV | Net present value, here at the case's 12% yearly discount rate |
| OpEx | Operating expenditure: the yearly cost of running the product |
| Period revenue | The selling price, VAT included, of the orders neither cancelled nor returned, without buyer-paid shipping and platform subsidy, which are shown as separate lines (BR-48) |
| POS | Point of sale: the in-store channel |
| RM | Relationship manager, the bank's contact for a merchant |
| ROI | Return on investment: (income less cost) ÷ cost |
| SLA | Service level agreement: the payout time a contract gives, in business days |
| SME | Small and medium-sized enterprise |
| VAT | Value-added tax |
| VND | Vietnamese dong; all money in this document is whole VND |
| WEB | The merchant's own website, as a sales channel |

### G.2 Codes

| Code | Stands for | Where defined |
|---|---|---|
| PP01 to PP05, PB | Pain point of the merchant (PP) and of the bank (PB) | Section 1.3 |
| UN | User need | Section 2.2 |
| BP- | Business process of the To-Be | Section 3.2.2; Appendix D.2 |
| BR- | Business requirement | Sections 4.2, 4.3 |
| F01 to F20 | Feature: F01 load data; F02 limit data by merchant; F03 mask buyer data; F04 money due; F05 date due; F06 match and classify; F07 money that should wait; F08 rank exceptions; F09 verify the cause; F10 proposal and evidence; F11 approve or return; F12 history; F13 non-sales credits; F14 results by channel; F15 channel advice; F16 VPBank option; F17 consent; F18 partner feeds; F19 RM page; F20 follow a case to close. P1 built; P2 (F18, F19) roadmap | Section 4; `docs/requirements/rtm.md` |
| UC- | Use case | `docs/requirements/use-cases.md` |
| B- | Binding rule, given by the case or the contract file | Section 5 |
| R- | Rule or parameter chosen by the team | Section 5; Appendix E.1 |
| A- | Assumption | Section 6.3 |
| RK- | Risk | Section 6.4 |
| S, N | Market source | Appendix H |
| RN | Research note of the team: RN08 the dataset study, RN10 AI running cost | `docs/research/08-dataset-study.md`, `10-model-cost.md` |
| Case §n | Section n of the organisers' case; "Case Appendix A, B, C" are the case's appendices | The case |
| ORD-, MCH- | Order and merchant identifiers of the data package | The data package |

## Appendix H. Sources

### H.1 Market sources cited

S codes come from the team's market research of 10 December 2026 (`docs/research/09-market-research-sources.csv`) and N01 to N39 from that of 15 December 2026 (`docs/research/11-market-sme-multichannel-sources.csv`), where each row also records the access date and what the source supports. N40 to N68 were read on 21 December 2026; S50, N25 and N33 were opened again on 22 December 2026 to confirm the figures section 1.1 takes from them; S67, S68 and N69 were read on 22 December 2026. Each web address leads to the page read, or to an archived copy where noted; the titles of the S sources and of N01 to N39 are in those lists.

| Id | Publisher | Date | Web address |
|---|---|---|---|
| S01 | Viet Nam News | 30 Dec 2025 | https://vietnamnews.vn/Economy/1732871/viet-nam-sees-strong-e-commerce-growth-in-2025.html |
| S09 | Tạp chí Kinh tế - Tài chính | 17 Dec 2025 | https://nghiencuu.tapchikinhtetaichinh.vn/thanh-toan-trong-thuong-mai-dien-tu-tai-viet-nam-xu-huong-chuyen-dich-thuan-loi-rui-ro-va-ham-y-chinh-sach-huong-toi-giai-doan-2026-2030-131998.html |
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
| S63 | SePay (vendor) | undated | https://sepay.vn/en/tai-khoan-ao-theo-don-hang.html |
| S67 | Vietbank | 15 Jan 2026 (applied from) | https://static.vietbank.com.vn/web/CardWebsite/support/dieu-khoan-dieu-kien-dich-vu-thanh-toan-the/dieu-khoan-dieu-kien-dich-vu-thanh-toan-the.pdf |
| S68 | Techcombank | undated | https://techcombank.com/content/dam/techcombank/public-site/documents/mb20-qtcard09-dieu-khoan-va-dieu-kien-smartpos.pdf |
| N01 | Caselaw.vn (law text) | 26 Aug 2021 | https://caselaw.vn/van-ban-phap-luat/408197-nghi-dinh-so-80-2021-nd-cp-ngay-26-08-2021-cua-chinh-phu-huong-dan-luat-ho-tro-doanh-nghiep-nho-va-vua |
| N02 | Statistics Office | 6 Oct 2026 | https://www.nso.gov.vn/wp-content/uploads/2026/10/Sach-trang-doanh-nghiep-Viet-Nam-nam-2026.pdf |
| N03 | VECOM | 27 May 2026 | https://vecom.vn/bao-cao-chi-so-thuong-mai-dien-tu-viet-nam-2026 (survey figures: the full report linked there, Figures 9, 15, 16, 31 and 40) |
| N04 | Sapo (vendor) | 30 Jan 2026 | https://www.sapo.vn/blog/buc-tranh-kinh-doanh-2025 |
| N06 | VCCI | 4 May 2026 | https://www.vcci.com.vn/news/tu-9-5-tiktok-shop-tiep-tuc-tang-bieu-phi-voi-nha-ban-hang |
| N08 | VCCI | 23 May 2026 | https://vcci.com.vn/tin-tuc/san-thuong-mai-dien-tu-dua-tang-phi-day-nguoi-ban-hang-vao-the-kho |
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
| N31 | VPBank | 1 Jan 2026 | https://www.vpbank.com.vn/uu-dai/sme/mot-ma-qr-quan-ly-da-phuong-thuc-thanh-toan |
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
| N55 | VOV | 29 Jun 2026 | https://vov.vn/phap-luat/dung-app-tao-thong-bao-chuyen-tien-gia-de-lua-nhieu-chu-cua-hang-post1310631.vov (archived copy: https://web.archive.org/web/20260630070759/https://vov.vn/phap-luat/dung-app-tao-thong-bao-chuyen-tien-gia-de-lua-nhieu-chu-cua-hang-post1310631.vov) |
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
| N69 | Sapo (vendor help) | undated | https://help.sapo.vn/xem-bao-cao-chi-phi-kenh-shopee |

### H.2 Organisers' material and team documents

| Name | Document |
|---|---|
| Case | Official Round 2 case study, Topic 2: AI Merchant Revenue Assurance Agent (11 pages). Binding sources, in order: the published clarifications log, the case, the data package (Case §9) |
| Data package | The organisers' synthetic dataset: 40 merchants, 2,400 orders, contracts, root-cause catalogue, practice set of 50 orders, VPBank merchant-services snapshot |
| Team documents | `docs/proposal/architecture.md`, the design of the MVP; `docs/generated/figures.md`, `rules.md` and `agent-eval.md`, every dataset figure, every parameter and the agent's measured results, produced by the product; research notes `docs/research/08-dataset-study.md` (RN08) and `10-model-cost.md` (RN10); the business case, `docs/business/financial-model.md` and `.xlsx` |
| Requirements | `docs/requirements/use-cases.md`, use cases and user stories with acceptance criteria (deliverable 4); `docs/requirements/rtm.md`, from each case requirement to features, screens, tests and owners |
| Diagrams | `docs/diagrams/`: the Business Flow Diagram (deliverable 3), `REVIA-BPMN-as-is.pdf` and `REVIA-BPMN-to-be.pdf`, shown in Appendix D; `REVIA-business-flow-as-is.pdf` and `-to-be.pdf`, the same journey from the AI's role |
