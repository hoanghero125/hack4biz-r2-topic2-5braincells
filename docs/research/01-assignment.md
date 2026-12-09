# 01. The assignment

Source: `assignment/H4B S1_Round 2_Topic 2_Case.pdf`. Section numbers refer to it. Last checked: 9 December 2026.

This is a digest. Where it and the case differ, the case is right.

## The mission

> How might we use AI to help Vietnamese merchants know what they should have received, find and explain revenue leakage across channels, and act on it responsibly, while creating sustainable value for both merchants and their bank?

Vietnamese retailers and household businesses collect through cash, cards, QR codes, e-wallets, websites, cash on delivery (COD) and marketplaces. Each channel has its own fees, deductions, settlement schedule and report. A merchant can sell well and still lose money without noticing. Other differences are harmless: money still inside its settlement window, or a bookkeeping entry not yet posted. For the bank, merchants with clean, verified revenue are better acquiring, cash-management and financing customers.

This is not a full accounting or payment platform. It is a focused, practical solution for a merchant's revenue assurance journey that shows how it could support a bank's merchant services (section 2).

## The five questions the solution must help answer (section 2)

1. How much should the merchant receive for each order, and when?
2. Which orders have a difference, and is it a delay, a loss, an excess or a bookkeeping issue?
3. What caused it, who should fix it, and how much money is at stake?
4. What should be done, by whom, with what evidence and approval, and where is no action needed?
5. Which collection channels serve the merchant best?

## Users (section 3)

| User | Need |
|---|---|
| Merchant owners | See what was earned versus received and what needs action |
| Merchant accountants | Reconcile channels, correct books and prepare claims |
| Household business owners | Simple, trustworthy checks without accounting staff |
| Bank merchant-services staff and relationship managers | Understand a merchant's collection issues and recommend suitable services |
| Providers, platforms and carriers | Receive precise, evidenced claims. They are recipients, not users |

A team may focus on one segment, channel family or type of difference, and must justify the choice in the BRD.

## Part B is all required

Part B of the case covers sections 6 to 9: the MVP, the demonstration situations, the deliverables and the submission. It opens with this line: "Every item in this part is required. A missing item loses marks directly." That applies to the capabilities, the user protections and the demo situations as much as to the deliverables.

## What the MVP must do (section 6)

An AI Agent MVP with a UI that runs the whole workflow end to end. A simple UI is fine. Provider, marketplace, carrier and bank integrations may be simulated.

| Capability | The MVP must |
|---|---|
| **Analyze** | Show key measures per merchant and channel: match rate, deductions and effective fee, settlement speed, unresolved differences, open exposure and ageing. Separate sales from non-sales credits where possible |
| **Forecast** | For each order, compute the contractual net amount and the expected payout date from the contract terms and calendar (Appendix A) |
| **Evaluate** | Compare expected with actual across payment, settlement, bank and book records; decide which orders are exceptions; assign a root cause from `reference/root_causes.csv` or a taxonomy mapped to it; size the open exposure with an audit trail |
| **Recommend** | For each exception: a proportionate action, the accountable owner, the approval path and the evidence (claim, refund, book correction or simply waiting), customer-money cases first. For each merchant: a channel recommendation (keep, change provider, add or drop a channel) |

### The VPBank alternative (section 6.3)

If a channel recommendation names a payment or collection service that is not VPBank's, or keeps a non-VPBank setup, the product must also show:

- the closest VPBank service from the snapshot (MerchantQR, POS and SmartPOS, SoftPOS or EcomPay);
- how it compares with the top choice;
- what would make it the better choice.

VPBank fees and settlement times are not in the package. Cite a dated source or label the figure as an assumption, and never reuse the sandbox contracts' fees for VPBank. The ranking must stay honest: a VPBank service ranked first needs the same evidence as any other. This is not needed for order-level actions such as a claim or refund.

### Required user protections (section 6.4)

- The agent proposes but never executes refunds, chargeback responses, journal entries, write-offs or claims.
- A named human approval for every action, and a second named approver for any action above VND 1,000,000 or any change to the books. The case marks this threshold as a sandbox control.
- An audit trail linking each finding and action to its source records and approvers.
- A point in the flow where the merchant's consent is recorded before verified revenue is used for financing or any other purpose.
- Buyer personal data masked in prompts, logs and the video; one merchant's data never shown to another.

