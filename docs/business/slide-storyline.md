# Project Overview: slide storyline

Ten slides for the Project Overview (Case §8, deliverable 1: problem, solution, workflow, system architecture, business value and financial metrics). Each slide's title is its main idea, written as a full sentence. Read in order, the ten titles tell the whole story.

Every figure has its source. "Proposal" is `docs/proposal/proposal.md`, "BRD" is `docs/brd/brd.md`, "Note" is a research note in `docs/research/`, and "Model" is `docs/business/financial-model.xlsx` (sheet named). Figures from the organisers' data package describe the sandbox, not the market; the package says its exceptions are more frequent than in real life (Proposal §3). "Agent evaluation" is `docs/generated/agent-eval.md` and "Figures" is `docs/generated/figures.md`. The figures were frozen on 18 December 2026: they come from the generated files of the submission branch and from the financial model as recalculated on 17 December 2026. Visual design, colours and layout are decided separately.

## The ten titles

1. A merchant that sells on several channels cannot tell money that is late from money that is lost.
2. The customer is the multi-channel SME retailer and the user its accountant, a segment the evidence can bound but cannot size.
3. For every order, the product works out what should have arrived and when, and sorts each difference into a delay, a loss, an excess or a bookkeeping issue.
4. Rules compute, an AI agent investigates, a checker screens what the agent writes, and a named person approves every action.
5. The four demonstration situations cover every kind of difference, including money the product leaves alone and a claim it stops.
6. The AI works only where judgement is needed: at the cost measured per exception, about VND 72,000 per merchant a year in the base case.
7. The architecture keeps each merchant's data apart, loads no buyer personal data, and still runs when the model does not.
8. For VPBank, the product is a way to win merchants: it shows what each channel really costs and recommends VPBank only where its published fees support it.
9. In the base case the bank earns VND 24.3bn over three years against VND 18.0bn of cost, an NPV of VND 3.8bn, and the low case loses money.
10. Most of the value goes to merchants as time, about 185 hours a year each, so the bank offers the product free and earns only if collections move to VPBank.

## Slide 1

Title: A merchant that sells on several channels cannot tell money that is late from money that is lost.

| Supporting point | Figure | Source |
|---|---|---|
| The merchant collects through cash, QR, wallets, cards, bank transfer, cash on delivery and marketplaces, and each pays on its own schedule, with its own fees and its own report | 7 collection routes | Proposal §1 |
| Fees change under the merchant's feet: in May 2026 TikTok Shop raised its transaction fee and Lazada its processing fee, and Lazada added a fee per order. The Finance Ministry's magazine writes that a seller finds it hard to tell whether a payout gap comes from a return, a cost or withheld tax | 5% to 6%; 5% to 6% plus VND 3,000 per order | BRD §1.2, M42 and M45 |
| The books alone do not show what is wrong: in the data package, many open receivables belong to orders that are only waiting, and many exceptions leave no open receivable at all | 220 of 451 open receivables are only waiting; 136 exceptions have none | Proposal §3 (dataset observation) |
| The evidence on the size of the pain is thin. In the BRD's words, the research "found no Vietnamese measurement of reconciliation time or revenue leakage: the 6-hour default rests on an Australian vendor survey" | 6 hours a week; 435 Australian SMEs surveyed | BRD §1.8; BRD M29 |

Visual: `docs/diagrams/as-is-flow-slide.png`. It must show the eight stages of today's order-to-cash journey, who does each, and the two stages where money is found late (stage 4) or not recovered (stage 7).

What a judge should remember: today the accountant finds a missing payout late, if at all, and cannot tell a delay from a loss.

## Slide 2

Title: The customer is the multi-channel SME retailer and the user its accountant, a segment the evidence can bound but cannot size.

| Supporting point | Figure | Source |
|---|---|---|
| The target customer is a small or medium retailer selling through its own website, social channels, marketplaces and possibly a store; household businesses with a similar process are the secondary segment. The primary user is the accountant who reconciles revenue; the owner or finance manager approves | agreed by the team on 14 December 2026 (D-21) | Proposal §5; BRD §1.5; Note 06 |
| SMEs make up almost all enterprises, and the wholesale and retail section is the ceiling for the segment. The count still includes wholesale, vehicle repair, large firms and single-channel firms | 97.4% of enterprises are SMEs; at most 363,585 enterprises in wholesale and retail | BRD §1.2, M36 and M37; BRD §1.3 |
| Among enterprises that answered VECOM's survey, about half sell through social networks or a website and a quarter on platforms; almost all accept transfers, most accept cash, and most use accounting software | 52% social, 46% website, 25% platforms; 91% transfer, 85% cash; 88% accounting software | BRD §1.2, M39 to M41 |
| VPBank counts about 200,000 SME customers. How many of them are multi-channel retailers is unknown | about 200,000 | BRD §1.2, M19; BRD §1.5 |
| What the evidence does not support, in the BRD's words: "The research found only a ceiling for the size of the target segment, no range." The BRD infers (RN11 Q4) that a dedicated reconciliation accountant "may be uncommon at the micro end" | 67.1% of enterprises are micro | BRD §1.8; BRD §1.3 and M37 |

