# Documents

Every document of REVIA, an AI agent that tells a merchant what each order should have paid, explains each difference and drafts the action for a person to approve. Start with the eleven deliverables, or go straight to the question you have.

## The eleven deliverables

The list is the one of section 8 of the [case](../assignment/H4B%20S1_Round%202_Topic%202_Case.pdf).

| No. | Deliverable | Open |
|---|---|---|
| 1 | Project Overview | [PowerPoint](business/slides/REVIA-deck.pptx), [PDF](business/slides/REVIA-deck.pdf) |
| 2 | BRD | [Word](brd/REVIA-BRD-v1.11.docx), [PDF](brd/REVIA-BRD-v1.11.pdf), [Markdown](brd/brd.md) |
| 3 | Business Flow Diagram | [As-Is](diagrams/REVIA-BPMN-as-is.pdf), [To-Be](diagrams/REVIA-BPMN-to-be.pdf) |
| 4 | Use Cases and User Stories | [use-cases.md](requirements/use-cases.md) |
| 5 | Wireframe and UI Mockup | [ui-mockup.md](design/ui-mockup.md) |
| 6 | Sequence Diagram | [sequence-exception.png](diagrams/sequence-exception.png) |
| 7 | API Specification | [api/README.md](api/README.md), [openapi.json](api/openapi.json) |
| 8 | Prompt Engineering Document | [prompt-engineering.generated.md](generated/prompt-engineering.generated.md) |
| 9 | Source code | [`backend/`](../backend) and [`frontend/`](../frontend), tag `r2-submission` |
| 10 | README | [README.md](../README.md) at the root |
| 11 | Video Demo | [Release `r2-submission`](https://github.com/hoanghero125/hack4biz-r2-topic2-5braincells/releases/tag/r2-submission), [script in Vietnamese](demo-script.md) |

## Find an answer

| Question | Read |
|---|---|
| How are payout amounts and dates computed? | [Payout rules](research/03-payout-rules.md), [BRD section 5.1](brd/brd.md#51-settlement-and-calculation-rules) |
| What did the AI do on a case? | [Seven cases, step by step](generated/agent-cases.md) |
| How often does the AI agree with the rules, and does it chase money that is not due? | [Agent evaluation](generated/agent-eval.md), [control test](generated/agent-controls.md) |
| How is the system built, and what keeps the AI in check? | [Architecture](proposal/architecture.md), sections 2 and 4 |
| How is each requirement traced? | [Requirements traceability matrix](requirements/rtm.md) |
| What was tested, and how do I repeat it? | [Testing](testing.md) |
| What are the figures of one merchant? | [Figures](generated/figures.md) |
| What does it cost, and what does the bank earn? | [Financial model](business/financial-model.md) |
| Where do the market claims come from? | [BRD Appendix H](brd/brd.md#appendix-h-sources), [research notes](research/README.md) |
| How do I run it? | [Running](running.md) |
| What is built, and where does it stop? | [Status and limitations](status.md) |

## Folders

| Folder | What it holds |
|---|---|
| [`brd/`](brd/README.md) | The business requirements document and its export scripts |
| [`business/`](business/README.md) | The financial model, VPBank's published fees, the slides |
| [`requirements/`](requirements/README.md) | Use cases, user stories and the traceability matrix |
| [`proposal/`](proposal/README.md) | Architecture, agent contracts and the product proposal |
| [`design/`](design/README.md) | Wireframes and screenshots |
| [`diagrams/`](diagrams/README.md) | Business flows, sequence diagram, system overview |
| [`api/`](api/README.md) | The API specification |
| [`generated/`](generated/README.md) | Figures, rules and AI results written by the product's own commands |
| [`research/`](research/README.md) | The assignment, the data, the rules and the market, studied one note at a time |
| [`images/`](images/README.md) | Two screens of the product on the organisers' data |
| [`brand/`](brand/README.md) | The REVIA logo files |
| [`submission/`](submission/README.md) | Builds the submission package |
| [`team/`](team/README.md) | The team's working notes in Vietnamese; not part of the submission |
