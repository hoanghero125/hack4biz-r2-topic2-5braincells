# Diagrams

How a merchant's money is checked today, how REVIA changes that, and how the system works inside. This folder holds deliverable 3 (Business Flow Diagram), deliverable 6 (Sequence Diagram) and the system overview.

## Which file is which

| Diagram | Open | What it shows |
|---|---|---|
| Business flow, As-Is (deliverable 3) | [PDF](REVIA-BPMN-as-is.pdf), [PNG](REVIA-BPMN-as-is.png), [SVG](REVIA-BPMN-as-is.svg) | Today's work from the order to the closed case and period, by the sales staff, the shop owner and the accountant, with the messages to and from the customer, the partners and the bank |
| Business flow, To-Be (deliverable 3) | [PDF](REVIA-BPMN-to-be.pdf), [PNG](REVIA-BPMN-to-be.png), [SVG](REVIA-BPMN-to-be.svg) | The same work with REVIA, from the order to the report of the period and the owner's review. The marks "Rules" and "AI" sit on the steps where the rules or the AI act, the mark "Person" where a person approves or decides. The [captions of the submitted PDF](../submission/src/business-flow.md) and [BRD Appendix D.1](../brd/brd.md#d1-rules-ai-and-people) say what the MVP does differently |
| Sequence (deliverable 6) | [PNG](sequence-exception.png), [SVG](sequence-exception.svg) | One exception through the user, the application, the AI, the rules and the data, in four panels |
| System overview | [PNG](system-overview.png), [SVG](system-overview.svg) | The modules, which one uses which, who may do what, and what the model sees and never sees |

## Sequence: one exception from start to finish

| Panel | What happens |
|---|---|
| [1. The investigation and the proposal](sequence-exception-1.png) | The AI investigates each exception without the rules' answer, the checker screens it and the result is stored. A second command stores the rules' proposal |
| [2. Opening and deciding](sequence-exception-2.png) | A person opens the case; no model is called. Where the rules send a finding to a person, that person decides before anything can be approved |
| [3. Approving and exporting](sequence-exception-3.png) | One person approves, or two different people. A returned proposal is resubmitted. The export sends nothing |
| [4. Following to the close](sequence-exception-4.png) | People record what they sent and the reply, until the case closes |
| [All four in one view](sequence-exception-slide.png) | The main messages of the four panels, the second page of the Sequence Diagram PDF |

## Supporting drawings

| Files | What they show |
|---|---|
| [`as-is-flow.png`](as-is-flow.png), [`to-be-flow.png`](to-be-flow.png), printed as [`REVIA-business-flow-as-is.pdf`](REVIA-business-flow-as-is.pdf) and [`REVIA-business-flow-to-be.pdf`](REVIA-business-flow-to-be.pdf) | The same journey by the eight stages of the case's Appendix C. The To-Be shows where the AI acts and where people approve |
| [`to-be-overview-brd.png`](to-be-overview-brd.png) | The To-Be flow on half a page |
| [`as-is-flow-slide.png`](as-is-flow-slide.png), [`to-be-flow-slide.png`](to-be-flow-slide.png), [`system-overview-slide.png`](system-overview-slide.png) | Shorter versions with larger text, for a slide |
| [`as-is-bpmn.pdf`](as-is-bpmn.pdf), [`to-be-bpmn.pdf`](to-be-bpmn.pdf), with one picture per process: [BP-01](to-be-bp-01.png), [BP-02](to-be-bp-02.png), [BP-03](to-be-bp-03.png), [BP-04](to-be-bp-04.png) | A first BPMN set: reconciliation, channel advice, consent, and the bank's access to a merchant's summary. The submitted flows are the two at the top of this page |

Every PNG but those of the first BPMN set has an SVG of the same name.

The step numbers and the pain marks #1 to #5 on these flows are those of BRD version 1.5. The current BRD, 1.15, does not use these numbers and calls the pains PP01 to PP05, in the same order.

## Colours

Violet means the AI acts here. Brown means a person approves, decides or consents here. Each also carries a word or its own line style, so the drawings read in black and white. They apply to the sequence, the system overview and the flows by stage; the BPMN diagrams are black and white.

## Change a drawing and export it

| Drawing | Edit |
|---|---|
| Flows by stage | `gen/make_asis.py`, or `gen/make_tobe.py` with `gen/tobe_full.py` and `gen/tobe_small.py`. They write `as-is-flow.html` and `to-be-flow.html`, which are not edited by hand |
| Sequence, system overview | `sequence-exception.html`, `system-overview.html` |
| Business flow in BPMN | `gen/bpmn.py`, which adds the title band and the marks and changes some words. The drawings themselves come from bpmn.io: export the diagram as SVG over `gen/bpmn-io-as-is.svg` or `gen/bpmn-io-to-be.svg` |

Run from the repository root, after `npm run setup` and, once, `npx playwright install chromium` in `frontend/`:

```bash
python3 docs/diagrams/gen/make_asis.py
python3 docs/diagrams/gen/make_tobe.py
node docs/diagrams/export.mjs

python3 docs/diagrams/gen/bpmn.py
node docs/diagrams/gen/bpmn.mjs
```

The first two commands are needed only for the flows by stage. `export.mjs` writes the SVG and PNG files of all four pages and the two `REVIA-business-flow` PDFs. The last two commands make the two `REVIA-BPMN` drawings: the SVG files, then a PDF and a PNG of each. The submitted PDF takes its enlarged parts from these SVG files, so [build it again](../submission/README.md#rebuild) after a change. The first BPMN set is not exported here: its PDFs are the originals.

[sources.md](sources.md) says which section of the case, the BRD or the architecture each drawn element comes from, and the size limits to keep.