Visual: built in the deck (`docs/business/slides/build_deck.py`): a bar chart of the VECOM channel shares (52%, 46%, 25%) from BRD M39, with the ceiling of 363,585 enterprises shown beside it and labelled "ceiling, not a market size".

What a judge should remember: the team chose a clear customer and user, and says openly what the market evidence cannot show.

## Slide 3

Title: For every order, the product works out what should have arrived and when, and sorts each difference into a delay, a loss, an excess or a bookkeeping issue.

| Supporting point | Figure | Source |
|---|---|---|
| The payout rules are read correctly: the product reproduces the organisers' practice set | 50 of 50 practice orders (one card order blank, as the practice set has it) | Proposal §1, §11 |
| Every one of the 2,400 orders in the data package falls into one category: no difference, only waiting, or an exception | 1,813 clean; 220 waiting; 367 exceptions | Proposal §3 (dataset observation) |
| The money at stake is kept in two totals that are never netted: what the merchant is owed and what it holds for customers | owed VND 62,569,719; held for customers VND 17,436,254 | Proposal §3; BRD §1.4 |
| Each exception gets a cause from the organisers' catalogue, an amount, an owner and an approval path. Parts of the owed total that are not plain facts carry a label | 22 catalogue codes, 21 of them causes; VND 7,419,000 resting on conflicting evidence, VND 10,560,034 projected (shown "provisional"), VND 85,128 on an assumed card rail | Proposal §3, "Words used here"; BRD BR-12 |

Visual: a screen of the product, the Overview (screen 2), from [`../design/images/shot-overview-en.png`](../design/images/shot-overview-en.png). The screenshot is taken on the small invented data set, not on MCH-018. It shows the four cards "Due under contract", "Received", "Owed to you" and "Held for customers", the orders by status in three groups (arrived and matched, on the way, needs action), the To do list and the automatic matching by sales channel.

What a judge should remember: the numbers are exact under the contract rules (50 of 50 practice orders, one card order blank, as the practice set has it), and money held for customers is shown apart from money owed to the merchant.

## Slide 4

Title: Rules compute, an AI agent investigates, a checker screens what the agent writes, and a named person approves every action.

| Supporting point | Figure | Source |
|---|---|---|
| The rule engine computes every amount and date; the agent investigates each exception with read-only tools and is not told the engine's answer | 6 read-only tools, one merchant each | Proposal §7, §11 |
| The two readings are compared. Agreement means the evidence has been read twice. A disagreement or an agent with no opinion sends the case once more to the stronger model; if it still does not agree, the rules' finding stands with a rules-only draft. A person decides only where the rules send a finding to one, for example on conflicting evidence. Agreement is with the rule engine, not accuracy against an outside truth | First answer on the small model: 335 of 360 agree (93.06%, 95% interval 89.95% to 95.25%). Latest answer, after at most one run on the stronger model: 367 of 367. The agent's own answer is shown on 333 of 367 cases (90.74%), the rules' on 34 | Agent evaluation; Proposal §7 |
| The checker rejects agent text that contains a typed figure, cites a record it was not given or another merchant's record, calls waiting money a loss, proposes an action not allowed for the cause, or contains buyer data; the engine's finding then stands with a "rules only" draft | 11 checker rules | Proposal §7; Architecture §4.7 |
| Every action has a named approver; a second, different person approves anything above the threshold or any change to the books. The product sends and posts nothing | VND 1,000,000 | Proposal §2, §9 |

Visual: `docs/diagrams/to-be-flow-slide.png`. It must show where the AI acts (violet) and where a person approves, decides or consents (brown), and the wait path that proposes nothing. The deck uses this slide cut (the BRD uses the BPMN diagrams). It shows the product as built: no personal field is loaded; the agent runs in a batch before a case is opened; the comparison routes nothing; only the rules' plan sends a case to a person; the proposal is the rules' plan and draft, whatever the agent answered.

What a judge should remember: the AI proposes and explains, only people approve, and the product itself moves no money and posts nothing.

## Slide 5

