# Diagrams

The diagrams for the submission: the business analyst's BPMN diagrams of the As-Is and the To-Be (deliverable 3, handed in); the team's business flow diagrams, the same journey from the AI's role, for BRD version 1.5 and the deck; the earlier BPMN models of BP-01 to BP-04; the sequence diagram (deliverable 6); and the system overview for the slides.

## Deliverable 3: the files handed in

| File | What it is | Page | Smallest text |
|---|---|---|---|
| `REVIA-BPMN-as-is.pdf` | The business analyst's As-Is BPMN: sales payment reconciliation from the order to the closed period. Rendered at 150 dpi as `REVIA-BPMN-as-is.png` (4625 pixels wide) for BRD Appendix D.1 | One page, 2220 by 1270 pt | Not measured |
| `REVIA-BPMN-to-be.pdf` | The business analyst's To-Be BPMN: merchant payment reconciliation and exception handling, with where the AI agent acts and where people approve; BRD Appendix D.2 says where the MVP differs. Rendered at 130 dpi as `REVIA-BPMN-to-be.png` (4839 pixels wide) for BRD Appendix D.2 | One page, 2680 by 1510 pt | Not measured |

The team's business flow diagrams below are not deliverable 3; they show the same journey from the AI's role and feed the deck.

| File | What it is | Page | Smallest text |
|---|---|---|---|
| `REVIA-business-flow-as-is.pdf` | As-Is business flow: the eight stages of Case Appendix C with the steps of the As-Is step table and their pain codes | One A4 landscape page | 7.5 pt |
| `REVIA-business-flow-to-be.pdf` | To-Be business flow: the process of BRD 3.2.2 from data intake to the period close, with where the AI acts and where people approve | One A4 landscape page | 7.5 pt |
| `to-be-overview-brd.png` and `.svg` | Compact To-Be flow for the body of BRD 1.5 to 1.7, sized for half an A4 portrait page (170 mm wide, 112 mm tall) | Image | 6.8 pt |

Each PDF page carries the diagram's title, legend and source line. The export script (below) prints them from `as-is-flow.html` and `to-be-flow.html`: the drawing is fitted inside 8 mm margins, so 1600 drawing units take 281 mm and text of 15 units, the smallest on both pages, prints at 7.5 pt. The overview's smallest text is 17 units on a 1200-unit width.

## Earlier BPMN models (BRD 1.5)

No longer placed in the BRD since version 1.6, which shows the two BPMN diagrams above in Appendix D.

| Diagram | Source | Images placed in BRD §3 |
|---|---|---|
| As-Is: the merchant's order-to-cash journey today | `as-is-bpmn.pdf` | `as-is-bpmn.png` (BRD 1.5 Appendix D.1) |
| To-Be: four business processes, BP-01 to BP-04 | `to-be-bpmn.pdf` | `to-be-bp-01.png` to `to-be-bp-04.png`, one per process (BRD 1.5 Appendix D.2 to D.5); the overview `to-be-overview-brd.png` was in BRD §3.2 until version 1.7 |

The PDF files are the business analyst's diagrams and are not edited. The PNG files are rendered from them at 150 dpi (`pdftoppm -png -r 150`); each To-Be image is the part of the page that holds one process, cropped with the `-x`, `-y`, `-W` and `-H` options of `pdftoppm`. The As-Is and BP-01 images are wide: fitted to an A4 portrait page, their smallest text is about 2 pt, so they are for zooming on screen; the PDF shows them at full size. BRD 1.5 §3 held the step tables that match these diagrams.

## Business flows, sequence and overview

Earlier team drawings, made for BRD 1.5; the submitted flow diagrams are the two BPMN files above. They keep BRD 1.5 step numbers, section numbers and pain codes #1 to #5 (in BRD 1.10 the pains are PP01 to PP05, section 1.3); only the source line and the legend of the full To-Be were brought up to BRD 1.10, where the process is section 3.2.2.

