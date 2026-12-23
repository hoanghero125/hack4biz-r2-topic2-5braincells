# REVIA: AI Merchant Revenue Assurance Agent. Business Requirements Document (BRD), Hack4Biz Round 2, Topic 2

## Document control

| **Item** | **Detail** |
|:---|:---|
| Version | 1.15 |
| Date | 23 December 2026 |
| Status | Final for submission |
| Version history | 1.15: a pilot test for the agent, VPBank's fee offers, the results of MCH-018 and MCH-011 in text, what the agent adds stated first. 1.14: what the agent adds counted, most figures moved to the appendices. 1.10 to 1.13: executive summary, pilot gates, VPBank's published terms, sensitivity. Earlier versions: the repository's history |
| Figures | From the rule engine and the stored agent runs on the data package, frozen 18 December 2026 (H.2) |
| Case sponsor | VPBank |
| Product name | REVIA, short for Revenue Intelligence Assistant |

**Labels.** A market fact has a source code, such as [S26], dated in Appendix H; a dataset observation comes from the organisers' synthetic data and is never a market rate (Case §4); an inference is a conclusion no source states; an assumption has an A- id. Money is in VND. The bookkeeper is the primary user; the rule engine is code, without AI, that computes every figure; the agent is the AI that investigates and explains. Every order has one of three statuses: matched; not yet due (in transit), which the case calls a delay and which needs no action; or exception.

Glossary: Appendix G; "Case §n": a section of the case; Appendix A maps the case to this document. Short on time: sections 0, 1.3, 3.2.3 and 7.4, and Appendix F.1.

**Evidence standard.** Every market figure has a dated source (Appendix H), and what would weaken each pain is kept beside it (B.2). VPBank's figures come from its published documents and the press, not from internal data. The sources give no Vietnamese figure for how much money sellers lose, or how often, so this document claims none; the pilot measures both from sellers' own records (B.4).

## 0. Executive summary

**Context.** Household businesses and micro enterprises in Vietnam sell through two to four channels and are paid by marketplaces, carriers, wallets, gateways, bank transfer and cash. Each holder of the money deducts its own fees and pays on its own schedule. Since 1 January 2026 households declare actual revenue instead of paying a lump-sum tax, so they must know both what they sold and what reached them.

**Problem.** Money reaches the bank net of fees, often late, mixed with other receipts and often without an order reference. The bookkeeper sees that totals differ, but not which orders are affected, whether the money is late or lost, whom to claim from, or whether only the books are wrong. The tools we reviewed each cover part of this, some of them several sources at once; we saw none that gives every difference a cause, an approver and a close (Appendix C). VPBank sees the credit, not the order or the fee behind it.

**Solution.** REVIA runs the case's four capabilities, Analyze, Forecast, Evaluate and Recommend, end to end, with cash on delivery as its first focus. It tells the seller which money to claim, wait for or give back, and which entry to fix. Rules compute what each order should pay and when, and every amount at stake. An AI agent reads the same records without being told the rules' cause, weighs rival explanations, and writes the explanation and the letter; a checker refuses answers that cite facts or figures not in the records. A named person approves each action; REVIA never pays, books or sends anything. The merchant gets claims it can evidence, repays each customer once and can trace its revenue to orders. VPBank gets sellers with a reason to collect and keep their money with it; new deposits are the larger part of its income (7.4).

| **Result on synthetic data** | **Figure** |
|:---|:---|
| Orders checked | 2,400: 1,813 matched; 220 not yet due (in transit), none chased; 367 exceptions, each with a cause, an amount and an owner |
| Net amount and payout date against the practice set | 50 of 50 on both |
| Owed to merchants | VND 62.57M, of which 43.48M by contract (parts: figure 6) |
| Customers' money, handled first | VND 17.44M net, on 30 orders |
| Agent's first answer, not told the rules' cause | Same cause as the rules in 335 of 367 (91.3%). Approvers see its text on 333, of which 108 add a step, entry or question. On 320 orders with nothing to claim it chased none |
| VPBank's NPV over three years, on assumptions | +VND 3.3 billion base; −8.9 billion low; +83.5 billion high |

## 1. Market context, target segment and problem statement

### 1.1 Market context

#### 1.1.1 Multi-channel commerce and payment landscape in Vietnam

E-commerce reached USD 38.5 billion in 2025, up 21% on the year before [N03]; the 4 large marketplaces sold about 442 trillion VND in the first 9 months of 2026, up 44.47% [N33]. Out of all enterprises that VECOM surveyed, 52% sell on social networks, 46% on their own website and 25% on marketplaces, so many use several channels. They take transfers (91%) and cash (85%) more than e-wallets (27%), and 77% of online consumers use cash on delivery [N03]. Someone else holds the money between sale and bank: TikTok Shop settles 1 to 15 days after delivery [N45]; GHTK remits COD three times a week to monthly [N46]; a personal VietQR transfer carries no order reference [N58].

#### 1.1.2 Revenue reconciliation challenges

Data is spread over systems: 61.2% of 150 northern SMEs find theirs hard to integrate [N48]. Each holder nets its deductions first, and they change: in May 2026 Shopee raised its card-payment fee to 6% from the 1st and TikTok Shop its transaction fee to 6% from the 9th, and Lazada announced 6% from the 26th [N44, N06, N08]; Shopee itself put off a further fee programme after the competition authority asked it to review the basis and effects [N51]; a ministry draft puts reference fees at 25.5% to 34.3% of order value [N47]. The matching is done by hand or bought: a firm advertises for an accountant to match four marketplaces' payouts with bank statements [N49]; a service sells it to households [N68]. Control now has dates: Resolution 198/2025/QH15 ended lump-sum tax from 1 January 2026 [N70], Decree 68/2026 of 5 March guides the declaration of actual revenue [S15]; Decree 141/2026 of 29 April raised the revenue on which a household pays no tax from VND 500 million to VND 1bn a year [S16, N76], and households with 2026 revenue of VND 1bn or less notify it by 31 January 2027, summing every channel [N41, N23].

#### 1.1.3 Relevance to VPBank

A statement line shows a credit, not the order or fee behind it, and money a carrier, wallet or platform holds is not on it (Case Appendix C). Banks want to lend to households but lack reliable data [N66]. VPBank reports about 200,000 SME customers, a 2026 pillar on its merchant ecosystem and a household package [S26], and a memorandum with the Tax Department to serve over 5.4 million household businesses [S50]; MB lends on sales revenue in transit [N25]. **Inference:** showing where every channel's money is gives the seller a reason to keep its account at the bank (section 7.3).

### 1.2 Target segment and selection rationale

#### 1.2.1 Target segment profile

| **Dimension** | **Target segment** |
|:---|:---|
| Business type | Household businesses and micro enterprises (at most 10 insured staff and VND 10bn revenue in trade [N01]); over 1 million households and individuals and over 104,000 enterprises trade online [N23]; 67.1% of 838,753 enterprises are micro [N02] |
| Sales channels | Two to four of: a marketplace, the own website, a food-delivery app, a store |
| Payment methods | Cash on delivery first, as a QR made for the order can replace it (F.1). Then escrow, e-wallets, gateways and food delivery, where a third party also holds the money and nets fees. Cash and transfers are checked too: the books close only with every channel |
| Operational characteristics | No finance team; books kept by the owner, relatives or a service [N18]; VND 0.6bn to 2.4bn revenue a year in the business case |
| Current reconciliation practices | Spreadsheets each period; bank alerts and cash checked daily (section 3.1) |
| Key challenges | PP01 to PP05 (section 1.3) |

#### 1.2.2 Segment selection rationale

**One job, two legal forms.** The customer is a seller with no finance team, paid through two to four channels. Some are registered as households, others as micro enterprises; the work is the same: tie each order to the money that arrived.

| **Where each appears** | **Household business** | **Micro enterprise** |
|:---|:---|:---|
| Why now | Declares actual revenue since 1 January 2026 | More orders, fees and holders to follow (**inference**) |
| In the data | 16 merchants, 12 in the data's micro size class | None: the 24 companies are small or medium and test the flow, not the segment |
| In the business case | Upside, not counted: no source counts VPBank's household customers | Counted, as a share of VPBank's SME customers |
| In the demonstration | ORD-02095 (MCH-030), the team's choice | MCH-018 and MCH-011, fixed by the case, are larger companies |

**Severity:** the tax authority holds e-commerce data on over 1 million households and individuals [N23]. **Limited resources:** most enterprises are micro and may outsource their books [N02, N18]. **Test data:** the 16 household merchants test the flow on the segment, the 24 companies outside it; the data says nothing about how often sellers meet these problems and is no reason for the choice. As the data tests households and the business case prices micro enterprises, the pilot takes both. **VPBank's reach:** its SME base and household package [S26, S50]. **Feasibility:** one reconciliation serves both. **Rejected:** retailers with an accountant (most enterprises are micro [N02]); households only, because more than 2.5 million, individuals included, earn under VND 1bn a year and only notify their revenue [N65], so PP01 weighs less on them.

### 1.3 Key pain points and supporting evidence

**Inference:** data spread over systems is the common root cause. The sources below document how each pain arises; how often it hits these sellers is for the pilot to measure (B.4). An unattributed press estimate puts this work at one to several hours a day for busy shops [N39]. Dataset evidence illustrates (B.3). Figure 1 places each pain on the way from sale to bank.

![Figure 1. How sales money reaches the bank account, and where each pain arises](figures/figure-01.png)

*Figure 1. How sales money reaches the bank account, and where each pain arises*

| **ID** | **Pain point** | **Root cause** | **Market evidence** | **Dataset evidence** | **Business impact** |
|:---|:---|:---|:---|:---|:---|
| PP01 | **Revenue must be declared as the sum of every channel but cannot be rebuilt from net, mixed receipts** | Money arrives net, mixed with owner top-ups | Actual revenue declared since January 2026 [N41, N70]. In Đắk Lắk, 31 cases of e-payments above declared revenue came to VND 487M of back tax and fines [N50] | VND 320,000,000 of owner top-ups beside VND 1,186,712,039 of sales credits | Wrong declaration; back tax and fines |
| PP02 | **Money sits with carriers, platforms and wallets for up to a month, and no single view shows what is overdue** | Each holder has its own cycle; late and not-yet-due money look alike | COD remitted up to monthly [N46]; payouts held up to 30 days [N45]. In 2026 police charged delivery staff with keeping collected COD: VND 263,879,624 [N72], 34 orders [N73]; who bore the loss is not reported | ORD-00047 79 days late; 65 orders overdue, 220 not yet due | Cash stuck, or lost if the holder fails |
| PP03 | **A personal VietQR transfer carries no order data, so money cannot be tied to sales** | Personal transfers, lump or short payments, differing references | About 15 million VietQR transfers a day, of all kinds [S57]; unlike VietQRPay, a personal one shows no order data [N58] | 25 transfers without an order code, unpaid in the books (REVIA ties all 25); 8 pairs of orders naming one payment, VND 7,419,000 | Goods shipped unpaid, or a paying customer chased |
| PP04 | **Fees are deducted before payout and rose on the marketplaces in May 2026, so deductions go unchecked** | Netted deductions; changing terms; books still balance | [N44, N06, N08, N51]; reference fees 25.5% to 34.3% of order value [N47]. Against: [N52] | 45 shortfalls averaging VND 25,000; 15 outdated book rates, no claim due | Overcharges unseen, or correct ones disputed |
| PP05 | **A cancellation or return spans four records, so refunds go wrong** | Refund, fees, books and chargeback in different systems | Refunds led consumers' e-commerce complaints to the competition authority, 31 of 144 in January to September 2025 [N57]; complaint clock [S20] | 30 orders hold VND 17,436,254 of customers' money | Complaints; revenue over-declared |

**PB, the bank's pain:** the bank sees the money, not the orders, so it advises without evidence and has no verified revenue to lend on [N66]; from the case.

### 1.4 Current solutions and market gaps

| **Pain point** | **Current solutions** | **Gap** | **Desired state** |
|:---|:---|:---|:---|
| PP01 | Sapo reconciles withheld tax [N54]; KiotViet free books [N60]; A2X splits payouts [N24] | From orders or tax; A2X works from payouts, but its page does not mention Shopee | Period revenue per channel from money received |
| PP02 | Sapo and MISA eShop flag delivered orders not yet paid [N11, N53]; Nhanh.vn its own COD [N62]; BigSeller estimates settlement [N63] | Marketplaces and carriers only; wallets and gateways not seen, nor the merchant's own contract date with grace | Each order's amount, date and holder; alert after grace |
| PP03 | SePay per-order virtual accounts [S63]; SeABank a QR per order [N26]; VPBank a dynamic QR per order [S25] and matching with its own account [N30] | New orders only; untied credits left to a person | Each credit tied, or shortlisted for a person |
| PP04 | VAR eCOM, Đình Đại check fee tables; MISA's page says order software flags wrong fees [N52, N59, N53] | Public tables, not the contract in force; overcharge not told from outdated book rate | Each deduction against its contract line |
| PP05 | MISA's page says order software flags unpaid refunds [N53] | No tool found follows the four legs [N56] to close | Customer first; closed when all four legs are done |

**Inference:** tools exist for each part, but we saw none that gives each item a cause, an approver and a close (Appendix C). For VPBank, REVIA is a layer on Shop Thịnh Vượng Pro [N30].

### 1.5 Problem statement

Multi-channel household businesses and micro enterprises are paid through marketplaces, carriers, wallets, gateways and their own till, each holder deducting fees and paying on its own schedule. The money reaching the bank is net, late, mixed with non-sales credits and often without an order reference, yet the seller must declare gross revenue and repay customers exactly. Money goes unrecovered, customers are repaid late or twice, and revenue is declared wrongly. The unmet need is one view across every holder of the money that explains each difference, proposes an action for a named person to approve, and follows it until money and books agree.

## 2. Stakeholders and user needs

### 2.1 Stakeholder identification

| **Stakeholder** | **Stakeholder type** | **Role and responsibility** | **Main concern** |
|:---|:---|:---|:---|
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

| **User need ID** | **Stakeholder** | **User need** | **Related pain point** |
|:---|:---|:---|:---|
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

The Business Flow Diagram (Case §8, deliverable 3) is a separate file of the submission: the business analyst's As-Is and To-Be drawings, whose "accountant" is the bookkeeper. Figure 4 shows where rules, AI and people act.

### 3.1 As-Is business process

Figure 2 shows today's work (in words: Appendix D). Step 1 covers stages 1 and 2 of the case's journey, step 2 stages 3 and 4, step 3 stages 5 to 7; stage 8, tax, uses the revenue of step 2.

