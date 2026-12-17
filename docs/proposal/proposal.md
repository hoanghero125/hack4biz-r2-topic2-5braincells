# Proposal: REVIA, an AI revenue assurance agent for multi-channel SME retailers

Hack4Biz Season 1, Round 2, Topic 2 (VPBank). Team 5 braincells. Version 2, 14 December 2026 (version 1: 10 December 2026). Updated 15 December 2026: the deterministic engine moves to the fullstack engineer, the build goes situation by situation, the BRD starts from a full draft, and the market evidence for the agreed customer is in research note 11. Corrected in place on 15 December 2026: the team's name in this line, and the survey in section 4, which is of 435 Australian SME decision-makers.

REVIA: an AI-powered collection assurance service for multi-channel SME retailers.

The team agreed the product idea on 14 December 2026: the customer, the users, the problem and the solution. How each part is built is still to be settled by the team. It is in Vietnamese in [`revia-de-xuat-nhom.md`](revia-de-xuat-nhom.md), and it wins over this document where the two differ on the product. This document keeps the design, the evidence and the plan.

Product name: **REVIA**, short for Revenue Intelligence Assistant, decided on 17 December 2026.

## How to read this

- This is the full proposal: what we build, for whom, why it should win, how it works, and the plan to 23 December.
- Every choice is stated as a decision with its reason and the alternatives. The proposal is agreed (the product on 14 December). The Appendix A engine is built; the rest is being built.
- Facts come from four places and are kept apart: the case, the data package, dated market research, and our own assumptions. Each claim says which.
- The detail behind each section is in the research notes under `docs/research/`.
- This version is a dated record and is not otherwise rewritten. These points have since been corrected or added to in later documents, and the later document wins:
  - Sections 4 and 10, a QR code per order at the bank: VPBank NEOBiz creates dynamic QR, and what is not published is whether the order reference comes back with the credit (BRD market row M22, research note 11, architecture 7.2).
  - Section 7, the checker: the proposal lists six grounds for rejection; architecture 4.7 defines 11 checker rules.
  - Section 8, rule 12, the transfer-matching window: the proposal says 0 to 2 days; the window is 0 to 3 days after the payment was started, because the observed delay is 0 to 2 days and the measured result decides (BRD R-15; parameter `transfer_match_window_days` in `core/params.py`).
  - Section 11, a request outside the signed-in user's scope: the proposal says "not found"; for another merchant's data the interface answers `403 FORBIDDEN_MERCHANT`, and for another merchant's order `404 NOT_FOUND` (architecture 8.1, test T10).
  - Section 11, "No rule reads a description": two narrow exceptions exist. The first reads a description's text: a chargeback's bank-line text may only choose among the shortlist the structured fields give, and such a tie always goes to a person. The second compares order ids: a cash day's shortage is shown on one order by the data package's reporting convention, which breaks a tie on the largest order id, and that order is labelled `REPORTING_CONVENTION` (BRD section 5.1, note under the table; architecture 3.4 and 3.6).
  - Section 12, the bank's 2026 "Zero Fee" QR programme: it is in BRD section 7.3 and not in this proposal.
  - Section 12, the success metric "days from a payout falling due to the difference being flagged": BRD section 7.1 measures the days from an order becoming overdue (the expected payout date plus one business day of grace, B-13), and only for causes whose ageing starts at the expected payout date (COD not remitted, late payout, hold; R-24).
  - Section 12, the success metrics for recovered money and for the bank: BRD section 7.1 leaves out of "revenue recovered" money on orders that were only late, and adds two bank metrics that section 12 does not list, collections moved to VPBank QR and active merchants.
  - Section 16, D-29: its five-code precedence list is superseded; `primary_precedence` in `core/params.py` lists all 21 cause codes (decisions D-29 and D-39 in `docs/research/06-decisions.md`, architecture 3.2, BRD R-20).
  - "Words used here" and section 7, the count of cause codes: the proposal says 22 cause codes; the catalogue has 22 codes, of which 21 are causes and one is `NONE` (BRD BR-12).

## Words used here

- **Payout:** the money a payment provider, marketplace or carrier sends to the merchant's bank account for a batch of orders.
- **Payout window:** the time the contract gives the provider to pay (its SLA, counted in business days) plus one business day of grace. Money inside the window is not late.
- **Contractual net:** what the merchant should receive for an order under its contract, after fees and deductions.
- **Exposure:** the money at stake on an order. It is owed to the merchant when the merchant is short, and held by the merchant when it has received too much.
- **Open receivable:** an amount the merchant's books still show as owed to it for an order.
- **Rail:** the route a payment takes, each with its own fee. For cards the rails are domestic and international.
- **Seller basis:** the list price minus the merchant's own discount. Commission is charged on it.
- **Root-cause catalogue:** the organisers' list of 22 cause codes (`reference/root_causes.csv`). Every exception must be mapped to one.
- **Space:** the team's workspace on BuildToLaunch, the platform the organisers use to follow each team.

## 1. Summary

**The problem.** A Vietnamese merchant collects through cash, QR, wallets, cards, bank transfer, cash on delivery and marketplaces. Each channel pays out on its own schedule, with its own fees and its own report. The merchant cannot tell money that is late from money that is lost, and usually finds out weeks later, if at all.

**What we build.** A web product with an AI agent that, for every order, works out what the merchant should have received and when, compares that with what actually arrived, and sorts each difference into one of four kinds: a **delay** (wait), a **loss** (claim), an **excess** (give back) or a **bookkeeping issue** (correct the books). For each one it names the cause, the amount, who should act, and what approval is needed. It never moves money or changes the books itself.

**Who it is for.** Small and medium retail businesses (SME) that sell on several channels (their own website and social channels, marketplaces, possibly physical stores) and collect by COD, bank transfer, QR, card and e-wallet through several providers. Household businesses with a similar reconciliation process are the secondary segment. The primary user is the accountant or staff member who reconciles revenue; the secondary user is the owner, director or finance manager.

**Why this should win.**

1. **The numbers are right, and we can show it.** Our reading of the binding payout rules reproduces all 50 practice orders, counting one card order whose rail cannot be determined as blank, as the practice set does. The classification of all 2,400 orders was worked out twice, with separately written logic, and the two agree order by order (research note 08).
2. **It does not cry wolf.** 220 orders in the data are only waiting: 219 are inside their payout window and one is a COD order not yet delivered. Dropping the one-day grace rule alone would wrongly flag 75 of them, worth VND 35.9 million. Showing money in transit as a loss is one of the three errors the case says materially reduce marks.
3. **The AI is used where judgement is needed, rules check it, and it is designed to be cheap to run.** The agent investigates each exception on its own and is compared with the rule engine. Agreement means the evidence has been read twice; a disagreement is run once more on the stronger model and shown with the case, and only the rule engine's plan sends a finding to a person. A checker blocks any agent text that contains a typed figure or calls waiting money a loss, and the rule engine's finding then stands. Rules settle 85% of orders with no model at all, every exception starts on the smallest model and goes to the strongest only through that one re-run. That is an estimated USD 2 per merchant a year in the base case.
4. **It is honest about the bank.** VPBank publishes its acceptance fees, so the VPBank alternative uses real, dated numbers, and VPBank is ranked first only where the evidence supports it.
5. **The market timing is real for the secondary segment.** In 2026 household businesses lost the lump-sum tax regime and must declare actual revenue. Our reading, which is an inference: declaring actual revenue means being able to show where the money for each sale went, and the case itself describes household businesses as needing checks "without accounting staff". This supports the secondary segment, not the primary customer.

**What we need from the team.** The focus (section 5) is agreed. What remains is the re-dated plan (section 13) and an owner for each deliverable (section 14).

## 2. What we are asked to do

The case asks: how might we use AI to help Vietnamese merchants know what they should have received, find and explain revenue leakage across channels, and act on it responsibly, while creating sustainable value for both merchants and their bank?

