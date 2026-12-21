# Diagrams

The diagrams for the submission: the business analyst's BPMN diagrams of the As-Is and To-Be processes, which are the ones in BRD §3 (deliverable 3); the As-Is and To-Be flows, whose slide cuts the deck uses (the BRD uses the BPMN diagrams); the sequence diagram (deliverable 6); and the system overview for the slides.

## BPMN diagrams in the BRD

| Diagram | Source | Images placed in BRD §3 |
|---|---|---|
| As-Is: the merchant's order-to-cash journey today | `as-is-bpmn.pdf` | `as-is-bpmn.png` (BRD Appendix D.1; its steps in BRD §3.1) |
| To-Be: four business processes, BP-01 to BP-04 | `to-be-bpmn.pdf` | `to-be-bp-01.png` to `to-be-bp-04.png`, one per process (BRD Appendix D.2 to D.5; the steps and the overview `to-be-overview-brd.png` in BRD §3.2) |

The PDF files are the business analyst's diagrams and are not edited. The PNG files are rendered from them at 150 dpi (`pdftoppm -png -r 150`); each To-Be image is the part of the page that holds one process, cropped with the `-x`, `-y`, `-W` and `-H` options of `pdftoppm`. The As-Is and BP-01 images are wide: fitted to an A4 portrait page, their smallest text is about 2 pt, so they are for zooming on screen; the PDF shows them at full size. BRD §3 holds the step tables that match the diagrams, and under each To-Be process says in what the MVP differs from it.

## Earlier flows, sequence and overview

| Diagram | Source (edit this) | Files |
|---|---|---|
| As-Is business flow | `as-is-flow.html` | `as-is-flow` (full), `as-is-flow-slide` (slide cut) |
| To-Be business flow | `to-be-flow.html` | `to-be-flow` (three panels stacked), `to-be-flow-1`, `-2`, `-3` (one panel each), `to-be-flow-slide` (slide cut) |
| Sequence: one exception | `sequence-exception.html` | `sequence-exception` (three panels stacked), `sequence-exception-1`, `-2`, `-3` (one panel each), `sequence-exception-slide` (slide cut) |
| System overview | `system-overview.html` | `system-overview` (full), `system-overview-slide` (slide cut) |

Every file name above exists as `.svg` and as `.png`. The PNG files are 3200 pixels wide. The SVG files carry their width, height and colours in plain attributes, so they display the same in a browser, an office program or an image viewer.

## Which file for which use

The table gives the smallest text on the page, in points, when the image is fitted to the space named. The slide body is 900 by 440 pt (a 16:9 slide less its title); A4 means a text block of 170 by 257 mm.

| Use | Files to use | Smallest text |
|---|---|---|
| Slide, As-Is | `as-is-flow-slide.png` | 10.1 pt |
| Slide, To-Be | `to-be-flow-slide.png` | 10.1 pt |
| Slide, sequence | `sequence-exception-slide.png` | 10.0 pt |
| Slide, system overview | `system-overview-slide.png` | 10.1 pt |
| Slide, a full panel, one per slide (for detail only) | `to-be-flow-1.png`, `-2`, `-3`; `sequence-exception-1.png`, `-2`, `-3` | To-Be 5.9, 5.6 and 5.9 pt; sequence 3.1, 4.3 and 5.6 pt |
| A4 portrait, each full diagram or panel | `as-is-flow`, `to-be-flow-1` to `-3`, `sequence-exception-1` to `-3`, `system-overview` | 4.2 pt (the width decides) |
| A4 portrait, a slide cut | any `-slide` file | 5.4 pt |
| A4 landscape | `as-is-flow` 5.0 pt; `to-be-flow-1` 6.4, `-2` 6.2, `-3` 6.4 pt; `sequence-exception-1` 3.4, `-2` 4.8, `-3` 6.1 pt; `system-overview` 5.4 pt; any `-slide` file 8.2 pt | as listed |
| A stacked whole on one page | `to-be-flow`, `sequence-exception` | 3.1 and 2.2 pt on A4 portrait: for a scrolling screen or an appendix, not for print |
| Editing | the `.html` source, then export again | |

On slides, use the four slide cuts. They keep the documents' wording, shortened where needed, and drop secondary rows: the As-Is drops "System"; the To-Be merges the steps into one row and leaves steps 11 and 13 to the full panel 3; the sequence shows one path through six lifelines. Each full panel carries its own title, legend and source line; each To-Be panel also carries the Appendix C stage strip.

## Shared style

All four share one type family (Arial, or Liberation Sans where Arial is absent), a 1600-unit-wide canvas, the same line weights, the same numbering (white numbers in ink squares), the same legend strip along the bottom, and the source line at the bottom right. Corners: rule engine, system and module boxes are square (radius 2); people's and the AI's steps are rounded (radius 10); notes are dotted.

Two accent colours carry fixed meanings, and each also has a form that survives greyscale:

| Colour | Meaning | Also shown by |
|---|---|---|
| Violet | The AI acts here | The tag "AI", a stripe down the left edge of the box, and a dash-dot line for AI messages |
| Brown | A person approves, decides or consents here | The tags "Person approves", "Person decides", "Person consents" (or "Approves", "Decides" on a message), and a double border |

The rule engine and system steps are neutral, with the tag "Code". The wait path is dashed and tagged "Wait, no action". Every legend swatch carries its word inside it.

**Changing the palette or the type.** Colours are set in one place per page: the `:root { … }` block at the top of the `<style>` element in the page's `<head>`. The block is the same on all four pages. The type family is set in the `font-family` attribute of each `<svg>` element. After a change, export again (below): the export writes the resolved colours into the SVG and PNG files.

