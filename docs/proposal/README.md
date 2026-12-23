# Proposal and design

How REVIA is designed, how the AI agent is held to its job, and the reasoning behind the product. An engineer should start with the architecture; a business reader with the summary of the proposal.

| File | What it answers |
|---|---|
| [architecture.md](architecture.md) | How is the product put together, and why? What is built is stated as built; a design that was not built is marked |
| [agent-contracts.md](agent-contracts.md) | What exactly is sent to the model, which tools it may call, which answer it must return, and how much one investigation may use |
| [proposal.md](proposal.md) | What does REVIA do, for whom, how is the AI used, and what is the business case? [Section 1](proposal.md#1-summary) is the summary |
| [revia-de-xuat-nhom.md](revia-de-xuat-nhom.md) | In Vietnamese: the users, their pains, the problem statement and the solution flow, with [a picture of the flow](images/revia-luong-giai-phap.png) |
| [tom-tat-de-xuat.md](tom-tat-de-xuat.md) | In Vietnamese: a summary of `proposal.md`, with the results on the data and the four demonstration situations |

REVIA is for household businesses and micro enterprises, as [BRD section 1.2](../brd/brd.md#12-target-segment-and-selection-rationale) explains. The proposal and the two Vietnamese texts still say small and medium retailers. Where they differ from the BRD or the architecture, the BRD and the architecture hold.

## Sections of the architecture worth opening

| Section | Answers |
|---|---|
| [2. Structure](architecture.md#2-structure) | Which module may use which, and how one merchant's data is kept from another |
| [3. The pipeline](architecture.md#3-the-pipeline-end-to-end) | How an order goes from raw records to a finding with a cause and an amount |
| [4. The agent](architecture.md#4-the-agent) | What the agent is told, what it is not told, and the eleven rules of the checker |
| [5. Approvals, audit and consent](architecture.md#5-approvals-audit-and-consent) | Who may approve, when two people are needed, and how the audit trail is chained |
| [7. Channel recommendation](architecture.md#7-channel-recommendation-and-the-vpbank-alternative) | How a channel verdict is reached, and how VPBank is compared fairly |
| [8. Interfaces](architecture.md#8-interfaces) | The API routes and the screens |
| [15. Decision log](architecture.md#15-decision-log) | Each design decision, its reason and the option rejected |
