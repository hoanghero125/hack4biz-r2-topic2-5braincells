# Project Overview: slide storyline

Twelve slides for the Project Overview (Case §8, deliverable 1: problem, solution, workflow, system architecture, business value and financial metrics), the cover and the closing slide included; the organisers allow at most twelve, counting both. Each slide carries one claim, written beside its headline as a full sentence; read in order, the twelve claims tell the whole story. The deck is built from HTML in `docs/business/slides/` (see its README); this file is the source of truth for what each slide says.

Every figure has its source. In the tables below "Proposal" is `docs/proposal/proposal.md`, "BRD" is `docs/brd/brd.md`, version 1.9, "Note" is a research note in `docs/research/`, and "Model" is `docs/business/financial-model.xlsx` (sheet named). Source ids in square brackets, such as [N03] or [S26], are those of the BRD's Appendix H and of `docs/research/`. Figures from the organisers' data package describe the sandbox, not the market; the package says its exceptions are more frequent than in real life (Proposal §3). "Agent evaluation" is `docs/generated/agent-eval.md` and "Figures" is `docs/generated/figures.md`. The figures were frozen on 18 December 2026: they come from the generated files of the submission branch and from the financial model as recalculated on 17 December 2026. The screens of the product on the slides come from the small invented data set in `backend/tests/fixtures/mini`, never from the organisers' data (`docs/design/README.md`): they show what the product looks like, and the case's own figures are written on the slides as text, with their sources. On the screens money is written the Vietnamese way, so 383.000 ₫ is VND 383,000.

## The twelve claims

1. Cover: know which money has not arrived, why, and what to do next.
2. REVIA tells a merchant which money is overdue and which is not yet due, explains why, and drafts the fix for a named person to approve.
3. A merchant that sells on several channels cannot tell money that is overdue from money not yet due.
4. The customer is the multi-channel household business or micro enterprise, the user whoever keeps its books: a segment the evidence can bound but cannot size.
5. Rules compute every amount and date, an AI agent investigates, a checker screens what it writes, and a named person approves every action.
6. The built product on the invented demo data set: what is owed, the work in order, and the same actions on every row.
7. One order for each kind of finding: overdue money, customer money, money not yet due and a book error, plus a case where the evidence conflicts.
8. Rules compute the money, an agent reads the evidence without being told the rules' answer, a checker screens it, and only the workflow writes; each merchant's data stays apart.
9. COD and plain transfers account for 50 of the 367 exceptions. A VPBank QR for each order would make them unlikely to arise, and REVIA advises it only where the evidence supports it.
10. Base case: the bank earns VND 24.3bn over three years against VND 18.0bn of cost; the low case loses money, shown on purpose.
11. Most of the value goes to merchants as time, about 185 hours a year each, so we propose that the bank offer REVIA free and earn as collections move.
12. A 90-day pilot with 200 VPBank merchants, with three gates taken from the business case and one rule that stops it.

