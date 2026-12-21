# Diagrams

The diagrams for the submission: the business flow diagrams, As-Is and To-Be, for BRD version 1.5 and the deck (deliverable 3), with the two PDF pages handed in; the business analyst's BPMN diagrams of the As-Is and To-Be processes; the sequence diagram (deliverable 6); and the system overview for the slides.

## Deliverable 3: the files handed in

| File | What it is | Page | Smallest text |
|---|---|---|---|
| `REVIA-business-flow-as-is.pdf` | As-Is business flow: the eight stages of Case Appendix C with the steps of the As-Is step table and their pain codes | One A4 landscape page | 7.5 pt |
| `REVIA-business-flow-to-be.pdf` | To-Be business flow: the BRD 1.5 process from data intake to the period close, with where the AI acts and where people approve | One A4 landscape page | 7.5 pt |
| `to-be-overview-brd.png` and `.svg` | Compact To-Be flow for the BRD body, sized for half an A4 portrait page (170 mm wide, 109 mm tall) | Image | 6.8 pt |

Each PDF page carries the diagram's title, legend and source line. The export script (below) prints them from `as-is-flow.html` and `to-be-flow.html`: the drawing is fitted inside 8 mm margins, so 1600 drawing units take 281 mm and text of 15 units, the smallest on both pages, prints at 7.5 pt. The overview's smallest text is 17 units on a 1200-unit width.

## BPMN diagrams in the BRD

| Diagram | Source | Images placed in BRD §3 |
|---|---|---|
| As-Is: the merchant's order-to-cash journey today | `as-is-bpmn.pdf` | `as-is-bpmn.png` (BRD §3.1) |
| To-Be: four business processes, BP-01 to BP-04 | `to-be-bpmn.pdf` | `to-be-bp-01.png` to `to-be-bp-04.png`, one per process (BRD §3.2) |

The PDF files are the business analyst's diagrams and are not edited. The PNG files are rendered from them at 150 dpi (`pdftoppm -png -r 150`); each To-Be image is the part of the page that holds one process, cropped with the `-x`, `-y`, `-W` and `-H` options of `pdftoppm`. The As-Is and BP-01 images are wide: fitted to an A4 portrait page, their smallest text is about 2 pt, so they are for zooming on screen; the PDF shows them at full size. BRD §3 holds the step tables that match the diagrams, and under each To-Be process says in what the MVP differs from it.

## Business flows, sequence and overview

| Diagram | Source (edit this) | Files |
|---|---|---|
| As-Is business flow | `as-is-flow.html` | `as-is-flow` (full, also printed as `REVIA-business-flow-as-is.pdf`), `as-is-flow-slide` (slide cut) |
| To-Be business flow | `to-be-flow.html` | `to-be-flow` (full, also printed as `REVIA-business-flow-to-be.pdf`), `to-be-flow-slide` (slide cut), `to-be-overview-brd` (BRD body) |
| Sequence: one exception | `sequence-exception.html` | `sequence-exception` (three panels stacked), `sequence-exception-1`, `-2`, `-3` (one panel each), `sequence-exception-slide` (slide cut) |
| System overview | `system-overview.html` | `system-overview` (full), `system-overview-slide` (slide cut) |

Every file name above exists as `.svg` and as `.png`. The PNG files are 3200 pixels wide, except `to-be-overview-brd.png`, which is 2400. The SVG files carry their width, height and colours in plain attributes, so they display the same in a browser, an office program or an image viewer.

## Which file for which use

The table gives the smallest text on the page, in points, when the image is fitted to the space named. The slide body is 900 by 440 pt (a 16:9 slide less its title); A4 means a text block of 170 by 257 mm.