Title: The four demonstration situations cover every kind of difference, including money the product leaves alone and a claim it stops.

| Supporting point | Figure | Source |
|---|---|---|
| Loss: ORD-00047 (MCH-018). COD collected by the carrier on 3 September, expected 14 September, still unpaid; a claim after the carrier fee | claim VND 418,460 | Proposal §6 |
| Excess: ORD-00373 (MCH-011). Two charges three minutes apart; the refund goes to the top of the queue, with two approvers because the books change | customer owed VND 931,000; merchant holds VND 922,807 too much | Proposal §6 |
| Delay: ORD-02186 (MCH-018). COD in transit, expected 2 December with grace to 3 December; the product says to do nothing and look again after 3 December. Without the one-day grace, 75 waiting orders would be flagged wrongly | 75 orders, VND 35,923,664 | Proposal §6; BRD §1.4 |
| Bookkeeping: ORD-02095 (MCH-030, a household business). MoMo charged the correct new rate and the books kept the old one; the rules propose "correct the books, do not claim", with two approvers | VND 25,170 charged; VND 18,458 booked; VND 6,712 open | Proposal §6 |
| Edge case: ORD-01482 and ORD-01483. The gateway's order reference and the merchant's own system link the one payment to different orders, so the case goes to a person and no customer is contacted | one payment of VND 1,918,000 | Proposal §6 |

Visual: a screen of the product, the AI investigation tab of the Case file (screen 4), from [`../design/images/shot-case-investigation-en.png`](../design/images/shot-case-investigation-en.png). The screenshot is taken on the small invented data set, not on ORD-02095: it shows ORD-0008, a payment captured twice, with the labelled rules-only stand-in, because the retake asks no model. It shows the explanation, each hypothesis with its outcome (Supported, Rejected) and the records for and against it, and beside them the proposal, a refund that needs two named approvers.

What a judge should remember: the product shows money in transit as waiting, never as a loss, and it stops a wrong claim against a provider.

## Slide 6

Title: The AI works only where judgement is needed: at the cost measured per exception, about VND 72,000 per merchant a year in the base case.

| Supporting point | Figure | Source |
|---|---|---|
| Rules settle clean and waiting orders with no model at all | 2,033 of 2,400 orders (85%) | Note 10, I1; Proposal §7 |
| Every exception starts on the smallest model; it is run once more on the strongest when the model refuses, the answer does not fit the schema or is rejected by the checker, or it agrees only in part with the rules, disagrees or gives no opinion. Sending hard cases straight to the strongest model is designed but not built | `claude-haiku-5-5` for all 367 exceptions; `claude-opus-5-5` for 140 of them (38.15%, against the 22% planned) | Agent evaluation, "Tiers"; Proposal §7; BRD R-31, R-32 |
| Cost per exception, measured over the 367 exceptions, against the estimate and against the strongest model on everything | USD 0.0293 measured; USD 0.022 estimated; USD 0.090 for the strongest alone | Agent evaluation, "Cost, tokens and time"; Proposal §7; Note 10, I4 |
| Per merchant a year in the base case, the AI costs part of the variable cost the business case allows, and running the strongest model on everything would exceed it | about VND 72,000, projected from the measured cost per exception over an assumed 94 exceptions a year (the model keeps the estimate of VND 54,000), of VND 200,000; VND 244,000 for the strongest model alone | BRD §7.4; Proposal §7, §12; Model, OpEx |
| The cost is measured on the data package, which was built to contain exceptions; the comparison of models was not run | one pass of 367 cases: USD 10.75 | Agent evaluation; BRD §7.4 |

Visual: built in the deck (`docs/business/slides/build_deck.py`), a chart from note 10, table I5, and the measurement: cost per merchant a year in the base case for the four designs (all on the strongest model VND 244,000; routed VND 54,000; routed with the middle model VND 30,000; all on the smallest model VND 6,000), with the built product's cost, about VND 72,000 projected from the cost measured per exception, marked beside the routed design.

What a judge should remember: the AI is placed where a person would weigh evidence, and its running cost fits a product sold to small businesses.

## Slide 7

Title: The architecture keeps each merchant's data apart, loads no buyer personal data, and still runs when the model does not.