| Diagram | Source (edit this) | Files |
|---|---|---|
| As-Is business flow | `gen/make_asis.py`, which writes `as-is-flow.html` | `as-is-flow` (full, also printed as `REVIA-business-flow-as-is.pdf`), `as-is-flow-slide` (slide cut) |
| To-Be business flow | `gen/make_tobe.py` with `gen/tobe_full.py` and `gen/tobe_small.py`, which write `to-be-flow.html` | `to-be-flow` (full, also printed as `REVIA-business-flow-to-be.pdf`), `to-be-flow-slide` (slide cut), `to-be-overview-brd` (body of BRD 1.5 to 1.7) |
| Sequence: one exception | `sequence-exception.html` | `sequence-exception` (four panels stacked), `sequence-exception-1`, `-2`, `-3`, `-4` (one panel each), `sequence-exception-slide` (slide cut) |
| System overview | `system-overview.html` | `system-overview` (full), `system-overview-slide` (slide cut) |

Every file name above exists as `.svg` and as `.png`. The PNG files are 3200 pixels wide, except `to-be-overview-brd.png`, which is 2400. The SVG files carry their width, height and colours in plain attributes, so they display the same in a browser, an office program or an image viewer.

## Which file for which use

The table gives the smallest text on the page, in points, when the image is fitted to the space named. The slide body is 900 by 440 pt (a 16:9 slide less its title); A4 means a text block of 170 by 257 mm.

| Use | Files to use | Smallest text |
|---|---|---|
| Deliverable 3, as handed in | `REVIA-BPMN-as-is.pdf`, `REVIA-BPMN-to-be.pdf` | Not measured |
| The same journey from the AI's role | `REVIA-business-flow-as-is.pdf`, `REVIA-business-flow-to-be.pdf` | 7.5 pt |
| Body of BRD 1.5 to 1.7, half an A4 portrait page | `to-be-overview-brd.png` | 6.8 pt |
| Slide, As-Is | `as-is-flow-slide.png` | 10.1 pt |
| Slide, To-Be | `to-be-flow-slide.png` | 10.1 pt |
| Slide, sequence | `sequence-exception-slide.png` | 10.0 pt |
| Slide, system overview | `system-overview-slide.png` | 10.1 pt |
| Slide, a full diagram or panel, one per slide (for detail only) | `as-is-flow.png`, `to-be-flow.png`; `sequence-exception-1.png`, `-2`, `-3`, `-4` | As-Is 6.0, To-Be 6.2 pt; sequence 3.1, 4.3 and 5.6 pt |
| A4 portrait, each full diagram or panel | `as-is-flow`, `to-be-flow`, `sequence-exception-1` to `-4`, `system-overview` | 4.5 pt for the business flows, 4.2 pt for the others (the width decides) |
| A4 portrait, a slide cut | any `-slide` file | 5.4 pt |
| A4 landscape | `as-is-flow` 6.6 pt; `to-be-flow` 6.7 pt; `sequence-exception-1` 3.4, `-2` 4.8, `-3` 6.1 pt; `system-overview` 5.4 pt; any `-slide` file 8.2 pt | as listed |
| A stacked whole on one page | `sequence-exception` | 2.2 pt on A4 portrait: for a scrolling screen or an appendix, not for print |
| Editing | the business flows: the generator in `gen/`; the other diagrams: the `.html` page; then export again | |

On slides, use the four slide cuts. They keep the documents' wording, shortened where needed, and drop secondary rows: the As-Is drops the step rows and the "System" row and keeps who, what, the difficulty and the stage's pain codes; the To-Be puts the process in one row of lanes without step numbers, tags or pain codes; the sequence shows one path through six lifelines. Each full diagram carries its own title, legend and source line; the To-Be also names the Appendix C stage above each column.

## Shared style

All four share one type family (Arial, or Liberation Sans where Arial is absent), a 1600-unit-wide canvas, the same line weights, the same numbering (white numbers in ink squares), the same legend strip along the bottom, and the source line at the bottom right. Corners: rule engine, system and module boxes are square (radius 2); people's and the AI's steps are rounded (radius 10); notes are dotted.

Two accent colours carry fixed meanings, and each also has a form that survives greyscale:

| Colour | Meaning | Also shown by |
|---|---|---|
| Violet | The AI acts here | The tag "AI", a stripe down the left edge of the box, and a dash-dot line for AI messages |
| Brown | A person approves, decides or consents here | The tags "Person approves", "Person decides", "Person consents" (or "Approves", "Decides" on a message), and a double border |

