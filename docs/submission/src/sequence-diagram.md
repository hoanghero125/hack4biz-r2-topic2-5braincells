## One exception, from start to finish

| Who takes part | In the diagram |
|---|---|
| User | The accountant, the owner or the second approver of one merchant |
| Application | The web app, the API and the batch run that starts each investigation |
| AI | The agent: a language model with six read-only tools, on a routine tier and an upper tier |
| Rules | The rule engine, which computes every figure, date and cause, and the checker, which accepts or refuses the agent's answers |
| Data | The workflow store: proposals, approvals, investigations and the audit trail. It is the only part that writes |
| Simulated systems | The merchant's order system, the providers, marketplaces and carriers, the bank statement and the books, read from the organisers' data package |

![The whole path in one view](../../diagrams/sequence-exception-slide.svg)

Three things hold in every panel that follows. The agent only reads and replies, so no arrow leaves it towards a write. What people approve is the rules' proposal, whatever the agent answered. Nothing leaves REVIA by itself: a person sends the approved letter and records what came back.

<div class="sheet">

## 1. The investigation, before anyone opens the case

![](../../diagrams/sequence-exception-1.svg)

</div>

<div class="sheet">

## 2. Opening the case and deciding

![](../../diagrams/sequence-exception-2.svg)

</div>

<div class="sheet">

## 3. Approving and exporting

![](../../diagrams/sequence-exception-3.svg)

</div>

<div class="sheet join">

## 4. Following the case to its end

![](../../diagrams/sequence-exception-4.svg)

</div>