| Supporting point | Figure | Source |
|---|---|---|
| Every stage, tool and API route receives a scope for exactly one merchant; a tool asked for something outside it answers "not found", the same as something that does not exist; the API answers 403 for another merchant's data and 404 for another merchant's order | 40 merchants in the data package, each seen only through its own scope | Proposal §3, §11; Architecture §8.1 |
| Names, phone numbers, addresses and free-text fields are not loaded, so they are in no prompt, log or screen, and there is nothing to unmask: our answer to the Personal Data Protection Law on our reading; real use also needs a data agreement (BRD A-12) | Law 91/2025/QH15, in force 1 January 2026 | Proposal §4, §9, §11; BRD A-12 |
| The agent writes references to record fields, never digits; the product fills in the engine's values, and the checker rejects any text with a typed number | none: a design rule | Proposal §11 |
| Without the model the whole journey runs in a labelled rules-only mode, and a judge needs no database server, no Docker and no API key to see it | 3 commands to set up | Proposal §7, §11 |

Visual: `docs/diagrams/system-overview-slide.png`. It must show the modules and the direction of their dependencies, the agent reaching the model only through read-only tools scoped to one merchant, what the model sees and never sees, and the workflow module as the only writer. The sequence diagram (`docs/diagrams/sequence-exception-slide.png`) is delivered separately as deliverable 6 and is not needed on this slide.

What a judge should remember: the safeguards the case requires are part of how the product is put together, and the product works without the model.

## Slide 8

Title: For VPBank, the product is a way to win merchants: it shows what each channel really costs and recommends VPBank only where its published fees support it.