The rule engine and system steps are neutral, with the tag "Code". The wait path is dashed and tagged "Wait, no action". Every legend swatch carries its word inside it. In the As-Is a neutral rounded mark such as "#3" names the pain of BRD §1.5 that a step suffers (#1 period close, #2 money not yet paid, #3 order matching, #4 deductions, #5 reversals).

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

The journey with REVIA as BRD version 1.5 describes it, in two bands of lanes: Person (the bookkeeper and the named approvers), Code (rule engine, checker and workflow) and AI. The upper band holds steps 1 to 7 and Appendix C stages 1 to 5, the lower band steps 8 to 13 and stages 6 to 8; a circled 8 joins them. Step numbers are the thirteen steps of the BRD §3.2 table; where one step has two actors it appears in each lane with the same number. The audit trail is a strip under the lower band.

| Element or step | Source |
|---|---|
| 1 Data intake: no personal or free-text field; every record scoped to one merchant | BRD 1.5 §3.2, step 1; BR-02, BR-28, BR-29 |
| 2 Expected amount and payout date under the contract line in force | §3.2 step 2; BR-09; B-03 to B-13 |
| 3 Match both ways; each order matched, not yet due or exception; a person confirms the order suggested for an unmatched credit | §3.2 step 3; BR-10, BR-11 |
| 4 Not yet due: in the payout window or its one business day of grace, by holder, aged, with the date to look again; no action; when grace ends it becomes an exception | §3.2 step 4; BR-07, BR-33; R-36 |
| 5 The rule engine gives each exception a root cause, exposure and kind and tells an overcharge from an outdated book rate | §3.2 step 5; BR-12, BR-13 |
| 6 The AI investigates each exception on read-only tools without the rule engine's answer; the checker rejects unsafe output; one re-run on a stronger model when needed; with no model, a labelled rules-only mode (subtitle) | §3.2 step 6; BR-35, BR-37; R-32, R-34 |
| 7 Conflicting evidence waits for a named person's determination; nothing is proposed until then | §3.2 step 7; BR-36; R-08 |
| 8 The rule engine sets the action, owner, amount, evidence and number of approvals; customer money first | §3.2 step 8; BR-14 to BR-18; R-26, R-27 |
| 9 The AI explains the case in plain language; the checker checks the text, and where the agent still disagrees after the re-run the rule engine's text is shown | §3.2 step 9; BR-32; R-35 |
| 10 The approver approves, or returns the proposal with a reason, which sends it back to drafting (the product has no separate reject; PR #117); two different named people above VND 1,000,000 or for any book change; the workflow refuses the same person twice; bank staff and the AI cannot approve | §3.2 step 10; BR-24, BR-25; R-27 |
| 11 The approved pack is exported; REVIA sends and executes nothing; the person sends or applies the action outside REVIA and marks it sent | §3.2 step 11; BR-23, BR-26, BR-49 |
| 12 Each case followed to close through draft, awaiting approval, approved, sent and closed, with days open; a claim closes on a matching bank credit or an approver's written reason; a reversal when each of its four legs is settled or not applicable | §3.2 step 12; BR-49 |
| 13 Period revenue view: from the money received, non-sales credits apart; a view, not a tax return | §3.2 step 13; BR-08, BR-48 |
| Audit trail | §3.2 step 11; BR-26 |

Left out on purpose:

- Channel advice, the owner's consent and the bank's view (BP-02 to BP-04 of BRD §3.2); the slide cut's footnote points to them.
- Model names, rule numbers other than those that name a control, screen names and the order of the work list beyond "customer money first".
- In the slide cut: step numbers, tags, pain codes and the follow-up states; the approver's reasoned close is its own box. In the BRD overview: steps 1 to 13 of the reconciliation process (BP-01) only, with short body text; its step numbers match the §3.2 table.

## Sequence: one exception from start to finish

Four panels:

1. **The batch run, before anyone opens the case.** At start-up the batch run loads the package (the rule engine reads the files and checks the manifest; no personal or free-text field is loaded) and runs one merchant's rules. For each exception it gets the rules' decision and finding from the rule engine, keeps them from the agent, and has the agent investigate on the routine tier through read-only tools. The checker checks the answer against the rules' decision. An `opt` frame runs the agent once more on the upper tier, never a third time, when the routine answer was refused, off-schema, rejected, partial, disagreeing or without an opinion, and the checker checks the second answer. A second `opt` frame, "no live answer can be shown", hands the rules' finding to the stand-in and checks its draft too: accepted, it is shown as "Rules only"; rejected, nothing is shown. The workflow store saves the investigation, the check report, the agreement and the audit events. No proposal is made here: a note says that `mra proposals create` stores each plan of the rules, with the rules' draft, whatever the agent answered.
2. **Viewing a case and deciding.** The web app asks the API for the order detail (the rule engine's forecast and findings, and from the workflow store the findings' state, the proposal and a reference to the latest investigation), and then, in a second call, for the stored investigation with its check report and agreement; no model is called. Where the rules send a finding to a person, the person records a determination; the API asks the rule engine for the plan with that answer, and the workflow store records the determination and, in one transaction, creates the proposal or releases the held one. A note says that a deferral creates no proposal.
3. **Approving and exporting.** From the stored proposal: one approval, or two from different people; the API compares the finding with the rules now and refuses a changed one (`409 STALE_FINDING`) or a held one (`409 DETERMINATION_REQUIRED`). Then the export, which sends nothing.
4. **Following the case to close.** A person confirms they sent the approved case, records the partner's reply and marks the four legs of a reversal; the case closes on a matching bank credit, on the legs, or on an approver's written reason. A returned proposal is resubmitted as a new one.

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
- The roles with their rights, and the screens of the web app (Sign in, Overview, Orders, Case file, To do and proposals, Receivables, Untied credits, Period revenue, Channel analysis; for bank staff, Businesses and Business summary). The Case file opens from an order, and the Business summary from the list of businesses.

| Element | Source |
|---|---|
| Modules and what each must not do | Architecture §2.1 table |
| Arrows, the module at the tail using the one at the head | Architecture §2.1 diagram and its note on entry points |
| Web app to API, JSON over HTTP | Architecture §0, §8.1 |
| Stored state, SQLite | Architecture §1.1, §2.3 |
| Data package read once at start-up, checked against its manifest | Architecture §1.1, §2.4, §5.2 |
| Language model: Claude, every case on the routine tier, one re-run on the upper tier when the first answer fails or does not agree, never a third. The rule that chooses a tier (as designed) is not built and is not drawn; Architecture §4.1, §4.5 | Architecture §1.1, §4.1, §4.5 |
| The agent's stand-in, handed the finding, checked, labelled "Rules only", used when no live answer can be shown | Architecture §2.2, §4.9 |
| What the model sees and never sees | Architecture §2.4 (point 4), §2.5, §4.2, §4.3; BRD BR-28 (section 4.3) and R-43 (section 5.4) |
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

The two business flow pages, `as-is-flow.html` and `to-be-flow.html`, are generated; do not edit them by hand. Their text, coordinates and layout rules are in `gen/` (Python 3 standard library only): `svglib.py` measures and wraps text and draws boxes, lanes and connectors; `page.py` holds the shared style and the page frame; `make_asis.py` draws the As-Is; `tobe_full.py` (full To-Be and its PDF) and `tobe_small.py` (slide cut and BRD overview) draw the To-Be, and `make_tobe.py` writes them into one page. To change one, edit the generator, then from the repository root:

```bash
python3 docs/diagrams/gen/make_asis.py
python3 docs/diagrams/gen/make_tobe.py
node docs/diagrams/export.mjs
node docs/diagrams/gen/check.mjs docs/diagrams/to-be-flow.html <empty folder for check images>
```

Each `make_` script prints the drawing heights. Keep the full drawings at most 1104 units tall, or the PDF text drops below 7.5 pt; keep the overview at most 900. `check.mjs` reports the smallest text, text outside its box, overlapping text, and connectors that cross a box or text or touch each other, and writes a 1x PNG of each drawing for a look. The flags expected on these pages are the circled continuation numbers over their node and the T-junctions where the exception path branches.

The script reads every `.html` page in this folder and writes all the SVG and PNG files listed above, and the two business flow PDF pages from the drawings marked `data-pdf`. It uses the front end's installed Playwright (the `@playwright/test` package) and nothing else.
