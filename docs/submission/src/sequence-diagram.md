<div class="sheet">

## One exception, from start to finish

| Who takes part | Names in the diagrams |
|---|---|
| User | **User**: the accountant, the owner or the second approver of one merchant |
| Application | **Web app** (the screens), **API** (the routes behind them) and **Batch run** (two commands: one starts each investigation, the other stores the rules' proposals). The view below draws all three as **Application** |
| AI | **Agent**: a language model with six read-only tools. It starts on a routine tier and moves once to an upper tier when needed |
| Rules | **Rule engine**: computes every figure, date and cause. **Checker**: accepts or refuses the agent's answers |
| Data | **Workflow store**: proposals, approvals, investigations and the audit trail. It is the only part that writes |
| Simulated systems | **Simulated systems**: the merchant's order system, the providers, marketplaces and carriers, the bank statement and the books, read from the organisers' data package |

![The four panels in one view](../../diagrams/sequence-exception-slide.svg)

Three things hold in every panel. The agent only reads and replies, so no arrow leaves it towards a write. What people approve is the rules' proposal: its action, its amount and its number of approvals never depend on the agent, and its letter uses the AI's wording only if the checker accepted it. Nothing leaves REVIA by itself: a person sends the approved letter and records what came back.

Sources, in the repository: the [architecture](../../proposal/architecture.md), sections 2.1, 4.2 to 4.9, 5.1 to 5.3 and 8.2; rules R-46 to R-49 of the [BRD](../../brd/brd.md); decisions D-27, D-32, D-36, D-37 and D-41 of the [decision log](../../research/06-decisions.md).

</div>

<div class="sheet">

## 1. The investigation and the rules' proposal, before anyone opens the case

![](../../diagrams/sequence-exception-1.svg)

</div>

<div class="sheet">

## 2. Opening the case and deciding

![](../../diagrams/sequence-exception-2.svg)

**Example: ORD-01482 and ORD-01483 (MCH-031).** One payment of VND 1,918,000 carries two identifiers that name different orders. Nothing is proposed until the owner or the accountant says which one holds. The proposal that follows needs two approvers, because the books change.

</div>

<div class="sheet">

## 3. Approving and exporting

![](../../diagrams/sequence-exception-3.svg)

</div>

<div class="sheet">

## 4. Following the case to its end

![](../../diagrams/sequence-exception-4.svg)

**Example: ORD-00047 (MCH-018).** The claim to the carrier is VND 418,460. It closes on one credit of that amount from the carrier, booked on or after the day the claim was sent, or when an approver closes it with a reason.

</div>