## As-Is business flow

This flow and the To-Be flow below were drawn from the step tables of an earlier draft of the BRD, which the BPMN diagrams above replaced; "BRD §3.1" and "BRD §3.2" in the two source tables below mean that draft. They are kept because the slides use their slide cuts.

The merchant's order-to-cash journey today, in the eight stages of Case Appendix C. Each stage shows who does it, what they do, on which system, and the difficulty. Two stages are marked as where money is found late or not recovered. Choosing collection channels is a side note, because it is not a stage of Appendix C.

| Element | Source |
|---|---|
| The eight stages, their names and order | BRD §3.1 table; Case Appendix C as digested in `docs/research/01-assignment.md` |
| Who, what, system and difficulty, with the pain points P01 to P07 | BRD §3.1 table, columns "Who", "What they do", "On which system", "Difficulty" |
| "Money found late" on stage 4 | BRD §3.1, stage 4: "Found late, if at all" |
| "Money not recovered" on stage 7 | BRD §3.1, stage 7: "Cases are dropped or closed before the money is recovered" |
| Side note on choosing channels (P08) | BRD §3.1, the paragraph after the table |

Left out on purpose:

- The market figures behind the pain points (BRD §1.6).
- In the slide cut, the "System" row. Its "What" and "Difficulty" lines are shortened forms of the full version's.

## To-Be business flow

The journey with the solution: the thirteen steps of BRD §3.2 in order, in lanes for Person, Code (rule engine and system), AI (agent) and the audit trail, in three panels: steps 1 to 6, 7 to 10, and 11 to 13. A numbered circle at a panel's edge shows where the flow continues.

Where the BRD names two actors for one step, the step appears in each actor's lane with the same number:

- 5: the agent investigates; the checker checks.
- 6: code compares and shows the result, which routes nothing; a person decides only what the rules' plan sends to a person.
- 7: code proposes from the rules' plan and draft; the accountant prepares; the agent's wording belongs to the investigation, and the proposal is not made from it.
- 8: people approve; the state machine counts the approvals.
- 11: code computes the recommendation by rules, with no AI step; people decide.
- 13: code checks consent; bank staff view.

The audit trail (step 10) is a band at the foot of each panel, in its own lane, so that no arrow between the Code and AI lanes has to cross it. A small square under a step marks that the step writes an event to the trail.

| Element or step | Source |
|---|---|
| Steps 1 to 13: name, who, what happens, screen | BRD §3.2 table; screen names from Architecture §8.3 |
| Lanes and role names | BRD §3.2, column "Who"; BRD §2.5 |
| Stage strip: stages 1 and 2 provide the data, 3 to 7 are covered by the MVP, 8 is roadmap | BRD §3.2, opening paragraph |
| Step 1 in the Code lane: loaded from the data package at start-up, the bank statement included, file upload on the roadmap; files checked, no personal or free-text field loaded, records scoped to one merchant | The product as built: Architecture §2.5; BRD §3.2 step 1 |
| The wait path: step 3 to step 4, nothing proposed | BRD §3.2 steps 4 and 7; Architecture §5.2 |
| Step 5: the agent runs in a batch before anyone opens a case, on the routine tier with at most one run on the upper tier; the checker checks every output, and when no live answer can be shown a checked "Rules only" stand-in is shown | The product as built: Architecture §4.6, §4.7; the sequence diagram |
| Step 6: the comparison is shown and routes nothing; only the rules' plan sends a case to a named person (a mis-linked pair or unclear chargeback, a cause still pending, or a finding the action leaves out) | The product as built: Architecture §4.6, §5.2 |
| Step 7: the proposal is the rules' plan and draft, made by `mra proposals create` or after a determination, whatever the agent answered; the figures come from the rules, only permitted actions, customer money first | The product as built: Architecture §4.4, §5.2 |
| Step 8: one named approver; a second, different named person above VND 1,000,000 or for any change to the books; the state machine counts the approvals and refuses the same person twice, before export | BRD §3.2 step 8; Architecture §5.2; decisions log |
| Step 9: export is a document; a person sends or posts it outside the product | BRD §3.2 step 9; Architecture §5.2 |
| Step 10: the events and the chain; a role refused a write leaves an event, a refused bank request answers 403 and writes none | The product as built: Architecture §5.2 |
| Steps 11 to 13: channels, consent, bank view; the recommendation is computed by rules, not stored, no event; without consent a bank request answers 403 | The product as built: Architecture §5.4 |
| "What no step does" | BRD §2.5 (the agent's row); BRD §3.2 steps 4 and 9; Architecture §5.2 |

The BRD uses the BPMN diagrams; the deck uses the slide cuts of this flow and of the As-Is flow. This flow, the sequence diagram and the system overview show the product as built. Of the screens, the drawing names only Orders, under the forecast step. "Bank view" in panel 3 is the name of step 13, not of a screen; the screens bank staff use are Businesses and Business summary.

Left out on purpose:

- The rule numbers behind each step.
- The model names.
- Matched orders, which need nothing after step 3.
- The detail of the channel advice (the VPBank alternative) and of the consent text.
- In the slide cut: step numbers, screen names and the audit markers; channel advice and the bank's view (steps 11 and 13), which a footnote points to. The slide cut says "routine tier first, one upper-tier run at most" in its footnote.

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

The script reads every `.html` page in this folder and writes all the SVG and PNG files listed above. It uses the front end's installed Playwright (the `@playwright/test` package) and nothing else.