| Use | Files to use | Smallest text |
|---|---|---|
| Deliverable 3, as handed in | `REVIA-business-flow-as-is.pdf`, `REVIA-business-flow-to-be.pdf` | 7.5 pt |
| BRD body, half an A4 portrait page | `to-be-overview-brd.png` | 6.8 pt |
| Slide, As-Is | `as-is-flow-slide.png` | 10.1 pt |
| Slide, To-Be | `to-be-flow-slide.png` | 10.1 pt |
| Slide, sequence | `sequence-exception-slide.png` | 10.0 pt |
| Slide, system overview | `system-overview-slide.png` | 10.1 pt |
| Slide, a full diagram or panel, one per slide (for detail only) | `as-is-flow.png`, `to-be-flow.png`; `sequence-exception-1.png`, `-2`, `-3` | As-Is 6.0, To-Be 6.1 pt; sequence 3.1, 4.3 and 5.6 pt |
| A4 portrait, each full diagram or panel | `as-is-flow`, `to-be-flow`, `sequence-exception-1` to `-3`, `system-overview` | 4.5 pt for the business flows, 4.2 pt for the others (the width decides) |
| A4 portrait, a slide cut | any `-slide` file | 5.4 pt |
| A4 landscape | `as-is-flow` 6.6 pt; `to-be-flow` 6.7 pt; `sequence-exception-1` 3.4, `-2` 4.8, `-3` 6.1 pt; `system-overview` 5.4 pt; any `-slide` file 8.2 pt | as listed |
| A stacked whole on one page | `sequence-exception` | 2.2 pt on A4 portrait: for a scrolling screen or an appendix, not for print |
| Editing | the `.html` source, then export again | |

On slides, use the four slide cuts. They keep the documents' wording, shortened where needed, and drop secondary rows: the As-Is drops the step rows and the "System" row and keeps who, what, the difficulty and the stage's pain codes; the To-Be puts the process in one row of lanes without step numbers, tags or pain codes; the sequence shows one path through six lifelines. Each full diagram carries its own title, legend and source line; the To-Be also names the Appendix C stage above each column.

## Shared style

All four share one type family (Arial, or Liberation Sans where Arial is absent), a 1600-unit-wide canvas, the same line weights, the same numbering (white numbers in ink squares), the same legend strip along the bottom, and the source line at the bottom right. Corners: rule engine, system and module boxes are square (radius 2); people's and the AI's steps are rounded (radius 10); notes are dotted.

Two accent colours carry fixed meanings, and each also has a form that survives greyscale:

| Colour | Meaning | Also shown by |
|---|---|---|
| Violet | The AI acts here | The tag "AI", a stripe down the left edge of the box, and a dash-dot line for AI messages |
| Brown | A person approves, decides or consents here | The tags "Person approves", "Person decides", "Person consents" (or "Approves", "Decides" on a message), and a double border |

The rule engine and system steps are neutral, with the tag "Code". The wait path is dashed and tagged "Wait, no action". Every legend swatch carries its word inside it. In the two business flows a neutral rounded mark such as "#3" names one of the five pains of BRD §1.5 (#1 period close, #2 money in waiting, #3 order matching, #4 deductions, #5 reversals): in the As-Is, the pain a step suffers; in the To-Be, the pain a step answers.

**Changing the palette or the type.** Colours are set in one place per page: the `:root { … }` block at the top of the `<style>` element in the page's `<head>`. The block is the same on all four pages. The type family is set in the `font-family` attribute of each `<svg>` element. After a change, export again (below): the export writes the resolved colours into the SVG and PNG files.

## As-Is business flow

The merchant's order-to-cash journey today, drawn for BRD version 1.5. The eight stages of Case Appendix C are cards; inside each, the steps of the As-Is step table (BRD §3.1, which follows the business analyst's BPMN diagram), numbered 1 to 14 as there, with who does each step; then the system used and the difficulty. Each step where money or hours are lost carries the code of the pain it suffers. A tab above a stage says what is lost there.

| Element | Source |
|---|---|
| The eight stages, their names and order | Case Appendix C |
| Steps 1 to 14, who does each and what they do | BRD 1.5 §3.1 step table; the diagram's "reconciliation accountant" is the bookkeeper |
| Pain codes: step 2 #3; step 5 #2; step 6 #3, #4; step 7 #2; step 8 #4; steps 9 and 11 #4, #5; step 10 #2, #4, #5; step 12 #2, #4, #5; steps 13 and 14 #1. Steps 1, 3 and 4 carry none | BRD 1.5 §3.1 step table, column "Where money or hours are lost" |
| "Hours lost" on stages 3 and 5, "Money found late" on stage 4, "Money not recovered" on stage 7 | BRD §3.1 step table: "Hours are lost here" (steps 6, 8), "Money is lost here" (step 12); Case Appendix C, stage 4: "Found late, if at all" |
| System and difficulty; COD remitted on the carrier's own schedule, from three times a week to monthly | BRD §3.1 step table and Case Appendix C; BRD §1.1 and step 5 of the step table, source [N46] (GHTK, 14 October 2025) |
| The five pains | BRD 1.5 §1.5 |