| Supporting point | Figure | Source |
|---|---|---|
| VPBank's acceptance fees are public and dated, and the comparison uses them; the sandbox contracts' fees never stand in for VPBank's. VPBank does not publish its settlement times, any reconciliation file, or whether a QR carries an order reference that comes back in a statement or file; these are assumptions and never move VPBank up the ranking. Its QR Payment page does say dynamic QR can be made on NEOBiz | schedule effective 1 August 2026; VietQR Pay 0.3% excl. VAT; EcomPay domestic debit 0.7% plus VND 1,500, excl. VAT; 3 of 20 terms assumed | Proposal §4, §10; BRD M21, M22, §1.3, R-42, A-01 to A-03; `vpbank-terms.csv` |
| For MCH-018, a VND 436,000 order paid by COD costs the carrier fee and is out of the merchant's hands for at least seven business days; the same order by VietQR Pay would cost far less. Two of its COD orders are overdue | VND 17,540 against VND 1,308; VND 1,161,970 at stake | Proposal §10 |
| The comparison is honest: on VietQR, VPBank is not cheaper than the merchant's current provider; EcomPay is cheaper only above a break-even and only if the cards are domestic debit, which is an assumption | 0% (sandbox contract, synthetic) against 0.3% excl. VAT; break-even about VND 142,000 per order | Proposal §10 |
| What is built: the rules give one verdict per listed channel, with the rule behind it and the VPBank block; an agent-written recommendation is not built. Over the 40 merchants, the VPBank block shows VPBank cheaper in 2 cases and dearer in 45, and leaves 248 unranked: the VPBank service is not a direct match, not every order could be priced, a term is an assumption, or the volume is low | 99 channels: keep 66, change provider 20, add 11, drop 2; separate business account advised to 4 merchants; 295 VPBank blocks | Verdicts: Figures, section 9; VPBank blocks: `backend/tests/data_expectations.toml`, `[recommendation]`, computed by `backend/src/mra/core/recommend.py`; BRD R-41 |
| Banks already advertise reconciliation of the money that passes through their own accounts: OCB, and VPBank itself in Shop Thịnh Vượng Pro and on its QR Payment page; MB targets multi-channel sellers by name, without a named reconciliation feature. What the product adds, on the BRD's inference, is the money of the other channels and the reason for each difference | MB: over 1.5 million multi-channel business customers, by its own claim | BRD §1.8; BRD M46, M50, M56 |
| The bank sees a payout when it lands, but not the orders behind it, nor the money while a carrier, e-wallet or marketplace holds it (the BRD's inference). So the product is pitched as a way to win merchants: moving what can move from COD to QR brings collections onto rails the bank can see, which matches VPBank's 2026 pillar of a modern merchant ecosystem and acquiring services | about 200,000 SME customers | BRD §1.8; Proposal §5, §10; BRD M19 |

Visual: a screen of the product, the Advice tab of Channel analysis (screen 8), from [`../design/images/shot-channels-advice-en.png`](../design/images/shot-channels-advice-en.png). The screenshot is taken on the small invented data set, not on MCH-018. It shows one card per channel with its verdict, the rule behind it and its reason, under the label "Rules only", and under each card the figures, the providers and the reference comparison with VPBank, folded. Opened, the comparison gives each figure's source in a "Source" column and marks an assumed term with the chip "Assumption".

What a judge should remember: the VPBank alternative uses real, dated fees and says plainly where VPBank is not the better choice.

## Slide 9

Title: In the base case the bank earns VND 24.3bn over three years against VND 18.0bn of cost, an NPV of VND 3.8bn, and the low case loses money.

| Supporting point | Figure | Source |
|---|---|---|
| The case's defaults are used unchanged: 3 years after go-live, 12% a year, 1,760 hours per FTE, adoption of 20%, 50% and 80%, 6 hours a week today | no default changed | Case Appendix B; BRD §5.3; Model, Assumptions |
| What it costs, low, base and high: CapEx once, fixed OpEx a year, variable cost over three years, and the total over three years | CapEx VND 3.0bn, 3.0bn, 3.5bn; fixed OpEx VND 2.4bn, 3.0bn, 4.0bn a year; variable cost VND 1.875bn, 6.0bn, 18.975bn; total VND 12.075bn, 18.0bn, 34.475bn | Proposal §12; Model, Summary |
| The base variable cost of VND 200,000 per merchant a year is split, not increased: AI model usage and the rest for onboarding and support. Every other input is labelled an assumption, with its reason on the Assumptions sheet; the high case keeps the base support rather than claim an economy of scale | VND 54,000 and VND 146,000; high VND 107,000 and VND 146,000 of VND 253,000 | Proposal §12; Model, OpEx and Assumptions |
| Bank income over three years from QR fees and balances, and the additional deposits behind it. QR fees are 44% of the base income, and the model leaves out VPBank's 2026 "Zero Fee" programme for merchants registering for QR Payment | income VND 1.8bn, 24.3bn, 148.5bn; deposits in year 3 VND 20bn, 240bn, 1,200bn; QR fees VND 10.8bn of the base 24.3bn | Proposal §12; Model, Summary; BRD §7.3, M21 (N31) |
| Return for the bank, low, base and high | ROI −85%, +35%, +331%; NPV −VND 8.8bn, +3.8bn, +85.9bn | Proposal §12; Model, Summary |

Visual: built in the deck (`docs/business/slides/build_deck.py`), a chart from the Summary sheet of `financial-model.xlsx`: cost and bank income over three years for the low, base and high scenarios side by side, with the NPV of each scenario under its name.

What a judge should remember: the case uses the organisers' defaults, and it shows a losing scenario on purpose: "a business case with no losing scenario is not believable" (Proposal §12).

## Slide 10

Title: Most of the value goes to merchants as time, about 185 hours a year each, so the bank offers the product free and earns only if collections move to VPBank.

| Supporting point | Figure | Source |
|---|---|---|
| Value to merchants over three years, from hours saved and revenue recovered, less the QR fee they pay on moved collections, low, base and high | VND 26bn; 174bn; 782bn (QR fee paid VND 1.35bn; 21.6bn; 162bn) | Proposal §12; Model, Summary |
| Hours saved per merchant a year, over 44 working weeks (the year behind the case's 1,760 hours per FTE), and in year 3 as full-time staff | 132, 185, 211 hours; 300, 1,680, 4,800 FTEs | Proposal §12; Model, Summary |
| In the base case the value to merchants is about seven times the bank's income, after the whole QR fee (0.3%, excl. VAT) they pay on moved collections; the fees they would stop paying on their current channels are not added back | 7.15 times in the base case; 14.5 in the low, 5.3 in the high | Proposal §12; Model, Cash flow and metrics |
| The bank's income counts only QR fees and balances, and both come from collections moved to VPBank: the balance is derived from them, so with nothing moved the bank earns nothing. Lower churn, lower cost to serve and lending on verified revenue are not counted | 3 sources of value left out | Proposal §12; Model, Assumptions (S8, S18) |
| The base NPV depends on merchants acting on the advice: with half of them consenting, it is about −VND 5.5bn; with a revenue 20% lower, about +VND 0.07bn; with no margin on balances, about −VND 6.5bn | each with one input changed | `docs/business/financial-model.md`, "Sensitivity" |
| The inputs rest on assumptions, and the BRD says so: the target base is "an assumption about reach, not a measured segment", and the research found no public count of merchants using VPBank's acceptance services; no Vietnamese leakage figure exists; an hour is valued at the minimum wage, a floor | 20,000 merchants in the base case; VND 25,500 an hour | BRD §7.3; BRD §1.8, M24 |

Visual: built in the deck (`docs/business/slides/build_deck.py`), a chart from the Summary sheet of `financial-model.xlsx`: value to merchants, net of the QR fee, against bank income over three years for the three scenarios.

What a judge should remember: the merchant gains far more than the bank earns, which makes the product a reason for merchants to bring their collections to VPBank.