- **The product must run four steps end to end:** Analyze (measures per merchant and channel), Forecast (contractual net amount and expected payout date per order), Evaluate (exceptions, a root cause from the organisers' catalogue, money at stake, audit trail) and Recommend (an action, owner, approval path and evidence per exception, and a channel recommendation per merchant with a VPBank alternative).
- **Protections are required:** the agent only proposes; every action has a named approver, and a second one above VND 1,000,000 or for any change to the books; every finding traces to source records; consent is recorded before verified revenue is used for anything else; buyer personal data is never loaded; one merchant never sees another's data.
- **Four situations must be shown** in the video and the README: three fixed orders and one of our choice.
- **Eleven deliverables are due at 23:59 on 23 December 2026.** There is no live demo this round. Judges see the video, the repository, the slides and the documents.

**How it is marked:** Business Analysis 30%, Solution Design 25%, MVP 25%, Documentation and Presentation 20%.

**What loses marks:** acting without approval; money in transit shown as a loss; data leaking between merchants. **What earns nothing:** rules keyed to the wording of a description, to identifiers or to row order, instead of reconciliation evidence. The number of agents and the size of the model earn nothing by themselves.

## 3. What the data shows

Source: the organisers' synthetic data package (40 merchants, 2,400 orders, 1 September to 2 December 2026). Detail: research notes 02, 03, 04 and 08. These are observations about the dataset, not about the market. The package itself says exceptions are more frequent than in real life.

**Every order falls into exactly one category.**

| Category | Orders | Money (VND) |
|---|---:|---:|
| No difference | 1,813 | 0 |
| Waiting, no action: 219 inside the payout window, 1 COD order not yet delivered | 220 | 0 |
| Exceptions | 367 | owed to merchants 62,569,719; held by merchants for customers 17,436,254 |

**The 367 exceptions by kind of difference**

| Kind | What it means | Orders | Largest causes |
|---|---|---:|---|
| Loss or money at risk | The merchant is short | 181 | Carrier has not remitted COD (25 orders, 19.7M); provider holding a payment (15, 10.6M); payout overdue (25, 9.7M); payment linked to the wrong order (8 orders, one of each of 8 pairs, 7.4M); order marked paid with no money behind it (15, 6.4M); chargeback (15, 4.7M) |
| Excess | The merchant holds a customer's money | 30 | Customer charged twice (15, 9.1M); order cancelled but not refunded (15, 8.4M) |
| Bookkeeping | Money is right, books or links are wrong | 156 | Fee, commission, withholding or platform subsidy not booked (88); customer transfers received but not matched to their order (25); refund not reversed in the books (20); books on an outdated fee rate (15); the other order of each mis-linked pair (8) |

Three parts of the VND 62.6 million owed are not plain facts, and the product labels them wherever they are shown: VND 7,419,000 is provisional (the 8 mis-linked pairs, awaiting a person's confirmation; see section 6), VND 10,560,034 is projected (held payments, dated by our own rule), and VND 85,128 rests on an assumed card rail.

**Four findings that shape the design**

1. **Only the date rule separates a delay from a loss.** An overdue COD order and an in-window COD order look identical in the records: same merchant, same status, an open receivable. An open receivable is not a reliable alarm either: 220 of the 451 open receivables belong to orders that are only waiting, and 136 exceptions have no open receivable at all.
2. **The contract, not the bank statement, exposes overcharges.** On 15 orders the provider charged more than the contract allows. The books copied the bank, so the books balance and nothing looks wrong.
3. **Some "problems" are not the provider's fault.** On 15 orders the provider charged the correct new MoMo rate and the merchant's books still use the old one. The right action is to fix the books. A claim to the provider would be wrong.
4. **Evidence can conflict.** On 8 payments the merchant's system and the payment gateway name different orders, and the payer's name sides with the merchant's system. One sale in each pair is unpaid. Acting on the wrong reading means chasing a customer who has already paid.

The three fixed demo orders come out of the general logic, with no special handling: ORD-00047 is overdue COD (claim VND 418,460 after the carrier fee), ORD-00373 is a double charge (the customer is owed VND 931,000, and the merchant holds VND 922,807 too much after fees), and ORD-02186 is COD still in transit (expected 2 December, grace to 3 December, no action).

## 4. What the market shows

Source: desk research on 10 December 2026, 65 sources of which 18 are official or primary. Detail and every source: research note 09. The sources behind 16 key claims were re-opened and checked: 11 were fully confirmed and 5 partly, and the corrections are applied here. For the agreed customer, the multi-channel SME retailer, research note 11 (15 December 2026, 39 sources) adds what could and could not be found, and section 1.3 of the BRD says how far that evidence carries the focus.

**What is well supported**

- **Household businesses face new duties in 2026.** The lump-sum tax regime ended and households declare actual revenue (Decree 68/2026/ND-CP, in force from 5 March 2026, with its thresholds raised to VND 1 billion by Decree 141/2026/ND-CP). According to the Finance Ministry's newspaper, they must also report every business bank account and e-wallet to the tax office. Press reports put the number of household businesses at about 5 million, about 3.6 million of them tax-managed. Take-up is early: in the first nine months of 2025 only about 18,500 households moved from lump-sum to declaration.
- **VPBank is investing in exactly this.** Its 2025 Annual Report lists "building a modern Merchant ecosystem and acquiring services" among its 2026 pillars, and describes data and AI as the foundation, including using transaction data and AI to shorten time-to-funding. It reports about 200,000 SME customers, names micro SMEs as its market-expansion segment, and describes a VND 20 trillion package for household businesses.
- **VPBank publishes its acceptance fees.** A schedule on VPBank's own site, effective 1 August 2026, lists, excluding VAT, VietQR Pay at 0.3%, POS and softPOS domestic debit at 0.7%, and EcomPay domestic debit at 0.7% plus a gateway fee of VND 1,500 per transaction. Every figure was re-checked against the bank's document. The organisers' snapshot says fees are not given, so this is something other teams may miss.
- **VPBank already lends on business documents.** Its e-invoice overdraft offers up to VND 500 million with approval in two to three minutes, based on invoices and financial statements.
- **QR payments are growing fast.** About 15 million VietQR transfers a day in early November 2025; QR payment value up more than 150% in the first nine months of 2025. The same source calls the number of QR acceptance points "very modest".
- **Handling of payment complaints is regulated.** A customer has at least 60 days to raise a complaint about a payment transaction, the provider must resolve it within 30 working days, and compensation follows within 5 working days of the result (Circular 15/2024/TT-NHNN, Article 6). This clock starts when the customer raises a complaint, for example about a double charge. The Consumer Protection Law's 30-day refund rule (Law 19/2023/QH15, Article 38) is narrower than it sounds: it covers a distance contract ended because the seller's information was wrong or incomplete, not refunds in general.

**What is thin, and we will say so in the BRD**

- **Nobody has sized own-store sellers.** The bounds are loose: e-commerce projected at about USD 31 billion for 2025, 650,000 video-commerce sellers, and sales-software vendors claiming 230,000 to 300,000 users each.
- **Multi-channel SME retailers are not counted, and their reconciliation time is not measured.** No source in notes 09 or 11 does either, and how many of VPBank's SME customers are multi-channel retailers is unknown. A ceiling for the segment can be stated, not a size (research note 11; BRD section 1.3).
- **COD's share cannot be pinned down.** Published figures run from 16% to over 80% and do not measure the same thing.
- **No Vietnamese study measures reconciliation time or leakage.** The organisers' default of 6 hours a week per merchant is supported by one vendor-sponsored survey of 435 Australian SME decision-makers, which counts accounting and reconciliation together, and is contradicted by nothing.
- **We did not find settlement times, reconciliation files or a per-order QR on VPBank's pages.** Anything we say about those is an assumption and will be labelled. We also found no public figure for how many merchants use VPBank's acceptance services.
- **How the personal-data rules apply to a model provider is our reading, not a settled point.** The Personal Data Protection Law (91/2025/QH15, in force 1 January 2026) is confirmed. Its decree (356/2025/ND-CP) was read only in two law-firm summaries. On that reading, sending buyer data to a model provider is a transfer to a third party that needs an agreement with the recipient, and a transfer abroad needs an impact assessment. The exemptions for household businesses and micro-enterprises do not cover anyone who processes sensitive personal data, sells data-processing services or reaches 100,000 data subjects. We found no rule specific to language models. Masking buyer data before any prompt is our answer either way.
- **One widely reported rule could not be confirmed.** Press reports say that from 1 March 2026 a household business's bank account must carry its registered name (Circular 25/2025/TT-NHNN). We could not read the circular itself, so we do not rely on it.

**Who already solves part of this.** Techcombank links its shop QR to sales software and reconciles its own QR money. VPBank's merchant portal reconciles QR. Sales software such as KiotViet and Sapo covers orders and some COD reconciliation. Carrier portals show their own COD. Nobody in what we found reconciles across COD, card, wallet and transfer with an evidence and investigation layer. That gap is our inference from what we did not find, not a survey.

## 5. The focus

**Decision, made by the team on 14 December 2026: small and medium retail businesses (SME) that sell on several channels,** namely their own website and social channels, marketplaces and possibly physical stores. They collect by COD, bank transfer, QR, card and e-wallet through several providers.

- **Secondary segment:** household businesses whose reconciliation process is similar.
- **Primary user:** the accountant or staff member in charge of reconciling revenue at such an SME. **Secondary user:** the owner, director or finance manager.
- **Business stakeholder:** VPBank. **External parties:** carriers, payment gateways and marketplaces.

The source is the team's product proposal, [`revia-de-xuat-nhom.md`](revia-de-xuat-nhom.md). It replaces the earlier focus (small merchants without accounting staff, household businesses first, on the own-online-store channel; decision D-13), which is now the secondary segment. The decision is recorded as D-21 in the research notes.

**Why it fits the evidence we have.**

- Exceptions occur on every channel family in the data: own website, in-store, marketplaces and food delivery (research note 08). A product that reconciles across channels is not tied to one of them.
- VPBank reports about 200,000 SME customers (section 4). The target customer sits inside that segment; how many of them are multi-channel retailers is unknown (research note 11).
- The case lists merchant accountants as a user group whose need is to "reconcile channels, correct books and prepare claims" (research note 01). That is the team's primary user.
- Household and company merchants in the data have near-equal match rates (82.7% and 83.5%, research note 08), which fits the team's view that the secondary segment's process is similar.

**What it changes in the product.** These are design decisions that follow from the agreed user, to be confirmed by the team; the team's document does not state them. The case lists merchant accountants as preparing claims (research note 01).

- Accounting detail is shown directly to the user, beside the plain finding, and not hidden behind a click.
- The accountant prepares the action; the second approval normally comes from the owner or finance manager, who also gives the merchant's consent.

**The honest weakness, and our answer.** The market research, including note 11 on the SME segment, has no count of multi-channel SME retailers in Vietnam, so a ceiling can be stated but not a size, and no Vietnamese measurement of reconciliation time or leakage; the 6-hour default rests on one Australian, vendor-sponsored survey that counts accounting and reconciliation together. We also found no public figure for how many merchants use VPBank's acceptance services, and the bank cannot see COD or wallet money. So we do not pitch this as a service that depends on the bank already holding the merchant's collections. We pitch it as a way to win and deepen merchants: the product reconciles whatever the merchant brings, shows what each provider really costs and how fast it pays, and recommends moving collections onto rails the bank can see. That matches VPBank's stated 2026 pillar. The wording of the primary user is left open for the team (BRD Appendix C, point C25), and section 1.3 of the BRD says what the evidence does not support.

**Alternatives considered**

| Alternative | For | Against |
|---|---|---|
| Small merchants without accounting staff, household businesses first, own online store (the earlier focus, now the secondary segment) | The strongest dated reason to act now (the 2026 household rules); the case lists it as a user group; all three fixed demo orders and both demo merchants are on the own-store channel, which has the highest exception rate (18.4% of its orders) | Little evidence on the size and pain of own-store sellers; the team's document puts the reconciliation work with an accountant or staff member, which this focus excludes |
| Household businesses on every channel | Strongest market evidence and VPBank fit | No fixed demo order or demo merchant is a household; in the data they are mostly in-store |
| Marketplace sellers | Fee and deduction pain is documented | The platform holds the money, so the bank can only help with evidence; no fixed demo order |
| In-store payments | Closest to VPBank's POS and QR products; second-highest money at stake in the data | No fixed demo order is in-store; no market evidence of the pain was found |

The product still runs on every order and every merchant. The focus decides the story, the screens' emphasis and the fourth situation.

## 6. The product

### Scope of this round

This round delivers the eleven items listed in section 14: a working MVP on the organisers' data package, with its source code, README and video, and the business and design documents around it. It is a demonstration that the idea works and makes business sense. It is not a product deployed for VPBank.

| | What |
|---|---|
| **In scope** | The whole journey on the data package: Analyze, Forecast, Evaluate and Recommend, and act with approval. For every order: what the merchant should receive and when, with the reasons behind both (which contract row, which time the clock started from, and whether the date was moved past the cut-off hour or a non-business day), which also serve as the audit trail; whether a difference is a delay, a loss, an excess or a bookkeeping error, its cause and the money at stake. An AI agent that investigates each exception, explains it and drafts the action, with a checker on its output. The screens below, which the design builds as ten (architecture, section 8.3), with the bank view cut to one merchant page. One-person and two-person approval, the audit trail and the consent step. The channel recommendation with the VPBank alternative. The four demonstration situations and the edge case. The eleven deliverables |
| **Out of scope** | The bank's portfolio view and the live re-run of an investigation, cut on 14 December to recover lost time: one consent-gated merchant page and the stored result stay. Executing anything: the product moves no money, posts nothing to the books and sends nothing to a provider or a customer. Live connections to banks, payment providers, marketplaces, carriers or accounting software: the MVP reads the data package. Uploading a bank statement file: named in the team's product idea, but the MVP reads bank lines from the data package, and the upload is a roadmap item. Real merchants and real personal data. Lending on verified revenue, which is a roadmap idea. A mobile app. Grouping small claims into one claim per provider, which is a roadmap idea |
| **Only if time is left** | The plain-language question box, and a screen that lists the rules and method |
| **Focus, not a limit** | The product and the pitch are aimed at multi-channel SME retailers, with household businesses as the secondary segment. Orders from every channel in the data are still processed |

What is cut first if time runs short, and what is never cut, is in section 13.

**The team's names for the parts.** The team's proposal groups the product into features F01 to F16: data intake (F01–F03), forecast (F04–F05), matching (F06, F07, F13), cause investigation (F08–F09), proposal and approval (F10–F12) and channel analysis (F14–F16). The definitions of the individual features are still to be added (decision D-22).

### The merchant's journey

The user in this journey is the accountant or staff member who reconciles revenue at the merchant. The owner, director or finance manager is the secondary user and approves.

1. **Connect.** The accountant brings orders, payment and payout reports, bank statement and books. In the MVP these come from the data package; real connections are simulated.
2. **See.** One screen answers "has the money come in?": what was sold, what should have arrived by today, what did arrive, and three lists: **act now**, **wait**, **fix the books**.
3. **Understand.** Each item opens to the finding with its evidence and its accounting entries side by side: what happened, how much, how we know (the records, linked), what we are unsure about, and the entries that would correct the books.
4. **Act, with approval.** The agent drafts the action: a claim to the carrier or provider with its evidence, a refund proposal, or a book correction. The accountant prepares it and a named person approves it. A second named person, normally the owner or finance manager, approves anything above VND 1,000,000 or any change to the books. Nothing is sent or posted by the product.
5. **Decide on channels.** A per-merchant view of what each channel costs and how fast it pays, with a recommendation and the VPBank alternative.

### Screens

| Screen | Shows | Case requirement |
|---|---|---|
| Merchant overview | Match rate, deductions and effective fee, settlement speed, unresolved differences, open exposure with ageing, by channel; sales apart from non-sales credits | Analyze |
| Worklist | Exceptions in priority order, customer money first; a separate "waiting, no action" list | Evaluate, Recommend |
| Order investigation | Expected against actual, the evidence trail, the agent's reasoning, the rule engine's view, and whether they agree | Forecast, Evaluate |
| Action and approval | The drafted action, its evidence pack, the approvers, the audit record | Recommend, protections |
| Channel recommendation | Keep, change provider, add or drop, with the VPBank alternative and what is an assumption | Recommend, section 6.3 |
| Consent | The merchant's recorded consent before verified revenue is used for anything else | Protections |

All screens are bilingual: Vietnamese first, with an English switch.

### The four demonstration situations

Together they cover all four kinds of difference the case names.

| # | Order | Kind | What the product shows |
|---|---|---|---|
| 1 | ORD-00047, MCH-018 (fixed) | Loss: money at risk | COD collected by the carrier on 3 September, expected 14 September, still unpaid. Claim VND 418,460 after the carrier fee. Owner: carrier operations. One approver |
| 2 | ORD-00373, MCH-011 (fixed) | Excess: customer money | Two successful charges of VND 931,000 three minutes apart, both paid out. The customer is owed VND 931,000. The merchant received VND 922,807 too much after fees, so a full refund costs it the VND 8,193 fee unless the provider returns it. Refund proposal, top of the queue. Two approvers, because the books also change |
| 3 | ORD-02186, MCH-018 (fixed) | Delay: no loss, no chase | COD ordered on a Saturday evening, expected 2 December, grace to 3 December. In transit. The product says: do nothing, look again after 3 December |
| 4 | ORD-02095, MCH-030 (ours) | Bookkeeping | A household business (the secondary segment) on its own website. MoMo charged VND 25,170, which is correct under the contract in force since 15 October. The books recorded VND 18,458 at the old rate, leaving VND 6,712 open. The agent weighs "provider overcharged" against "books out of date", checks the contract by date, and concludes: correct the books, do not claim. Two approvers, because the books change |

**Why this fourth situation.** The fixed three are a loss, an excess and a delay. This adds the bookkeeping kind, on a merchant of the secondary segment, on the own-website channel. It also shows the product stopping a wrong action: a claim to a provider that did nothing wrong.

**The headline edge case: when two identifiers disagree** (ORD-01482 and ORD-01483, MCH-031). One MoMo payment of VND 1,918,000. The merchant's system attached it to one order; the gateway and the payout name the other; the payer's name matches the first. Whichever reading is right, exactly one sale is unpaid and the bank received one payment. The product follows the documented rule for the link, flags the conflict, sends it to human review, and proposes no contact with either customer until a person confirms. This goes in the README's Testing section and briefly in the video.

**The two merchant views** required by the case, MCH-018 and MCH-011, come from the same screens. Both collect through non-VPBank providers, so the VPBank alternative applies to both.
## 7. How the AI is used

**Decision: a rule engine computes, an AI agent investigates and drafts, a checker stands between the agent and the user.**

### Three layers

| Layer | What it does | Why it is built this way |
|---|---|---|
| **Rule engine** (code, no AI) | For every order: contractual net, expected payout date, waiting or overdue, matching across payment, payout, bank and books, a candidate cause from the organisers' root-cause catalogue, and the money at stake | Contract arithmetic must be exact and repeatable. Wrong numbers lose marks directly |
| **AI agent** (Claude) | For each exception, investigates with read-only tools without being told the engine's answer: pulls the records, tests competing explanations, names the cause with the records it rests on, states its confidence. Then drafts the action for its recipient and words the channel advice | This is the work a person does today by phone and message: weighing evidence, explaining, and writing the claim |
| **Checker** (code, no AI) | Rejects agent output that contains a typed figure, cites a record it was not given or a record of another merchant, calls waiting money a loss, proposes an action not allowed for the cause, or contains buyer data | The case asks for handling of wrong or harmful outputs. When the checker rejects, the engine's finding stands and a rule-based draft replaces the agent's text, labelled "rules only" |

### Two readings, compared

The engine and the agent reach their conclusions separately and are then compared.

- **They agree:** the finding is shown as read twice.
- **They disagree or the agent cannot decide:** the case is run once more on the stronger model; if the last answer still does not agree, the agent's answer is not shown and the rules' finding stands with a checked rules-only draft. A disagreement does not send the case to a person.
- **The evidence conflicts, or the rules' plan leaves a finding open:** the rules send the case to a person, who sees the readings side by side and decides. This is the rules' decision, not the agreement's.

The evaluation run of 17 December 2026 measured it on the 367 exceptions (`docs/generated/agent-eval.md`). The first answer, on the small model, agrees with the engine on 335 of 360 cases (93.06%, 95% interval 89.95% to 95.25%). The latest answer, after at most one more run on the stronger model when the model refuses, the first answer does not fit the schema or is rejected by the checker, or it agrees only in part, disagrees or gives no opinion, agrees on 367 of 367. The agent's own answer is shown on 333 of 367 cases (90.74%); the other 34 are shown from the rules. The 100 control orders, the comparison of models and repeated runs were not run. Two limits are stated wherever these numbers appear. It measures agreement with the rule engine, not accuracy against an outside truth. And both read the same loaded records and the same payout arithmetic, which the practice set and the tests cover separately.

### What the agent adds

In this dataset the rule engine can settle every cause on its own: each of the 22 causes has a rule-based signature. So the agent is not there to re-derive what rules settle. It adds:

1. **A second reading of every exception,** reached without the engine's answer.
2. **The explanation.** It sets out the competing explanations and the records that rule each one out. In situation 4, an open amount on a MoMo order could be a provider overcharge or books on an old rate; the agent shows why it is the second.
3. **Conflicting evidence stated, not guessed away.** When the gateway reference and the OMS link point at different orders, the agent says so and the rules send the case to a person (the headline edge case).
4. **The action in the recipient's terms.** A claim to a carrier with the waybill, delivery time and contract clause. A refund proposal with both captures. A book correction shown as entries, with a short explanation in words that the owner or finance manager can read when approving.
5. **Channel advice in plain words,** from the cost and speed the engine measured for each channel. Not built: the channel verdicts are the rules' (section 10).

Real merchant data is messier than this dataset: references go missing, formats differ, and one order can have several problems. That is where a second reading that weighs evidence earns its place.

A plain-language question box ("Tiền tuần này về đủ chưa?") is designed but sits outside the planned days. It is built only if something finishes early.

### Which model does which job, and what it costs

A product sold to SME merchants has to be cheap to run. Before the build we costed every place the product calls a model, from the data's real volumes and the vendor's published prices (research note 10). The table is that estimate; the measured cost follows it.

| Work | Share | Model | Estimated cost |
|---|---|---|---|
| Clean and waiting orders | 85% of orders | None: rules only | Nothing |
| Routine exceptions | 87% of exceptions | `claude-haiku-5-5`, the smallest current model | USD 0.0024 each |
| Hard exceptions, and routine ones that fail a check | 13% by rule, plus an assumed 10% of routine cases run again: about 22% of exceptions in all | `claude-opus-5-5` | USD 0.090 each |
| Channel advice | Once a month per merchant | `claude-haiku-5-5` | USD 0.002 each |

As designed, a rule marks a case as hard before any model is called: two identifiers point at different orders, the card rail had to be assumed, the amount rests on a projected date, or the amount is above VND 1,000,000 (not built: see "Measured" below). A routine case is run again on the stronger model, once, when the model declines, its answer does not fit the result schema, the checker rejects its result, or it agrees only in part with the rule engine, disagrees with it or gives no opinion. This automatic re-run is the last item on the cut list (section 13).

- **Per exception:** about USD 0.022, against USD 0.090 if the strongest model handled everything.
- **Per merchant a year, base case** (VND 1.2 billion of revenue, 5% of orders in exception): about USD 2, or VND 54,000. Running the strongest model on everything would cost about VND 244,000, more than the business case allows per merchant for model usage, onboarding and support together.

**Measured.** The built product does not apply the hard-case rule: every case starts on the small model, and the re-run sends it to the stronger model. In the evaluation run 140 of the 367 exceptions (38.15%) were run again, 130 of them naming a rejection by the checker, against the 22% planned. The pass cost USD 10.75, or USD 0.0293 per exception, against the estimate of USD 8.01 and USD 0.022 (USD 10.85 with the earlier attempts the run replaced; `docs/generated/agent-eval.md`). Only the cost per exception is measured; projected at that mean over the base merchant's assumed 94 exceptions a year, the model cost would be about VND 72,000 a year instead of VND 54,000, still within the variable cost the business case allows. The channel advice calls no model, because the agent's part of it is not built.

Three limits. The comparison of models planned for the evaluation (every case on the smallest and the strongest model, and a cause kept on the small model only if it does as well there) was not run, so the split between the models is still a plan. A weak draft that names the right cause is not caught by the checks, so drafts also have to be read by hand. And the exception rate in real trading is our assumption; the data package's own rate is 15.3%, and the data package was built to contain exceptions.

### What the agent never does

- Compute or alter a figure. It writes references to record fields, and the product fills in the engine's values.
- Execute anything. It proposes; people approve; the product sends and posts nothing.
- See another merchant's data, or a buyer's name or phone number. Records are scoped to one merchant, and no personal or free-text field is loaded, so none can reach the model.
- Treat text inside the data as an instruction. Descriptions and notes never reach it.

### If the model is unavailable

The product still runs the whole journey in a clearly labelled rules-only mode. Judges see a video and a README, and the top four teams demo live at the Hackathon, so the product cannot depend on a network call.

## 8. Rules and parameters

These go into the BRD's "business rules and parameters" table, each with its value and its reason.

### Binding rules, taken as given

Appendix A and the contract file: the net formula, fees on the amount the customer paid, commission and withholding on the seller basis, rounding to the nearest dong, the business calendar, the cut-off hour, the SLA, and one business day of grace. Our reading reproduces 50 of 50 practice orders, counting one card order with an undetermined rail as blank, as the practice set does (research note 03).

### Our own rules, where the binding rules are silent

| # | Rule | Value | Reason |
|---|---|---|---|
| 1 | What counts as a capture | Payment status `success`, or `collected_by_carrier` for COD | The only reading that scores 50 of 50; counting `partial` and `held` scores 46 |
| 2 | Which payments belong to an order | The gateway's order reference, over the merchant system's link | The data package's convention; the other reading scores 48 of 50 |
| 3 | Clock for the payout date | Payment completion time, or initiation if missing; order time for COD | The package's guidance. Only 3 orders' dates differ under the other choice and no verdict changes |
| 4 | Card order whose rail cannot be determined | Domestic rail, labelled as an assumption | Appendix A says so. Affects 4 orders, VND 85,128 |
| 5 | Held payment | Projected date on the same clock; an exception once that date plus grace has passed; sized at the projected net; labelled a projection | The catalogue expects holds to be judged; the practice set gives them no date |
| 6 | Order marked paid with no money behind it | Sized at the amount the customer should have paid | Matches the package's worked example; no fee exists on a payment that never succeeded |
| 7 | Mis-linked payment | Link follows the gateway reference; exposure is one order's amount per pair; always human review; no customer contacted before confirmation | The evidence conflicts on all 8 pairs. One sale per pair is unpaid either way |
| 8 | Chargeback | Sized at the full debit, with its breakdown shown | Matches the package's worked example |
| 9 | COD order not yet delivered | In transit, "awaiting delivery", no payout date yet | Nothing has been collected, so nothing is due |
| 10 | Penalty on an order that really was late | An explained deduction, not an exception | A penalty is only disputable when delivery was on time. All 15 in the data are on on-time orders |
| 11 | Bank lines that are not payouts | Classified by counterparty: the merchant's own bank (interest, account fee), the merchant's own account name (owner top-up), a debit from a card acquirer (a card-dispute debit), anyone else (a customer transfer to match) | Uses structured fields, not description wording. Non-sales credits are recorded and classified, never dropped |
| 12 | Matching a customer transfer to an order | Same merchant, same amount, dated 0 to 2 days after the order's payment was started; one credit to one order; the payer's name only corroborates | Matches 25 of 25 uniquely in the data |
| 13 | Order-less payout deductions (advertising) | Shown at merchant level, never spread over orders | The package's guidance |
| 14 | E-invoice timing | No rule in the MVP | No dated source for a deadline. An invoice left unadjusted after a refund is shown as a note only |

### Tolerances

| Parameter | Value | Reason |
|---|---|---|
| Amount tolerance | 0 dong | Money is whole VND and the practice set matches exactly. A non-zero tolerance would hide the small overcharges |
| Grace before "overdue" | 1 business day | Appendix A |
| Small claims | Each is shown on its own line | The 45 small cases in the data (overcharge, missing shipping, undue penalty; average about VND 25,000) sit with different merchants, providers and months, so grouping would merge almost nothing. Grouping per provider per month matters at real volumes and is left to the roadmap. Customer-money cases are never delayed |
| Ageing bands | 0–30, 31–60, 61–90, over 90 days | Standard receivables bands |

### Priority order of the worklist

1. **Customer money** (double charge, cancellation not refunded). The case says to handle these first. Once a customer complains about a double charge, the provider has 30 working days to resolve it.
2. **Losses with a clock** (chargebacks). A missed response deadline loses the money.
3. **Money at risk with an unlicensed holder** (overdue COD). Carriers are not licensed payment intermediaries.
4. **Money at risk with a provider** (overdue payout, hold, overcharge, missing shipping, undue penalty).
5. **Money owed by a customer, or missing in the store** (part payment, order marked paid with no money, cash-drawer shortage, mis-linked pair after confirmation).
6. **Book corrections.**
7. **In transit:** listed separately as "waiting, no action".

Within a level: larger amount first, then older.

## 9. Responsible operation

| Requirement | How the product meets it |
|---|---|
| The agent proposes and never executes | No function in the product can send a refund, a claim, a chargeback response, a journal entry or a write-off. An approved action produces a document to send or post by hand; the simulated integrations only record that it was approved |
| A named approver for every action | An action cannot leave "proposed" without a named person |
| A second approver above VND 1,000,000 or for any change to the books | Enforced in the action's state machine, and the second approver must be a different person |
| Audit trail | Every finding and action links to the ids of the records it rests on, the engine version, the agent's reasoning, the checker's result and the approvers with times |
| Consent before verified revenue is used elsewhere | A consent record per merchant with purpose, scope and date. The "verified revenue" summary cannot be opened for a financing purpose without it. Lending itself is a roadmap item |
| Buyer data not loaded | Names, phone numbers, addresses and free-text fields are not loaded, so they are in no prompt, no log and no screen. There is no unmask switch, because there is nothing to unmask. The agent works with order, payment and payout ids |
| One merchant never sees another's data | Every query is scoped to one merchant at the data layer, and the checker rejects any output citing another merchant's record |

Two points go into the BRD's risks. On our reading of the personal-data rules (section 4), sending buyer data to a model provider needs an agreement with the recipient. And a payment complaint, once raised, has a 30-working-day resolution deadline. We found no general legal deadline for a merchant's own refund, so the product uses a target of our own (7 days, a parameter) and labels it as ours.

## 10. Channel recommendation and the VPBank alternative

**Method.** Each provider is judged on five things. The recommendation is one of: keep, change provider, add or drop.

| Criterion | What it asks | How it is measured from the data |
|---|---|---|
| Cost | The actual fee, and whether it exceeds the contract | Effective fee against the contract rate |
| Speed | Days to payout | Days to payout, and how much is due and unpaid |
| Reliability | Exception rate, money at risk | Exceptions and money at stake per provider |
| Counterparty risk | A carrier is not a licensed payment intermediary, so COD money is protected only by contract (Appendix C of the case) | From the kind of provider: a carrier holding COD money is flagged; the other kinds are not |
| Reconciliation burden | Whether money arrives as one lump or per order | From the number of orders per payout: one payout covering many orders is a lump to be split; one payout per order is not |

The first three were already in the design; the last two are new. Both are shown beside the recommendation and used in the advice; the verdict rules in the architecture (section 7.1) are unchanged.

**The VPBank alternative.** Wherever a recommendation names or keeps a non-VPBank service, the product shows the closest VPBank service, how it compares, and what would make it the better choice.

- VPBank terms sit in a small reference table. Every row carries its source, its date and a status: **published** or **assumption**.
- Fees are published (schedule effective 1 August 2026). Settlement times and reconciliation data are not published and are labelled as assumptions.
- The sandbox contracts' fees never stand in for VPBank's.
- VPBank is ranked first only when the evidence says so.

**What an honest comparison looks like, using MCH-018** (sandbox contract terms are synthetic; VPBank figures are from its published schedule, excluding VAT):

| What MCH-018 uses now | Sandbox contract | Closest VPBank service | VPBank published fee | Honest verdict |
|---|---|---|---|---|
| VietQR | 0% | MerchantQR, VietQR Pay | 0.3% | VPBank is not cheaper. It would be the better choice only for its per-order reconciliation data, which is not publicly documented (assumption) |
| Cards online (OnePay) | 1.76% domestic | EcomPay | 0.7% plus VND 1,500 per transaction, for domestic debit cards | Cheaper above about VND 142,000 per order if the cards are domestic debit. The data does not separate debit from credit, so that is an assumption, and so is the settlement time |
| COD through carriers | 1.5% plus VND 11,000, paid after 7 business days | MerchantQR, paid before or at delivery | 0.3% | Far cheaper where the buyer accepts paying by QR. That it is also faster, and that a QR can be issued per order at delivery, are assumptions: VPBank publishes neither. Keep COD where buyers insist, and watch it closely |

On a VND 436,000 order the carrier's fee is VND 17,540, and the money is out of the merchant's hands for at least seven business days. The same order paid by VietQR Pay would cost VND 1,308. Two of this merchant's COD orders are overdue, with VND 1,161,970 at stake. That is the recommendation the data supports: move what you can from COD to QR, and it is also the one that brings the collections to the bank.

**What is built.** The rules give one verdict per listed channel, each with the rule that produced it, and the VPBank block beside it, with every VPBank figure sourced and dated or labelled an assumption. The agent's part, choosing and ordering among the verdicts and writing the reasons, is not built. On the 40 merchants of the data package the rules give 99 channel verdicts: keep 66, change provider 20, add 11 and drop 2, with no channel left without enough data; 4 merchants are also advised to open a separate business account (`docs/generated/figures.md`, section 9). Of the 295 VPBank blocks, 2 show VPBank cheaper and 45 dearer; the other 248 are not ranked, because the VPBank service is not a direct match, not every order could be priced, a term is an assumption, or the volume is low (`backend/tests/data_expectations.toml`, `[recommendation]`; computed by `backend/src/mra/core/recommend.py`). For MCH-018 the rules give change provider, from COD to prepaid, on its website and keep on its POS, and advise a separate business account (BRD, Appendix E.1, example 7).

## 11. Architecture

### The stack

| Layer | Choice | Why |
|---|---|---|
| Core, agent and API | Python 3.12, FastAPI | Both engineers work in Python, and the research scripts that already pass the practice set are Python, so the rules are restructured, not rewritten |
| Money | Whole VND as integers, rates as integer basis points; a test fails the build on any floating-point arithmetic in the core | Wrong contract arithmetic loses marks directly |
| Data | The organisers' CSV files read into typed records and checked against their manifest. Findings are recomputed in memory on each start | Findings are a pure function of data and rules; a stored copy could go stale |
| Stored state | One SQLite file for what people and the agent do: investigations, proposals, approvals, consents, the audit trail | No database server to install |
| AI | Anthropic Python SDK, our own tool loop; as designed, `claude-haiku-5-5` for routine cases and `claude-opus-5-5` for hard ones. As built, every case starts on `claude-haiku-5-5` and some are run again on `claude-opus-5-5` | Section 7; details below |
| Front end | React and TypeScript, with a component library; two typed dictionaries, Vietnamese and English | UX is marked; a missing translation fails the build |
| Tests and checks | pytest, ruff, mypy, Vitest; one CI job | |

**Setup for a judge:** put the organisers' data package in place (it is not in the repository), then three commands and one address in the browser. No database server, no Docker, and no API key is needed to see the whole journey.

### How the pieces fit

Load → Forecast → Match → Evaluate → Agent investigation → Checker → Recommendation → Approval → Audit.

- **Isolation by construction.** Every stage, tool and API route receives a scope object for exactly one merchant. A request for anything outside it gets "not found", the same as something that does not exist.
- **Personal data is not loaded.** Names, phone numbers and free-text fields are never loaded, so they are never sent to the model or shown on a screen. This also keeps any instruction-like text hidden in the data away from the agent.
- **Several findings per order, one primary.** Every rule is tested on every order, so one problem cannot hide another. Money is sized at order level: what the contract provides, minus what arrived.
- **No rule reads a description.** Bank lines are classified by counterparty and link fields. A chargeback is tied to its order by structure (the acquirer, the timing, the amount); the text only corroborates.

### The agent

| Decision | What | Alternative rejected |
|---|---|---|
| Models | As designed: `claude-haiku-5-5` for routine exceptions and channel advice; `claude-opus-5-5` for the exceptions a rule marks as hard and for routine cases that fail a check. As built: every exception starts on `claude-haiku-5-5` and only the re-run reaches `claude-opus-5-5`; the hard-case rule and the AI channel advice are not built (section 7, "Measured"). One loop and one prompt, a model name per tier | `claude-opus-5-5` on every exception: about four times the running cost. `claude-haiku-5-5` on everything: cheapest, but hard cases are where a wrong reading costs most. The evaluation's comparison, on two models and on three only if time is left, confirms or changes the split |
| Who runs the loop | Our own loop on the Messages API | The vendor-hosted agent service. Our tools are local and bound to one merchant, every call must be written to our audit trail, and the product must run offline |
| Tools | Six read-only tools, each scoped to one merchant: the order's dossier, contract rows compared, the journal, unlinked bank lines, an order search, the cash-drawer day | Tools that write. The agent has no route that changes anything |
| Figures | The agent writes references to record fields, never digits. The product fills in the values and links each to its source. The checker rejects any text containing a typed number | Letting the model write numbers and checking them afterwards, which is unreliable across Vietnamese and English number styles |
| Blind investigation | The agent is not told the engine's cause or amount | Giving the model the engine's verdict to explain, which would make agreement meaningless |
| When the model declines or fails | The case is labelled "rules only" and still gets a draft through the same checker | A separate demo path |

**Cost and time, estimated with the arithmetic in the design.** About USD 0.022 per exception; about USD 8 for the 367 exceptions; about USD 10 for a full evaluation pass that adds 100 control orders (50 in transit and 50 clean); about USD 64 once to run every case on all three models (less on the two the plan expects to use); a ceiling of **USD 150** to the deadline. A full pass takes about two hours at four conversations at a time. These are the estimates made before the build. The pass of 17 December 2026 over the 367 exceptions measured USD 10.75, USD 0.0293 per exception, and 31.5 seconds per case on average (section 7, "Measured"; `docs/generated/agent-eval.md`); the control orders and the comparison of models were not run.

**What is sent to the model provider.** Order, payment and book figures of synthetic merchants, with no personal or free-text field. This is stated in the README, and listed in the BRD as a point that needs a data agreement before any real use.

### How we know it works

| Test | Passes when |
|---|---|
| Practice set | 50 of 50 on net amount and payout date, on every run of the checks |
| Worked examples | The package's 20 testable examples reproduce |
| Fixed orders | ORD-00047, ORD-00373 and ORD-02186 give the findings in section 6, with no code that names them |
| Totals | 1,813 clean, 220 waiting, 367 exceptions; owed 62,569,719, with its provisional, projected and assumed parts labelled; held 17,436,254 |
| Isolation | No route, tool or prompt can return another merchant's record |
| Checker | Each rule rejects a hand-made bad output |
| Agent evaluation | Agreement with the engine is reported per cause, stated as agreement and not as accuracy; the count of in-window orders given an action is zero |

The organisers' data is not in the repository, so the automated checks on GitHub run on a small hand-written data set with one order per cause. The full checks run on a machine that has the data, so each engineer needs a local copy of the data package to run them before every pull request.

## 12. Business case and success metrics

The slides need CapEx, OpEx, benefits and ROI in low, base and high scenarios. This first pass was settled on 17 December 2026; BRD §7.3 gives the reason for each input.

**Fixed by the case (Appendix B):** 3-year horizon; 12% discount rate; 1,760 productive hours per FTE per year; adoption of 20%, 50% and 80% of the target base in years 1, 2 and 3; 6 hours of reconciliation per merchant per week today. The case gives no number of weeks; we count 44, the working year behind its 1,760 hours (44 weeks of 40 hours).

**Our assumptions, to be labelled as such**

| Assumption | Low | Base | High | Basis |
|---|---|---|---|---|
| Target base (merchants) | 5,000 | 20,000 | 50,000 | Assumption about reach, not a measured segment: 2.5%, 10% and 25% of VPBank's about 200,000 SME customers of all industries. How many are multi-channel retailers is unknown (research note 11; BRD section 1.3). Household businesses, the secondary segment, are not counted. For scale: the base is 5.5% of the 363,585 enterprises in wholesale and retail, a ceiling for the segment |
| Share of reconciliation time saved | 50% | 70% | 80% | Assumption |
| Value of an hour | VND 25,500 | VND 25,500 | VND 25,500 | Region I minimum wage for 2026. A floor, so benefits are understated |
| Merchant's yearly revenue | VND 600M | VND 1.2bn | VND 2.4bn | Assumption, below the VND 10bn ceiling of a micro enterprise in trade and around the VND 1bn household-business line. At this size the 6 weekly hours are about 0.15 FTE: reconciliation is a part-time task of the owner or a part-time or outsourced bookkeeper, not of a dedicated accountant |
| Revenue recovered | 0.05% | 0.15% | 0.30% | Assumption. No Vietnamese leakage figure exists, and the dataset's rates must not be used |
| Collections moved to VPBank QR | 10% | 20% | 30% | Assumption: the share of yearly revenue that moves from COD to VietQR Pay at VPBank, among merchants who consent to advice. On QR alone VPBank is not cheaper than a 0% provider (section 10), so the move is from COD. Marketplace payouts cannot move, so applying the share to the whole revenue overstates it |
| Share of merchants who consent to advice and act on it | 100% | 100% | 100% | Placeholder until a pilot measures it: only merchants who consent to bank advice receive the recommendation (BRD BR-27) |
| Bank's share of the 0.3% QR fee | 50% | 50% | 50% | Assumption |
| Days moved collections stay in the merchant's VPBank account | 30.4 | 22.8 | 15.2 | Assumption, no source |
| Extra average balance per merchant | VND 5M | VND 15M | VND 30M | Derived: collections moved, of consenting merchants, held for the days above |
| Margin on balances | 3% | 3% | 3% | Assumption |
| CapEx | VND 3.0bn | VND 3.0bn | VND 3.5bn | Assumption: a team of six for six months, plus security and integration |
| OpEx per year | VND 2.4bn | VND 3.0bn | VND 4.0bn | Assumption: run team, cloud, support |
| Variable cost per active merchant per year | VND 250,000 | VND 200,000 | VND 253,000 | Assumption: model usage, onboarding and support per merchant. Model usage is estimated at about VND 54,000 of it in the base case and VND 107,000 in the high case (research note 10); at the cost per exception measured in the evaluation run, over the assumed 94 exceptions a year, the base figure would be about VND 72,000, which the base total still covers (section 7); the high case keeps the base case's VND 146,000 for onboarding and support |
| Cost-to-serve saving per active merchant per year | VND 0 | VND 0 | VND 0 | Not counted until VPBank measures it |

**Result over three years**

| | Low | Base | High |
|---|---:|---:|---:|
| Active merchants in year 3 | 4,000 | 16,000 | 40,000 |
| Hours saved per merchant per year | 132 | 185 | 211 |
| Hours saved in year 3, as FTEs | 300 | 1,680 | 4,800 |
| Value to merchants over 3 years (time and recovered revenue, less the QR fee they pay) | VND 26bn | VND 174bn | VND 782bn |
| Bank income over 3 years (QR fees and balances) | VND 1.8bn | VND 24.3bn | VND 148.5bn |
| Cost over 3 years (CapEx, OpEx and variable cost) | VND 12.1bn | VND 18.0bn | VND 34.5bn |
| ROI for the bank | −85% | +35% | +331% |
| NPV at 12% | −VND 8.8bn | +VND 3.8bn | +VND 85.9bn |

**How to read it.** On fee and balance income alone, the product loses money in the low scenario and pays back in the base one. It does not count lower churn or lower cost to serve, which the case lists among the ways a bank measures value, or lending on verified revenue, which the case treats as a roadmap idea. The value to merchants, after the QR fee they pay on moved collections, is about seven times the bank's income in the base case, most of it as time, about 185 hours a year for each merchant. That is the argument for offering it as a free service: the bank earns only if collections move to VPBank. Showing a negative low case is deliberate: a business case with no losing scenario is not believable.

**What the base case is sensitive to.** Changing one input and keeping the others: a merchant revenue 20% lower leaves a base NPV of about VND 0.07bn; if only half of the merchants consent to advice, the base NPV is about −VND 5.5bn; with no margin on balances, about −VND 6.5bn. The base NPV stays positive down to about 14,600 merchants and down to a moved share of about 16% (`docs/business/financial-model.md`, "Sensitivity").

### Success metrics

The BRD must state success metrics and expected benefits. Proposed:

| For | Metric | How it is measured |
|---|---|---|
| The merchant | Hours a week the reconciliation accountant spends reconciling | Before and after, against the 6-hour default |
| The merchant | Days from a payout falling due to the difference being flagged | From the engine's dates; today it is found "late, if at all" |
| The merchant | Share of money owed that is claimed with evidence, and share recovered | From approved actions and later payouts |
| The customer | Paid orders that were cancelled: refund proposed within our 7-day target. Double charges: refund proposed the day the second charge is found | From the worklist |
| The bank | Handling time per merchant request, current and savings balances, merchant churn, cost to serve | The measures the case's banking notes name |
| The bank | Model cost per investigated exception and per merchant a year, against the estimate of USD 0.022 and VND 54,000 | From the usage the model provider reports for every call |
| The MVP | Practice set 50 of 50; no waiting order given an action; agreement between agent and engine, reported per cause; the four situations and two merchant views shown from the submitted commit | From the checks and the evaluation run |

## 13. The plan to 23 December

Updated Tuesday 15 December. Four days were lost between 10 and 14 December: only the Appendix A engine was built. Building restarts on 15 December. The end dates do not move. There are 9 days from 15 to 23 December, two engineers, and no spare day between 15 and 20 December.

Since 14 December the fullstack engineer builds the API, the screens, the approval flow and the deterministic engine: matching, evidence, causes and sizing, the action policy and the drafts without AI, the measures and the figures export, and the mini data set for tests (D-23). After four lost days everything from matching to the agent sat with one person, so the whole journey depended on one queue. The AI and data engineer keeps the checker, the investigation agent, the evaluation, the channel recommendation and the prompt engineering document.

The build goes situation by situation (D-24). The four demonstration situations and the edge case run end to end without AI by the end of 17 December and with AI by the end of 18 December. Every order and every cause follow on 18 and 19 December. A journey that runs early is what the video, the judges' checklist and the documents all need; building each layer for all 2,400 orders first risks having nothing that runs.

### Day by day

| Day | Fullstack engineer | AI and data engineer | Documents | Milestone |
|---|---|---|---|---|
| Mon 14 | Plan re-dated; documents aligned with the agreed proposal; API contract with sample answers merged | | Workshop 19:00; Space set up | **Product idea agreed by the team; API contract fixed; API key ready** |
| Tue 15 | Screen shell and Orders screen on the real API; rules for the demonstration situations (match, evidence, five signatures, order-level sizing) | Reads the agent contract against the rule engine's output | BRD first full draft and the SME market note (merged); As-Is flow; requirements traceability table with the feature list; backlog for the four situations; team meeting 22:00 | **BRD draft ready for review** |
| Wed 16 | Approvals store; action policy and non-AI drafts; real findings behind the API; Case, Actions and Watching screens start | Checker starts; agent starts | To-Be flow; wireframes; BRD section 2 reviewed; slides storyline starts | |
| Thu 17 | Case, Actions and Watching screens; approvals, determination and consent on screen; the other 16 causes and bank lines start | Checker; agent | BRD sections 1, 4 and 5 reviewed; sequence diagram; slides storyline; financial case and VPBank terms table start | **Four situations and the edge case end to end, without AI** |
| Fri 18 | Investigation view; the other causes, bank lines and totals; mini data set; measures start | Agent investigates the four situations and the edge case on the real data | Use cases and stories; BRD sections 6 and 7 reviewed; financial case; VPBank terms table; slides draft starts | **The same journey with AI; totals reproduce on every order** |
| Sat 19 | Measures and the figures export; Analyze screens; channel screens start | Agent over every exception: first full run starts in the evening; channel recommendation starts | Slides draft; video script | Every order classified; first full run starts |
| Sun 20 | Channel screens; API specification; end-to-end checks | Evaluation; channel recommendation | Video script; BRD assembly and final slides start | **Feature freeze** (the figures were frozen on 18 December) |
| Mon 21 | Fixes only; README with Testing section; release | Prompt engineering document | BRD and slides final; final wireframes from the real screens | **Submission commit** |
| Tue 22 | Stand by | Stand by | Every document checked against the generated figures; video recorded from the submission commit | |
| Wed 23 | | | Final check; submit by 15:00 | Spare until 23:59 |

Against the plan of 14 December: the journey without AI moves from "every order on 18 December" to "the four situations and the edge case on 17 December, every order on 18 December". The first live investigations move from 19 to 18 December, because the API key was ready on 14 December instead of 16. The dates of 20 to 23 December do not move.

### Where there is no slack

1. The fullstack side now carries the deterministic engine and the screens. Each is one queue; they run side by side only because they touch different folders.
2. 17 December rests on four items landing in two days: the approvals store, the action policy and drafts, real findings behind the API, and the three screens.
3. The first full agent run on the evening of 19 December needs every exception classified by that afternoon. If the other 16 causes slip, the run covers the causes that exist, and the report says which.
4. The figures were frozen once, on 18 December, from the generated files of the submission branch and the financial model. A cause or a rule changed after that means regenerating every document.
5. The order of cuts below does not change. One case is added there, for the other 16 causes.

### Who does what

| Role | Owns |
|---|---|
| Project manager | The Space and the board, weekly goals, updates and retro, the As-Is and To-Be flows (matching the step tables of the BRD's section 3), the sequence diagram, questions to the organisers, the backlog for the four situations, the video, the final check and submission |
| Fullstack engineer | API, screens, approvals and audit, the investigation view, the API specification. Since 14 December also the deterministic engine: matching, causes and sizing, the action policy and the non-AI drafts, the measures and the figures export, the mini data set for tests. Wrote the first draft of the BRD and the SME market note for their owners to finish. Owns the repository |
| AI and data engineer | The checker, the investigation agent, the evaluation, the channel recommendation, the prompt engineering document |
| Product and marketing | The product proposal and its focus (agreed 14 December), wireframes (first and final), sections 1 and 7 of the BRD (reviewed and finished from the draft), the VPBank terms table, the financial case, the slides |
| Business analyst | The requirements traceability table with the feature list F01 to F16, sections 2, 4, 5 and 6 of the BRD (reviewed and finished from the draft) and its assembly, use cases and user stories, the final check of every document against the generated figures |

Each role has a task sheet in `docs/team/tasks/`, with every task's title, dates, description and acceptance criteria. The same tasks are on the board, each assigned to its owner. The guide to how the team uses the board is `docs/team/README.md`. Both are in Vietnamese.

### What is outside the plan, and what to cut first

**Outside the planned days, built only if something finishes early:** the plain-language question box and a screen that lists the rules and method. Grouping small claims is left to the roadmap (section 8).

**Cut now, on 14 December:**

1. The bank's portfolio view (one consent-gated merchant page stays, locked until the merchant consents).
2. The live re-run of an investigation (the stored result stays).

**Also changed now:** the comparison of models is expected to run on two models, the smallest and the strongest. The middle model is added only if time is left.

**If time still runs short, cut in this order:**

1. Charts (tables stay).
2. AI wording of channel advice for merchants other than the demonstration ones (rule-based text stays).
3. The automatic re-run of a routine case on the stronger model (a case that fails then shows a checked rules-only draft).

The order does not change. One case is added: if the other 16 causes are not done by the evening of 19 December, the channel screens are built on the measures that exist and the agent's evaluation is reported for the implemented causes only.

**Never cut:** the four situations and the edge case, both merchant views with the VPBank alternative, two-person approval, the audit trail, the consent step, no personal data loaded, merchant isolation, the rules-only mode, and the README's Testing section.

### Risks

| Risk | What we do |
|---|---|
| The API key fails or runs out | The key has been in place since 14 December. The journey without AI is complete and is what anyone gets from a clone plus the data package. But a submission with no live AI loses most of the "meaningful AI" credit |
| The agent disagrees with the engine often | Read the disagreements by cause and fix the tool, the prompt or the rule, capped at two days. If agreement is still low, report the measured number as it is; a disagreement is run once more on the stronger model and shown with the case |
| A late clarification changes a rule | Every rule choice is one parameter with a test. Change it, re-run the checks, regenerate the figures |
| The two engineers collide in the same file | Each item owns its files; the three shared files have one owner each |
| Pull requests wait for a merge | The fullstack engineer, who reviews and merges every pull request into develop (D-31), merges as soon as the automated checks pass, and at an agreed time each day at the latest |
| An engineer has no local copy of the data package | The full checks cannot run before a pull request. Each engineer places the package on the first day, as the README describes |

### What the organisers expect on BuildToLaunch

- **The tasks are on the board,** entered from the role sheets in `docs/team/tasks/` and assigned to their owners. Each member keeps the status of their own tasks up to date.
- **Two updates a week** and **a retro every week**. We suggest updates on Tuesday and Friday.
- **Every task is on the board before its work starts**, so its branch takes the board's name and the board can follow the pull request. This needs the Space connected to the repository first. The platform's help text says the branch on GitHub must match the task's branch name exactly, or nothing syncs (research note 07). Merged pull requests into `develop` do appear on the board, as separate items when the branch name matches no task; the automatic move of a task by its own branch will be checked with the first pull request made on a task's branch.
- **Workshop on Monday 14 December**, listed at 19:00 with the time still to be confirmed. By then the Appendix A engine is working, which is what we can show.
- **Ask early.** Replies to help questions send no notification, so someone has to check back.

## 14. Deliverables

| No. | Deliverable | Comes from | Suggested owner | Ready |
|---|---|---|---|---|
| 1 | Project overview slides (at most 10) | Sections 1, 5, 7, 10 and 12 | Product and marketing | 21 Dec |
| 2 | BRD (.docx), with all seven contents the case lists: market, segment and problem; stakeholders and user needs; As-Is and To-Be; business requirements and their priority; rules and parameters; scope, exclusions, assumptions and risks; success metrics and expected benefits | Research notes 08 and 09; sections 5, 8, 9 and 12; the generated rules table | Business analyst, with product and marketing | 21 Dec |
| 3 | Business flow, As-Is and To-Be, showing where AI acts and where humans approve | Appendix C of the case; sections 6, 7 and 9 | Project manager | 16 Dec |
| 4 | Use cases and user stories with acceptance criteria | Section 6; the worklist levels in section 8. Must include a "no action, wait" case: ORD-02186 | Business analyst | 18 Dec |
| 5 | Wireframes | Section 6 screens, then replaced by the real screens | Product and marketing | 16 Dec, final 21 Dec |
| 6 | Sequence diagram | Section 11, "how the pieces fit" | Project manager, confirmed by the fullstack engineer | 17 Dec |
| 7 | API specification | Generated from the code | Fullstack engineer | 20 Dec |
| 8 | Prompt engineering document | Generated from the prompts in the code, plus guardrails and edge cases. It is checked against the agent at the Hackathon, so it must be generated, not written by hand | AI and data engineer | 21 Dec |
| 9 | Source code on GitHub | The repository, with the submission commit hash | Both engineers | 21 Dec |
| 10 | README with setup, assumptions, limitations and a Testing section | The four situations, the two merchant views, the edge cases | Both engineers | 21 Dec |
| 11 | Video, 3 to 5 minutes | Recorded from the submission commit, hash on screen | Project manager | 22 Dec |

**One rule for every document:** numbers are copied from the generated figures file, never typed from memory. A number in a document that differs from the code is one of the easiest ways to lose marks.

## 15. Questions for the organisers

To raise in the official Q&A channel. For each, we state our assumption now and carry on.

1. **Mis-linked payments.** On all 8, the payer's name matches the order the merchant's system chose, while the gateway reference names the other. Is the gateway reference still to be trusted, and should the unpaid sale carry exposure? Our assumption: rule 7 above.
2. **Card orders with an undetermined rail.** Appendix A says to use the domestic rail; the practice set leaves the net blank. Our assumption: Appendix A, labelled.
3. **Held and partly paid orders.** The practice set gives them no expected date. May teams use their own projected date? Our assumption: rule 5 above.
4. **Submission.** The platform says the exact deadline and submission format are still to be confirmed. Where will they be published?
5. **The clarifications log.** Where is it published, and has anything been posted yet?

Replies to help questions on the platform send no notification, so someone must check back.
## 16. Decisions in this proposal, and what is needed next

### Decisions made, each reversible at review

| Decision | Chosen | Main alternative |
|---|---|---|
| Focus | Small and medium multi-channel retail businesses (SME); household businesses with a similar process as the secondary segment; the reconciliation accountant as primary user (the team, 14 December) | Small merchants without accounting staff, household businesses first, own online store (the earlier focus) |
| Fourth demo situation | ORD-02095, a bookkeeping case on a household business | The mis-linked pair, now the headline edge case |
| AI role | Rule engine, blind AI investigator, checker | AI only words the engine's result |
| Models | `claude-haiku-5-5` for routine cases, `claude-opus-5-5` for hard ones; about USD 150 to the deadline | `claude-opus-5-5` on everything (four times the running cost), or `claude-sonnet-5-5` on the hard cases if the comparison supports it |
| Stack | Python and FastAPI, React front end | Python only with a simple UI framework |
| Mis-linked payments | Follow the gateway reference, carry one order's amount as exposure, always human review | Exposure 0 |
| Merchant's own refund target | 7 days, labelled as ours | No target |
| Second approver for a household business | A second person the owner names | The bank; or one approver |
| Buyer names on screen | None loaded, so none shown | An unmask switch |
| Product name | REVIA, short for Revenue Intelligence Assistant (decided 17 December 2026) | Any other |
| D-23. Who builds the deterministic engine (14 December) | The fullstack engineer: matching, evidence, causes and sizing, the action policy and the non-AI drafts, the measures and the figures export, the mini data set. The AI and data engineer keeps the checker, the agent, the evaluation, the channel recommendation and the prompt document | Keep the split and accept the risk; pair on every item |
| D-24. Order of building (14 December) | Situation by situation: the four situations and the edge case without AI by the end of 17 December, with AI by the end of 18 December; every order and cause on 18 and 19 December | Finish each layer for every order before joining them |
| D-25. How the BRD is produced (14 December) | From a full draft written from the proposal, the design and the research notes; the business analyst and the product owner review and finish it section by section | Each section written from blank by its owner |
| D-26. Market evidence for the agreed customer (15 December) | Research note 11, and the BRD says what the evidence does not support: no source counts multi-channel SME retailers or measures their reconciliation time, and the wording of the primary user is left open for the team | Argue the focus from note 09, which was written around household businesses |
| D-27. Refusals by role (15 December) | The API answers 403 `ROLE_NOT_ALLOWED` when a role may not act; any approver may reject, and a rejection carries a reason | Reuse `NOT_AN_APPROVER` for every role refusal |
| D-28. API types and smoke (15 December) | Front-end types generated from the OpenAPI file; an end-to-end smoke against the real API on every pull request | Hand-written types kept in step by review |
| D-29. Shape notes for the rule engine (15 December) | **Three shape notes for the rule engine as built.** The primary cause is recorded on the order's assessment and not on the finding. A sixth difference type, `NOT_ASSESSED`, carries the label `NOT_YET_ASSESSED` and no exposure, for an order in a state the rules do not cover yet (cash at day grain, a pending bank transfer). An order with a non-zero exposure and no finding from the implemented signatures carries the label `CAUSE_PENDING`, counts as an exception and is never typed `NONE`; `DELAY` means the cut-off is inside the window and money is still due. The precedence list is `ORDER_MAPPING_ERROR`, `DUPLICATE_CAPTURE`, `COD_NOT_REMITTED`, `STALE_FEE_SCHEDULE`, `IN_TRANSIT`, a parameter and the team's own choice | A primary flag on the finding; treating uncovered orders as matched; typing every order inside its window as `DELAY` |
| D-30. Bank statement upload (15 December) | **Uploading a bank statement file is not built in this round.** The MVP reads bank statement lines from the organisers' data package, as it reads every other source; the upload named in the team's product idea moves to the roadmap | A file import for the package's own bank-line format |
| D-31. Who reviews pull requests (15 December) | **Every pull request into `develop` is reviewed and merged by the fullstack engineer, who owns the repository.** A pull request is merged when the automated checks pass | The two engineers reviewing each other's pull requests |

### What is needed to start, and from whom

| No. | What | Who |
|---|---|---|
| 1 | **Review this proposal.** The team agreed the product idea on 14 December. How each part is built is still to be agreed; the repository owner confirms the plan and the design | The whole team; the repository owner |
| 2 | **Add the collaborators to the repository,** so every member can read these documents and open pull requests | Fullstack engineer, as repository owner |
| 3 | **Connect the BuildToLaunch Space to the repository.** Done on 14 December | Fullstack engineer |
| 4 | **An Anthropic API key with about USD 150 of credit.** In place since 14 December | Fullstack engineer |
| 5 | **The focus in section 5 is agreed** (14 December). Keep it aligned with the team's product proposal | Product and marketing |
| 6 | **Send the five questions in section 15** to the organisers, and ask in the same message whether the platform's help button is the official Q&A channel | Project manager |
| 7 | **Check your own tasks on the board** against your sheet in `docs/team/tasks/`, and keep their status up to date | Everyone |

## Where the evidence is

| Topic | Note |
|---|---|
| The assignment | `docs/research/01-assignment.md` |
| The dataset | `docs/research/02-dataset.md` |
| The payout rules, verified 50 of 50 | `docs/research/03-payout-rules.md` |
| The demonstration situations | `docs/research/04-demo-situations.md` |
| Decisions | `docs/research/06-decisions.md` |
| The BuildToLaunch platform | `docs/research/07-buildtolaunch.md` |
| The team's agreed product proposal (Vietnamese) | `docs/proposal/revia-de-xuat-nhom.md` |
| The detailed design behind section 11 | `docs/proposal/architecture.md`, `docs/proposal/agent-contracts.md` |
| The team's guide to the board and each role's tasks (Vietnamese) | `docs/team/README.md`, `docs/team/tasks/` |
| The dataset study: every cause, sizing, our rule choices | `docs/research/08-dataset-study.md` |
| Market research and its 65 sources | `docs/research/09-market-research.md` |
| Market note on multi-channel SME retailers, 39 sources | `docs/research/11-market-sme-multichannel.md` |
| The BRD, version 0.3 | `docs/brd/brd.md` |