## Demonstration situations (section 7)

These four must appear in the video and in the Testing section of the README. Three use fixed orders so that all teams are compared on the same ground.

| Situation | Order | Merchant | What to show |
|---|---|---|---|
| Money at risk | ORD-00047 | MCH-018 | A COD order. Follow the carrier remittance, decide whether money is overdue, size it and propose who should act |
| Customer money | ORD-00373 | MCH-011 | Check captures and refunds. Decide whether the merchant holds money that belongs to the customer and what should happen, with approval |
| No loss, no chase | ORD-02186 | MCH-018 | An order placed close to the cut-off. Show whether it is a loss or an expected delay, and what the merchant should (not) do |
| Team-selected | our choice | any | A situation that shows our segment or what makes the solution different |

Also required: the merchant view and channel recommendation for MCH-018 and MCH-011, with the VPBank alternative where section 6.3 applies. For each situation, connect the problem, the records used, the method, the finding and the proposed action. Teams are not expected to match a predetermined answer.

The three fixed orders are worked through in [04-demo-situations.md](04-demo-situations.md).

## Deliverables (section 8)

All eleven are required (see "Part B is all required" above).

| No. | Deliverable | Required content |
|---|---|---|
| 1 | Project Overview (.pptx, at most 10 slides) | Problem, solution, workflow, system architecture, business value and the financial metrics below |
| 2 | BRD (.docx) | See "BRD contents" below |
| 3 | Business Flow Diagram | As-Is and To-Be, showing where AI acts and where humans approve |
| 4 | Use Cases and User Stories | Key interactions with acceptance criteria, including at least one "no action, wait" case. May sit inside the BRD |
| 5 | Wireframe / UI Mockup | Key screens of the working journey |
| 6 | Sequence Diagram | Interactions among user, application, AI, rules, data and mocked systems. May sit in the slides |
| 7 | API Specification | Interfaces used in the MVP: inputs, outputs, errors. One page is acceptable |
| 8 | Prompt Engineering Document | Model and parameters, system prompt, examples, guardrails, edge cases. Must match the code; it is checked against the agent at the Hackathon |
| 9 | Source code (GitHub) | The runnable MVP, with the commit hash of the submission |
| 10 | README (inside GitHub) | Setup and run steps, assumptions, limitations, and a Testing section covering the four situations (records, finding, why it is right), the two merchant views and edge cases |
| 11 | Video Demo (3 to 5 minutes) | The real product running from the submitted commit (state the hash), covering the four situations |

### BRD contents (section 8.1)

- Market context, target segment and problem statement.
- Stakeholders and user needs.
- As-Is and To-Be process.
- Business requirements and their priority.
- Business rules and parameters: our tolerances, thresholds and priorities, each with its value and rationale or source.
- MVP scope, exclusions, assumptions and risks.
- Success metrics and expected benefits.

### Financial metrics in the Project Overview (section 8.2, Appendix B)

One or two slides with CapEx, OpEx, expected benefits (for example reconciliation hours saved, recovered revenue, additional deposits or service income) and ROI in low, base and high scenarios. Use these defaults unless a dated source supports another value, and list any changed value with its source in the BRD:

| Parameter | Default |
|---|---|
| Horizon | 3 years after go-live |
| Discount rate | 12% per year |
| Productive hours per FTE | 1,760 per year |
| Adoption, share of the target base | Year 1: 20%, year 2: 50%, year 3: 80% |
| Reconciliation time today | About 6 hours per merchant per week |

## Submission (section 9)

- **Deadline:** 23:59, 23 December 2026, through the official submission form.
- **No live demo in Round 2.** Judges assess the video, repository, slides and documents. The Organizing Committee does not deploy or run the product.
- The **Top 4** (two per topic) advance to the Hackathon, where they demo live and extend this same codebase.
- **Binding sources, in order:** the published clarifications log, the case, then the data package. If something is unclear, state a consistent assumption and raise it in the official Q&A channel.

## How it is marked (Part C)