The cut changed on 19 December 2026: a cover and an executive summary come first; the former slides 3 and 4 (what the product computes, and how it works) became slide 5; the former slides 6 and 7 (the AI's cost, and the architecture) became slide 7. No figure changed. The same day, after review, the screens were retaken on the invented demo data set; money past its date is called "overdue", never "late" or "lost"; and slides 5 and 7 to 10 gained the figures named in their tables: the parts of the owed total, the AI budget in the model, today's 0% on VietQR in the sandbox, the QR fee income of the low and high cases, the revenue recovered per merchant and the count of Must requirements.

The cut changed again on 20 December 2026, when the organisers allowed twelve slides: a slide of the product as a window comes sixth, and the former slide 10 became slide 11 (value) and slide 12 (the ask and the team). The screens were retaken from the product at its new default text size, slide 5 shows a case file's timeline instead of two overview screens, and the slides use the product's terms: Shortfall, Overpayment, Not yet due and Book error. After an independent check of every figure against its source, the business case table shows fixed OpEx over three years and the margin on balances, so that its rows add up, and several claims were worded closer to their sources. No figure changed.

## Slide 1

Claim: know which money has not arrived, why, and what to do next.

The cover names the product, says in two sentences what it does, and carries three facts as chips: 2,400 orders checked against contracts, 50 of 50 practice orders exact, every action approved by a named person. It names the round, the topic, the case sponsor and the team.

| Supporting point | Figure | Source |
|---|---|---|
| Every one of the 2,400 orders in the data package falls into one category: no difference, only waiting, or an exception | 1,813 clean; 220 waiting; 367 exceptions | Proposal §3 (dataset observation) |
| The payout rules are read correctly: the product reproduces the organisers' practice set | 50 of 50 practice orders (one card order blank, as the practice set has it) | Proposal §1, §11 |

Visual: the REVIA lockup and symbol from `docs/brand/`.

## Slide 2

Claim: REVIA tells a merchant which money is overdue and which is not yet due, explains why, and drafts the fix for a named person to approve.

The executive summary previews every later slide in five panels (the problem, who it is for, what REVIA does, the evidence, the business case) and closes on the offer we propose: free for merchants; the bank earns only when collections move to VPBank, and nothing moves without a named person. Each figure on it appears again, with its source, on the slide that covers it.

| Supporting point | Figure | Source |
|---|---|---|
| The books alone do not show what is wrong: in the data package, many open receivables belong to orders that are only waiting, and many exceptions leave no open receivable at all | 220 of 451 open receivables are only waiting; 136 exceptions have none | Proposal §3 (dataset observation) |
| Every one of the 2,400 orders in the data package falls into one category: no difference, only waiting, or an exception | 1,813 clean; 220 waiting; 367 exceptions | Proposal §3 (dataset observation) |
| The two readings are compared. Agreement means the evidence has been read twice. A disagreement or an agent with no opinion sends the case once more to the stronger model; if it still does not agree, the rules' finding stands with a rules-only draft. A person decides only where the rules send a finding to one, for example on conflicting evidence. Agreement is with the rule engine, not accuracy against an outside truth | First answer on the small model: 335 of 360 agree (93.06%, 95% interval 89.95% to 95.25%). Latest answer, after at most one run on the stronger model: 367 of 367. The agent's own answer is shown on 333 of 367 cases (90.74%), the rules' on 34 | Agent evaluation; Proposal §7 |
| Return for the bank, low, base and high | ROI −85%, +35%, +331%; NPV −VND 8.8bn, +3.8bn, +85.9bn | Proposal §12; Model, Summary |
| Hours saved per merchant a year, over 44 working weeks (the year behind the case's 1,760 hours per FTE), and in year 3 as full-time staff | 132, 185, 211 hours; 300, 1,680, 4,800 FTEs | Proposal §12; Model, Summary |
| In the base case the value to merchants is about seven times the bank's income, after the whole QR fee (0.3%, excl. VAT) they pay on moved collections; the fees they would stop paying on their current channels are not added back | 7.15× in the base case; 14.5× in the low, 5.3× in the high | Proposal §12; Model, Cash flow and metrics |

Visual: none beyond the figures.

What a judge should remember: the whole case on one slide, with a pilot as the next step.

## Slide 3

Claim: A merchant that sells on several channels cannot tell money that is overdue from money not yet due.

| Supporting point | Figure | Source |
|---|---|---|
| The merchant collects through cash, QR, wallets, cards, bank transfer, cash on delivery and marketplaces, and each pays on its own schedule, with its own fees and its own report | 7 collection routes | Proposal §1 |
| Fees change under the merchant's feet: in May 2026 TikTok Shop raised its transaction fee and Lazada its processing fee, and Lazada added a fee per order. The Finance Ministry's magazine writes that a seller finds it hard to tell whether a payout gap comes from a return, a cost or withheld tax | 5% to 6%; 5% to 6% plus VND 3,000 per order | Note 11, [N06], [N08] and [N22] |
| The books alone do not show what is wrong: in the data package, many open receivables belong to orders that are only waiting, and many exceptions leave no open receivable at all | 220 of 451 open receivables are only waiting; 136 exceptions have none | Proposal §3 (dataset observation) |
| The evidence on the size of the pain is thin. In the BRD's words, the research "found no Vietnamese measurement of reconciliation time or revenue leakage: the 6-hour default rests on an Australian vendor survey". The 6 hours a week is the case's default, backed only by that one vendor's survey | 6 hours a week; 435 Australian SMEs surveyed | BRD §1.3, Appendix E.2 [S31] |

Visual: the eight stages of today's order-to-cash journey, who does each, and the two stages where money is found late (stage 4) or not recovered (stage 7), redrawn in the deck from `docs/diagrams/as-is-flow-slide.svg`. Beside them, as text, the case's own pair: ORD-00047 is 79 days past its date and ORD-02186 is still inside its window, both cash on delivery with an open receivable; only the contract's date rule tells them apart (BRD Appendix F.2; README, Testing). Below it, the same pair of verdicts in the product on the invented demo data set: [`slides/images/demo-order-overdue.png`](slides/images/demo-order-overdue.png) (ORD-0043, "Shortfall: past its payment date") and [`slides/images/demo-order-on-the-way.png`](slides/images/demo-order-on-the-way.png) (ORD-0028, "Not yet due: inside its term"). Each stage names who does it; stages 4 and 7 are outlined in amber, where money is found late or not recovered (Case Appendix C).

What a judge should remember: today the accountant finds a missing payout late, if at all, and cannot tell money not yet due from overdue money.

## Slide 4

Claim: The customer is the multi-channel household business or micro enterprise, the user whoever keeps its books: a segment the evidence can bound but cannot size.

| Supporting point | Figure | Source |
|---|---|---|
| The target customer is a household business or micro enterprise that sells on two to four of a marketplace, a website, a food app and a store. The user is whoever keeps its books: the owner, an accountant or an outside service; the owner approves and consents | two to four channels | BRD §1.2.1, §2.1 |
| SMEs make up almost all enterprises, and the wholesale, retail and vehicle repair section is the ceiling for the segment. The count still includes wholesale, vehicle repair, large firms and single-channel firms. The SME and micro shares are of all enterprises with results in 2024, not of the section | 97.4% of all enterprises are SMEs, 67.1% micro; at most 363,585 enterprises in wholesale, retail and vehicle repair at the end of 2025 | [N02]; BRD §1.2 |
| Among enterprises that answered VECOM's survey, about half sell through social networks or a website and a quarter on platforms; almost all accept transfers, most accept cash, and most use accounting software | 52% social, 46% website, 25% platforms; 91% transfer, 85% cash; 88% accounting software | [N03]; BRD §1.1.1 |
| VPBank counts about 200,000 SME customers, and names more than 5.4 million household businesses as the group its programme with the tax authority addresses. How many sell on several channels is unknown | about 200,000; over 5.4 million | [S26]; [S50] |
| What the evidence does not support, in the BRD's words: "The research found only a ceiling for the size of the target segment, no range." The BRD infers (RN11 Q4) that a dedicated reconciliation accountant "may be uncommon at the micro end" | 67.1% of enterprises are micro | BRD §1.3; [N02] |

Visual: built in the deck, a bar chart of the VECOM shares from [N03]: how enterprises sell (52%, 46%, 25%) and how they get paid and keep books (91%, 85%, 88%), with the ceiling of 363,585 enterprises beside it, labelled "a ceiling, not a market size". A further panel gives the bank's insight (the last row of slide 9's table).

What a judge should remember: the customer and user are clear; the market is bounded but not sized, so the business case runs low, base and high.

## Slide 5

Claim: Rules compute every amount and date, an AI agent investigates, a checker screens what it writes, and a named person approves every action.

| Supporting point | Figure | Source |
|---|---|---|
| The rule engine computes every amount and date; the agent investigates each exception with read-only tools and is not told the engine's answer | 6 read-only tools, one merchant each | Proposal §7, §11 |
| The checker rejects agent text that contains a typed figure, cites a record it was not given or another merchant's record, calls waiting money a loss, proposes an action not allowed for the cause, or contains buyer data; the engine's finding then stands with a "rules only" draft | 11 checker rules | Proposal §7; Architecture §4.7 |
| Every action has a named approver; a second, different person approves anything above the threshold or any change to the books. The product sends and posts nothing | VND 1,000,000 | Proposal §2, §9 |
| The payout rules are read correctly: the product reproduces the organisers' practice set | 50 of 50 practice orders (one card order blank, as the practice set has it) | Proposal §1, §11 |
| Every one of the 2,400 orders in the data package falls into one category: no difference, only waiting, or an exception | 1,813 clean; 220 waiting (219 inside their payout window, 1 COD order not yet delivered); 367 exceptions (181 shortfalls or money at risk, 30 overpayments, 156 book errors) | Proposal §3; BRD §5.3.1 and Appendix B.3 (dataset observation) |
| The money at stake is kept in two totals that are never netted: what the merchant is owed and the overpayments it must refund | owed VND 62,569,719, of which 7,419,000 provisional, 10,560,034 projected, 1,022,000 allocated by the cash-day convention and 85,128 on an assumed card rail; overpayments to refund VND 17,436,254 net (customers paid VND 17,890,000) | Proposal §3; BRD Appendix B.3; Figures §5 |
| Each exception gets a cause from the organisers' catalogue, an amount, an owner and an approval path. Parts of the owed total that are not plain facts carry a label | 22 catalogue codes, 21 of them causes; of the owed total, VND 7,419,000 provisional, VND 10,560,034 projected and VND 85,128 on an assumed card rail | BRD §5.3.1, BR-12; Proposal §3, "Words used here" |
| The case's grace day matters: without its one business day of grace, waiting orders would be flagged as overdue | 75 orders, VND 35,923,664 | Proposal §6 |
| Only the owner grants consent, per purpose; the bank sees a merchant's data only with it | consent recorded before verified revenue is used | BRD §4.2, BR-27 |

Visual: the five steps of the to-be flow as built (forecast, match and classify, investigate, screen the text, approve), redrawn in the deck from `docs/diagrams/to-be-flow-slide.svg`, and a stacked bar of the 2,400 orders by status. Beside them a screen of the product on the invented demo data set: the timeline of the case file of ORD-0043, which dates the order from its contract, base day plus 7 working days and then the grace days ([`slides/images/demo-case-timeline.png`](slides/images/demo-case-timeline.png)).

What a judge should remember: the AI proposes, people approve, the bank sees data only with the owner's consent, and REVIA moves no money.

## Slide 6

Claim: The built product on the invented demo data set: what is owed, the work in order, and the same actions on every row.

| Supporting point | Figure | Source |
|---|---|---|
| The overview leads with the shortfall past its contractual date, each part with its label, then what is due under contract, what was received and the overpayments to refund | four cards | The product; BRD §3.2.2 |
| The work list has one row per order with its kind, cause and amount, and the same three actions on every row (open the case, decide, view the proposal), each an icon button whose name shows on hover and keyboard focus | three actions per row | The product |
| A case file holds the conclusion, the amounts under the contract, the timeline, the evidence and the AI's investigation | five tabs | The product; Proposal §7 |
| A named person approves; a second, different person above VND 1,000,000 or for any change to the books. The product sends nothing: the case file is exported and the merchant sends it | VND 1,000,000 | Proposal §6, §9 |

Visual: the reconciliation overview of demo merchant MCH-A as a window, at 1350 px wide and the default text size, shown at its own size ([`slides/images/demo-product-overview.png`](slides/images/demo-product-overview.png)), beside the four steps of a working day.

What a judge should remember: this is a working product, not a mockup, and each screen leads to the next action.

## Slide 7

Claim: One order for each kind of finding: overdue money, customer money, money not yet due and a book error, plus a case where the evidence conflicts.

| Supporting point | Figure | Source |
|---|---|---|
| Shortfall: ORD-00047 (MCH-018). COD collected by the carrier on 3 September, expected 14 September, still unpaid; a claim after the carrier fee | carrier holds VND 436,000; claim VND 418,460 after the VND 17,540 carrier fee | Proposal §6; README, Testing |
| Overpayment: ORD-00373 (MCH-011). Two charges three minutes apart; the refund goes to the top of the queue, with two approvers because the books change | customer owed VND 931,000; merchant holds VND 922,807 too much | Proposal §6 |
| Not yet due: ORD-02186 (MCH-018). COD in transit, expected 2 December with grace to 3 December; the product says to do nothing and look again after 3 December. Without the one-day grace, 75 waiting orders would be flagged wrongly | 75 orders, VND 35,923,664 | Proposal §6 |
| Ledger mismatch: ORD-02095 (MCH-030, a household business). MoMo charged the correct new rate and the books kept the old one; the rules propose "adjust the books, do not claim", with two approvers | VND 25,170 charged; VND 18,458 booked; VND 6,712 open | Proposal §6 |
| Edge case: ORD-01482 and ORD-01483. The gateway's order reference and the merchant's own system link the one payment to different orders, so the case goes to a person and no customer is contacted | one payment of VND 1,918,000 | Proposal §6 |

Visual: for each situation, the case order's figures as text, and under them what that kind of proposal card looks like in the product on the invented demo data set, not the case order's own card: [`slides/images/demo-proposal-claim.png`](slides/images/demo-proposal-claim.png) (claim from the carrier, one approver), [`slides/images/demo-proposal-refund.png`](slides/images/demo-proposal-refund.png) (refund the customer, two approvers), [`slides/images/demo-proposal-wait.png`](slides/images/demo-proposal-wait.png) ("Nothing to do") and [`slides/images/demo-proposal-books.png`](slides/images/demo-proposal-books.png) (correct the books, two approvers). The source line says the cards are not these orders. The case fixes the first three orders; the fourth is the team's choice (BRD Appendix F.2).

What a judge should remember: the product shows money not yet due as waiting, never as overdue, and it stops a wrong claim against a provider.

## Slide 8

Claim: Rules compute the money, an agent reads the evidence without being told the rules' answer, a checker screens it, and only the workflow writes; each merchant's data stays apart.

| Supporting point | Figure | Source |
|---|---|---|
| Every stage, tool and API route receives a scope for exactly one merchant; a tool asked for something outside it answers "not found", the same as something that does not exist; the API answers 403 for another merchant's data and 404 for another merchant's order | 40 merchants in the data package, each seen only through its own scope | Proposal §3, §11; Architecture §8.1 |
| Names, phone numbers, addresses and free-text fields are not loaded, so they are in no prompt, log or screen, and there is nothing to unmask: our answer to the Personal Data Protection Law on our reading; real use also needs a data agreement (BRD A-12) | Law 91/2025/QH15, in force 1 January 2026 | Proposal §4, §9, §11; BRD A-12 |
| Without the model the whole journey runs in a labelled rules-only mode, and a judge needs no database server, no Docker and no API key to see it | 3 commands to set up | Proposal §7, §11 |
| The two readings are compared. Agreement means the evidence has been read twice. A disagreement or an agent with no opinion sends the case once more to the stronger model; if it still does not agree, the rules' finding stands with a rules-only draft. A person decides only where the rules send a finding to one, for example on conflicting evidence. Agreement is with the rule engine, not accuracy against an outside truth | First answer on the small model: 335 of 360 agree (93.06%, 95% interval 89.95% to 95.25%). Latest answer, after at most one run on the stronger model: 367 of 367. The agent's own answer is shown on 333 of 367 cases (90.74%), the rules' on 34 | Agent evaluation; Proposal §7 |
| The agent was also given orders that need no action, chosen by a written rule before the first call: every order waiting for a payout that is not due, and clean orders that look like an exception. It is asked in the same way as on an exception and is not told | 320 orders asked (220 waiting, 100 clean), 314 valid answers, 313 name the expected state, none proposes chasing money; one run on the small model, USD 1.28 with the repeated runs | `docs/generated/agent-controls.md` |
| The checker screens every live run of the agent; a rejected draft gives way to the rules' text | 141 of 507 live runs rejected; 11 of the 367 latest answers stand rejected | Agent evaluation, checker outcomes; BRD §7.1 |
| Rules settle clean and waiting orders with no model at all | 2,033 of 2,400 orders (85%) | Note 10, I1; Proposal §7 |
| Every exception starts on the smallest model; it is run once more on the strongest when the model refuses, the answer does not fit the schema or is rejected by the checker, or it agrees only in part with the rules, disagrees or gives no opinion. Sending hard cases straight to the strongest model is designed but not built | `claude-haiku-5-5` for all 367 exceptions; `claude-opus-5-5` for 140 of them (38.15%, against the 22% planned) | Agent evaluation, "Tiers"; Proposal §7; BRD R-31, R-32 |
| Cost per exception, measured over the 367 exceptions, against the estimate and against the strongest model on everything | USD 0.0293 measured; USD 0.022 estimated; USD 0.090 for the strongest alone | Agent evaluation, "Cost, tokens and time"; Proposal §7; Note 10, I4 |
| The model's base variable cost of VND 200,000 per merchant a year is VND 54,000 of AI use and VND 146,000 of onboarding and support. The measured cost, projected over an assumed 94 exceptions a year, is VND 18,000 over the AI budget; it fits the VND 200,000 total only if onboarding and support take VND 128,000 instead of 146,000. No source gives an NPV for that case | about VND 72,000 projected against the AI budget of VND 54,000; VND 244,000 for the strongest model alone | BRD §7.4; Proposal §7, §12; `docs/business/financial-model.md`, "of which AI model usage"; Model, OpEx |
| The cost is measured on the data package, which was built to contain exceptions; the comparison of models was not run | one pass of 367 cases: USD 10.75 | Agent evaluation; BRD §7.4 |

Visual: the system overview, redrawn in the deck from `docs/diagrams/system-overview-slide.svg`: loader, rule engine, agent (Claude, two tiers, six read-only tools) and checker in one row; web app, API (one merchant per scope) and the workflow, the only writer (approvals, consent, audit trail), in the other. Beside it, a chart from note 10, table I5, and the measurement: cost per merchant a year in the base case (all on the strongest model VND 244,000; measured and projected about VND 72,000; planned in the business case VND 54,000) against a line at VND 54,000, the AI budget in the model. Below, a screen of the AI analysis tab in the product on the invented demo data set, where no model runs: the tab shows the rules' text, labelled "Rules only" ([`slides/images/demo-ai-investigation.png`](slides/images/demo-ai-investigation.png)).

What a judge should remember: the safeguards the case requires are part of how the product is put together, the AI sits where a person would weigh evidence, and its measured running cost is VND 18,000 a merchant a year over the AI budget in the model.

## Slide 9

Claim: COD and plain transfers account for 50 of the 367 exceptions. A VPBank QR for each order would make them unlikely to arise, and REVIA advises it only where the evidence supports it.

| Supporting point | Figure | Source |
|---|---|---|
| Two kinds of exception come from money that travels without its order: cash the carrier collected and has not handed over, and bank transfers no record ties to an order. A QR made for each order would make both unlikely to arise, whichever bank issues it. The money is stuck, not lost. 18 short payments are left out, because 12 of them were already paid by VietQR | 25 COD orders, VND 19,657,460 of the VND 62,569,719 owed (31.4%); 25 transfers, no money owed; 50 of 367 exceptions | `backend/tests/data_expectations.toml`, `[totals]` and `[position]`; the test `test_the_exceptions_a_vietqr_collection_bears_on`. The organisers' data is seeded with exceptions, so this is an observation, not a market rate. It assumes that buyers accept QR (A-06) and that VPBank's QR returns the order reference (A-02) |
| VPBank's acceptance fees are public and dated, and the comparison uses them; the sandbox contracts' fees never stand in for VPBank's. VPBank does not publish its settlement times, any reconciliation file, or whether a QR carries an order reference that comes back in a statement or file; these are assumptions and never move VPBank up the ranking. Its QR Payment page does say dynamic QR can be made on NEOBiz | schedule effective 1 August 2026; VietQR Pay 0.3% excl. VAT; EcomPay domestic debit 0.7% plus VND 1,500, excl. VAT; 3 of 20 terms assumed | Proposal §4, §10; [S27], [S25]; BRD R-42, A-01 to A-03; `vpbank-terms.csv` |
| For MCH-018, a VND 436,000 order paid by COD costs the carrier fee and is out of the merchant's hands for at least seven business days; the same order by VietQR Pay at VPBank would cost far less, and by its current VietQR provider nothing. The bank earns when collections move from COD to VPBank's QR; against the sandbox's 0% VietQR provider, VPBank's QR at 0.3% is dearer, and the product does not rank VPBank first on QR, so the reason to move is leaving COD, with its carrier fee and its wait | VND 17,540 by COD; VND 0 by VietQR today (sandbox contract); VND 1,308 by VPBank VietQR Pay | Proposal §10, §12; Model, Assumptions S6; `docs/business/financial-model.md` |
| The comparison is honest: on VietQR, VPBank is not cheaper than the merchant's current provider; EcomPay is cheaper only above a break-even and only if the cards are domestic debit, which is an assumption | 0% (sandbox contract, synthetic) against 0.3% excl. VAT; break-even about VND 142,000 per order | Proposal §10 |
| What is built: the rules give one verdict per listed channel, with the rule behind it and the VPBank block; an agent-written recommendation is not built. Over the 40 merchants, the VPBank block shows VPBank cheaper in 2 cases and dearer in 45, and leaves 248 unranked: the VPBank service is not a direct match, not every order could be priced, a term is an assumption, or the volume is low | 99 channels: keep 66, change provider 20, add 11, drop 2; separate business account advised to 4 merchants; 295 comparisons with a VPBank service | Verdicts: Figures, section 9; VPBank blocks: `backend/tests/data_expectations.toml`, `[recommendation]`, computed by `backend/src/mra/core/recommend.py`; BRD R-41 |
| Banks already advertise reconciliation of the money that passes through their own accounts: OCB, and VPBank itself in Shop Thịnh Vượng Pro and on its QR Payment page; MB targets multi-channel sellers by name, without a named reconciliation feature. What the product adds, on the BRD's inference, is the money of the other channels and the reason for each difference | MB: over 1.5 million multi-channel business customers, by its own claim | BRD §1.4, Appendix C; [N25], [N27], [N30] |
| Bank staff, the merchant-services user, see one merchant's summary only with the owner's consent | one consent-gated merchant page | BRD §2.1, §6.1, BR-27 |
| The bank sees a payout when it lands, but not the orders behind it, nor the money while a carrier, e-wallet or marketplace holds it (the BRD's inference). So the product is pitched as a way to win merchants: moving what can move from COD to QR brings collections onto rails the bank can see, which matches VPBank's 2026 pillar of a modern merchant ecosystem and acquiring services | about 200,000 SME customers | BRD §1.1.3 (inference), [S26]; Proposal §5, §10 |

Visual: the 50 of 367 exceptions as the first panel; the comparison table with the COD row boxed; a bar chart of the fee on the VND 436,000 order (VND 17,540 by COD, VND 0 by VietQR today in the sandbox, VND 1,308 by VPBank VietQR Pay); and the product's advice for the COD channel of MCH-018, with the VPBank alternative beside it ([`slides/images/case-advice-cod.png`](slides/images/case-advice-cod.png)).

What a judge should remember: the bank's service removes a cause the product found in the data, and the product says plainly where VPBank is not the better choice.

## Slide 10

Claim: Base case: the bank earns VND 24.3bn over three years against VND 18.0bn of cost; the low case loses money, shown on purpose.

| Supporting point | Figure | Source |
|---|---|---|
| The case's defaults are used unchanged: 3 years after go-live, 12% a year, 1,760 hours per FTE, adoption of 20%, 50% and 80%, 6 hours a week today | no default changed | Case Appendix B; BRD Appendix E.2; Model, Assumptions |
| What it costs, low, base and high: CapEx once, fixed OpEx over three years, variable cost over three years, and the total over three years, so the rows add up | CapEx VND 3.0bn, 3.0bn, 3.5bn; fixed OpEx VND 2.4bn, 3.0bn, 4.0bn a year, VND 7.2bn, 9.0bn, 12.0bn over three years; variable cost VND 1.875bn, 6.0bn, 18.975bn; total VND 12.075bn, 18.0bn, 34.475bn | Proposal §12; Model, Summary |
| The base variable cost of VND 200,000 per merchant a year is split, not increased: AI model usage and the rest for onboarding and support. Every other input is labelled an assumption, with its reason on the Assumptions sheet; the high case keeps the base support rather than claim an economy of scale | VND 54,000 and VND 146,000; high VND 107,000 and VND 146,000 of VND 253,000 | Proposal §12; Model, OpEx and Assumptions |
| Bank income over three years from QR fees and balances, and the extra balances behind it. Both come from collections moved to VPBank, and on QR alone the product does not rank VPBank first against a 0% provider. QR fee income uses VPBank's published 0.3%; its 2026 "Zero Fee" offer for merchants registering for QR Payment is not modelled and would lower it | income VND 1.8bn, 24.3bn, 148.5bn: QR fee income VND 0.7bn, 10.8bn, 81.0bn (exact 0.675bn, 10.8bn, 81bn) and margin on balances VND 1.1bn, 13.5bn, 67.5bn (exact 1.125bn, 13.5bn, 67.5bn); extra balances in year 3 VND 20.0bn, 240.0bn, 1,200.0bn | Proposal §10, §12; Model, Summary ("QR fee income over 3 years") and Assumptions S6; BRD §7.4, [N31] |
| Return for the bank, low, base and high, to one decimal | ROI −85.1%, +35.0%, +330.7%; NPV −VND 8.8bn, +3.8bn, +85.9bn | Proposal §12; Model, Summary; `docs/business/financial-model.md`, "Proposal figures against the model" |
| The base NPV of +VND 3.8bn depends on merchants acting on the advice. Each figure is the resulting base NPV with one input changed: merchant revenue 20% lower, about +VND 0.07bn; half of merchants consenting, about −VND 5.5bn; no margin on balances, about −VND 6.5bn | each with one input changed | `docs/business/financial-model.md`, "Sensitivity" |
| Each bound holds with the other inputs at base: the base NPV stays positive down to a target base of about 14,600 merchants and a moved share of about 16% of collections; it turns negative if VPBank's share of the QR fee is below about 27% or its margin on SME deposits below about 1.9% | 14,600; 16%; 27%; 1.9% | `docs/business/financial-model.md`, "Sensitivity"; BRD §7.4 |

Visual: built in the deck, a chart from the Summary sheet of `financial-model.xlsx`: cost and bank income over three years for the low, base and high scenarios side by side, with the NPV of each scenario under its name; beside it the cost and income table to one decimal with the base column boxed, the case's defaults, and what the base NPV becomes when one input changes. Cost keeps one colour and bank income another on slides 10 and 11.

What a judge should remember: the case uses the organisers' defaults, and it shows a losing scenario on purpose: "a business case with no losing scenario is not believable" (Proposal §12).

## Slide 11

Claim: Most of the value goes to merchants as time, about 185 hours a year each, so we propose that the bank offer REVIA free and earn as collections move.

| Supporting point | Figure | Source |
|---|---|---|
| Value to merchants over three years, from hours saved and revenue recovered, less the QR fee they pay on moved collections, low, base and high | VND 26bn; 174bn; 782bn (QR fee paid VND 1.35bn; 21.6bn; 162bn) | Proposal §12; Model, Summary |
| Revenue recovered is an assumption of 0.15% of yearly revenue in the base case, counting only money that would not arrive without a claim | VND 1.8m a merchant a year (0.3m low, 7.2m high); VND 2.25bn, 54bn and 540bn over three years | `docs/business/financial-model.md`, "Revenue recovered"; Model, Assumptions S5 |
| Hours saved per merchant a year, over 44 working weeks (the year behind the case's 1,760 hours per FTE), and in year 3 as full-time staff | 132, 185, 211 hours; 300, 1,680, 4,800 FTEs | Proposal §12; Model, Summary |
| In the base case the value to merchants is about seven times the bank's income, after the whole QR fee (0.3%, excl. VAT) they pay on moved collections; the fees they would stop paying on their current channels are not added back | 7.15× in the base case; 14.5× in the low, 5.3× in the high | Proposal §12; Model, Cash flow and metrics |
| The bank's income counts only QR fees and balances, and both come from collections moved to VPBank: the balance is derived from them, so with nothing moved the bank earns nothing. Lower churn, lower cost to serve and lending on verified revenue are not counted; the cost to serve has an input set to 0 until measured | 3 sources of value left out | Proposal §12; Model, Assumptions S18 |
| The inputs rest on assumptions, and the BRD says so: the target base is "an assumption about reach, not a measured segment", and the research found no public count of merchants using VPBank's acceptance services; no Vietnamese leakage figure exists; an hour is valued at the minimum wage, a floor | 20,000 merchants in the base case; VND 25,500 an hour | BRD §7.4, Appendix E.2; Note 09 |
| Beyond the figures, and not counted: customers get their money first, never netted against what the merchant is owed; with consent, verified revenue for a financing conversation | only the merchants' time and recovered revenue are sized, by assumption | BRD §7.3 |

Visual: built in the deck, a chart from the Summary sheet of `financial-model.xlsx`: value to merchants, net of the QR fee, against bank income over three years for the three scenarios, with value ÷ bank income under each.

What a judge should remember: the merchant gains far more than the bank earns, which makes the product a reason for merchants to bring their collections to VPBank.

## Slide 12

Claim: A 90-day pilot with 200 VPBank merchants, with three gates taken from the business case and one rule that stops it.

| Supporting point | Figure | Source |
|---|---|---|
| The pilot's size and length are the team's proposal. The team loads each merchant's files with the owner's consent, because the product has no upload screen and no link to core banking. No cost is given, because the model holds none | 200 merchants, 90 days | The team's proposal, 22 December 2026 |
| What it measures. Merchant: hours a week reconciling, days from overdue to flagged, money recovered. Customer: days from a cancellation to its close | about 6 hours a week today | BRD §7.2 |
| Three gates, each the point below which the base NPV turns negative with the other inputs at base. Consent and the moved share scale the bank's income in the same way, so 16% of the 20% assumed is 80% consent | 80% of merchants consent (base assumes 100%); 16% of collections moved (base 20%); 14.4 days in the account (base 22.8) | `docs/business/financial-model.md`, "Sensitivity" and Assumptions S6, S14, S15 |
| One stop rule, in plain words | fewer than 80% consent | BRD §7.4 |
| Four answers only VPBank has: its share of the QR fee, its margin on SME balances, how soon MerchantQR pays out, and whether a QR made for one order returns its reference | share 50% assumed, about 27% needed; margin 3% assumed, about 1.9% needed | BRD §7.4, Appendix E.2 (A-02, A-14); `docs/business/financial-model.md` |
| After the pilot, from the requirements not built in this round | the bank's portfolio view of all consenting merchants; live connections to banks, payment providers, marketplaces and carriers; lending on verified revenue | BRD §4.2, BR-43 to BR-45 |
| The team, by name and role | 5 people | README, Team |

Visual: none beyond the panels; the two pilot numbers and the three gates large; the team as five names with roles.

What a judge should remember: the ask can be answered with yes or no, and the team has said in advance what would make it stop.
