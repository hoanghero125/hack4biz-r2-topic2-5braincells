# Where each drawn element comes from

For a reader who wants to check a drawing against the documents, or change one. "Case" is the [organisers' case](../../assignment/H4B%20S1_Round%202_Topic%202_Case.pdf), "BRD" is [version 1.11](../brd/brd.md), and "Architecture" is [architecture.md](../proposal/architecture.md). The two submitted BPMN diagrams are explained in the captions of the [submitted PDF](../submission/src/business-flow.md); [BRD Appendix D.1](../brd/brd.md#d1-rules-ai-and-people) says where the MVP differs from the To-Be.

## Submitted To-Be diagram (BPMN)

What the marks and the words set by `gen/bpmn.py` rest on.

| Drawn | BRD requirements and rules |
|---|---|
| "Load sales records, payment data and contracts"; "Leave out personal data, log sources" | BR-02, BR-28; section 6.2 (no upload in the MVP) |
| "Rules" on the net amount, the match, the order of the list and the re-check | BR-09, BR-10, BR-18, BR-33 |
| "Rules" and "AI" on the investigation: the rules set the cause and the amount, the AI works without them, a checker screens its answer | BR-12, BR-13, BR-35; R-34 |
| "Rules" and "AI" on the proposal: the rules set the action, the amount and the owner, the AI drafts the letter | BR-14 to BR-18; R-35 |
| "Person" on "Verify cause and related orders" | BR-36; R-46 |
| "Person" on the two approvals, and the note above them | BR-24, BR-25; R-27, R-28 |
| "Rules" on "Verify outcome", "Rules" and "Person" on "Close case": a claim closes on its bank credit, any other case by an approver | BR-49; R-47, R-48 |
| "Rules" on the report and the channel advice | BR-03 to BR-07, BR-19, BR-20; R-41, R-42 |
| "Person" on the owner's review and consent | BR-27; R-44 |
| Results saved for the period, open cases carried into the next one, the report at the cut-off | None: steps of the full process that the MVP does not run, as the captions of the submitted PDF say |

## As-Is flow by stage

The eight stages, their names, their order and most of the difficulties come from Case Appendix C. Steps 1 to 14 and the pain marks were drawn from the step table of BRD version 1.5; BRD section 3.1 now describes the same work as three processes.

| Stage | Steps | Pain marks on the drawing | Pains in the BRD, section 1.3 |
|---|---|---|---|
| 1 Sell and collect | 1, 2 | #3 | PP03 |
| 2 Daily close | 3, 4, 5 | #2 | PP02 |
| 3 Reconcile | 6 | #3, #4 | PP03, PP04 |
| 4 Detect differences | 7 | #2 | PP02 |
| 5 Find the cause | 8 | #4 | PP04 |
| 6 Remediate | 9, 10, 11 | #2, #4, #5 | PP02, PP04, PP05 |
| 7 Track and close | 12 | #2, #4, #5 | PP02, PP04, PP05 |
| 8 Report and tax | 13, 14 | #1 | PP01 |

- "Remitted on its own schedule, from three times a week to monthly" is source N46 of BRD Appendix H.
- Choosing a collection channel is not a stage of Appendix C, so it is not drawn. The bank's own pain (PB) is not drawn either.
- The slide version leaves out the steps and the "System" row.

## To-Be flow by stage

| Step | Drawn | BRD requirements and rules |
|---|---|---|
| 1 | Data intake: no personal field, one merchant per record | BR-02, BR-28, BR-29 |
| 2 | Expected amount and payout date | BR-09; B-03 to B-13 |
| 3 | Match both ways; a person confirms the order suggested for a credit | BR-10, BR-11; R-45 |
| 4 | Not yet due: no action until grace ends | BR-07, BR-33; B-13, R-36 |
| 5 | Root cause and exposure | BR-12, BR-13; R-20, R-21 |
| 6 | The AI investigates; the checker rejects unsafe output; one re-run | BR-35, BR-37; R-32, R-34 |
| 7 | Evidence conflicts: a named person decides | BR-36; R-08, R-46 |
| 8 | Action, owner, amount, evidence, number of approvals | BR-14 to BR-18; R-26, R-27 |
| 9 | The AI explains the case; the checker checks the text | BR-35; R-34, R-35 |
| 10 | Approve, or return with a reason; two people above VND 1,000,000 or for a book change | BR-24, BR-25; R-27, R-28, R-49 |
| 11 | Export the pack, then mark it as sent | BR-23; B-17, R-47 |
| 12 | Follow each case to its close | BR-49; R-46 to R-48 |
| 13 | Period revenue from the money received | BR-08, BR-48; R-14 |
| Strip | Audit trail | BR-26; R-50 |

Channel advice, the owner's consent and the bank's view are not on this flow. The submitted To-Be diagram shows the first two; the bank's view is described in [BRD section 3.2.2](../brd/brd.md#322-to-be-process-description).

## Sequence diagram

No arrow leaves the agent toward a write: it reads through its tools and replies to the batch run.

| Message or frame | Architecture |
|---|---|
| Panel 1: the batch run starts every investigation, and the agent never uses the workflow store | 2.1 |
| Panel 1: load the package, check its manifest, keep no personal or free-text field | 1.1, 2.5 |
| Panel 1: one loop over the exceptions, each stored when it ends | 4.5 |
| Panel 1: the agent is not told the rules' answer; six read-only tools on one merchant; no digits in its text | 4.2, 4.3, 4.4 |
| Panel 1: the checker's report and the agreement; at most one more run on the upper tier | 4.6, 4.7 |
| Panel 1: "Rules only" when no answer of the AI can be shown. The batch run fills the template, so the AI's lifeline carries only the AI | 4.9 |
| Panel 1: `mra proposals create` stores the rules' plans, before or after the investigation | 2.1, 4.9, 5.2 |
| Panel 2: order detail, then the stored investigation; no model call | 8.2 |
| Panel 2: a person's determination creates or releases the proposal | 5.2, 8.2 |
| Panel 3: the proposal with its letter, in the AI's wording if it passes every check, otherwise the rules' | 4.4, 5.2 |
| Panel 3: one decision per person; a changed finding or a held proposal is refused | 5.2, 8.2 |
| Panel 3: a returned proposal is resubmitted by the accountant or the owner | 5.1, 5.2, 8.2 |
| Panel 3: the export returns the case file and sends nothing | 5.2, 8.2 |
| Panel 4: sent, replies, the four legs of a reversal, close, and who may do each | 5.1, 5.2, 8.2; BRD R-46 to R-49 |
| Names of the audit events | 5.3 |

Left out: error codes other than the three named in panel 3, consent, and the channel advice. One agent lifeline stands for both model tiers.

## System overview

| Element | Architecture |
|---|---|
| Modules, what each must not do, and the arrows between them | 2.1 |
| Stored state in one SQLite file | 1.1, 2.3 |
| Data package read once at start-up and checked against its manifest | 1.1 |
| Language model: every case starts on the routine tier, with one re-run on the upper tier | 4.1, 4.5 |
| What the model sees and never sees | 2.4, 2.5, 4.2, 4.3 |
| Roles and their rights | 5.1 |
| Screens | 8.3 |
| Evaluation harness, outside the product | 4.10 |

Left out: the frameworks, the files inside each module, and the two screens that are not built. The slide version also drops the roles' rights, the list of screens and the evaluation harness.

## Limits to keep when a drawing changes

- Colours are set once per page, in the `:root` block of the `<style>` element. The four pages use the same values; for the flows they are in `gen/page.py`.
- Keep the two full flows at most 1,104 units tall, or their A4 page prints text below 7.5 pt. Keep `to-be-overview-brd` at most 900. Each `make_` script prints the heights.
- Keep the text of the sequence panels at 18 units or more on a drawing 1,600 units wide: that prints at 8 pt on the A3 pages of the Sequence Diagram PDF.
- After a change to a page, look for text outside its box, overlaps and lines through a box:

```bash
node docs/diagrams/gen/check.mjs docs/diagrams/to-be-flow.html <folder for check images>
```