| Area | Weight | What judges look for |
|---|---|---|
| Business Analysis | 30% | Credible, dated market research kept apart from dataset observations and assumptions. A clear segment and channel focus. Requirements traced from problems to what the MVP implements. Justified rules, tolerances and method |
| Solution Design Quality | 25% | Creativity, relevance and feasibility. Good UX and system design. Meaningful AI: value beyond data retrieval, static reports or rephrasing a mismatch report, with reliable, transparent outputs and handling of wrong or harmful ones. Responsible operation: customer money first, approvals built in, data protected |
| MVP / Feature Quality | 25% | The full workflow running on every order and on the four situations. The VPBank alternative where required. Correct contract arithmetic and payout dates under Appendix A. Sound findings and root causes. Consistency with our own method, and handling of edge and no-action cases, shown in video, code and README |
| Technical Documentation and Presentation | 20% | Clear, consistent and complete documents. Reproducible setup with clear instructions. A convincing demo and business case |

### What does not earn marks, and what loses them

- Technical complexity, model size and the number of agents do not by themselves earn marks.
- These **materially reduce marks**: executing money movements or book changes without approval; presenting money in transit as a loss; leaking data between merchants.
- These **earn no credit**: rules keyed to description wording, identifiers or row order instead of reconciliation evidence.

## What is binding and what is ours to decide (section 5)

- **Binding (5.1):** the contract terms in `reference/merchant_provider_contracts.csv`, the sandbox calendar and the payout rules in Appendix A define what the merchant is entitled to and when. See [03-payout-rules.md](03-payout-rules.md).
- **Ours (5.2):** the matching approach, tolerances, investigation logic, root-cause reasoning, priorities, remediation and AI approach. No algorithm is mandated. Different conclusions are acceptable if they are reasonable, evidence-based and consistent with the contract rules and our own documented method.

## Banking practice notes worth designing around (Appendix C)

Appendix C describes today's order-to-cash journey in eight stages. The MVP mainly covers stages 3 to 7 (reconcile, detect differences, find the cause, remediate, track and close). Stages 1 and 2 provide the data, and stage 8 (report and tax) may appear in a roadmap. Its notes include:

- **Value the bank measures:** shorter handling time per request, higher CASA (current and savings account) balances, lower merchant churn and lower cost to serve.
- **Where order data comes from:** partnerships with sales-software vendors, marketplace APIs or files the merchant uploads. Each route needs a data-sharing agreement and the merchant's consent.
- **Cash:** differences usually come from the cashier's float and late deposits. Banks also monitor large or unusually split cash deposits for anti-money-laundering purposes. Leaving cash out of the MVP is acceptable if we say why.
- **Per-order VietQR or virtual accounts** let payments reconcile automatically on arrival. This is a valid process change to propose and a service the bank can offer.
- **Who handles disputes:** for cards the bank is the acquirer and handles disputes itself. For e-wallets, marketplaces and carriers the bank only helps the merchant prepare evidence to claim from the third party.
- **Chargebacks** follow card-scheme rules with reason codes, response deadlines and required documents. Missing a deadline loses the money, so an agent should track it.
- **Marketplaces:** the main risks are fees and deductions that change with platform policy, returns and unpaid COD. Small sellers rarely have a separate contract, so state which terms are checked against.
- **Settlement cycles:** know each intermediary's settlement cycle and its responsibility when it pays late.
- **Carriers are not licensed payment intermediaries.** COD money is protected only by the contract, counterparty risk is higher, and overdue COD deserves early warning.
- **Customer money first:** an unrefunded cancellation or duplicate charge is a consumer-protection issue and can become a complaint to the bank.
- **Non-sales credits:** owner top-ups and transfers of unclear origin are anti-money-laundering signals. Record and classify them rather than just excluding them.
- **Maker-checker:** one person prepares, another approves, for large actions or anything that changes the books, with amount thresholds for each approval level. The agent proposes, the merchant or accountant approves, bank staff handle the bank's part (card disputes), and every step is logged. Complaints should follow the State Bank's deadlines for payment-service disputes.
- **Acquirer risk signals:** a high refund rate or card payments that do not match orders are worth flagging.
- **Mixed accounts:** owners often mix personal and business money. Separating personal transfers from sales, and suggesting a separate business account, is useful advice.
- **Personal data:** order data holds buyers' names, phone numbers and addresses. Under the Personal Data Protection Law, mask or minimise it when sending claims to third parties and before passing it to a language model.
- **Financing:** with the merchant's consent, verified revenue can support cash-flow loans, payout advances or overdrafts. This is a roadmap idea, not part of the MVP.