Left out on purpose:

- Choosing collection channels, which is not a stage of Appendix C (a note under the cards says so).
- The bank's pain (PB), which the five codes do not cover.
- In the slide cut: the step rows and the "System" row; each card shows who, what, the difficulty and the pains of the stage as a whole.

## To-Be business flow

The journey with REVIA as BRD version 1.5 describes it, in two bands of lanes: Person (the person who does the books and the named approvers), Code (rule engine, checker and workflow) and AI. The upper band holds Appendix C stages 1 to 5, the lower band stages 6 to 8; a circled 6 joins them. Step numbers are the eight MVP steps of BRD §3.2; where one step has two actors it appears in each lane with the same number. The audit trail is a strip under the lower band. Each box that answers one of the five pains carries its code.

| Element or step | Source |
|---|---|
| 1 Data intake: no personal or free-text field; every record scoped to one merchant | BRD 1.5 §3.2, step 1 |
| 2 Expected amount and date under the contract line in force | §3.2 step 2; BR-09; B-03 to B-13 |
| 3 Match both ways; only a bank credit proves money arrived; a person confirms the order suggested for an unmatched credit | §3.2 step 3; BR-10; detailed edition §3.2, "What the MVP does differently" |
| 3 Waiting, by holder: inside the payout window and one business day of grace, grouped by holder, aged, with a re-check date; nothing proposed; when grace ends it becomes an exception at the next run | BR-07, BR-11, BR-33; B-13; R-23, R-36; detailed edition §3.2 (F07) |
| 4 The AI investigates each exception without the rules' answer, on read-only tools for one merchant, drafts its wording, and runs once more on a stronger model under R-32 | §3.2 step 4 and "What the MVP does differently"; BR-35; R-32 |
| 4 The rules set cause, exposure and kind and tell an overcharge from a stale book rate; the checker blocks wrong AI output; with no model, a labelled rules-only mode (subtitle) | §3.2, opening sentence; BR-12, BR-13, BR-35, BR-37; R-34 |
| 5 Conflicting evidence waits for a named person | §3.2 step 5; BR-36; R-08 |
| 6 The rules set the action, owner, amount and number of approvals, customer money first; "no claim" and its reason where only the books are wrong | §3.2 step 6; BR-14, BR-18; R-26, R-27 |
| 7 One named approver; two different named people above VND 1,000,000 or for any change to the books; a rejection needs a reason; the workflow refuses the same person twice; only then can the JSON pack be exported; bank staff and the AI cannot approve | §3.2 step 7; §2.2 "Roles"; BR-24, BR-25; R-27; UC-APPROVE |
| 8 A person sends or applies the action outside REVIA and marks it sent; REVIA sends nothing | §3.2 step 7 ("nothing is sent"); detailed edition §3.2 ("a person confirms that the action was sent") |
| 8 Each case followed: draft, awaiting approval, approved, sent, closed, with the days open; partners' replies simulated | §3.2 step 8; BR-49; detailed edition §3.2 |
| 8 A claim closes on a matching bank credit or when an approver closes it with a reason; a reversal when its four legs (refund once, fees, books and invoice, chargeback) are settled or not applicable | BR-49; §1.5, pain #5; detailed edition §3.2 |
| Period revenue view: per channel and in total, non-sales credits kept apart and unknown ones flagged; a view, not a tax return | BR-08, BR-48; §6.2 |
| Audit trail | §3.2 step 7; BR-26 |

Left out on purpose:

- Channel advice, the owner's consent and the bank's view (BP-02 to BP-04 of BRD §3.2); the slide cut's footnote points to them.
- Model names, rule numbers other than those that name a control, screen names and the order of the work list beyond "customer money first".
- In the slide cut: step numbers, tags, pain codes and the follow-up states; the approver's reasoned close is its own box. In the BRD overview: the body text of most boxes; step numbers are kept.

