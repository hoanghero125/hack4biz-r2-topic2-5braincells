# Status, deliverables, assumptions and limitations

What exists today, part by part, the deliverables and documents, who owns what, what the product assumes, and where it stops. The short version is in the [README](../README.md#how-it-works). Each requirement of the case is traced to its evidence and state in [`requirements/rtm.md`](requirements/rtm.md).

## Status

State as of 22 December 2026. "Built" means merged on `develop`.

### In short

- The engine (all 21 causes of the case's catalogue, bank lines, every one of the 2,400 orders classified) runs.
- The API has its full contract, and in engine mode its orders, order detail, findings (the action queue: customer money first, then losses with a deadline, then overdue cash on delivery), proposals, approvals, answers to findings, export packs, case follow-up, untied credits, receivables by holder, period revenue, cause catalogue, overview, measures (by channel and by provider) and channel recommendation (rules only: one verdict per listed channel, with the VPBank alternative) run on the rule engine, the action policy and the workflow store.
- The investigation read serves what `mra agent run` stored, or, with no API key, the rules' own reading stored by `mra agent rules-only`, and `/api/meta` says which parts are real; what answers `501` in each mode is under [Limitations of the API and the web app](#limitations-of-the-api-and-the-web-app).
- `mra figures` writes every merchant's measures to `docs/generated/figures.md`.
- With real data, consent is stored: a bank user's merchant list holds the merchants whose latest advisory consent is a grant (none on a fresh database), and the bank summary answers `403 CONSENT_REQUIRED` until one is given, then the merchant's totals and the channel verdicts of its rules-only recommendation (never the merchant-level advice).
- The web app runs on that API: Sign in, Overview, Orders, the Case file (Summary, Evidence, AI analysis, Proposal and History tabs), To do, Receivables, Untied credits, Period revenue, Proposals, Channel analysis (Measures, Advice and Sharing with the bank tabs), and for bank staff Businesses and Business summary.
- The investigation agent, its checker and the command that runs and stores it are built. The agent was run over the 367 exceptions of the organisers' data: the routine tier's first answer agrees with the rule engine on 335 of 367 cases (91.3%, 95% interval 88.0% to 93.8%), or 93.06% of the 360 valid answers, and the latest answer, after at most one run on the upper tier, on 367 of 367; the agent's own answer is shown on 333 of 367 cases (90.74%) and the rules' on 34.
- That is agreement with the rule engine, not accuracy (`docs/generated/agent-eval.md`). A control test was run on 220 orders waiting for a payout that is not due and 100 clean orders that look like an exception, 320 in all: the agent proposed chasing money on none ([`agent-controls.md`](generated/agent-controls.md)). Repeated runs: 60 exceptions were each asked three times; the same cause came back all three times in 43, the cause changed between turns in 2, and 15 had a turn with no valid answer. The comparison of models was not done.
- The figures in the documents were frozen on 18 December 2026, from the generated files in `docs/generated/` and the financial model; the financial model was recalculated on 22 December 2026 with the measured AI cost.

### Part by part

| Part | State | Detail |
|---|---|---|
| Rule engine (`backend/src/mra/core/`) | Built and tested | All 21 catalogue causes. Bank lines are classified from their structured fields. An order is typed matched only when it has one of three clean shapes (sold and paid; returned and refunded; cancelled and settled). On the 2,400 orders: 1,813 matched, 220 waiting inside the payout window, 367 exceptions (loss 181, excess 30, bookkeeping 156), 0 cause pending, 0 not assessed. Owed to merchants VND 62,569,719; held for customers VND 17,436,254. The practice set passes 50 of 50 on net and on date |
| Workflow store (`backend/src/mra/workflow/`) | Built and tested | Proposals, approvals by two different named people, determinations, consent and an append-only, hash-chained audit trail in one SQLite file. The API stores and reads them in engine mode |
| Mini data set (`backend/tests/fixtures/mini/`) | Built and tested | Invented orders in the data package's schema, one per cause plus near-misses, orders with two problems and calendar edges, so the tests run without the organisers' data |
| API contract | Built and tested | Every route of the contract, described in `docs/api/openapi.json`, which a test keeps equal to the code |
| API behind the contract | Built and tested | In engine mode the orders, findings, proposals, consents, audit events, cause catalogue, overview, measures, recommendation and bank summary answer from the engine, the policy and the store, and approvals, answers, consent and the export are stored. The investigation read serves stored investigations. The recommendation is worked out from the loaded data and not stored, so there is nothing to regenerate and that one route answers `501 NOT_AVAILABLE_YET` in engine mode; every write route answers `501` in sample mode. See [Limitations of the API and the web app](#limitations-of-the-api-and-the-web-app) |
| Web app (`frontend/`) | Built | Screens 1 to 12 of BRD section 4.1, on the real API: Sign in, Overview, Orders with its detail panel, the Case file and its five tabs, To do and proposals, Receivables, Untied credits, Period revenue, Channel analysis and its three tabs, and for bank staff Businesses and Business summary. The Evidence tab shows time, amount, partner reference and status; the AI analysis tab shows every run and the question to confirm; an approved proposal gives a letter to print or save as PDF, with the JSON beside it. With real data the Businesses list is empty until a merchant grants consent. Screens 13 (rules and method) and 14 (Ask) are not built. What single user stories still lack is named in [`requirements/use-cases.md`](requirements/use-cases.md) |
| Case follow-up (`core/closure.py`, the workflow store) | Built and tested | A person marks a case sent, records replies and the steps of a reversal (each recorded done once; a correction of the books needs a second person when one approval was enough), and closes it; a claim closes on a matching bank credit or an approver's reason; days open are shown |
| Documents | Built | The proposal and design, the BRD (version 1.14; one BRD, the one handed in), the requirements matrix (version 1.4) and the use cases and user stories (version 1.5), the wireframes and UI mockup (`docs/design/`), research notes 01 to 13 and the decision log, the business analyst's BPMN diagrams of the As-Is and the To-Be and four earlier diagrams, the API specification, the financial model, the slide storyline and the deck, the VPBank terms table, the team guide |
| Action policy (`backend/src/mra/core/policy.py`) | Built and tested | Decides the proposed action, its components, the number of approvals, the journal lines and the reference dates for a finding, or that it only waits |
| Proposals (`backend/src/mra/proposals.py`, `mra proposals create`) | Built and tested | Turns the policy's plans into stored proposals and keeps each tied to the finding it rests on |
| Wiring of the workflow routes to the store | Built | Consent, the audit list, proposals, approvals, answers to findings and the export pack run on the store in engine mode |
| Investigation agent, its checker and `mra agent run` (`backend/src/mra/agent/`, `guard/`, `batch/`) | Built and tested | Investigates an order on the routine tier and once more on the upper tier when needed, checks every answer, falls back to the rules-only draft, and stores each case; it was run over every exception order of the organisers' data on 17 December 2026 and the results are in `docs/generated/agent-eval.md` (the store itself is not committed) |
| Agent evaluation (`backend/src/mra/agent_eval.py`, `agent_eval_store.py`, `mra agent eval`) | Built in part | Reads the stored runs read-only, calls no model, and writes `docs/generated/agent-eval.md` and `agent-eval.json`: coverage, what is shown, agreement of the answer's primary cause with the rule engine (with a 95% Wilson interval, for the routine tier's first answer and for the latest answer, and per core cause), failures apart from the score, tiers, checker rules per tier, why a case is not shown live, cost, tokens and time. The control test is reported apart ([`agent-controls.md`](generated/agent-controls.md)). Not done: comparing models, two self-checks of the evaluation itself (an agent that is always right and one that never answers), cases verified by hand, the remaining metrics of architecture 4.10, and the commit hash in the report. It reports the run over the 367 exception orders of the organisers' data, which is stored in `var/` and not committed. `mra agent cases` (`agent_cases.py`) tells named cases of the same store one by one, and seven are in [`agent-cases.md`](generated/agent-cases.md) |
| Prompt engineering document (`backend/src/mra/prompt_document.py`, `mra prompt-document`) | Built and tested | Models and parameters, system prompt, examples, tools, output schema, guardrails and edge cases, all read from the code; written to `docs/generated/prompt-engineering.generated.md` |
| Measures (`backend/src/mra/core/measures.py`, `mra figures`) | Built and tested | The measures of architecture section 6 for every merchant, by channel and by provider, and for the whole package, with the merchant overview; written to `docs/generated/figures.md`, with the rule parameters in `docs/generated/rules.md` |
| Channel recommendation with the VPBank alternative (`backend/src/mra/core/recommend.py`, `vpbank.py`) | Built and tested (rules only) | One verdict per listed channel by a fixed precedence, from the thresholds of `RecommendParams` (`docs/generated/rules.md`), with the closest VPBank service priced from `backend/src/mra/reference/vpbank_terms.csv` and `vpbank_service_map.csv`. The Advice tab of Channel analysis shows these verdicts; the agent writes no channel advice. On the organisers' data: 99 channel verdicts, keep 66, change provider 20, add 11 and drop 2, and a separate business account advised to 4 merchants (section 9 of `docs/generated/figures.md`) |

## Deliverables

The 11 deliverables of the case. All are required. Deliverables 1 to 8 are handed in as one zip, built from the files below by [`submission/`](submission/README.md).

| No. | Deliverable | Where it is | State today |
|---|---|---|---|
| 1 | Project Overview (.pptx, at most 12 slides, cover and closing included (organisers, 20 December 2026; the case PDF says 10)) | [`business/slide-storyline.md`](business/slide-storyline.md); [`business/slides/`](business/slides/) | Storyline written with the figures frozen on 18 December 2026; the deck is `REVIA-deck.pptx`, whose text, shapes, tables and charts can be edited, and the same slides as `REVIA-deck.pdf`, with screens of the product on the organisers' data, only the orders and the merchant the case names and the team's ORD-02095, from `business/slides/images/` |
| 2 | BRD (.docx) | The BRD handed in is one document; its body, from the summary to section 7, is at most 20 pages, with the cover and the appendices outside the organisers' limit: [`brd/brd.md`](brd/brd.md) and [`brd/REVIA-BRD-v1.14.docx`](brd/REVIA-BRD-v1.14.docx) and its PDF. The Word file is the master; `brd/brd.md` is the same text, written from it by [`brd/export/to_markdown.py`](brd/export/to_markdown.py) | Version 1.14, final for submission, 23 December 2026 |
| 3 | Business Flow Diagram, As-Is and To-Be | [`diagrams/`](diagrams/): `REVIA-BPMN-as-is.pdf`, `REVIA-BPMN-to-be.pdf` | The business analyst's two BPMN diagrams, a separate file of the submission. BRD Appendix D.1 says where the MVP differs from the To-Be. The team's `REVIA-business-flow-*.pdf` show the same journey from the AI's role |
| 4 | Use Cases and User Stories | [`requirements/use-cases.md`](requirements/use-cases.md) | Version 1.5, final: 13 use cases and 54 stories, with the state of each |
| 5 | Wireframe or UI Mockup | [`design/ui-mockup.md`](design/ui-mockup.md); images and the retake command in [`design/`](design/) | Complete: the design direction, a wireframe and a screenshot of every screen (the History tab, the Businesses list, Settings, Period revenue and Untied credits have a screenshot only), and the four situations and the edge case step by step. The screenshots were retaken on 22 December 2026 |
| 6 | Sequence Diagram | [`diagrams/`](diagrams/): `sequence-exception` | Drawn, showing the product as built; delivered as its own file, not on a slide |
| 7 | API Specification | [`api/README.md`](api/README.md); contract [`api/openapi.json`](api/openapi.json) | Written specification and the contract generated from the code; a test fails when the contract differs from the code |
| 8 | Prompt Engineering Document | [`generated/prompt-engineering.generated.md`](generated/prompt-engineering.generated.md); contracts in [`proposal/agent-contracts.md`](proposal/agent-contracts.md) | Generated from the code by `mra prompt-document`; a test fails when it differs from the code. The agent's run over the organisers' data is reported in `docs/generated/agent-eval.md`; the prompt document links to it |
| 9 | Source code (GitHub) | The repository | Submitted as tag `r2-submission`; the hash is in the submission form and the video |
| 10 | README | [`README.md`](../README.md) | Written; Testing covers the four situations, the edge case, the two merchant views and the agent, and how to walk the situations on screen. The commit of the submission is named by its tag, `r2-submission` |
| 11 | Video Demo (3 to 5 minutes) | [Release `r2-submission`](https://github.com/hoanghero125/hack4biz-r2-topic2-5braincells/releases/tag/r2-submission); script: [`demo-script.md`](demo-script.md) | Recorded from the submitted commit, with English subtitles |

The requirements traceability matrix, [`requirements/rtm.md`](requirements/rtm.md), traces each of these deliverables to its evidence.

## Documents

| Document | What it holds |
|---|---|
| [`assignment/README.md`](../assignment/README.md) and the [case PDF](../assignment/H4B%20S1_Round%202_Topic%202_Case.pdf) | The organisers' material, which source wins when two disagree, and checksums |
| [`proposal/proposal.md`](proposal/proposal.md) | The solution proposal: what we build, for whom, how the AI is used, rules, the business case and the plan to the deadline |
| [`proposal/tom-tat-de-xuat.md`](proposal/tom-tat-de-xuat.md) | A Vietnamese summary of the proposal |
| Team product proposal, in [`proposal/`](proposal/) (the file ending `-de-xuat-nhom.md`) | The customer, users, problem and solution the team agreed on 14 December 2026, in Vietnamese. It wins over the solution proposal where the two differ on the product, except on the customer, which BRD section 1.2 now sets (D-42) |
| [`proposal/architecture.md`](proposal/architecture.md) | The detailed design: modules, pipeline, agent, approvals and audit, interfaces, testing |
| [`proposal/agent-contracts.md`](proposal/agent-contracts.md) | The agent's request shape and output contracts |
| [`brd/brd.md`](brd/brd.md) | The business requirements document, the one BRD (body at most 20 pages; cover and appendices not counted), version 1.14, written from the Word file |
| [`brd/REVIA-BRD-v1.14.docx`](brd/REVIA-BRD-v1.14.docx) | The Word file of the business requirements document handed in (body at most 20 pages; cover and appendices not counted), the master of the BRD; contents list, fonts and PDF by `brd/export/update_contents.sh` |
| [`requirements/rtm.md`](requirements/rtm.md) | The requirements traceability matrix, version 1.4: each requirement of Part B of the case traced to the BRD, features, screens or routes, tests, state and owner, with the gaps found while tracing |
| [`requirements/use-cases.md`](requirements/use-cases.md) | Use cases and user stories, version 1.5: 13 use cases and 54 stories with acceptance criteria (52 built, 2 in part), including "No action, wait" (UC-07, ORD-02186) |
| [`design/ui-mockup.md`](design/ui-mockup.md) | Deliverable 5: the design direction, the wireframes and screenshots of the screens, and the four situations and the edge case screen by screen |
| [`research/README.md`](research/README.md) | Index of research notes 01 to 13: the assignment, the data, the payout rules, the demonstration situations, the dataset study, the market |
| [`research/06-decisions.md`](research/06-decisions.md) | The decision log |
| [`diagrams/README.md`](diagrams/README.md) | The BPMN diagrams of the As-Is and To-Be processes, the earlier flows, the sequence diagram and the system overview, with slide cuts and the export script |
| [`business/financial-model.md`](business/financial-model.md) | The financial model, with the workbook beside it |
| [`business/slide-storyline.md`](business/slide-storyline.md) | The twelve-slide storyline for the project overview |
| [`business/slides/`](business/slides/) | The deck, `REVIA-deck.pdf` and `REVIA-deck.pptx`, its HTML source and the scripts that build it |
| [`business/vpbank-terms.md`](business/vpbank-terms.md) | VPBank's published acceptance terms and the ones it does not publish |
| [`api/README.md`](api/README.md) | The API specification: sign-in, routes, modes, errors and merchant isolation |
| [`api/openapi.json`](api/openapi.json) | The API description, generated from the code |
| [`team/README.md`](team/README.md) | Working notes of the team, not part of the submission: the working guide, in Vietnamese, with the backlog and each role's task sheet in [`team/tasks/`](team/tasks/) |
| [`running.md`](running.md), [`testing.md`](testing.md) and this file | The setup and run steps in full, the testing detail, and the status, assumptions and limitations |

## Who owns what

- The fullstack engineer owns the engine, the API, the web app, the approvals and the repository.
- The AI and data engineer owns the investigation agent, its checker, the evaluation, the channel recommendation and the prompt engineering document.
- The project manager runs the board, the flow diagrams, the video and the submission.
- Product and marketing own the product proposal, the wireframes, the financial case and the slides.
- The business analyst owns the requirements, the use cases and user stories, and the final check of every document against the generated figures.

The full split is in section 13 of [`proposal/proposal.md`](proposal/proposal.md).

## Assumptions

- The binding rules of the case's Appendix A and the contract file in the data package are taken as given. They decide what a merchant is entitled to and when.
- Where those rules are silent, the team's own rule choices stand. They are in section 8 of [`proposal/proposal.md`](proposal/proposal.md) and section 5 of [`brd/brd.md`](brd/brd.md). Section 6.3 of the BRD lists every assumption.
- The 4 card orders whose rail matches neither contract fee are priced on the domestic rail (VND 85,128 of exposure), and the figure carries the label `ASSUMED_CARD_RAIL`.
- The team's readings of the rules the case leaves open stand until the organisers answer.
- The data package is synthetic. It shows how the product behaves, not the size of the market or how merchants behave. VPBank fees and settlement times are not in it, so any VPBank figure carries a dated source or an "assumption" label.

## Limitations of the engine

Five situations lie outside the organisers' data. None occurs in the 2,400 orders, and each sends the order to a person, who is asked to look, so the order is never called matched:

1. A partial payment refunded in full on a returned or cancelled order shows a loss of about 30% of the payable, because the entitlement is priced on the full payable.
2. A delivered order whose completed refund has not yet come off a payout is typed bookkeeping, although its money and its books are right.
3. A cancelled order whose completed refund has not yet been deducted shows an excess until the provider deducts it.
4. An order fully explained by a finding whose amount comes from the forecast goes to a person when the entitlement differs from the forecast, for example a duplicate capture on an order with a late-delivery penalty.
5. A payout recorded with no bank credit yet shows as an unexplained shortfall and sends its orders to a person, although the money may only be on its way.

## Limitations of the API and the web app

- In engine mode the orders list, the order detail, the findings list and the cause catalogue answer from the engine and the action policy, and consent and the audit events are read from the store (consent is also written to it).
  - Proposals are created by `mra proposals create`, and by the server only as the result of a person's answer to a finding or of a resubmission.
  - Stored proposals are read from the store and approved or returned with a reason through the API; each is compared with what the rules say now, and one whose finding has changed is refused with `409 STALE_FINDING`.
  - A person's answer to a finding that awaits one is stored together with the proposal it leads to, and an approved proposal is handed over as one export pack that is the same each time it is asked for; nothing is sent.
  - The investigation read and an order's latest investigation serve what `mra agent run` stored for the current rule run, and a run's text only when the checker accepted it unchanged.
  - The overview and the measures answer from the engine's figures for the signed-in merchant.
  - The recommendation is computed from the rules for the signed-in merchant, and only its regeneration answers `501 NOT_AVAILABLE_YET`, so no figure of the sample is ever shown under a real merchant id.
- The audit list of one merchant is that merchant's own trail: its events only, numbered from 1 (`sequence`), each with the hash of the one before it (`previousHash`, null for the first) and a hash of its own (`hash`). None of the three depends on what other merchants wrote. The database itself keeps one chain for everyone; its numbers and hashes are shown to no merchant and are checked by `mra audit verify`.
- A finding's state in engine mode is worked out from the policy's decision and what the store holds. On a database no one has run `mra proposals create` on, a finding reads as proposed or closed only through an answer given through the API: the link answer on a mis-linked pair stores its proposal, while a deferral leaves its finding awaiting a decision, marked `deferred`. A stored proposal puts its finding in the state its own state says, and a finding whose plan the store refuses to hold before an answer (one for a customer) reads as awaiting a determination.
- In sample mode the routes read invented content and every write route (consent, approvals, determinations, export, the follow-up steps, the decision on a credit and its undo, regenerate) answers `501 NOT_AVAILABLE_YET` and changes nothing. Twelve operations document `501`: the eleven writes that answer it in sample mode only, and the regeneration of the recommendation, which answers it in both modes. There is no route to start an investigation.
- With real data a bank user's merchant list holds the merchants that granted advisory consent, and the bank summary is refused with `403 CONSENT_REQUIRED` without it; once consent is given the summary answers the merchant's totals (the same as its owner's overview, without the action queue), and `recommendation` is its owner's rules-only recommendation with the channel verdicts and VPBank comparisons but without the merchant-level advice (`merchantVerdicts` is empty).
- Screens 13 (rules and method) and 14 (Ask) are not built. A merchant page the web app does not know, such as `/merchants/<merchantId>/rules`, shows an unavailable page; any other unknown address goes back to the user's first screen.
- Sign-in is simulated (see [Run the API](running.md#run-the-api)).

## Limitations of the whole

- The engine and the API use rules only and call no model. The agent and its checker are built and run only from `mra agent run`, `mra agent smoke` and `mra agent controls`; `mra agent rules-only` asks no model and stores the rules' own reading of each exception that has no case. A run over the organisers' data has been made and `mra agent eval` reports it (`docs/generated/agent-eval.md`); the report measures agreement with the rule engine only, not accuracy: 335 of 360 first answers of the routine tier agree (93.06%), and 367 of 367 latest answers. A control test was run on 220 orders waiting for a payout that is not due and 100 clean orders that look like an exception, 320 in all: the agent proposed chasing money on none ([`agent-controls.md`](generated/agent-controls.md)). Repeated runs: 60 exceptions were each asked three times; the same cause came back all three times in 43, the cause changed between turns in 2, and 15 had a turn with no valid answer. The comparison of models was not done. The hand-verified cases of architecture 4.10 were not done.
- Every case starts on the cheaper model (`claude-haiku-5-5`, the routine tier) and goes to the stronger one (`claude-opus-5-5`, the upper tier) only when the first answer is refused, does not fit the schema, fails a check or does not fully agree with the rules; no rule sends a hard case straight to the stronger one. The run sent 140 of 367 cases (38.15%) to the upper tier and cost USD 11.24, USD 0.0306 a case, at the published prices (BRD Appendix D.2; the run file stored USD 10.75, before the published price of cache writes was applied), against a design estimate of USD 8.01.
- The channel recommendation is the rules' only: one verdict per listed channel with the rule behind it and the VPBank block; the agent does not choose, order or explain the verdicts.
- The audit trail has no key: see [Verify the audit trail](running.md#verify-the-audit-trail) for what it does and does not detect.
- Every integration with a bank, provider, marketplace or carrier is simulated from the organisers' data package, the only data the product reads.
- Nothing is executed: REVIA sends nothing, moves no money and posts no entry. A person exports the approved action, carries it out, marks it sent, and REVIA follows the case until it closes.
- Uploading a bank statement file is not part of this round (decision D-30 in the decision log, [`research/06-decisions.md`](research/06-decisions.md)).
- The product runs locally and is not deployed.
- A sent claim closes on its bank credit when new bank lines are loaded and `mra proposals create` is run; the data package ends on 2 December 2026, so this is shown by a test, not on the screen.
- REVIA ties every customer credit of the package, so the Untied credits screen has none to show.
- Earned and received include VND 215,000 of cash counted twice (MCH-016 105,000; MCH-040 110,000): the order that reports a short cash day carries the whole day's cash. Exposure and period revenue are not affected.
- CI runs the front end's end-to-end smoke in sample mode and in engine mode over the mini data set. The walk over the organisers' data (`npm --prefix frontend run test:walk`) runs only locally, because CI has no data package.