![Figure 2. Today's work in three steps, and where each breaks](figures/figure-02.png)

*Figure 2. Today's work in three steps, and where each breaks*

### 3.2 To-Be business process

#### 3.2.1 Proposed solution overview

REVIA takes the bookkeeper from seeing a difference to settling it, through Analyze, Forecast, Evaluate and Recommend (figure 3), and never executes (BR-23).

![Figure 3. REVIA's four capabilities](figures/figure-03.png)

*Figure 3. REVIA's four capabilities*

#### 3.2.2 To-Be process description

**System:** code; the rule engine computes, the product records, checks and blocks. **AI:** the agent weighs evidence, names what is missing and writes; it decides nothing. **Human:** a named person decides. Figure 4 shows who acts at each step; Appendix D.1 gives the detail.

![Figure 4. Who acts at each step of the To-Be process](figures/figure-04.png)

*Figure 4. Who acts at each step of the To-Be process*

#### 3.2.3 What the agent adds, measured

Rules find only the patterns written in advance. The agent is a second reader: it investigates payment, payout, bank and book records without being told the rules' answer, tests rival causes, and writes for the approver. Some facts it reads are comparisons made in code, such as whether a contract row is superseded. No amount comes from it.

| **Case** | **Rules alone** | **With the agent** |
|:---|:---|:---|
| ORD-01482 and ORD-01483, one payment | Two possible links in general terms, to a person | Names both orders and the records for and against each link, leaves both open and asks the person one question |
| ORD-00047, COD unpaid | A fixed sentence for the cause, the record ids, VND 418,460 and a standard claim letter | Rules out a provider paying late, because a carrier holds this cash; says when the order was delivered, what was collected and when it was due |
| ORD-02095, books wrong | "The records point to a fee table that no longer matches the contract on this order"; correct the entry | "MoMo charged a fee of 25.170 ₫ for order ORD-02095, exactly as the new contract CTR-0343 says"; correct the entry and update the fee table, so that later orders book right |

**What the agent adds.** On 333 of the 367 exceptions the approver reads the agent's explanation and, where a letter is due, its draft if that passes every check. In 108 of those 333 (32%) it also gives something the rules' text leaves out: in 58 a further step, such as updating the fee table or tracing the cashier's shift; in 35 the book entry that goes with the action; in 15 the question which of two named orders a payment belongs to. These steps come from the case's own catalogue of causes.

**How far it agrees.** The rules apply the contract, so on this data agreement is the result to expect. The first answer, given without the rules' cause, is the measure we report: the same cause in 335 of 367 (91.3%), another in 16, no opinion in 9, the wrong form in 7. The checker holds an answer to the actions allowed for the rules' cause, so none of the 16 reached an approver. The 140 doubtful cases were asked again on the larger model, in a new investigation told neither the rules' cause nor why the first answer was refused; all 140 named the rules' cause, which we do not count as agreement, as only doubtful cases are asked again. Had one still differed, the screen would say so and keep the rules' text (R-35).

**What the pilot adds.** Real records will hold patterns no rule covers. Whether the agent catches them, and whether approvers work better with it, is gate B of the pilot (7.4).

**What the checker stops.** Eleven checks read every answer. They refused 130 first answers, for a fact not in the records, a figure typed instead of cited, or an action the policy does not allow; the rules' text stands on 34 exceptions (Appendix D.2). Asked blind about 320 orders with nothing to claim, the agent proposed chasing money on none (7.1).

### 3.3 Key process improvements

| **Business activity** | **As-Is** | **To-Be** | **Expected improvement** | **Related pain point** |
|:---|:---|:---|:---|:---|
| Payment matching | By hand from bank alerts | Both ways by reference; untied credits shortlisted | No paying customer chased | PP03 |
| Settlement tracking | Payouts checked on arrival | Date per order from contract; holder and age; exception after grace | Overdue flagged the day after grace | PP02 |
| Fee verification | Accepted as netted | Each fee from the contract line in force | Overcharge claimed; book rate corrected, no claim | PP04 |
| Exception investigation | Partner called | Catalogue cause, exposure, agent's explanation | Cause, owner, amount before contact | PP02, PP04 |
| Refund management | On complaint | Customer money first; four legs to close | Repaid once, the amount paid | PP05 |
| Revenue reconciliation | Rebuilt by hand | Revenue from money received, non-sales apart | Revenue traced to orders | PP01 |
| Channel evaluation | No combined view | One verdict per channel, VPBank beside | Choice on own evidence | PP02–04, PB |

## 4. Business requirements and their priority

### 4.1 Requirement prioritisation method

| **Priority** | **Definition** | **MVP treatment** |
|:---|:---|:---|
| Must have | Required by the case, or core reconciliation fails without it | Built; two stories in part (6.2) |
| Should have | Expected by the assessment or the team's design | Built within the agreed scope |
| Could have | Useful, not required | Not built this round |
| Won't have | Not this round | Roadmap |

BR-48 and BR-49 are Should because the case names them only in its Appendix C; both are built. BR-48 answers PP01. Case source in brackets; acceptance criteria: Appendix F.1. **Screens:** 1 Sign in, 2 Overview, 3 Orders, 4 Case file, 5 To do and proposals, 6 Receivables, 7 Untied credits, 8 Period revenue, 9 to 11 Channel analysis, 12 Businesses (bank staff).

### 4.2 Functional business requirements

| **BR ID** | **Business requirement** | **Related user need** | **Priority** | **Feature ID** |
|:---|:---|:---|:---|:---|
|  | **4.2.1 Data intake and preparation** |  |  |  |
| BR-01 | A UI runs the whole workflow end to end (§6.1) | All | Must | All |
| BR-02 | Runs on the data package, integrations simulated (§6.1) | All | Must | F01 |
| BR-08 | Non-sales credits classified; unknown ones flagged (§6.2) | UN07 | Must | F13 |
| BR-39 | Screens in Vietnamese with an English switch (Part C) | All | Should | All |
|  | **4.2.2 Analyze: reconciliation and performance analysis** |  |  |  |
| BR-03 | Match rate per merchant and channel (§6.2) | UN09 | Must | F14 |
| BR-04 | Deductions and effective fee, taken and contractual (§6.2) | UN04, UN09 | Must | F14 |
| BR-05 | Settlement speed: median, maximum, on-time rate (§6.2) | UN02, UN09 | Must | F14 |
| BR-06 | Unresolved differences by kind (§6.2) | UN04 | Must | F14 |
| BR-07 | Open exposure and ageing by holder, never netted (§6.2) | UN02 | Must | F14 |
| BR-48 | Period revenue from money received; not a tax return (App. C) | UN07 | Should | F14 |
|  | **4.2.3 Forecast: expected receipts and settlement dates** |  |  |  |
| BR-09 | Net and payout date per order, contract line shown (§6.2) | UN02 | Must | F04, F05 |
|  | **4.2.4 Evaluate: transaction matching and exception detection** |  |  |  |
| BR-10 | Expected against payments, payouts, bank and books (§6.2) | UN01, UN02 | Must | F06 |
| BR-11 | Each order matched, not yet due or exception; each exception loss, excess or bookkeeping issue (§6.2) | UN03, UN04 | Must | F06, F08 |
| BR-33 | At least one "no action, wait" case, with its re-check date (§7, §8) | UN03 | Must | F07 |
|  | **4.2.5 Evaluate: root cause investigation** |  |  |  |
| BR-12 | A catalogue root cause per exception; overcharge told from outdated book rate (§6.2) | UN04 | Must | F09 |
| BR-13 | Exposure sized with an audit trail (§6.2) | UN04 | Must | F09 |
| BR-36 | Conflicting evidence to a person; no customer contacted first (§7) | UN01, UN08 | Must | F09 |
|  | **4.2.6 Recommend: resolution and evidence preparation** |  |  |  |
| BR-14 | Proportionate action; no claim if only books are wrong (§6.2) | UN04 | Must | F10 |
| BR-15 | The accountable owner of each action (§6.2) | UN04 | Must | F10 |
| BR-17 | The evidence attached to each action (§6.2) | UN08 | Must | F10 |
| BR-18 | Customer-money cases first (§6.2) | UN05 | Must | F08, F10 |
| BR-38 | Legal complaint clock and refund target, labelled (App. C) | UN05 | Should | F10 |
|  | **4.2.7 Approval and case management** |  |  |  |
| BR-16 | The approval path of each action (§6.2) | UN08 | Must | F11 |
| BR-24 | Named approval per action; non-approval returns it with a reason (§6.4) | UN08 | Must | F11 |
| BR-25 | Second, different approver above VND 1,000,000 or for book changes (§6.4) | UN08 | Must | F11 |
| BR-49 | Each case followed to its close, with days open (App. C) | UN06 | Should | F20 |
|  | **4.2.8 Recommend: channel optimisation and VPBank alternative** |  |  |  |
| BR-19 | Per channel: keep, change provider, add or drop (§6.2) | UN09 | Must | F15 |
| BR-20 | Closest VPBank service beside any other, compared, with what would make it better (§6.3) | UN09, UN11 | Must | F16 |
| BR-21 | Every VPBank figure sourced and dated, or an assumption (§6.3) | UN11 | Must | F16 |
| BR-22 | VPBank ranked first only on equal evidence (§6.3) | UN11 | Must | F16 |

**Could:** BR-41 question box; BR-42 rules screen. **Won't:** BR-43 bank portfolio view (F19), BR-44 live connections (F18), BR-45 lending, BR-46 grouped small claims, BR-47 mobile app.

### 4.3 Non-functional requirements and business controls

| **Requirement group** | **Requirement (all Must)** | **BR ID** | **Feature ID** |
|:---|:---|:---|:---|
| Data privacy (UN12) | No buyer personal data in prompts, logs, screens or the video (§6.4) | BR-28 | F03 |
| Access control (UN12) | Never show one merchant's data to another (§6.4) | BR-29 | F02 |
| Auditability (UN08, UN12) | A hash-chained audit trail to source records and approvers (§6.4) | BR-26 | F12 |
| Explainability (UN08) | The agent works without the rule engine's answer; a checker blocks wrong output (Part C) | BR-35 | F09 |
| Evidence integrity (UN08) | No rule keyed to wording, identifier shape or row order (Part C) | BR-34 | F09 |
| Reliability (UN04) | A labelled rules-only mode when the model is unavailable (Part C; §9) | BR-37 | All |
| Consent management (UN10) | Record consent before verified revenue is used (§6.4) | BR-27 | F17 |
| Human oversight (UN12) | Propose, never execute (§6.4) | BR-23 | F10, F11 |

**Submission and demonstration requirements,** apart from the product: BR-30 the four demonstration situations (§7; Appendix F.2); BR-31 merchant view and channel advice for MCH-018 and MCH-011 (§7; Appendix F.1); BR-32 problem, records, method, finding and action connected (§7); BR-40 AI running cost (§8.2, Should; section 7.4).

## 5. Business rules and parameters

**B-** rules are binding (the case, its Appendix A, the contract file); **R-** rules are the team's where those are silent (Case §5.2), with the reason beside each; assumptions carry A- ids. "App." is an appendix of the case, "§" a section. A number missing from a series is a retired id. Every parameter, with its source, is in the team documents (H.2). The rules reproduce all 50 practice orders on net and date.

### 5.1 Settlement and calculation rules

In plain words: an order should pay its price less the seller's discount, plus subsidy and shipping, less each fee in the contract of that day; it is late only one business day after the promised date.

| **Rule ID** | **Business rule** | **Value / condition** | **Rationale / source** |
|:---|:---|:---|:---|
| B-01 | Cut-off | End of 2 December 2026, Vietnam time | App. A |
| B-02 | Business calendar | Monday to Friday, except 2 September 2026 | App. A |
| B-03 | Contract effective date | The contract row in force on the transaction date, marketplaces included | App. A, C |
| B-04 | Seller basis | `gmv_vnd` − `discount_merchant_vnd` | App. A |
| B-05 | Contractual net | Seller basis + platform subsidy + customer shipping − processing fee − commission − payout deduction − merchant shipping | App. A |
| B-06 | Processing fee | `percent_bps` (and `payment_fee_bps` on marketplaces) of the amount paid, plus `fixed_fee_vnd` | App. A |
| B-07 | Commission, payout deduction | `commission_bps`, `withholding_bps` on the seller basis; 150 bps (1.5%) for households on platforms is a sandbox term, not tax | App. A |
| R-13 | Penalty | Late order: penalty valid; on time: claim back | A late-delivery penalty has no basis when delivery was on time |
| B-08 | Rounding | Each fee half up to the VND | App. A |
| B-09 | Card rail | The rail whose fee equals the fee charged; else domestic | App. A |
| R-05 | Rail unknown | Domestic, labelled "Assumed" | Assumption A-04. 4 orders |
| R-01 | Capture | Status `success`; `collected_by_carrier` for COD | App. A dates a payout only from money taken |
| R-04 | Clock | Payment completion, else initiation; order time for COD | Package guidance |
| B-10 | Expected payout date | From the clock; at or after cut-off hour or on a non-business day, next business day; plus SLA business days | App. A |
| B-11 | COD settlement | Order time plus seven business days | Sandbox contract term |
| B-12 | No date | Without a capture or confirmed COD collection | App. A |
| R-12 | COD undelivered | Not yet due, no date, no action | Nothing collected |
| B-13 | Grace period | Overdue once the cut-off passes expected date plus one business day | App. A |
| R-06 | Held payment | Projected on the same clock and grace; labelled a projection | The case grants no extension |

### 5.2 Transaction matching and reconciliation rules

Matching runs order to money and money to order across payment, settlement, bank and books (BR-10); only a bank credit proves money arrived.

| **Rule ID** | **Business rule** | **Value / condition** | **Business reason** | **Checked on the data** |
|:---|:---|:---|:---|:---|
| R-02 | Reference | Gateway order reference equal to `channel_order_ref`, before the merchant's own link | The payout line carries the gateway's reference, so it ties money to order | 50 of 50; the other reading 48 |
| R-03 | Many-to-one | Two captures on one order: the earliest drives the date; all payouts count | A double charge must show, not cancel out | 15 double charges found |
| R-19 | Amount tolerance | 0 VND between contract and payout | A tolerance would hide small overcharges | 45 shortfalls, VND 25,000 on average |
| R-15 | Date tolerance | Transfer of equal amount 0 to 3 days after initiation; several fits go to a person | A short window limits false ties | 0 to 2 days seen |
| R-45 | Untied credit | Up to 5 transfer or VietQR orders from the 7 days before, within VND 1,000; a person confirms | Late payers, rounded sums; a list short enough to check | Not exercised: R-15 ties all 25 |
| R-08 | One-to-many | One payment tied to two orders: one exposure, provisional on the order the gateway's reference leaves unpaid (R-02); to a person | Either customer may have paid | 8 pairs, all in conflict |
| R-14 | Non-sales, unidentified credits | By counterparty: interest, fee, owner top-up, card-dispute debit, customer transfer; else flagged. Never dropped | Case App. C. Watching for suspicious transfers stays with the bank's anti-money-laundering function | Owner top-ups of VND 320M kept out of revenue |
| R-10, R-11 | Card dispute | Tied by the VND 100,000 charge within 120 days; text-only ties to a person | A debit names no order, so date and amount must fit | 15 of 15 debits |
| B-20 | Evidence; cash drawer | No rule on wording, identifiers or row order. A chargeback is tied by its amount, its date and the VND 100,000 charge, which ties all 15 in the data; where only its text could tie it, a person decides. A cash shortage sits on one order of the day, by the package's convention | Part C; the package's cash convention | 15 cash orders, labelled |
| R-36 | Not yet due (pending) after grace | Date to look again: the day after grace; no proposal; shown, not re-run | Not late before then | 220 orders, none chased |

### 5.3 Discrepancy classification and resolution rules

#### 5.3.1 Discrepancy classification

**B-15:** every exception maps to a code of `root_causes.csv`, whose loss stage is binding. **B-19:** money not yet due is never a loss. **R-21:** the kind follows exposure: above 0 loss, below 0 excess, 0 bookkeeping issue.

| **Status** | **Kind** | **Loss stage in the catalogue** | **Orders in the data** |
|:---|:---|:---|---:|
| Matched | None | None | 1,813 |
| Not yet due | None | In transit | 220 |
| Exception | Loss | At risk 143; realized 30 | 173 |
| Exception | Excess | Money that belongs to customers | 30 |
| Exception | Bookkeeping issue | Accounting 123; unapplied 25 | 148 |
| Exception, provisional | Loss on one order, bookkeeping issue on the other | Allocation: 8 payments that two orders claim, until a person decides | 16 |

#### 5.3.2 Root cause and resolution matrix

The catalogue's 20 exception codes, each with its orders in the data and its owner in the catalogue.

| **Root cause (orders)** | **Financial impact** | **Accountable owner** | **Recommended action** | **Required evidence** |
|:---|:---|:---|:---|:---|
| `SETTLEMENT_LATE` (25), `PROVIDER_HOLD` (15) | At risk: net past grace | Payment ops | Claim; send documents | Contract, date, capture |
| `COD_NOT_REMITTED` (25) | At risk: COD after carrier fee | Carrier ops | Claim from carrier | Shipment, fee, date |
| `FEE_OVERCHARGE` (15), `SHIPPING_OMITTED` (15), `PAYOUT_NETTING` (15) | At risk: excess fee, missing shipping, undue penalty | Payment or marketplace ops | Claim the difference | Contract line, payout, delivery |
| `DUPLICATE_CAPTURE` (15), `CANCEL_NOT_REFUNDED` (15) | Excess: customer money | Payment ops; finance | Refund what was paid, first | Captures or cancellation |
| `CHARGEBACK` (15) | Realized: debit and charge | Payment ops | Answer; book the debit | Debit, delivery proof |
| `PARTIAL_PAYMENT` (18), `FALSE_PAYMENT_SUCCESS` (15) | At risk: payable owed | Finance; payment ops | Collect; internal review | Order, payment status |
| `CASH_DRAWER_SHORT` (15) | Realized: shortage | Store ops | Internal review | Cash count |
| `TRANSFER_UNMATCHED` (25) | Unapplied: none | Bank reconciliation | Apply to the order it is tied to | Credit, order |
| `ORDER_MAPPING_ERROR` (16) | Allocation: provisional | Payment ops | Nothing until a person decides | Both orders, references |
| `FEE_NOT_ACCRUED` (30), `COMMISSION_NOT_ACCRUED` (25), `WITHHOLDING_NOT_ACCRUED` (15), `PLATFORM_SUBSIDY_MISSING` (18), `STALE_FEE_SCHEDULE` (15), `REFUND_NOT_SYNCED` (20) | Accounting: books only | Finance | Book correction, no claim | Payout, contract, journal |

#### 5.3.3 Open exposure and prioritisation

In plain words: money owed to the seller and money owed to customers are counted apart, and customers' money comes first.

| **Rule ID** | **Business rule** | **Value / condition** | **Rationale / source** |
|:---|:---|:---|:---|
| R-20 | Affected amount; no double count | Exposure = entitlement − money received; one primary cause per order by precedence; money in its window counts 0 | The same money is never claimed twice |
| B-14 | COD claim | Net after carrier fee | App. A |
| R-07, R-09 | Unpaid order; chargeback | The customer payable; the full debit | Package examples |
| R-40 | Open exposure | Owed and held never netted; refund owed is what the customer paid | Protects customer money |
| R-23, R-24 | Ageing | 0–30, 31–60, 61–90, over 90 days, from when it arose | Money in its window does not age |
| R-26 | Priority | Customer money; chargebacks; overdue COD; provider money at risk; customer debt or missing money; books; not yet due. Then amount, age | Case §6.2, Appendix C |
| R-29, R-30 | Refund target; legal clock; dispute documents | 7 days, "our target"; complaint clock 60 days, 30 and 5 working days; dispute documents 5 working days from the debit, estimated (A-18) | Team target [S42]; Circular 15/2024 [S20]; the shorter of two banks' terms [S67, S68] |
| R-22 | Small claims | One line each, not grouped, so a partner can answer each claim; grouping is roadmap (BR-46) | 45 cases, 44 groups |

#### 5.3.4 Case lifecycle and closure conditions

Figure 7 in Appendix D.1 shows the states of a case; the rules follow.

| **Rule ID** | **Business rule** | **Value / condition** | **Rationale / source** |
|:---|:---|:---|:---|
| R-46 | Opening; states | An action is drafted for each exception; on conflicting or thin evidence, no action until a person decides (may defer). Draft, awaiting approval, approved, sent, closed; a returned proposal goes back to draft (R-49); days open | A person settles conflicts |
| R-47 | Awaiting response; recovery | A person marks sent and records replies. A claim closes on one bank credit of the claimed amount from the party, on or after sending, that no other claim fits, or by an approver's reason | Only a bank credit proves money |
| R-48 | Refund and reversal | Closes when four legs are done or not applicable with a note: refunded once; fees recovered; books and invoice corrected; chargeback answered. A leg is done once; the books leg needs a second named person if only one approved | PP05, F20 |

### 5.4 Approval and governance rules

In plain words: one named person approves, two above VND 1,000,000 or when the books change, and REVIA itself never acts.

| **Rule ID** | **Business rule** | **Value / condition** | **Rationale / source** |
|:---|:---|:---|:---|
| B-16, R-27 | Single and dual approval | One named approver; two different ones above VND 1,000,000 or for a book change; never set by the model | §6.4 |
| R-28 | Named human approval | Owner, bookkeeper or a named second person; not bank staff or the agent. A shop with one owner names the relative who keeps the books or its outside service; until then the owner alone approves claims up to VND 1,000,000, and book corrections wait | §6.4 asks for two people and makes no exception |
| R-49 | Return with a reason and resubmission | There is no reject: an approver returns the proposal with a written reason to draft; the preparer resubmits; no approval carries over | §6.4 |
| B-17 | AI execution restrictions | Never executes, books or sends; a person exports and marks sent | §6.4 |
| R-32, R-34, R-35 | AI output control | Each case starts on Claude Haiku 5.5. The checker rejects typed figures, records not given, buyer data and actions outside the policy; one re-run on Claude Opus 5.5; then the rule engine stands, and the approver sees it when the two differ | Part C |
| R-50 | Audit trail | Every step hash-chained with person and time; the chain can be verified | §6.4 |
| R-44 | Merchant consent | Two purposes, "Payment channel advice" and "Financing pre-check"; the owner grants or withdraws each; each change recorded. The second purpose is for the roadmap: consent can be recorded, but nothing built uses it (BR-45) | §6.4 |
| R-43, R-51 | Data privacy and isolation | Buyer data never loaded; records scoped to one merchant | §6.4 |

### 5.5 Channel recommendation and VPBank alternative rules

In plain words: a channel is kept, changed, added or dropped on the merchant's own records, with VPBank beside it on published fees only.

| **Rule ID** | **Business rule** | **Value / condition** | **Rationale / source** |
|:---|:---|:---|:---|
| R-37 to R-39 | Channel measures | Match rate over due orders; effective fee over gross receivable beside contract; median days; on-time over paid plus unpaid past grace | Not-yet-due excluded |
| R-25 | Minimum sample | 5 orders; below it, low volume, no advice | Under 5, one order is 25% or more |
| R-41 | Keep, change, add, drop | First named rule that holds; thresholds Appendix E.1 | Case §6.2, Appendix C |
| B-18 | VPBank data source | Sourced and dated or labelled; never sandbox fees | §6.3 |
| R-42 | VPBank option | Beside each keep, change or add naming another service; compared on cost, from published fees only; settlement time shown apart, as information; what would make it better (services and fees: Appendix F.3) | §6.3; A-01 to A-03 |

On the data, 47 of 295 comparisons with a VPBank service could be ranked (figure 14). In 22 of the 45 where VPBank is dearer than the cheapest option, it still costs less than the merchant pays today (F.1). The reasons are in Appendix F.3.

## 6. MVP scope, exclusions, assumptions and risks

### 6.1 MVP scope

| **Dimension** | **Scope** |
|:---|:---|
| Target users | Bookkeeper, owner, second approver; bank staff on one consenting merchant |
| Dataset coverage | 40 merchants, 2,400 orders, 1 September to 2 December 2026 |
| Sales channels | POS, Website, Marketplace (Shopee, TikTok Shop, Lazada), food delivery |
| Payment methods | Cash, transfer, VietQR, card, e-wallet, gateway, COD, escrow |
| Functional coverage | Analyze, Forecast, Evaluate, Recommend; approval; follow-up; untied credits; money holders; period revenue; channel verdicts; consent |
| Integration scope | Data package loaded once; every integration simulated |
| AI capabilities | Investigates, names the cause, explains; computes and decides nothing |
| Human involvement | Confirm orders; settle conflicts; approve or return; send and mark; close; consent |

### 6.2 Exclusions and limitations

| **Category** | **Content** |
|:---|:---|
| Out of scope | Executing transactions; booking entries; replacing accounting software; tax returns; credit decisions; the bank's portfolio view; acquirer fraud signals, which need card data only the acquirer holds |
| MVP limitations | One batch run: no statement upload, live feeds or re-check after grace; replies typed in; maximum payout days on no screen (API only); built in part: the agent's and the rules' conclusions when they differ, listed run by run but not side by side (US-17); consent for financing, without its revenue statement (US-44); not built: routing hard cases straight to the larger model, question box, rules screen; no bank request dates for chargebacks in the data (R-30). Every credit is tied, so Untied credits lists none; a sent claim closes on its bank credit when new statement lines load, which the data, ending on 2 December 2026, has not yet exercised |
| Future enhancements | Live connections (F18); RM page (F19); provider-behaviour forecasts; lending on verified revenue; grouped small claims; mobile app |

### 6.3 Assumptions and dependencies

**How real data would arrive:** first the files a seller exports itself; then marketplace access the seller authorises; then sales software. Each route needs a data agreement and the owner's consent; the MVP simulates all of them. Synthetic data may go to the model provider (A-12). **Data quality:** real exception rate 5% against 15.3% in the data (A-07); readings of R-05, R-06, R-08 stand until the organisers answer (A-13). **Contracts:** rows by effective date (B-03); unknown card rails domestic (A-04), re-priced cards domestic debit (A-05); a small seller with no contract of its own would be checked against the marketplace's published fee table by effective date, labelled a market configuration. **Merchants:** the owner consents and names the second approver (A-17); household books follow the same flows (A-11); COD buyers accept QR or card (A-06). **VPBank's terms**: the standing fees apply, as the 0% offer ended on 26 November 2026 (F.3); the press reports that MerchantQR money arrives almost at once [S25], but VPBank's own pages publish no settlement time (A-01); a dynamic QR is created per order [S25], but no source says its reference comes back on the statement (A-02) or in reconciliation data (A-03); dispute terms are taken from two other banks (A-18). **Business case:** VND 26,000 per USD (A-10); inputs of Appendix E.2 (A-14). Now measured: AI cost, USD 0.0306 per exception (A-08), and second asks, 140 of 367 (38%, A-09).

**Before real data is used,** the pilot agreement has to settle who is controller and who is processor among the merchant, VPBank and the team; how long the model provider keeps prompts and where it processes them; deletion when a merchant withdraws consent; and a new review if the provider's terms change. Until these are signed, the pilot runs in rules-only mode (BR-37), so they cannot delay the baseline month; then the agent joins and faces its own test, gate B (7.4).

### 6.4 Risks and mitigation

| **Risk ID** | **Risk** | **Likelihood** | **Business impact** | **Mitigation** |
|:---|:---|:---|:---|:---|
| RK-01 | Incorrect matching | Low | Paying customer chased; loss missed | Zero tolerance; ambiguous fits to a person (R-15, R-45) |
| RK-02 | AI hallucination | High at first (3.2.3) | Wrong cause reaches approver | Rules compute figures; checker; rule engine stands (R-34, R-35) |
| RK-03 | Missing or conflicting evidence | Medium | Wrong party contacted | Nothing proposed until a person decides (R-08, R-46) |
| RK-04 | Incorrect fee configuration | Medium | Overcharge missed | Contract line in force applied; practice set 50 of 50 |
| RK-05 | Data leakage | Low | Legal breach; lost trust | Buyer data never loaded; tenant scope (R-43, R-51) |
| RK-06 | Unauthorised action | Low | Money or books changed unapproved | Never executes; dual approval; audit (B-17, R-27, R-50) |
| RK-07 | Low use, or little income per merchant | High | Negative business case | Pilot measures collections moved and income per merchant before the main spend (7.4) |
| RK-08 | Model unavailable | Medium | Investigation stops | Rules-only mode (BR-37) |
| RK-09 | Sellers fear sharing exposes their revenue | High | No data, no product | Works without sharing; consent per purpose, withdrawable; the screen says who sees what (R-44) |
| RK-10 | Marketplaces or rival vendors cut access | Medium | Channels go blind | Start from the seller's own files; depend on no single vendor |
| RK-11 | Real data sent to an AI abroad breaks data law | Medium | Fine; service stopped | The agent reads no names or buyer data; impact file within 60 days of the first transfer, Law 91/2025 [N74, N75]; rules-only mode if refused |
| RK-12 | A partner does not answer a claim | Medium | Money stays out; case stays open | Evidenced claim; days open shown; closable with a reason (BR-49, R-47) |

## 7. Success metrics and expected benefits

### 7.1 MVP success metrics

Measured on the data, which has no answer key for causes, so root cause is measured as agreement with the rules. Control test: on 220 orders not yet due and 100 clean look-alikes, asked without being told, the agent proposed chasing money on none; 6 got no valid answer. The repeat test is in Appendix D.2.

| **Metric** | **Definition** | **Target** | **Actual result** | **Measurement method** |
|:---|:---|---:|:---|:---|
| Contractual net accuracy | Practice orders with the organisers' net | 50 of 50 | 50 of 50 | Practice set |
| Expected payout date accuracy | Practice orders with the organisers' date | 50 of 50 | 50 of 50 | Practice set |
| Exception detection and classification | Exceptions with a catalogue cause | 367 of 367 | 367 of 367; as in the team's dataset study (H.2) | Rule run |
| Agreement with the rules on the cause | First answer, not told the rules' cause, names the same one | ≥ 90% | 335 of 367, 91.3% (95% interval 88.0 to 93.8%); 93.1% of the 360 in the required form | Agent evaluation |
| No-action correctness | Not-yet-due orders given an action | 0 | 0 of 220 | Rule run |
| Evidence completeness | Exceptions whose source records all exist in the merchant's own data | 100% | 367 of 367; 351 of 351 proposals | Control count |
| Approval compliance | Exports without the required approvals | 0 | 0: all 1,983 attempts to export, send or approve without the right approvals or role were refused | Control count |
| AI output reliability | Agent text shown after the checker refused it | 0 | 0: 130 first answers refused; agent's text on 333 of 367, the rules' on 34 | Agent evaluation |
| Audit integrity | Events that verify | 100% | 1,948 of 1,948; one event altered in a copy is found | Control count |
| Data protection compliance | Buyer data shown; cross-merchant leaks | 0 | 0 | Tests on the whole package |

### 7.2 Expected benefits for merchants

Measured in a pilot against each merchant's first month; until then, assumptions only (E.2).

| **Business benefit** | **Related pain point** | **KPI** | **Measurement method** |
|:---|:---|:---|:---|
| Reduced reconciliation time | PP01–PP05 | Hours saved | Weekly log against 6 hours (Case App. B); base 70% (A-14) |
| Improved settlement visibility | PP02 | Days to detect overdue (target: 1 after grace, R-36) | Grace end to flag |
| Reduced matching errors | PP03 | Wrong-match rate (baseline: first pilot month) | Overturned ÷ matched credits |
| Improved revenue recovery | PP02, PP04 | Amount recovered (assumed 0.15% of revenue, A-14) | Claims closed on a credit (R-47) |
| Improved refund management | PP05 | Days to resolve (refund target 7, R-29) | Cancellation to four legs closed |

### 7.3 Expected benefits for VPBank

**Offer (the team's proposal):** REVIA is free for the merchant; VPBank pays for it. Its first gain is deposits: a seller that sees all its money in one place has a reason to collect at VPBank and stay. Its share of the 0.3% QR fee, which the merchant pays, comes on top. In the base, new balances bring VND 13.5bn of the 24.3bn and QR fees 10.8bn. **Inference,** with only balances and QR fees sized (7.4).

| **REVIA capability** | **Merchant behaviour / operational change** | **VPBank benefit** | **KPI** |
|:---|:---|:---|:---|
| Cash flow visibility, period revenue | Keeps collections in a VPBank account | Deposits (CASA), retention | Added average balance; churn |
| Payment matching analysis | Takes a QR per order instead of COD or a plain transfer, so money arrives with its order | Collections | Share of collections moved to a VPBank QR |
| Channel recommendation | Sees VPBank's published fee beside today's cost, including where VPBank is dearer (F.1), and what would make it the better choice (F.3) | Acquiring | Conversion rate |
| Evidence preparation | Brings evidenced claims | Lower cost to serve | Handling time |
| Verified revenue with consent (roadmap) | Shares revenue for a purpose | Financing | Qualified leads |

### 7.4 Financial feasibility summary

Bank view over three years, VND bn; model and inputs: Appendix E.2.

| **Financial metric** | **Low** | **Base** | **High** |
|:---|---:|---:|---:|
| CapEx | 3.0 | 3.0 | 3.5 |
| OpEx, three years (fixed plus variable cost per active merchant) | 9.2 | 15.6 | 34.1 |
| Expected benefits (bank income) | 1.8 | 24.3 | 148.5 |
| Net benefits | −10.4 | +5.7 | +110.9 |
| ROI, % | −85 | +30 | +295 |
| NPV at 12%, VND bn | −8.9 | +3.3 | +83.5 |

**Feasibility.** The base case returns 30% over three years and pays back early in year 3; the low case does not pay back, so the spending is staged behind a pilot. In the base an active merchant earns the bank VND 810,000 a year, 450,000 from new balances and 360,000 from QR fees, and costs VND 221,000, of which VND 75,000 is AI at its measured cost. In the low case it earns VND 240,000 and costs VND 260,000: a reason to stop at the gate, not to scale. The base NPV falls to zero at 16.5% of collections moved to a VPBank QR (20% assumed), 15.5 days in the account (22.8 assumed) or VND 0.99bn of yearly revenue (1.2bn assumed). Neither income carries the base alone (figure 13). Merchants would gain about seven times what the bank earns (E.2).

**Pilot before the main spend.** The team proposes 200 merchants over 90 days, households and micro enterprises with much cash on delivery, on both sides of VND 1bn of yearly revenue. Days 1 to 30 only measure (B.4), the advice is live from day 31, and two gates are read on days 61 to 90. Before them VPBank risks at most VND 1.75bn: 1.0bn of the CapEx, two months of the build team (A-14), and up to 0.75bn to run the pilot, which is not in the three cases (E.2). The other VND 2.0bn waits for gate A.

**Gate A, the investment.** **We stop if an active merchant brings the bank less than VND 666,000 a year in new balances and fees together, or if fewer than 17% of collections move to a VPBank QR.** The fee counts at the published 0.3% even while an offer waives it, so a temporary waiver cannot fail the pilot; waived for good, about 30% would have to move. The share alone is not enough: at 17%, with only half of that money new to VPBank, the base NPV would be −VND 3.9bn. A pass holds for such sellers only (E.2).

**Gate B, the agent.** Once the agreements of 6.3 are signed, exceptions are split at random between the rules' text alone and the agent's. **The agent stays if approvers decide faster or reverse fewer decisions with it, make no fewer correct ones, and see no unsupported claim.** Otherwise REVIA goes on in rules-only mode (B.4). Neither gate has been run yet.

## Appendix A. Where this BRD answers the case

Every requirement of the organisers' case that the BRD or the business analysis has to cover, and where this document answers it. "§" is a section of the case.

| **Case requirement** | **Where answered** |
|:---|:---|
| §8.1: market context, target segment and problem statement | 1.1 to 1.5; Appendices B and C |
| §8.1: stakeholders and user needs | 2.1, 2.2 |
| §8.1: As-Is and To-Be process | 3.1 to 3.3; Appendix D; the drawings are the separate Business Flow Diagram |
| §8.1: business requirements and their priority | 4.1 to 4.3 |
| §8.1: business rules and parameters: tolerances, thresholds and priorities, each with its value and rationale or source | 5.1 to 5.5; Appendix E.1 |
| §8.1: MVP scope, exclusions, assumptions and risks | 6.1 to 6.4, each risk with its likelihood |
| §8.1: success metrics and expected benefits | 7.1 to 7.4 |
| §2: the five questions of the case | What and when, BR-09; which orders, BR-10, BR-11, BR-33; cause, owner and money, BR-12, BR-13, BR-15, BR-36; action and approval, BR-14 to BR-18, BR-23 to BR-26, BR-49; channels, BR-03 to BR-05, BR-19 to BR-22 |
| §3: a focus on one segment, channel family or type of difference, justified | 1.2.1 (segment and payment-method focus), 1.2.2 |
| §4: dataset kept apart from market evidence; external data documented with source and purpose | "Labels", in Document control; 1.3; Appendices B.3 and H |
| §5.1: contract terms, calendar and Case Appendix A binding; another assumption labelled a market configuration | 5.1 (B-01 to B-13); R-05; A-04 |
| §5.2: own matching approach, tolerances, investigation, root causes, priorities, remediation and AI approach, justified | 3.2.2; 5.2 to 5.4 |
| §6.1: an AI agent MVP with a UI running the whole workflow; integrations may be simulated | BR-01, BR-02; 3.2; 6.1 |
| §6.2 Analyze: match rate, deductions and effective fee, settlement speed, unresolved differences, open exposure and ageing per merchant and channel; sales apart from non-sales credits | BR-03 to BR-08; R-14, R-23, R-24, R-37 to R-40 |
| §6.2 Forecast: contractual net and expected payout date per order | BR-09; 5.1; Appendix F.2 |
| §6.2 Evaluate: compare across records, decide exceptions, assign a root cause from `root_causes.csv`, size exposure with an audit trail | BR-10 to BR-13; 5.2; 5.3.1 to 5.3.3 |
| §6.2 Recommend: a proportionate action, owner, approval path and evidence, customer money first; a channel recommendation per merchant | BR-14 to BR-19; 5.3.2; R-26, R-41; Appendix F.1 |
| §6.3: the closest VPBank service, how it compares, what would make it better; VPBank figures sourced or labelled; honest ranking | BR-20 to BR-22; B-18, R-42; A-01 to A-03; Appendix F.3 |
| §6.4: propose, never execute; named approval and a second approver above VND 1,000,000 or for a book change; audit trail; consent before use of verified revenue; buyer data masked; no data across merchants | 4.3; BR-23 to BR-29; 5.4 |
| §7: the four situations, with problem, records, method, finding and action | BR-30, BR-32; Appendix F.2 |
| §7: merchant view and channel recommendation for MCH-018 and MCH-011, with the VPBank alternative | BR-31; Appendix F.1 (the merchant view, UC-09 and the verdicts table) |
| §8, deliverable 3: As-Is and To-Be, showing where AI acts and where people approve | The Business Flow Diagram, a separate file; in this document 3.1, 3.2.2 and figure 4 |
| §8, deliverable 4: use cases with acceptance criteria, at least one "no action, wait" case | 4.1; Appendix F.1 (UC-07 is the wait case); the requirements document (H.2) |
| §8.2 and Case Appendix B: CapEx, OpEx, benefits, ROI in low, base and high scenarios; defaults unless a dated source; changed values listed | 7.4; Appendix E.2 |
| §9: no live demo; the organisers do not run the product | BR-37 |
| Part C: dated market research kept apart from dataset observations and assumptions | "Labels", in Document control; 1.1, 1.3; 6.3; Appendices B and H |
| Part C: a clear segment and channel focus | 1.2; the business case's base, 7.4 |
| Part C: requirements traced from problems to what the MVP implements | 1.3 to 2.2 (pains to user needs); 4.2, 4.3 (user needs to requirements and features); the table at the end of this appendix; the traceability matrix (H.2) |
| Part C: meaningful AI with reliable, transparent outputs and handling of wrong or harmful ones | 3.2.3; BR-35, BR-37; R-32, R-34, R-35; 7.1; gate B of the pilot, 7.4 and B.4; RK-02, RK-11; figure 8 |
| Part C: responsible operation: customer money first, approvals built in, data protected | BR-18, BR-23 to BR-29; 5.4 |
| Part C: money in transit (not yet due) never a loss; no rule keyed to wording, identifiers or row order | B-19, B-20; BR-11, BR-34; R-21, R-36 |
| Case Appendix C: As-Is checked against the eight stages; MVP on stages 3 to 7; stage 8 in the roadmap | 3.1, 3.2; a view for stage 8 (BR-48); the tax return excluded (6.2) |
| Case Appendix C note: the value the bank measures | 7.3; 7.4 |
| Case Appendix C note: data-sharing agreements and consent for order data | BR-27; R-44; A-12; 6.3 (how real data would arrive); RK-09 to RK-11 |
| Case Appendix C note: cash may be left out if explained | Cash is in scope: B-20; Appendix F.2 (a cash shortage) |
| Case Appendix C note: virtual accounts or a dynamic VietQR per order | R-41; Appendix F.1 (10 per-order QR verdicts) and F.3 |
| Case Appendix C note: cards handled by the bank as acquirer; e-wallets, marketplaces and carriers claimed by the merchant with evidence | BR-14, BR-15, BR-17; 5.3.2 |
| Case Appendix C note: chargeback deadlines tracked | R-26 (chargebacks second); R-30 (an estimated day to send the dispute documents); 6.2 |
| Case Appendix C note: marketplace terms checked against | B-03; 6.3 (Contracts) |
| Case Appendix C note: each intermediary's settlement cycle and its responsibility when late | BR-05, BR-15; R-37 to R-39; 5.3.2 |
| Case Appendix C note: carriers unlicensed; early warning for overdue COD | R-36 (flagged the day after grace); R-26 (overdue COD third) |
| Case Appendix C note: unrefunded cancellations and duplicate charges first | BR-18; R-26 |
| Case Appendix C note: owner top-ups and transfers of unclear origin recorded and classified | BR-08; R-14, which leaves anti-money-laundering checks to the bank |
| Case Appendix C note: maker-checker with amount thresholds, logging, State Bank complaint deadlines | BR-24 to BR-26, BR-38; B-16, R-27, R-28, R-30, R-50 |
| Case Appendix C note: acquirer fraud signals | 6.2 (out of scope, with the reason) |
| Case Appendix C note: personal and business money mixed; a separate business account | R-41; Appendix F.1 (4 merchants advised) and F.3 |
| Case Appendix C note: buyer data masked under the Personal Data Protection Law | BR-28; R-43; RK-11 |
| Case Appendix C note: verified revenue for lending as a roadmap idea | BR-45; 6.2 |

**From each pain to the screen that answers it.** Pains are those of section 1.3, needs of 2.2, requirements of 4.2 and 4.3, screens of 4.1. "The four" are the demonstration situations of Appendix F.2: ORD-00047, ORD-00373, ORD-02186 and the team's ORD-02095.

| **Pain** | **User need** | **BRD requirements** | **Screen of the product** | **Demonstration order or merchant** |
|:---|:---|:---|:---|:---|
| PP01 Revenue cannot be rebuilt from net, mixed receipts | UN07 | BR-08, BR-48 | 8 Period revenue | Shown in the merchant view of MCH-018: an owner top-up of VND 80,000,000 kept apart from VND 8,993,640 of sales credits |
| PP02 No single view shows what is overdue | UN02, UN03, UN04, UN06, UN09 | BR-05, BR-07, BR-09 to BR-11, BR-33, BR-49 | 6 Receivables; 4 Case file | ORD-00047: 79 days late, a claim to the carrier. ORD-02186: not yet due, no action |
| PP03 A transfer carries no order data | UN01, UN09 | BR-10, BR-19, BR-36 | 7 Untied credits (no credit on this data, where every credit is tied); 4 Case file; 10 Channel analysis, advice (a QR per order) | Shown by the edge case, example 5 of F.2: ORD-01482 and ORD-01483: one payment, two orders named |
| PP04 Deductions go unchecked | UN02, UN04, UN06, UN08, UN09 | BR-04, BR-09, BR-10, BR-12 to BR-14, BR-35, BR-49 | 4 Case file; 9 Channel analysis, measures | ORD-02095: the fee taken is right and the books hold the old rate, so no claim |
| PP05 Refunds go wrong across four records | UN04, UN05, UN06 | BR-06, BR-18, BR-38, BR-49 | 5 To do and proposals; 4 Case file | ORD-00192: cancelled, still unrefunded (example 6 of F.2). ORD-00373: a double charge. The refund comes first, and both close by the same four legs (R-48) |
| PB The bank sees the money, not the orders | UN09, UN10, UN11 | BR-19 to BR-22, BR-27 | 10 and 11 Channel analysis, advice and sharing with the bank; 12 Businesses | Shown in the channel view of MCH-018 and MCH-011: the advice for each website, with the closest VPBank service beside it |

## Appendix B. Evidence behind the pains

### B.1 Further facts by pain

Market facts not already given in section 1, each dated, with what it does and does not show. None measures how often a pain occurs.

| **Pain** | **Fact** | **Source, date** |
|:---|:---|:---|
| Market | For 2025 another tracker counts VND 458.16tn on marketplaces, up 26%, while sellers with revenue fell 5.6% to about 672,000 | [S55], 12 Feb 2026 |
| Market | The trade ministry's projection for 2025 was about USD 31bn of e-commerce, up 25.5%; VECOM's USD 38.5bn (section 1.1.1) uses another method | [S01], 30 Dec 2025 |
| PP01 | The Ministry of Finance counts more than 2.5 million households and individuals with revenue under VND 1bn a year; e-commerce tax collected in the first ten months of 2026 was VND 241tn, up 42%, and the 2026 notification includes revenue on which a platform withheld tax | [N65], 21 Dec 2026; [N23], 3 Dec 2026 |
| PP01 | The 2026 notification is made on Form 01/TKN-CNKD, which also lists the tax a platform withheld, to have it refunded or offset; sellers are told to keep order, return, refund and cancellation data to reconcile. Platform withholding rests on Law 108/2025/QH15, Art. 13, and Decree 252/2026/NĐ-CP, Art. 43. Both articles were read in the published text; the form and the advice to sellers come from press reports of the Tax Department's guidance | [N41], 29 Nov 2026; [N42], 27 Nov 2026; [N23], 3 Dec 2026 |
| PP01 | The tax authority does not treat all money into an account as revenue; it compares invoices, books and related data. Two household owners in Hanoi describe sales and personal money as mixed until they opened a separate business account. Two accounts, not a survey | [N43], 1 Dec 2026 |
| PP01 | Platforms withhold tax for households and individuals; neither report says they do so for enterprises | [N23, N22], 3 and 5 Dec 2026 |
| PP02 | A delivery company that closed in 2018 left more than 600 shops short of about VND 5.5bn of collected COD | [N40], 4 Sep 2018 |
| PP02 | TikTok Shop may hold payouts up to 30 days on unusual activity; GHTK holds the COD of disputed orders | [N45], 1 Jul 2026; [N46], 14 Oct 2025 |
| PP02 | No official Shopee payout period was found: its seller page says sellers withdraw after the order is completed and Shopee has paid, with no period | [N10], 22 Mar 2026 |
| PP03 | NAPAS and BIDV describe QR transfers as short of order and reconciliation data; many households still receive sales money in personal accounts (the article's statement, with no share) | [N58], 27 Oct 2025; [S57], 24 Nov 2025 |
| PP03 | A man used an app to show several shop owners a fake "transfer successful" notice after scanning the shop's QR code; no number of victims or amount is given | [N55], 29 Jun 2026 |
| PP04 | The draft's reference totals by marketplace: Shopee 33.3% to 34.3%, TikTok Shop 30.5% to 32%, Lazada 27% to 31%, Tiki 25.5% to 29%, in mandatory and programme fees. A reference total, not what every shop pays | [N47], 8 Nov 2026 |
| PP04 | TikTok Shop added a VND 3,000 fee on every order from 27 October 2025; a seller says that on an order of a few tens of thousands of dong it leaves almost no profit. A seller's statement | [N67], 28 Oct 2025 |
| PP04 | Many shop owners say selling costs, advertising and logistics included, now take nearly a quarter of revenue and leave a net margin of 5% to 10% | [N64], 19 May 2026 |
| PP04 | Sellers pay to have the matching done: an accounting service quotes a common set-up fee of VND 15M to 20M; a firm offers an accountant VND 10M to 14M a month to follow late or held money on four marketplaces. One service and one advertisement, not a statistic | [N68], 29 Jul 2026; [N49], 19 Nov 2026 |
| PP05 | A return after the invoice was issued needs an adjustment invoice (Circular 91/2026/TT-BTC, Art. 10(5)(c.1), as reported), and a platform offsets the tax it withheld on cancelled or returned transactions (Decree 252/2026/NĐ-CP, Art. 45(2), read in the published text) | [N56], 9 Dec 2026 |
| PP05 | Circular 15/2024/TT-NHNN, Art. 6: a customer has at least 60 days to complain about a payment transaction, the provider resolves it within 30 working days and compensates within 5 working days of the result. Consumer Protection Law 19/2023/QH15, Art. 38: a 30-day refund applies when a consumer ends a distance contract over inaccurate seller information; not a general refund deadline | [S20], 30 Jun 2026; [S42], 20 Jun 2023 |

### B.2 Counter-evidence kept

What would weaken each pain, kept beside it. Why current tools miss each pain is in section 1.4.

| **Pain** | **Counter-evidence** |
|:---|:---|
| PP01 | Households of VND 1bn or less pay no tax on that revenue and the form is free, so the payer may be the bank, which holds the business account, more than the merchant; the Đắk Lắk gaps may not come from failing to reconcile [N50] |
| PP02 | Platforms are shortening payout periods for good shops, so the pain shifts from waiting long to not knowing which order is late [N45]; no market total of money held overdue or lost exists; 88% of the enterprises VECOM surveyed use accounting or finance software [N03], so a merchant may expect it to do this work (1.4 says what such tools do not compare); COD may be shrinking, and counts of its share disagree [S09] |
| PP03 | Per-order QR is spreading [S63], so REVIA's lasting role here is to move merchants onto it |
| PP04 | Wrong deductions at scale are not documented; a vendor writes that payout differences come from fees and withheld tax, not from platforms' errors, and also that gaps left unreconciled can grow large [N52]. If a pilot finds few, the pain narrows to the effective fee per channel |
| PP05 | A merchant may not buy for this pain alone, because the refunds are not the merchant's money |
| PB | Taken from the case alone |

### B.3 What the organisers' data package shows

Dataset observations, from 40 merchants (16 household businesses, 24 companies) and 2,400 orders, 1 September to 2 December 2026.

| **Observation** | **Figure** |
|:---|:---|
| Orders matched | 1,813 |
| Orders not yet due | 220: 219 inside their payout window, 1 COD order not yet delivered |
| Exceptions | 367: loss 181, excess 30, bookkeeping issue 156; 5.3.1 shows 16 of these apart |
| Orders with an open receivable in the books | 451, of which 220 are only not yet due; 136 of the 367 exceptions have none, so an open balance is no sign of a problem |
| Target segment only: the 16 household businesses | 965 orders: 725 matched, 88 not yet due, 152 exceptions (loss 60, excess 10, bookkeeping issue 82); VND 18,379,407 owed to them, VND 3,021,763 held that belongs to customers. MCH-018 and MCH-011, the merchants the case names, are companies |
| Money owed to merchants | VND 62,569,719: 43,483,557 by contract; 10,560,034 on payments a provider holds, projected; 7,419,000 on 8 payments two orders claim, until a person decides; 1,107,128 by convention or assumption (figure 6) |
| Money held that belongs to customers | VND 17,436,254 net, on 30 orders; the refund owed is what each customer paid, which is more |
| Unresolved differences by channel | In-store (POS) 171, own website (WEB) 95, marketplace 67, food delivery 34 |

![Figure 5. What the 2,400 orders of the data package turned out to be. Loss and bookkeeping issue each include 8 orders waiting for a person's decision (5.3.1)](figures/figure-05.png)

*Figure 5. What the 2,400 orders of the data package turned out to be. Loss and bookkeeping issue each include 8 orders waiting for a person's decision (5.3.1)*

![Figure 6. Money owed to merchants, by how firm each part is](figures/figure-06.png)

*Figure 6. Money owed to merchants, by how firm each part is*

The exception rate, 15.3%, is that of a package built to test the rules; the business case assumes 5% (A-07).

### B.4 How the pilot tests each pain

The evidence so far is documentary: no seller has been interviewed yet. The pilot of section 7.4 (200 merchants, 90 days) starts with a first month in which REVIA only measures, so that each pain gets a baseline from real sellers.

| **Pain** | **What the first month measures** | **The pain is weaker than we think if** |
|:---|:---|:---|
| PP01 | Gap between the revenue a seller would have declared from its bank credits and the sum of its orders | The two agree for most sellers without extra work |
| PP02 | Number and value of payments past grace, and how many the seller already knew of | Sellers already know of most of them |
| PP03 | Share of transfers that cannot be tied to one order, and hours spent on them | Nearly all carry an order code already |
| PP04 | Deductions that differ from the contract line, and how many turn out to be the seller's own outdated rate | Differences are rare or not worth the claim |
| PP05 | Days from cancellation to refund, and refunds paid twice or for the wrong amount | Refunds are already on time and right |
| All | Hours of reconciliation a week, from a log the seller keeps; the business case assumes 6 (Case Appendix B) | The log shows an hour or two |

Four questions go to every seller at the start: when did you last find money missing, and how; what did you do about it; who keeps the books; and what would stop you from sharing your sales data.

**How gate B tests the agent.** Each exception is given at random the rules' text alone or the agent's, and the same approver meets both kinds. At the exception rate the business case assumes, 200 merchants bring about 3,100 exceptions in the 60 days after the baseline month; if the agreements are signed later there are fewer, and the result is reported with its count and interval. The product already writes both texts; the switch that assigns one per case is still to be built. These are the team's proposals, and no result exists yet.

| **Measure** | **How it is taken** | **Use** |
|:---|:---|:---|
| Time to decide | From opening the case to the decision, with each text | Gate: shorter, or fewer reversals |
| Decisions reversed | Decisions later returned or corrected, over all decisions | Gate: fewer, or shorter time |
| Correct decisions | Against a reference set by an accountant outside the case who sees neither text | Gate: no fewer |
| Unsupported claims | Shown answers with a cause or fact the records do not bear out, on a sample read by that accountant | Gate: none |
| Agent and rules differ | How often, which side the approver takes, and which was right against the reference | Reported |
| Evidence it adds | Cases where the agent names a missing or conflicting record, a step or a question the rules' text lacks, and the approver used it | Reported; 108 of 333 in the data add one, not yet judged for use |
| Drafts used | Letters approved as written, over letters shown | Reported |

## Appendix C. Competitors

Capabilities as the public pages opened on 21 and 22 December 2026 describe them. "Not seen" means the capability was not seen in the material read; it does not mean the product lacks it. The REVIA column is the MVP scope.

| **Capability** | **Sapo** | **MISA eShop** | **Nhanh.vn** | **VAR eCOM** | **Đình Đại** | **SePay** | **REVIA** |
|:---|:---|:---|:---|:---|:---|:---|:---|
| Reconciles several sources | Marketplaces, its own software [N11] | Marketplaces, carriers [N53] | Marketplace payout files; COD of orders it ships [N61, N62] | Marketplace, bank, accounting software [N52] | Shopee, TikTok Shop [N59] | Bank and order [S63] | Payments, settlements, bank, books, COD (BR-10) |
| Checks against the contract or fee table | Platform-withheld tax [N54] | Says order software flags wrong fees [N53] | Carrier fees against the contract rates [N62] | Published fee tables [N52] | Monthly fee tables [N59] | Not seen | The contract line in force on the transaction date (BR-09) |
| Names the cause of each item | Separates fee types [N69] | Not seen | Not seen | Not seen | Not seen | Not seen | One root cause per exception (BR-12) |
| Proposes an action with evidence and an approver | Reminds the seller to claim [N11] | Not seen | Not seen | Not seen | Claim files [N59] | Not seen | BR-14 to BR-17, BR-24, BR-25 |
| Follows the case until money and books close | Not seen | Not seen | Not seen | Not seen | Not seen | Not seen | BR-49 |

**Nhanh.vn against the five pains.** It syncs orders and stock across Shopee, TikTok Shop, Lazada and stores, imports a platform's reconciliation file and shows the difference per order (PP02 and PP04, marketplaces) [N61]. For orders shipped through Nhanh, Nhanh itself checks weight, COD and carrier fees against the contract rates and then pays the merchant (PP02 and PP04, COD) [N62]. Not seen: matching bank statements, which its guide leaves to a manual transfer entry (PP01, PP03) [N61]; a reversal followed across refund, fees and books (PP05); a cause, an action and an approver per difference.

**Why Đình Đại.** It checks Shopee and TikTok Shop fees against each month's fee table and prepares claim files for returns that come back short [N59]: of the tools read, the closest to PP04.

**Banks.** VPBank advertises reconciliation with its own account [N30]; OCB reports its own transfer, card and wallet payments [N27]; SeABank issues a QR per order with multi-store reports [N26]. **Adjacent.** KiotViet gives households free books and tax forms [N60]; MB lends against sales revenue while marketplace money is on its way [N25]; A2X splits payouts into revenue, fees, refunds and tax, and its page does not mention Shopee [N24]; BigSeller estimates each Shopee or TikTok Shop order's settlement, flags orders paid differently and exports them to raise with the platform, and its page mentions neither bank statements nor COD [N63].

**Inference** (from the table): each part can be copied, and Sapo and MISA hold order data and could move into it; what REVIA adds is the combination: data across every holder of the money, settlement rules by effective date, a cause tied to an action, approval with an audit trail, and the close. The conclusion per pain is in section 1.4.

## Appendix D. How the work is shared, and the product's screens

The As-Is and To-Be drawings are the submission's separate Business Flow Diagram (Case §8, deliverable 3; H.2). This appendix gives each To-Be step in detail, the run behind the agent's figures, and the letter screen.

**Today, in words (figure 2).** Step 1, record orders and payments: cash is counted, transfers are checked by bank alert, cards and wallets by transaction id, COD by waybill and marketplaces by order status; a personal transfer names no order (PP02, PP03). Step 2, reconcile each period: orders, payouts and statements are compiled in Excel and checked against contracts and books; payouts are net lump sums, late money is taken for lost and revenue is rebuilt by hand (PP01 to PP04). Step 3, handle exceptions: the partner is asked and the owner approves or rejects, but refunds wait for a complaint, an overcharge and a book error look alike, and no approval is recorded (PP04, PP05).

### D.1 Rules, AI and people

The steps of figure 4, with what the system, the AI and people each do.

| **Process** | **System responsibility** | **AI responsibility** | **Human responsibility** | **Output** |
|:---|:---|:---|:---|:---|
| Data preparation | Load data without personal fields; scope to one merchant | None | Provide the data | Scoped records |
| Reconciliation | Compute net and date; match both ways; classify; date not-yet-due money; suggest orders for untied credits | None | Confirm a suggested order | Status per order |
| Exception investigation | Cause and exposure; checker rejects unsafe output | Investigate with read-only tools, not told the rules' cause; weigh explanations against records | Settle conflicting evidence | Cause, exposure, evidence |
| Resolution and approval | Draft action, owner, amount, evidence, approvers; customer money first; enforce two approvers; audit | Explain the case; draft the outgoing letter | Approve, or return with a reason; export, send outside REVIA, mark sent | Approved action |
| Case monitoring | Track states and days open; close a claim on its bank credit; hold a reversal to four legs | None | Record replies; close with a reason; mark legs | Closed case |
| Reporting and recommendation | Period revenue; channel verdicts, VPBank beside; bank view only with consent | None in the MVP | Review channels; grant or withdraw consent | Revenue; verdicts |

A proposal addressed to a partner or a customer shows its letter to the approver: the agent's draft where it passed every check, otherwise the rule engine's, with references and, where they apply, the calculation and due date added by the rules. It can be printed or copied once approved, and a person sends it.

**Where the MVP differs from the To-Be drawing.** The drawing has the accountant verify each cause before an action is drafted; REVIA drafts at once, and the approver checks cause and action together, except where evidence conflicts. Data is loaded as a package: no upload screen and no scheduled start. An order not yet due is not re-checked automatically after grace; screen 6 shows its date. On thin or conflicting evidence a person decides or defers, with no request sent to a partner and no deadline or escalation. The bookkeeper carries out an approved action outside REVIA and marks it sent; REVIA follows the case to its closing condition and shows days open (BR-23, BR-49). Case states, approvals and days open are kept while the package is loaded, and a sent claim closes on its bank credit when a newer statement is loaded (figure 12); no case has closed this way yet, because the data ends on 2 December 2026. REVIA keeps no accounting period: results are not saved per period, and no cut-off starts the report. The channel verdicts are computed once. The owner opens the consent page; the bank sends no request. Two things the product does are not drawn: a person confirms which order an untied credit belongs to, and bank staff open one consenting merchant's summary (BP-04).

![Figure 7. The states of a case, from draft to close](figures/figure-07.png)

*Figure 7. The states of a case, from draft to close*

### D.2 What became of the agent's answers

The counts and the cost of the run are in the evaluation report (H.2). At the published prices, cache writes included, it cost USD 11.24, or USD 0.0306 per exception, and the median case took 28 seconds. Six of the nine answers with no opinion, and all sixteen that named another cause, are among the 130 the checker refused. By the rules' cause, the sixteen are eight missing platform subsidies, three provider holds, two unpaid cash-on-delivery orders, two late payouts and one untied transfer. In the eight subsidy cases the money is right and the agent proposed nothing; in the other eight it proposed the action of another cause. So the agent changed no cause the rules had named. The second ask is a new investigation on the larger model with the same records and tools; the rules' cause helps decide which cases are asked again but is never shown to the model. Asked again, all sixteen named the rules' cause; approvers see eleven of those second answers, and the rules' text on the other five. The store keeps what the check found in a refused answer, not the answer. The 108 answers that go further than the rules' text (3.2.3) are listed one by one in the team documents (H.2).

**What the checker stops.** It refused 130 first answers; 108 of these had named the rules' cause and were refused for a fact, a figure or an action (a different 108 from that of 3.2.3), 16 had named another cause and 6 gave no opinion. By first fault, 84 cited a fact not in the records, 28 typed a figure instead of citing it, 18 drafted an action the policy does not allow or left out a required one. After the second ask 106 of them were shown and 24 kept the rules' text. In all, approvers see the agent's text on 333 exceptions and the rules' text on 34: these 24, nine first answers with a wording fault, and one more second answer. A wording fault is not a refusal: the answer passed every check of fact, figure and action but uses a word about loss, collection or provision that is not allowed for that order. The check does not read a negation, so "do not ask the customer to pay again" is caught too, and as a precaution the rules' text is shown instead. Seven cases side by side are in the team documents (H.2); figure 8 shows the path of the 367.

![Figure 8. The path of the 367 exceptions through the agent and the checker](figures/figure-08.png)

*Figure 8. The path of the 367 exceptions through the agent and the checker*

**Asked three times.** In the repeat test, 60 exceptions were asked three times each on the smaller model: 161 of 180 answers were valid and 159 of them named the rules' cause; 43 exceptions kept one cause all three times, 15 missed a valid answer at least once and 2 changed cause (H.2).

### D.3 Screens

Taken from the running product on the organisers' data. Money is written the Vietnamese way: 418.460 ₫ is VND 418,460. Figures 9 to 12 are the overview, the receivables, the AI analysis and the letter an approver sees. Figures 9 and 10 belong to MCH-018, whose results are in text in F.1. The channel advice screen and the others are in the UI mockup (H.2).

![Figure 9. Overview of MCH-018 (Organic Góc Bếp): what the contract owes, what arrived, the shortfall, and money not yet due](figures/figure-09.png)

*Figure 9. Overview of MCH-018 (Organic Góc Bếp): what the contract owes, what arrived, the shortfall, and money not yet due*

![Figure 10. Receivables of MCH-018: who holds the money, not yet due or overdue, by age](figures/figure-10.png)

*Figure 10. Receivables of MCH-018: who holds the money, not yet due or overdue, by age*

![Figure 11. Case file of ORD-02095, MCH-030, AI analysis: the explanation, its evidence, and the two runs, the first refused by the checker](figures/figure-11.png)

*Figure 11. Case file of ORD-02095, MCH-030, AI analysis: the explanation, its evidence, and the two runs, the first refused by the checker*

![Figure 12. Case file of ORD-00047, MCH-018, proposal: the letter to the carrier with its calculation, waiting for a named approver](figures/figure-12.png)

*Figure 12. Case file of ORD-00047, MCH-018, proposal: the letter to the carrier with its calculation, waiting for a named approver*

## Appendix E. Rule parameters and business-case inputs

The thresholds behind rule R-41 (E.1) and the inputs of the business case (E.2). Each rule is stated once, in section 5; every parameter, with value and source, is in the team documents (H.2).

### E.1 Thresholds of the channel verdict (R-41)

| **Threshold** | **Value** | **Reason** |
|:---|:---|:---|
| Change provider for a cheaper comparable rail | Saving of more than 50 bps | Half a percent of the money moved is where asking buyers to pay another way is worth it |
| Change provider for fewer exceptions; add a per-order QR | At least 2 orders | One is an incident its finding handles; two are a pattern |
| Keep as sound | At least 95% paid on time | 19 payouts of 20, so a channel paid late is not called sound |
| COD rules apply | COD at least 20% of the channel's gross sales, and at least 5 COD orders with a known payout | A fifth is a material share; 5 is the minimum sample (R-25) |
| Move COD to prepaid | 1 COD order paid late or unpaid past grace | Case Appendix C: carriers are unlicensed and overdue COD needs early warning |
| Drop | Share of the merchant's gross sales below 15%, and either deductions above 25% of the channel's gross or money not right on more than 20% of due orders | A small channel is worth dropping when it costs more than the margin allows or often pays wrong. The 25% is a sandbox setting, which only food-delivery channels exceed here; real marketplaces' reference fees of 25.5% to 34.3% [N47] must be set against the seller's own margin |
| Separate business account | Any owner top-up or unexplained credit | Case Appendix C; bank interest is not counted |
| Per-order QR for untied credits, whole merchant | At least 3 customer credits in the period tied to no order | Two make a pattern on a channel; a whole merchant may have a harmless untied credit, so three. In the data every credit is tied, so the rule holds for no merchant |

### E.2 Business-case inputs

The inputs of section 7.4; the model, with every formula and check, is in the team documents (H.2). Case Appendix B defaults, unchanged: 3 years, a 12% discount rate, 1,760 productive hours per FTE a year (44 weeks), adoption of 20%, 50% and 80%, about 6 hours of reconciliation per merchant a week (the only survey found is Australian [S31]; a Vietnamese press estimate is one to several hours a day for busy shops [N39]). The target base counts micro enterprises in VPBank's SME base; household businesses are not counted, because no source counts VPBank's household customers, so its V20000 package [S26] is upside. An hour is valued at VND 25,500, the Region I minimum wage under Decree 293/2025/NĐ-CP, in force since 1 January 2026 [S41], so benefits are understated. Adoption is 20%, 50% and 80% of the target base in years 1, 2 and 3 of every scenario. In the base an active merchant saves about 185 hours a year (6 × 44 × 70%), or 0.105 of an FTE at 1,760 hours.

| **Input (Assumption A-14 unless marked)** | **Low** | **Base** | **High** |
|:---|---:|---:|---:|
| Target base, merchants: 2.5%, 10% and 25% of VPBank's about 200,000 SME customers [S26] | 5,000 | 20,000 | 50,000 |
| Share of reconciliation time saved | 50% | 70% | 80% |
| Merchant's yearly revenue, VND bn | 0.6 | 1.2 | 2.4 |
| Revenue recovered | 0.05% | 0.15% | 0.30% |
| Collections moved to a VPBank QR | 10% | 20% | 30% |
| Days moved collections stay in the account | 30.4 | 22.8 | 15.2 |
| CapEx, VND bn | 3.0 | 3.0 | 3.5 |
| Fixed OpEx per year, VND bn | 2.4 | 3.0 | 4.0 |
| Variable cost per active merchant a year, VND | 260,000 | 221,000 | 295,000 |
| of which AI, at the measured cost per exception | 37,000 | 75,000 | 149,000 |
| of which onboarding and support | 223,000 | 146,000 | 146,000 |

**What one active merchant brings the bank in a year:**

| **VND per active merchant a year**     |  **Low** | **Base** |   **High** |
|:---------------------------------------|---------:|---------:|-----------:|
| Margin on the added balance            |  150,000 |  450,000 |    900,000 |
| VPBank's half of the QR fee            |   90,000 |  360,000 |  1,080,000 |
| Variable cost                          | −260,000 | −221,000 |   −295,000 |
| Left to pay for the build and the team |  −20,000 | +589,000 | +1,685,000 |

**Basis.** AI cost: USD 0.0306 per exception (measured, H.2) × 47, 94 and 187 exceptions a year, which are 5% (A-07) of the orders a merchant's revenue makes at a mean order of VND 641,192, taken from the data as an assumption (A-14), not a market figure: if real orders are half that size, the AI cost doubles and the base NPV falls to about +VND 1.6bn. The VND 75,000 a year compares with about VND 1.0M of merchant time the base assumes is saved in finding causes (0.9 hours × 44 weeks × VND 25,500), the step the agent supports; gate B measures how much of that is the agent's. CapEx: a team of six for six months, plus security and integration; VND 1.0bn of it falls before the pilot's gates (7.4). Running the pilot is not in the three cases, whose OpEx starts at go-live: at the base rate three months are VND 0.75bn, and if all of it is spent the base NPV is +VND 2.6bn. Fixed OpEx: a share of the build's VND 0.5bn a month kept running for a year, half in the base, 40% in the low case and 67% in the high. Yearly revenue: around the VND 1bn household tax line and far below the VND 10bn micro ceiling [N01]. Revenue recovered: only money that would not arrive without a claim; the data's rates are not used. QR fee: 0.3%, published, excluding VAT [S27]; VPBank's half is assumed, because it does not publish the split. Margin: 3%, below the lowest VPBank lending rate we found published, 3.99% [S26]. Time saved: matching falls from 3.5 hours a week to 0.4, finding causes from 1.5 to 0.6, actions from 0.6 to 0.4, and follow-up stays at 0.4.

**What a merchant gains in the base.** Time, 6 hours × 44 weeks × 70% × VND 25,500 = VND 4.7M a year, plus 0.15% of VND 1.2bn recovered = VND 1.8M, less the 0.3% QR fee on VND 240M moved = VND 0.7M: VND 5.8M, about seven times the VND 0.81M the bank earns.

**The days and the moved share.** The days are set so that the extra balance is VND 5m, 15m and 30m a merchant; the balance is the scenario. The moved share has two sources: cash on delivery, where the merchant pays the carrier's fee and waits seven business days or more, and plain transfers, which carry no order reference (PP03). No source gives either share for these merchants: one article puts COD at about 67% of online transactions in 2024, down from over 80% in 2022 [S09], and other counts are lower. Marketplace payouts cannot move. So 20% is the assumption the pilot tests first. It is an average over every active merchant, including those who move nothing: if half of them act on the advice, each of those must move 40%. Money that already reaches a VPBank account, by transfer or as remitted cash on delivery, adds the fee but little or no new balance, so the base assumes the moved collections now go to another bank; the pilot measures how many do. Against a 0% QR provider VPBank does not win on price (F.1).

**Where our own advice cuts the fee.** REVIA ranks a free VietQR above VPBank's QR when the merchant already has one, so not every moved payment pays a fee. With no fee at all the base NPV is −VND 5.0bn, and 30% of collections, not 20%, must move to break even; if only half of the moved money is new to VPBank it is −VND 1.9bn. Gate A of 7.4 therefore reads income as well as the share moved: at break-even about VND 370,000 of the 666,000 is margin on new balances and 296,000 is VPBank's half of the QR fee. After a pass, and before the rest is released, the target base is recounted as VPBank's SME customers with a similar share of cash on delivery, and the NPV with it.

**Who is counted where.** The product serves households and micro enterprises; the pilot tests 200 merchants; only micro enterprises among VPBank's SME customers count as income. At the case's adoption rates the base needs 4,000 active merchants in year 1 and 16,000 in year 3. One article counts over 140,000 businesses on VPBank's digital banking platform and over 2,000 businesses and households using its payment solutions [N77]. The base cannot rest on the second group: year 3 is eight times its size, and with only 2,000 active merchants in year 3 the NPV would be −VND 8.5bn. It rests on the first, businesses that already bank with VPBank online: year 1 needs about 3% of them and year 3 about 11%. The article does not say how many of them are micro enterprises or sell through several channels, so the target base is the first figure VPBank should replace with its own.

**How firm the base case is.** The base NPV is +VND 3.3bn. Figure 13 changes one input at a time and keeps the rest; this table gives the value at which the NPV falls to zero.

![Figure 13. Base NPV when one input changes](figures/figure-13.png)

*Figure 13. Base NPV when one input changes*

| **Input**                         |    **Base** | **NPV is zero at** |
|:----------------------------------|------------:|-------------------:|
| Collections moved to a VPBank QR  |         20% |              16.5% |
| Days in the account               |        22.8 |               15.5 |
| Merchants in the target base      |      20,000 |             15,100 |
| VPBank's share of the QR fee      |         50% |                30% |
| Margin on balances                |          3% |               2.0% |
| Fixed OpEx a year                 |   VND 3.0bn |          VND 4.4bn |
| Variable cost per merchant a year | VND 221,000 |        VND 365,000 |
| Merchant's yearly revenue         |   VND 1.2bn |         VND 0.99bn |
| Moved money that pays the QR fee  |        100% |                60% |
| Moved money that is new to VPBank |        100% |                68% |

Two VPBank fee offers were published for 2026, and the sources do not say whether they are linked: a Zero Fee programme for merchants registering for QR Payment during the year, whose page names neither the fees covered nor for how long [N31]; and 0% on domestic MerchantQR payments until 26 November 2026 [S25]. Neither is in the three cases, which use the published 0.3%. If such offers went on, fee income would shrink: the base NPV is +VND 2.0bn with no QR fee in year 1 and −VND 5.0bn with none in any year (figure 13). Risks add up: with no fee in any year and only half of the moved money new to VPBank it is −VND 10.1bn. New balances are the larger income, but at the base volumes they do not carry the case without the fee.

## Appendix F. Use cases and worked examples

### F.1 Key use cases and acceptance criteria

Each is run on the data package with the cut-off of 2 December 2026 (B-01); the ids are those of the requirements document (H.2). The first four rows are the demonstration situations of Case §7 and the fifth is the edge case; their full working is in F.2.

| **Use case** | **Given** | **Then (acceptance criterion), with the arithmetic** |
|:---|:---|:---|
| UC-07 No action, wait (BR-33) | ORD-02186, MCH-018: COD order placed Saturday 21 November 2026, delivered 22 November | Clock from Monday 23 November + 7 business days = 2 December; grace to 3 December, after the cut-off. Chưa đến hạn: 134,000 − 13,010 = VND 120,990 not yet due; look again on 4 December 2026; no proposal |
| UC-02, UC-04 Loss (BR-14) | ORD-00047, MCH-018: COD collected by the carrier, placed on the 2 September holiday | Clock from 3 September + 7 business days = 14 September; 79 days past it at the cut-off. Thiếu hụt: a claim to the carrier for 436,000 − 17,540 = VND 418,460; one approver |
| UC-05 Customer money (BR-18, BR-25) | ORD-00373, MCH-011: two captures of VND 931,000 for one order | Charged 2 × 931,000 = 1,862,000; owed back 931,000. Thu thừa, first in the work list: a refund of VND 931,000 and the book entry; two different named approvers |
| UC-02 Books wrong, money right (BR-14) | ORD-02095, MCH-030: VND 1,678,000; books at 110 bps, contract at 150 bps | 1,678,000 × (150 − 110) bps = VND 6,712. Sai lệch sổ sách: a book correction of VND 6,712, two approvers; no claim |
| UC-03 Conflicting evidence (BR-36) | ORD-01482 and ORD-01483, MCH-031: one payment of VND 1,918,000; two identifiers disagree; both orders worth VND 1,918,000 | Nothing proposed until a named person decides; VND 1,918,000 held provisionally on ORD-01482 (R-08) |
| UC-04 to UC-06, UC-08 Approve, return, export (BR-24 to BR-26) | Any proposal on screen 5 | A return needs a reason and sends the proposal back to drafting; a resubmission carries no approval over; export only with the approvals of R-27; every step audited; bank staff and the agent cannot approve |
| UC-09 Channel advice (BR-19 to BR-22, BR-31) | MCH-018 and MCH-011 on screen 10 | The verdicts below, each with its rule; beside each channel, a VPBank block, each VPBank figure Published (dated, sourced) or Assumption |
| UC-10 Consent and the bank view (BR-27) | Any merchant's owner, then bank staff | Only the owner grants or withdraws each purpose; without consent the bank's request gets no data; each change recorded |
| UC-12, UC-13 Revenue and follow-up (BR-48, BR-49) | Any merchant | Revenue per channel and in total from the money received, credits apart; revenue amounts open the orders behind them, and the table downloads for Excel; each case open until its closing condition, with days open |

**Channel recommendation on the 40 merchants** (BR-19 to BR-22, BR-31; dataset observations). 99 verdicts: keep 66, change provider 20, add 11 (10 of them a per-order QR, PP03), drop 2; and 4 merchants advised to open a separate business account (PP01). Of 295 VPBank comparisons, each against the cheapest supported option the merchant already has under contract, on the standing fee schedule VPBank is cheaper in 2, dearer in 45 and not ranked in 248, for the reasons in F.3. In 22 of the 45 it still costs less than what the merchant pays under contract today, as on both demonstration merchants' websites (MCH-018: VND 5,139 against 92,570 on the same 9 orders). This assumes that the carrier's contract fee is for collecting the cash and that delivery cost does not change; VND 77,000 of the 92,570 is the flat VND 11,000 on 7 parcels. If that flat fee stayed payable as delivery, today's cost would be VND 15,570, still three times VPBank's 5,139. Both demonstration merchants' websites move from COD to prepaid, with VPBank's MerchantQR beside it.

**Merchant view of the two demonstration merchants** (Case §6.2 Analyze and §7; dataset observations at the cut-off, in VND; orders in all channels). For each, earned = received + not yet due + owed to the merchant − customers' money held.

| **Measure** | **MCH-018, Organic Góc Bếp** | **MCH-011, Denim Dust Studio** |
|:---|:---|:---|
| Profile | Small company, grocery, Đà Nẵng; store and own website | Medium company, fashion, Ho Chi Minh City; own website, Shopee, TikTok Shop |
| Orders | 59: 45 matched, 6 not yet due, 8 exceptions (7 loss, 1 bookkeeping issue) | 59: 46 matched, 5 not yet due, 8 exceptions (3 loss, 2 excess, 3 bookkeeping issue) |
| Match rate, over orders due (R-37) | 84.9% (45 of 53); money right on 86.8% (46 of 53) | 85.2% (46 of 54); money right on 90.7% (49 of 54) |
| Earned under contract | 13,801,399 | 52,189,103 |
| Received, cash included | 10,435,640 | 48,456,219 |
| Not yet due | 1,511,869 | 3,614,346 |
| Owed to the merchant | 1,853,890; oldest 89 days | 1,838,585; oldest 75 days |
| Who holds it | GHN 743,510; J&T 418,460; ZaloPay 335,920; OnePay 70,000; a customer still owes 23,000; holder not identified 263,000 (marked paid, no money found) | J&T 1,723,585; a customer still owes 100,000; Shopee 15,000 |
| Its age | 31 to 60 days 1,137,430; 61 to 90 days 716,460 | 31 to 60 days 1,723,585; 61 to 90 days 115,000 |
| Customers' money held | 0 | 1,720,047 net, on ORD-00373 and ORD-00700; the refunds owed are 931,000 and 923,000 |
| Effective fee, settled orders | 1.94%, as contracted (178,360 of 9,171,000) | 7.24%, as contracted (3,703,588 of 51,124,000) |
| Settlement speed | Median 2 days, longest 11; 92.9% on time (39 of 42) | Median 3.5 days, longest 11; 98.1% on time (52 of 53) |
| Sales credits at the bank | 8,993,640; the other 1,442,000 received is cash in the till (9 orders) | 46,656,219; the other 1,800,000 is advertising Shopee netted from two payouts |
| Credits kept apart | Owner top-up 80,000,000; interest 235,000 | Interest 380,000 |

**Channel verdicts of the two demonstration merchants** (dataset observations; VPBank fee published [S27]; thresholds in Appendix E.1):

| **Merchant, channel** | **Verdict (rule)** | **Closest VPBank service** | **Why** |
|:---|:---|:---|:---|
| MCH-018, own website | Change provider: offer COD buyers VietQR, which the channel already takes (`CHANGE_PROVIDER_COD_TO_PREPAID`) | MerchantQR, published 0.30% before VAT; EcomPay at checkout | COD via JNT: 7.85%, a median 9 days, 1 of 6 unpaid past grace; GHN also holds VND 743,510 overdue, 1 of its 3 orders due, more than JNT but under the 5 orders a rate needs (R-25); MoMo: 1.29%, within 2 days. On fee alone VietQR costs less, VND 0 against VND 5,139 on the same 9 orders, so VPBank's QR ranks below it. Paying as fast is needed but not enough; the two conditions: F.3 |
| MCH-018, store | Keep (`KEEP_NO_SUPPORTED_ALTERNATIVE`) | MerchantQR; for cards, POS and SoftPOS | 0.77% on average over all methods, all 14 paid on time; no rule finds a better option. VietQR costs nothing under contract, so MerchantQR at 0.30% is dearer. On domestic debit cards VPBank publishes 0.70% against 1.76% in the sandbox contract, plus device rental: the better choice above about VND 15M of such sales a month with a POS (160,000 ÷ 1.06%), or VND 4.7M with SoftPOS (50,000 ÷ 1.06%). In the data the store took two card payments in three months, VND 589,000 (about VND 0.2M a month); with the website, ten for VND 2,741,000 (0.9M a month). Both are far below, so the condition is not met |
| MCH-018, whole merchant | Add a separate business account (`ADD_SEPARATE_BUSINESS_ACCOUNT`) | A VPBank business account; terms not compared, not on the screen (F.3) | Owner top-ups or unexplained credits mix business and personal money (PP01) |
| MCH-011, own website | Change provider: offer COD buyers VietQR, which the channel already takes (`CHANGE_PROVIDER_COD_TO_PREPAID`) | MerchantQR, published 0.30% before VAT; EcomPay at checkout | 1 of its 5 COD orders unpaid past grace; carriers 2.44% to 3.07%, paid in 11 days: VND 107,030 on the 4 paid orders, against VND 12,606 at 0.30% (the product shows VND 30,774, as it adds the 6 VietQR orders); e-wallets 1.20% to 1.50%. On fee alone VietQR costs less, so VPBank's QR ranks below it. Paying as fast is needed but not enough; the two conditions: F.3 |
| MCH-011, Shopee and TikTok Shop | Keep (Shopee `KEEP_NO_SUPPORTED_ALTERNATIVE`; TikTok Shop `KEEP_SOUND`) | EcomPay, for the merchant's own website; none replaces marketplace escrow | TikTok Shop's 11.91% is the price of selling there, not of collecting; all 20 orders were paid on time. No VPBank service replaces marketplace escrow, so there is no fee to compare; EcomPay becomes the better choice only for buyers who order on the merchant's own website instead. |

### F.2 Worked examples

Dataset observations: records, amounts and dates from the data package, with the findings of the rule run. The case fixes ORD-00047, ORD-00373 and ORD-02186; the team chose ORD-02095, a household business whose books are wrong and money right, and the edge case ORD-01482 and ORD-01483. Examples 1 to 4 are the four demonstration situations (BR-30), example 5 the edge case and example 6 a cancelled order; the channel view of BR-31 is the verdicts table of F.1.

**Cash in scope: a shortage at MCH-001 on 19 October 2026.** Expected cash VND 52,000, counted VND 42,000: a shortage of VND 10,000, which belongs to the merchant and the day, not to an order. To report it per order, it sits on the day's cash order, ORD-01335, labelled `REPORTING_CONVENTION` (B-20); it says nothing about what caused the shortage.

**Example 1 (Case §7). Money at risk: ORD-00047, merchant MCH-018**

| **Item** | **Value** |
|:---|:---|
| Records | Order ORD-00047, cash on delivery, placed on 2 September 2026 and delivered on 3 September. Shipment SHP-000003, carrier JNT, remittance status `pending`, expected remittance 14 September 2026 |
| Amounts | Collected by the carrier VND 436,000; carrier fee VND 17,540; contractual net 436,000 − 17,540 = VND 418,460 |
| Expected date | 2 September is a holiday of the sandbox calendar, so the base day is Thursday 3 September; seven business days later is Monday 14 September 2026. Grace ends on 15 September |
| At the cut-off of 2 December 2026 | The money is 79 calendar days past its expected date |
| Finding | `COD_NOT_REMITTED`; open exposure VND 418,460 |
| Proposed action | A claim to the carrier for VND 418,460, the net after the carrier fee. One approver, because nothing in the books changes |

**Example 2 (Case §7). Customer money: ORD-00373, merchant MCH-011**

| **Item** | **Value** |
|:---|:---|
| Records | Payments PAY-000368 and PAY-000369, two successful `VNPAY` captures of VND 931,000 three minutes apart on 14 September 2026. Settlement STL-00203, paid on 15 September. Bank line BNK-000512, a credit of VND 1,845,614. No refund |
| Amounts | The customer payable is VND 931,000; the customer was charged VND 1,862,000. The fee is VND 8,193 on each capture (88 bps), VND 16,386 in all; the merchant received VND 1,845,614 |
| Exposure | Contractual net of one sale 931,000 − 8,193 = VND 922,807; open exposure 922,807 − 1,845,614 = −VND 922,807: the merchant holds that much too much |
| Owed to the customer | 1,862,000 − 931,000 = VND 931,000. The refund is the amount the customer paid, not the net held |
| Finding | `DUPLICATE_CAPTURE`, an excess; action amount VND 931,000 |
| Proposed action | A refund of VND 931,000 to the customer, first in the work list, and its book entry; two different approvers, because the books change; the payment-complaint clock shown (R-30). The fee of VND 8,193 on the second capture stays with the merchant unless the provider returns it |

**Example 3 (Case §7). No loss, no chase: ORD-02186, merchant MCH-018**

| **Item** | **Value** |
|:---|:---|
| Records | Order ORD-02186, cash on delivery, placed on Saturday 21 November 2026 and delivered on 22 November. Shipment SHP-000136, carrier GHTK, remittance status `pending`, expected remittance 2 December 2026 |
| Amounts | Collected by the carrier VND 134,000; carrier fee VND 13,010; contractual net 134,000 − 13,010 = VND 120,990 |
| Expected date | Placed on a Saturday, so the base day is Monday 23 November; seven business days later is Wednesday 2 December 2026. Grace ends on 3 December, after the cut-off |
| Finding | `IN_TRANSIT`; open exposure VND 0; VND 120,990 is not yet due |
| Proposed action | None: no claim, no approval. Look again on 4 December 2026, the day after grace ends. Only the date rule separates this order from example 1 |

**Example 4 (Case §7, the team's choice). Books wrong, money right: ORD-02095, merchant MCH-030**

| **Item** | **Value** |
|:---|:---|
| Records | Contract CTR-0343 (MoMo, 150 bps from 15 October 2026), settlement STL-01588, bank line BNK-001518 (a credit of VND 1,652,830 on 18 November 2026), journal JNL-02095. MCH-030 is a household business |
| Fees | On the transaction of VND 1,678,000: under the contract 1.5% = VND 25,170; in the books 1.1% = VND 18,458, the rate the contract replaced |
| Money and books | Received 1,678,000 − 25,170 = VND 1,652,830, equal to the entitlement; the books differ by 25,170 − 18,458 = VND 6,712 |
| Finding | `STALE_FEE_SCHEDULE`, a bookkeeping issue; open exposure VND 0 |
| Proposed action | A book correction: raise the payment-fee expense and lower the receivable by VND 6,712. Two different approvers, because the books change. No claim to the provider. It separates a gap in the money from a gap in the books, and tests the approval of a household business |

**Example 5 (edge case). Two identifiers disagree: ORD-01482 and ORD-01483, merchant MCH-031**

| **Item** | **Value** |
|:---|:---|
| Records | Payment PAY-001484, one `MOMO` payment of VND 1,918,000. The merchant's system links it to ORD-01482. The gateway's order reference and the payout line name ORD-01483. Both orders are delivered and worth VND 1,918,000, so the amount does not say which customer still owes |
| Finding | `ORDER_MAPPING_ERROR`: one finding spanning both orders, labelled `CONFLICTING_EVIDENCE`. The exposure of VND 1,918,000 sits provisionally on ORD-01482, and ORD-01483 shows VND 0 |
| Why it needs a person | Under R-02 the gateway's reference ties the payment to ORD-01483, so ORD-01482 is provisionally the unpaid order; the merchant's own link says the opposite. The amounts are equal and both orders are delivered, so no record REVIA reads settles it. The payer's name is buyer data it does not load (R-43); the person deciding can check it outside REVIA |
| What happens | Nothing is proposed for either customer until a person answers (`AWAITING_DETERMINATION`). Screen 4 shows the two orders side by side and, under AI analysis, the two possible links with the records for and against each (US-13). The owner's or bookkeeper's answer creates a link correction and a book correction, which need two approvers (R-08) |

**Example 6. A cancelled order not refunded: ORD-00192, merchant MCH-007**

| **Item** | **Value** |
|:---|:---|
| Records | Order ORD-00192, a sale in the store paid by VietQR; the payment succeeded and was paid out in full, expected on 9 September 2026. The order is cancelled and has no refund record. MCH-007 is a household business |
| Amounts | The customer paid VND 131,000; the VietQR fee is VND 0; the merchant received VND 131,000 |
| Exposure | On a cancelled order the merchant is entitled to nothing: 0 − 131,000 = −VND 131,000, held for the customer |
| Finding | `CANCEL_NOT_REFUNDED`, an excess; one of 15 such orders, VND 8,358,126 in all, net of fees |
| Proposed action | A refund of VND 131,000, handled with customer money first; one approver, because it is not above VND 1,000,000. A correction of the books, if the records then need one, takes a second approver. The case closes when the four legs of R-48 are done: refund, fees, books and invoice, chargeback |

### F.3 VPBank's services beside the merchant's own

**Where each service fits.** Fees are VPBank's published schedule in force from 1 August 2026, before VAT [S27]. The last column gives one condition per service; the turnover at which VPBank waives a rental is part of the fee, not a second condition.

| **Service** | **Closest use** | **Published fee** | **Better choice for the merchant when** |
|:---|:---|:---|:---|
| MerchantQR | Own website, store, payment at the door | VietQR Pay 0.30%; VietQR Global 0.60%; international card by QR 0.6% to 2.2% (issued in Vietnam), 1.5% to 3.8% (abroad) | Transfers that cannot be tied to an order cost more to resolve than the fee difference, and the order reference comes back on the statement (A-02) |
| POS, SmartPOS | Store, cards | Domestic debit 0.70%; international scheme 1.2% to 2.2% (issued in Vietnam), 3.5% to 3.8% (abroad). Rental VND 160,000 or 200,000 a month, waived from VND 60M of monthly turnover | Domestic debit sales are above about VND 15M a month, or VND 19M with the VND 200,000 device, against the sandbox fee of 1.76% (F.1) |
| SoftPOS | Store, few card sales | As POS; VND 50,000 a month, waived from VND 100M | The merchant wants no device, and domestic debit sales are above about VND 4.7M a month (F.1) |
| EcomPay | Website checkout, cards | Domestic debit 0.70% plus VND 1,500 per transaction, no monthly fee; international 1.4% to 3.8% plus VND 2,500 to 3,000, and VND 700,000 a month | Orders are large enough to absorb the fixed fee |

VPBank's own pages publish no settlement time for any of these. The press reports that MerchantQR money arrives almost at once and that a dynamic QR is created for each order [S25]; it does not say that the order reference comes back on the statement (A-01, A-02). REVIA therefore ranks on cost only and shows settlement time as information (R-42).

**Offers.** The press reported 0% on domestic MerchantQR payments, and 0.3% for international customers, until 26 November 2026 [S25]. That is before the cut-off of 2 December, so REVIA ranks on the standing schedule [S27], the fee a merchant would pay from now on. The article gives no start date; the offer may have covered most of the data's period, and while it ran MerchantQR cost a merchant no more than a free VietQR. VPBank's Zero Fee programme for merchants registering in 2026 does not name the fees it covers [N31], so it is not counted as a lower price; a merchant should ask before choosing.

**When MerchantQR beats a free VietQR.** Two conditions, both needed. First, it pays within one business day, as the free VietQR does; the product's screen states only this one. Second, since VPBank still charges 0.30%, the cost of tracing transfers without an order code (share traced × minutes each × value of a minute) is more than the fee difference per order, which needs the order reference to come back on the statement (A-02). At MCH-018 the difference is 5,139 ÷ 9 = VND 571 an order: at VND 25,500 an hour, 1.3 minutes if every transfer is traced, 13 if one in ten is. The pilot measures the share and the minutes (B.4). In the data every VietQR payout already names its order, so MCH-018 gains nothing here; a seller paid by personal VietQR would (PP03).

**Why 248 of 295 comparisons are not ranked.** Each is counted once, under the first reason that applies, in the order of figure 14: 132 have fewer than 5 orders, 54 are not a direct match for the service used, 39 rest on a VPBank term that is an assumption, and 23 have an order that could not be priced.

![Figure 14. The 295 comparisons with VPBank: ranked, and why the rest are not](figures/figure-14.png)

*Figure 14. The 295 comparisons with VPBank: ranked, and why the rest are not*

**What would let more be ranked on cost:** a published fee for domestic credit cards and for e-wallets and, for low volume, more months of data. A published settlement time, and confirmation that the order reference comes back, would not change the cost ranking; they would let REVIA compare speed and tracing work beside it.

**A separate business account.** Four merchants are advised to open one, because owner top-ups or unexplained credits sit among their sales. For the one household among them the closest VPBank offer is the household package V20000 [S26] with Shop Thịnh Vượng Pro, which matches sales against a VPBank account automatically and free of charge [N30]. The other three are companies and need a VPBank business account, whose terms are not compared here.

## Appendix G. Glossary

### G.1 Terms and acronyms

| **Term or acronym** | **Meaning** |
|:---|:---|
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
| Root-cause catalogue | The organisers' list of 22 codes (`reference/root_causes.csv`): 20 exception causes, IN_TRANSIT and NONE |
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
| Second reader | The agent's role: it reads the same records as the rule engine without being told the rule engine's answer (section 3.2.3) |
| Consent | The merchant owner's recorded permission for one stated purpose of sharing (R-44) |
| Verified revenue statement | Sales credits verified against payouts for a period, receivables not yet due and open differences, prepared for a financing conversation behind consent. Not built in the MVP |
| VPBank alternative | The closest VPBank service shown beside a recommendation that names or keeps a non-VPBank service (Case §6.3) |
| Business process (BP-01 to BP-04) | REVIA's four processes: reconciliation and exception handling; channel analysis and recommendations; merchant consent; bank access to a merchant's insights |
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

| **Code** | **Stands for** | **Where defined** |
|:---|:---|:---|
| PP01 to PP05, PB | Pain point of the merchant (PP) and of the bank (PB) | Section 1.3 |
| UN | User need | Section 2.2 |
| BP- | Business process of REVIA | Appendix G.1, "Business process" |
| BR- | Business requirement | Sections 4.2, 4.3 |
| F01 to F20 | Feature: F01 load data; F02 limit data by merchant; F03 mask buyer data; F04 money due; F05 date due; F06 match and classify; F07 money that should wait; F08 rank exceptions; F09 verify the cause; F10 proposal and evidence; F11 approve or return; F12 history; F13 non-sales credits; F14 results by channel; F15 channel advice; F16 VPBank option; F17 consent; F18 partner feeds; F19 RM page; F20 follow a case to close. P1 built; P2 (F18, F19) roadmap | Section 4; the master list is the traceability matrix (H.2) |
| UC-, US- | Use case (UC-01 to UC-13) and user story (US-01 to US-54), none missing. F.1 shows the key ones; UC-01, whether a payment arrived, and UC-11, rules-only mode, are only in the full list | The requirements document (H.2) |
| B- | Binding rule, given by the case or the contract file | Section 5 |
| R- | Rule or parameter chosen by the team; a number missing from a series is a retired id | Section 5; Appendix E.1 |
| A- | Assumption | Section 6.3 |
| RK- | Risk | Section 6.4 |
| S, N | Market source | Appendix H |
| RN | Research note of the team: RN08 the dataset study, RN10 AI running cost | Appendix H.2 |
| Case §n | Section n of the organisers' case; "Case Appendix A, B, C" are the case's appendices | The case |
| ORD-, MCH- | Order and merchant identifiers of the data package | The data package |

## Appendix H. Sources

### H.1 Market sources cited

S codes come from the team's market research of 10 December 2026 (`docs/research/09-market-research-sources.csv`) and N01 to N39 from that of 15 December 2026 (`docs/research/11-market-sme-multichannel-sources.csv`), where each row also records the access date and what the source supports. N40 to N75, S25, S67 and S68 were read for this document and checked against it on 22 December 2026; what each page supports is in `docs/research/12-brd-sources.csv`. N76 and N77 were read on 23 December 2026: N76 for the VND 1bn threshold, N77 for the counts of businesses in E.2; S25 was read again that day for its fee offer. Each web address leads to the page read, or to an archived copy where noted; the titles of the S sources and of N01 to N39 are in those lists.

| **Id** | **Publisher** | **Date** | **Web address** |
|:---|:---|:---|:---|
| S01 | Viet Nam News | 30 Dec 2025 | https://vietnamnews.vn/Economy/1732871/viet-nam-sees-strong-e-commerce-growth-in-2025.html |
| S09 | Tạp chí Kinh tế - Tài chính | 17 Dec 2025 | https://nghiencuu.tapchikinhtetaichinh.vn/thanh-toan-trong-thuong-mai-dien-tu-tai-viet-nam-xu-huong-chuyen-dich-thuan-loi-rui-ro-va-ham-y-chinh-sach-huong-toi-giai-doan-2026-2030-131998.html |
| S15 | Thời báo Tài chính Việt Nam | 10 Mar 2026 | https://thoibaotaichinhvietnam.vn/nghi-dinh-682026nd-cp-buoc-chuyen-quan-trong-trong-quan-ly-thue-ho-kinh-doanh-193417.html |
| S16 | Nhân Dân | 26 May 2026 | https://nhandan.vn/ocop/nguong-1-ty-dong-va-cu-hich-thay-doi-cach-quan-ly-ho-kinh-doanh-post964740.html |
| S20 | State Bank of Vietnam (consolidated text) | 30 Jun 2026 | https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/75-vbhn-nhnn.signed.pdf |
| S25 | Thương hiệu & Công luận | 4 Sep 2026 | https://thuonghieucongluan.com.vn/vpbank-sme-mot-ma-merchantqr-nhan-thanh-toan-tu-tai-khoan-the-den-vi-dien-tu-a332892.html |
| S26 | VPBank | Mar 2026 | https://www.vpbank.com.vn/-/media/vpbank-latest/5nha-dau-tu/bao-cao-thuong-nien/2025/annual-report-2025.pdf |
| S27 | VPBank | 24 Jul 2026 | https://www.vpbank.com.vn/-/media/tin-tuc/2026/BIEU-PHI-CAC-DICH-VU-THANH-TOAN-CHAP-NHAN-THE.pdf |
| S31 | IT Brief Australia | 12 May 2025 | https://itbrief.com.au/story/australian-smes-lose-time-to-payment-inefficiencies-survey-finds |
| S41 | Hà Tĩnh provincial portal, on Decree 293/2025/NĐ-CP | 11 Nov 2025 | https://hatinh.gov.vn/vi/bai-viet/tang-luong-toi-thieu-vung-tu-112026 |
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
| N63 | BigSeller (vendor) | 22 Dec 2026 (last updated) | https://help.bigseller.com/vi/detailPage/intro-to-shopee-and-tiktok-shop-platform-reconciliation.3793 |
| N64 | Tạp chí Kinh tế - Tài chính | 19 May 2026 | https://tapchikinhtetaichinh.vn/nha-ban-hang-xoay-truc-truoc-lan-song-tang-phi-tren-san-online-156513.html |
| N65 | Thời báo Tài chính Việt Nam | 21 Dec 2026 | https://thoibaotaichinhvietnam.vn/chinh-sach-thue-moi-giam-ganh-nang-tiep-suc-ho-kinh-doanh-lon-manh-208714-208714.html |
| N66 | Thời báo Ngân hàng | 17 Mar 2026 | https://thoibaonganhang.vn/minh-bach-thue-chia-khoa-giup-ho-kinh-doanh-mo-cua-tin-dung-ngan-hang-178995.html |
| N67 | Dân trí | 28 Oct 2025 | https://dantri.com.vn/kinh-doanh/tiktok-shop-lien-tuc-tang-phi-nguoi-ban-than-tho-lao-dao-20251027233952581.htm |
| N68 | VAR eCOM (service) | 29 Jul 2026 | https://varecom.vn/ke-toan-ho-kinh-doanh-tmdt/ |
| N69 | Sapo (vendor help) | undated | https://help.sapo.vn/xem-bao-cao-chi-phi-kenh-shopee |
| N70 | LuatVietnam | 21 May 2025 | https://luatvietnam.vn/doanh-nghiep/nghi-quyet-198-cua-quoc-hoi-6-chinh-sach-phat-trien-kinh-te-tu-nhan-561-102210-article.html |
| N72 | Người Quan Sát | 21 Jul 2026 | https://nguoiquansat.vn/bat-tam-giam-nu-nhan-vien-buu-ta-sn-2001-305448.html |
| N73 | Người Quan Sát | 19 Sep 2026 | https://nguoiquansat.vn/khoi-to-shipper-bui-van-duc-317240.html |
| N74 | Kế toán Anpha (law text) | 26 Jun 2025 (law date) | https://ketoananpha.vn/luat-bao-ve-du-lieu-ca-nhan-nam-2025 |
| N75 | EY Vietnam | 3 Mar 2026 | https://www.ey.com/vi_vn/technical/tax/tax-and-law-updates/nghi-dinh-so-356-2025-nd-cp-quy-dinh-chi-tiet-mot-so-dieu-va-bien-phap-thi-hanh-luat-bao-ve-du-lieu-ca-nhan |
| N76 | Thư viện Pháp luật (law text) | 29 Apr 2026 (law date) | https://thuvienphapluat.vn/documents/law.aspx?id=k%3DpBek9EZ3Tn |
| N77 | Nông nghiệp và Môi trường | 3 Jul 2026 | https://nongnghiepmoitruong.vn/vpbank-sme-thuc-day-tai-chinh-toan-dien-cho-doanh-nghiep-sme-tai-viet-nam-d819698.html |
| N78 | Quốc hội | 10 Dec 2025 | https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/01/108-qh15.signed.pdf |
| N79 | Chính phủ | 30 Jun 2026 | https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/252-ndcp.signed.pdf |

### H.2 Organisers' material and team documents

| **Name** | **Document** |
|:---|:---|
| Case | Official Round 2 case study, Topic 2 (11 pages). Binding sources, in order: the published clarifications log, the case, the data package (Case §9) |
| Data package | The organisers' synthetic dataset: 40 merchants, 2,400 orders, contracts, root-cause catalogue, practice set of 50 orders, VPBank merchant-services snapshot |
| Team documents | `docs/proposal/architecture.md`, the design of the MVP; `docs/generated/figures.md`, `rules.md`, `agent-eval.md`, `agent-controls.md`, `agent-cases.md` and `control-counts.md`: figures, parameters, the agent's results and tests, seven cases side by side and the control counts, all produced by the product; docs/research/13-agent-beyond-rules.csv, the 108 answers that go further than the rules' text; research notes docs/research/08-dataset-study.md (RN08) and 10-model-cost.md (RN10); the business case, `docs/business/financial-model.md` and `.xlsx` |
| Requirements | `docs/requirements/use-cases.md`, use cases and user stories with acceptance criteria (deliverable 4); `docs/requirements/rtm.md`, from each case requirement to features, screens, tests and owners |
| Diagrams | `docs/diagrams/`: the Business Flow Diagram (deliverable 3), `REVIA-BPMN-as-is.pdf` and `REVIA-BPMN-to-be.pdf`, submitted as a separate file; docs/design/ui-mockup.md, the UI mockup (deliverable 5) |