## Sequence: one exception from start to finish

Three panels:

1. **The batch run, before anyone opens the case.** At start-up the batch run loads the package (the rule engine reads the files and checks the manifest; no personal or free-text field is loaded) and runs one merchant's rules. For each exception it gets the rules' decision and finding from the rule engine, keeps them from the agent, and has the agent investigate on the routine tier through read-only tools. The checker checks the answer against the rules' decision. An `opt` frame runs the agent once more on the upper tier, never a third time, when the routine answer was refused, off-schema, rejected, partial, disagreeing or without an opinion, and the checker checks the second answer. A second `opt` frame, "no live answer can be shown", hands the rules' finding to the stand-in and checks its draft too: accepted, it is shown as "Rules only"; rejected, nothing is shown. The workflow store saves the investigation, the check report, the agreement and the audit events. No proposal is made here: a note says that `mra proposals create` stores each plan of the rules, with the rules' draft, whatever the agent answered.
2. **Viewing a case and deciding.** The web app asks the API for the order detail (the rule engine's forecast and findings, and from the workflow store the findings' state, the proposal and a reference to the latest investigation), and then, in a second call, for the stored investigation with its check report and agreement; no model is called. Where the rules send a finding to a person, the person records a determination; the API asks the rule engine for the plan with that answer, and the workflow store records the determination and, in one transaction, creates the proposal or releases the held one. A note says that a deferral creates no proposal.
3. **Approving and exporting.** From the stored proposal: one approval, or two from different people; the API compares the finding with the rules now and refuses a changed one (`409 STALE_FINDING`) or a held one (`409 DETERMINATION_REQUIRED`). Then the export, which sends nothing.

The agent's messages only read through tools or reply to the batch run: no arrow leaves the agent toward a write. Each panel shows only the lifelines it uses. In panels 2 and 3 the web app is drawn as "The screens": the messages are the API's calls, and the screens that make these calls are the Case file and Proposals and approvals. The Case file is the one named, on the answer to the person in panel 2.

| Message or fragment | Source |
|---|---|
| The batch run as the starter of every investigation; the agent never imports the workflow store | Architecture §2.1 and its note on entry points |
| Load the package, the manifest check, no personal or free-text field loaded | Architecture §1.1, §2.4, §2.5 |
| `loop` over exceptions; storing each finished investigation | Architecture §4.5 |
| The batch run gets the rules' decision and finding first and keeps them from the agent; six read-only tools on one merchant; records with no personal field; a cause, references and a draft with no digits | Architecture §4.2, §4.3, §4.4 |
| The checker is handed the rules' decision and the assessment by the batch run; it calls nothing; check report and agreement | Architecture §2.2, §4.6, §4.7 |
| `opt` [routine answer refused, off-schema, rejected, partial, disagreeing or no opinion]: one run on the upper tier, never a third, and a second check | Architecture §4.1, §4.5, §4.6 |
| `opt` [no live answer can be shown]: the batch run hands the rules' finding to the stand-in; its draft is checked; "Rules only", or nothing shown if the check rejects it | Architecture §2.2, §4.6, §4.9 |
| Audit events `INVESTIGATION_COMPLETED`, `CHECK_REPORTED`, `AGREEMENT_COMPUTED`, `DETERMINATION_RECORDED`, `PROPOSAL_CREATED`, `APPROVAL_GRANTED`, `APPROVAL_REJECTED`, `PROPOSAL_EXPORTED` | Architecture §5.3 |
| Note: no proposal is made in the batch run; `mra proposals create` stores each plan of the rules with the rules' draft as the system actor | Architecture §2.1 (entry points), §5.2 |
| Viewing: `GET` order detail (findings' state, proposal, reference to the latest investigation), then `GET` investigation (stored run, check report, agreement; text only if accepted unchanged; `LIVE` or `DETERMINISTIC`); no model call | Architecture §8.2, §8.3 |
| `opt` [the rules send the finding to a person]: a determination; the API decides with the answer; one store call records it and creates the proposal or releases the held one; `DEFER` creates none | Architecture §5.2, §8.2 |
| Approval: one decision per person; either approver may come first; the same person is refused; a changed finding is refused (`409 STALE_FINDING`) | Architecture §5.2, §8.2; decisions log |
| Export: the pack is returned, the export recorded, nothing sent | Architecture §5.2, §8.2 |

Left out on purpose:

- Which failures send a case up (the routing between the tiers is drawn: one re-run on the upper tier; §4.1, §4.6, §4.8 hold the full list); refusals, timeouts and error codes (§4.8, §8.1).
- The rejected, deferred and superseded states.
- Consent and the channel recommendation, which the To-Be flow shows.
- The language model as a lifeline: the agent lifeline stands for both tiers.
- In the slide cut: the web app, the API and the batch run are one lifeline, "Application"; the data package is a note on the rule engine; the upper-tier run and the stand-in are one note, and the person's determination is another; the `loop` and `opt` frames are not drawn.

## System overview

One picture of the product, in a full version and a slide cut:

- The modules of Architecture §2.1 and the direction of their dependencies, as built: the checker depends on the agent's result shape; the workflow module uses no other module.
- The entry points: the batch run uses the workflow module, the checker, the agent and the rule engine; the API and the command `mra proposals create` use the workflow module, `mra.proposals` and the rule engine (one arrow from the entry-point group to the rule engine stands for the API's and the command's use).
- The rule engine reading the data package once, at start-up, and keeping no personal or free-text field.
- The agent reaching the language model through read-only tools scoped to one merchant, on the routine tier with one re-run on the upper tier; the checked stand-in when no live answer can be shown; and what the model sees and never sees.
- The workflow module as the only writer, into the stored state; its box lists proposals, investigations, approvals, determinations, consents and the audit trail.
- The evaluation harness, outside the product: it reads the stored runs through the workflow store and calls no model.
- The roles with their rights, and the screens of the web app (Sign in, Overview, Orders, To do, Not yet due, Proposals and approvals, Channel analysis; for bank staff, Businesses). The Case file opens from an order, and the Business summary from the list of businesses.

| Element | Source |
|---|---|
| Modules and what each must not do | Architecture §2.1 table |
| Arrows, the module at the tail using the one at the head | Architecture §2.1 diagram and its note on entry points |
| Web app to API, JSON over HTTP | Architecture §0, §8.1 |
| Stored state, SQLite | Architecture §1.1, §2.3 |
| Data package read once at start-up, checked against its manifest | Architecture §1.1, §2.4, §5.2 |
| Language model: Claude, every case on the routine tier, one re-run on the upper tier when the first answer fails or does not agree, never a third. The rule that chooses a tier (as designed) is not built and is not drawn; Architecture §4.1, §4.5 | Architecture §1.1, §4.1, §4.5 |
| The agent's stand-in, handed the finding, checked, labelled "Rules only", used when no live answer can be shown | Architecture §2.2, §4.9 |
| What the model sees and never sees | Architecture §2.4 (point 4), §2.5, §4.2, §4.3; BRD §2.5 |
| Roles and their rights | Architecture §5.1 |
| The screens of the web app; Businesses and Business summary as bank staff's screens | Architecture §8.3, §2.4 (point 6), §5.4; the built navigation |
| Evaluation harness: reads the stored runs through the workflow store, calls no model | Architecture §4.10 |

Left out on purpose:

- The front-end and API frameworks.
- `mra.proposals` as a box of its own: it turns the rules' plans into stored proposals through the workflow module.
- The internal files of each module.
- Rules and method, and Ask, which are not built (§8.3).
- The language model's two tiers as separate boxes; one box stands for both.
- In the slide cut: the roles' rights, the screen list and the evaluation harness; the API's use of the rule engine is in the entry-points label, not an arrow.

## Exporting

From the repository root, once:

```bash
npm run setup
```

If Playwright's Chromium is not on the machine, also run `npx playwright install chromium` in `frontend/`.

Then, after any change to a source page:

```bash
node docs/diagrams/export.mjs
```

The script reads every `.html` page in this folder and writes all the SVG and PNG files listed above, and the two PDF pages of deliverable 3 from the drawings marked `data-pdf`. It uses the front end's installed Playwright (the `@playwright/test` package) and nothing else.
