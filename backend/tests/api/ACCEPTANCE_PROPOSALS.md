# Proposals, approvals, determinations, the export pack and the creation command: acceptance criteria

The tests named `test_ac_proposals_*.py` in this folder, `test_ac_queue.py` in `backend/tests/core/` and `test_ac_determine_and_propose.py` in `backend/tests/workflow/` check these criteria. The design is in [`docs/proposal/architecture.md`](../../../docs/proposal/architecture.md) (sections 2.1, 3.5, 5.1 to 5.5, 8.1, 8.2 and 8.4), the decisions in [`docs/research/06-decisions.md`](../../../docs/research/06-decisions.md) (D-27 to D-39) and the action policy's rules in [`ACCEPTANCE_POLICY.md`](../core/ACCEPTANCE_POLICY.md).

The product proposes and never executes. A finding becomes a proposed action (components, an amount, the number of approvals, journal lines, reference dates, a draft in two languages); approvers decide it; an approved proposal leaves the product as one document, the export pack; every step is an event of the audit trail. Proposals are created in two places only: by the command `mra proposals create`, and by the determination request that records a person's answer (never by a read, never at server start).

Everything runs on the mini data set in `backend/tests/fixtures/mini/` (its README lists every order with the result worked out by hand) through `create_app(MINI_ROOT, db_path=<a file of the test>)`, except the tests marked "package", which use the organisers' data through `MRA_DATA_DIR` and skip, with a notice, when it is absent. Proposals a test reads through the API are stored by the product's own function for building one (`mra.proposals.new_proposal`) from the plan the action policy gives on the same data, or by the command; no test builds a snapshot by hand, except the one named at AC-193. Every figure is a literal worked out in a comment beside it. A package copy or a database is always under the test's scratch folder.

"Held" is a proposal stored in `NEEDS_DETERMINATION`. "Seeded" is a proposal stored by `proposal_support.seed_proposal`. "A changed copy of mini" is a copy in which the payout line of ORD-0009 pays 399,000 instead of 400,000 and the file's MD5 is rewritten in the copy's manifest, so the loader accepts it and the run id differs.

## Proposals and findings

| Criterion | Tests |
|---|---|
| **AC-32 The order names its proposal.** The detail of an order shows the latest proposal that is not superseded and covers its primary finding (the order's own id for a cause-pending order), with its state; none when there is none | `test_ac_proposals_content.py::test_ac32_*` |
| **AC-40 A finding follows its proposal.** Held and deferred read `AWAITING_DETERMINATION`; proposed, awaiting a second approval, approved, returned, exported and sent read `PROPOSED`; closed reads `CLOSED`. With no proposal: a wait is `WATCHING`, a deferral or a plan sent to a person with no answer `AWAITING_DETERMINATION`, anything else `OPEN`; a further finding and a merchant-level record are always `OPEN`; a superseded proposal alone decides nothing | `test_ac_proposals_content.py::test_ac40_*`; the table of states, row by row, in `test_ac_queue.py::test_ac40_row_*` |
| **AC-50 Nothing before the command.** On a database nothing has written, the proposals list is empty, every finding has no proposal, and the other routes answer normally | `test_ac_proposals_content.py::test_ac50_*` |
| **AC-51 What a proposal says.** Components in the plan's order, the lead component's recipient and owner team, the action amount, whether the books change, the number of approvals and its rule, the rule's text in English (`explanation`) and in both languages (`approvalRuleText`), the journal lines, the reference dates, both drafts, the source `DETERMINISTIC` | `test_ac_proposals_content.py::test_ac51_*`; every created proposal in `test_ac_proposals_command.py::test_ac52_to_ac55_*` |
| **AC-52 Two approvals exactly when the books change or the amount is above VND 1,000,000.** The rule is `CHANGES_BOOKS`, `AMOUNT_ABOVE_THRESHOLD` or `SINGLE_APPROVAL`; no module of the API or the workflow holds the threshold | `test_ac_proposals_content.py::test_ac52_*`; `test_ac_proposals_command.py::test_ac52_to_ac55_*`; `test_ac_proposals_conventions.py::test_ac52_*` |
| **AC-53 Journal lines.** Whole VND, debits equal credits, each names its order, no memo; none when no component changes the books | `test_ac_proposals_content.py::test_ac53_*` |
| **AC-54 Reference dates.** A legal date names Circular 15/2024/TT-NHNN, Article 6; our own refund target is never legal; a carrier claim has none | `test_ac_proposals_content.py::test_ac54_*` |
| **AC-55 A recipient reference is a provider or carrier code**, null for a customer or an internal action, never a person | `test_ac_proposals_content.py::test_ac55_*` |
| **AC-56 What a proposal shows is read from what was stored.** The same before and after an approval, and after a restart on changed data | `test_ac_proposals_content.py::test_ac56_*` |

## Approvals

| Criterion | Tests |
|---|---|
| **AC-57 One approval.** Any approver gives the one approval a proposal needs: 201 with the approval (user id, display name, role, decision, time, no note), the state `APPROVED`, one `APPROVAL_GRANTED` event carrying the amount, the number and the rule | `test_ac_proposals_approvals.py::test_ac57_*` |
| **AC-58 Two approvals.** Two different approvers, either order, the designated second approver included; the trail holds two events from two user ids | `test_ac58_*` |
| **AC-59 The same person twice** while a second approval is awaited, approving or rejecting, is `409 SECOND_APPROVER_MUST_DIFFER` and nothing changes | `test_ac59_*` |
| **AC-60 A rejection with a reason** from proposed, or from awaiting a second approval by someone who has not decided, gives `REJECTED` and one `APPROVAL_REJECTED` event | `test_ac60_*` |
| **AC-61 A rejection needs a reason.** No note, an empty note or spaces only is `422` on the field `note`, "A rejection needs a reason.", without repeating the note; nothing changes | `test_ac61_*` |
| **AC-62 A decided proposal.** The person who decided repeating the same decision gets `409 ALREADY_DECIDED`; anyone else, or the opposite decision, `409 INVALID_STATE` | `test_ac62_*` |
| **AC-63 A proposal that cannot be decided.** Held is `409 DETERMINATION_REQUIRED`; superseded and deferred are `409 INVALID_STATE` | `test_ac63_*` |
| **AC-64 A finding that changed.** A seeded proposal reads unchanged. After a restart on a changed copy it reads changed, is not awaited by anyone, and approving or rejecting it is `409 STALE_FINDING` | `test_ac64_*` |
| **AC-65 Bad requests.** An unknown proposal is `404`; an unknown decision, an unknown field or a note above 2,000 characters is `422` without repeating the value | `test_ac65_*` |
| **AC-66 Two at the same moment** on a one-approval proposal: one decision is recorded, the other caller gets a 409 | `test_ac66_*` |
| **AC-67 Who awaits what.** `awaitingMe` lists the proposals the signed-in approver can decide next: proposed or awaiting a second approval, finding unchanged, not yet decided by that person; the designated second approver sees a proposed proposal. `core.queue.awaits` is the function | `test_ac67_*` in `test_ac_proposals_approvals.py` and `test_ac_queue.py` |
| **AC-68 After a restart** approvals, rejections and states are as before | `test_ac68_*` |
| **AC-108 A reason is stored as typed**, surrounding spaces and Vietnamese marks included, in the event, the approval record and the answer | `test_ac108_*` |
| **AC-188 A store refusal of what the server built is `500 INTERNAL`**, message "Something went wrong.", no store text | `test_ac188_*` in `test_ac_proposals_approvals.py` and `test_ac_proposals_determinations.py` |
| **AC-189 A path id the store cannot hold** (a space, a control or a format character) is `404` before any store call, on the proposal, approval, export and determination routes | `test_ac189_*` |
| **AC-193 A key of two ids.** `plan_for` passes the first id of a key of exactly one id and gives nothing for any other key; a proposal stored with a two-id key (the one place a test builds a proposal the product never writes) reads changed and is `409 STALE_FINDING` | `test_ac193_*` |
| **AC-97, AC-98, AC-103, AC-104, AC-105 Who may write.** A user of another merchant is `403 FORBIDDEN_MERCHANT`; a proposal of another merchant through one's own path is `404`; bank staff are `403 FORBIDDEN_MERCHANT` on every write route with or without consent and read no proposal; no cookie is `401`; nothing changes | `test_ac97_*`, `test_ac98_*`, `test_ac103_*`, `test_ac104_*`, `test_ac105_*` |

## Determinations

| Criterion | Tests |
|---|---|
| **AC-69 Recording an answer.** The owner or the accountant, on a finding that awaits one: 201 with the finding id, the answer, the recorder, the time, the finding's state after the write and the proposal; one `DETERMINATION_RECORDED` event; the note is stored and not answered back | `test_ac_proposals_determinations.py::test_ac69_*` |
| **AC-70 A designated second approver may not determine**: `403 ROLE_NOT_ALLOWED`, nothing stored, one `ACCESS_DENIED` event naming that user; also on the package, in a household that holds a mis-linked pair | `test_ac70_*` in `test_ac_proposals_determinations.py` and `test_ac_proposals_situations.py` |
| **AC-71 One determination per finding.** A second one, any answer, is `409 INVALID_STATE` and the first stands, unless the first is `DEFER`: any other answer can follow a deferral | `test_ac71_*` |
| **AC-72 What does not await an answer** (a wait, a merchant-level entry, a further finding, an exception the policy does not send to a person, a finding already determined) is `409`; an unknown finding `404`; a body the request model refuses `422` | `test_ac72_*` |
| **AC-73 An answer that does not apply** (a link answer on a cause-pending order, `ACCEPT_RULES` on a mis-linked pair, `ACCEPT_AGENT` anywhere) is `422` on the field `answer`, "This answer does not apply to this finding.", before anything is written; a valid answer can still be recorded afterwards | `test_ac73_*` |
| **AC-74 Releasing, creating and deferring.** `ACCEPT_RULES` on a held finding releases its proposal with the same id and contents and creates none, except that its draft no longer asks for the determination just recorded (one `PROPOSAL_DRAFT_REWORDED` event of the system after the person's event); on a finding with no stored proposal and a refund it creates one `PROPOSED` in the same request; `DEFER` moves a held proposal to `DEFERRED`, creates none, leaves the finding waiting for a decision (`deferred`), and the proposal can no longer be approved or exported | `test_ac74_*` |
| **AC-75 A link answer creates the proposal in the same request**: `LINK_CORRECTION`, with `BOOK_CORRECTION` when the books need an entry, internal, two approvals under `CHANGES_BOOKS`, none addressed to a customer, named by the detail of both orders | `test_ac75_*` |
| **AC-165 `ACCEPT_AGENT` is refused on every product path**: the route (`422`), the new store function (before its transaction), the command (reported as refused) | `test_ac165_*`; AC-158 |
| **AC-173 Nothing outside the workflow package calls `record_determination(`** | `test_ac_proposals_conventions.py::test_ac173_*` |
| **AC-174 The order of refusals**: `401`, `403 FORBIDDEN_MERCHANT`, `422` (body), `404`, `409` (does not await an answer), `422` (does not apply), then `403 ROLE_NOT_ALLOWED` with its one event | `test_ac174_*` |
| **AC-175 One transaction, two events**: the person's `DETERMINATION_RECORDED`, then the system's `PROPOSAL_CREATED` (or, for a held proposal it releases, the system's `PROPOSAL_DRAFT_REWORDED`), with consecutive sequence numbers; `mra audit verify` accepts the trail | `test_ac175_*` |
| **AC-183 One deciding order for a finding on two orders.** The order that carries the exposure (read from the payment's structured link, never the order of identifiers); the stored draft is the same whichever order a reader opens | `test_ac_queue.py::test_ac183_*`; `test_ac_proposals_determinations.py::test_ac183_*` |
| **AC-187 A proposal does not read as changed because a person answered.** Held proposals released by `ACCEPT_RULES`, the proposal created for the double capture with a second finding, the pair's proposal, and a deferred proposal all read unchanged and (but the deferred one) accept an approval | `test_ac187_*` |
| **AC-192 Which entry takes an answer.** `core.queue.accepts_determination` is true exactly for an entry that is the subject of its deciding order's decision and whose state is `AWAITING_DETERMINATION`; false for a matched or waiting finding, a merchant-level record, a further finding and a finding already determined, unless the standing answer is `DEFER`; the determination route calls it | `test_ac_queue.py::test_ac192_*`; `test_ac_proposals_conventions.py::test_ac192_*` |

## The store function `record_determination_and_propose`

| Criterion | Tests |
|---|---|
| **AC-162 Success.** On a subject with no proposal and a proposal addressed to a customer it returns the determination and a `PROPOSED` proposal; exactly two events with consecutive sequence numbers, the person's then the system's; the chain verifies | `test_ac_determine_and_propose.py::test_ac162_*` |
| **AC-163 A proposal refused after the determination is written keeps nothing**: `InvalidInput`, no determination, no proposal, the event count and head unchanged; the same subject can then be answered | `test_ac163_*` |
| **AC-164 The chain still verifies** after a refusal, a success, an approval and a consent on another merchant | `test_ac164_*` |
| **AC-165 `ACCEPT_AGENT` is refused first**, before the transaction and before the role check, for a determiner and a non-determiner alike, with nothing kept, not even `ACCESS_DENIED` | `test_ac165_*` |
| **AC-166 `DEFER` with a new proposal** is refused before anything is kept | `test_ac166_*` |
| **AC-167 `DEFER` with none** defers the held proposal and creates none | `test_ac167_*` |
| **AC-168 A held proposal is released** and the new one is not created; the released one is returned | `test_ac168_*` |
| **AC-169 A role that may not determine** gets `RoleNotAllowed` and one `ACCESS_DENIED` event | `test_ac169_*` |
| **AC-170 The system actor** must be a `SYSTEM` actor bound to no other merchant, and a new proposal must be for the subject answered; otherwise `InvalidInput` before anything is written | `test_ac170_*` |
| **AC-171 A second call on the same subject** is `InvalidState` and adds nothing | `test_ac171_*` |
| **AC-172 The two existing functions stay**: their signatures, and `ACCEPT_AGENT` still taken from a direct caller | `test_ac172_*` (the existing store suite is the rest of the proof) |

## The queue in the core (`backend/tests/core/test_ac_queue.py`)

| Criterion | Tests |
|---|---|
| **AC-152 Entries, figures and order.** One entry per order finding, per cause-pending order and per merchant-level record (the mini README's counts and sums by kind: 1 and -50,000, 7 and 435,000, 3 and -33,000, 1 and 5,000,000, 3 and -427,000); a further finding is its own entry with no exposure; the ranking amount is never negative; the entries come in the order of the rule (level, larger amount, older, earlier reference date, key); the current decision is the deciding order's, decided again with a stored answer, none for a merchant-level record or an answer the policy refuses | `test_ac152_*` |
| **AC-150, AC-151 Levels and priorities.** Every entry has the level of its code (customer money 1, a chargeback 2, overdue cash on delivery 3, money at risk with a provider 4, owed by a customer or missing 5, book corrections 6, in transit 7) and the priority of its level (1 and 2 high, 3 to 5 medium, 6 and 7 low) | `test_ac151_*`, `test_ac150_*` |
| **AC-181 A wait ranks as a wait**: level 7 whatever its code, also in a run in which a wait's primary is not in transit | `test_ac181_*` |
| **AC-160 The run id is one value.** `run_identity(manifest digest, parameters)` equals the run id of a full run, differs for another manifest or other parameters, and the same inputs give the same id | `test_ac160_*` in `test_ac_queue.py` |

## Export

| Criterion | Tests |
|---|---|
| **AC-76 One pack.** Exporting an approved proposal answers one pack and moves the proposal to `EXPORTED`: the proposal id, the title, both drafts, the components with recipient, owner and books flag, the amount, the finding ids, the snapshot hash, the time, the approvals with role, name and note, the journal lines and reference dates of the stored snapshot, the record ids of the snapshot's evidence in order, the head, and the notice "Không có gì được gửi đi." / "Nothing was sent." | `test_ac_proposals_export.py::test_ac76_*` |
| **AC-77 The head** is `<position>:<hash>` of the proposal's export event in the merchant's own trail, the two values the merchant's audit list shows for it, and the same on every repeat; `mra audit verify --merchant <id> --expect <head>` finds it, refuses a position beyond the trail as cut and a wrong hash as changed, leaves the file as it was, and needs `--expect`; without `--merchant` the expectation stays the head of the whole database | `test_ac77_*`, `test_ac_audit_command.py` (`test_ac8_*`) |
| **AC-78 The same pack every time**, by any approver, after a restart, and after a restart on changed data; no event is written | `test_ac78_*` |
| **AC-79 What cannot be exported** (proposed, awaiting a second approval, rejected, held, deferred, superseded) is `409 INVALID_STATE`; an unknown proposal is `404` | `test_ac79_*` |
| **AC-80 Any approver may export**, one who did not approve included; one `PROPOSAL_EXPORTED` event | `test_ac80_*` |

## The creation command (`mra proposals create [--data DIR] [--db PATH]`)

| Criterion | Tests |
|---|---|
| **AC-42 What a first run stores.** For every merchant one proposal per plan the policy decides whose answer does not change it, and nothing else: on mini 26 proposals, 4 held (ORD-0012, ORD-0050, ORD-0052, ORD-0053); the mis-linked pair gets nothing before an answer; on the package 351 (367 exceptions less the 16 orders of the 8 pairs, confirmed against the data) | `test_ac_proposals_command.py::test_ac42_*` |
| **AC-43 A second run writes nothing**: no proposal, no event, the same head; it prints `Created 0 proposals`, `Superseded 0` and `Already stored and unchanged: 26` (351 on the package) | `test_ac43_*` |
| **AC-44 What a creation records.** One `PROPOSAL_CREATED` event by the system (kind `SYSTEM`, id `system`, name `System`, no role) with the finding ids, the amount, the number of approvals, the source, the snapshot and its hash; the snapshot holds the rules version `assess-15`, the run id, the cause, the orders with their money position, the records cited as table and id, the components, the approval in both languages, the lines, the dates, the uncovered findings and the wait; no answer and no personal field | `test_ac44_*` |
| **AC-45 No proposal for a wait, a matched order or what awaits an answer.** On the package none for the 220 waiting orders, the 1,813 matched ones and the 16 orders of the pairs | `test_ac45_*` |
| **AC-46 The pair before an answer**: nothing stored whichever of its orders is read | `test_ac46_*` |
| **AC-47 Held or awaiting.** A plan with no customer component is held; one with is not stored and is counted as awaiting an answer, not refused (ORD-0017) | `test_ac47_*` |
| **AC-92 The command writes only creations of the system**; **AC-95** the trail verifies after it, with one event per proposal | `test_ac92_*`, `test_ac95_*` |
| **AC-100 Nothing of another merchant** appears in any answer to a user of one merchant, after the command | `test_ac100_*` |
| **AC-131 `mra assess --out` still writes the baseline file** (SHA-256 `c4df0f95…913e67e`, package) | `test_ac131_*` |
| **AC-157 The lines it prints** (six, ids and counts only), its defaults for `--data` and `--db`, and the same in its own process | `test_ac157_*` |
| **AC-158 Exit codes.** 0 when nothing is refused; 2, with nothing written, for a missing or invalid package or a file that is not a workflow database; 1 for a trail that does not verify (`audit chain broken at sequence <n>: …` or `audit chain broken: …`), nothing written; 1 when a subject is refused (`MCH-A ORD-0012: PolicyError` for a stored `ACCEPT_AGENT` answer) while every other subject is stored | `test_ac158_*` |
| **AC-159 Supersede and replace.** On a changed copy, each proposed or awaiting-second proposal is superseded by the system and replaced by one with the new run id and no approvals; the superseded one keeps its approvals; approved, rejected, exported, deferred and held proposals are untouched | `test_ac159_*` |
| **AC-160 The run id** printed by the command, answered by `/api/meta`, written in every snapshot and printed by `mra assess` are equal | `test_ac160_*` in `test_ac_proposals_command.py` |
| **AC-161 Where the module sits.** `mra.proposals` imports of `mra` only `mra.core` and `mra.workflow`, never the data set or its loader; the core and the workflow do not import it; none of its functions takes a merchant id or the data set; the loop over merchants is in the command-line module | `test_ac_proposals_conventions.py::test_ac161_*` |
| **AC-184 Idempotent after each change**: after supersede and replace, a release by `ACCEPT_RULES`, a creation by the determination route and a deferral, a run creates and supersedes nothing and writes nothing | `test_ac184_*` |
| **AC-185 A defect of the core** (the policy refusing an order with no answer) stops the command at once with `error: policy refused order <order> of merchant <merchant>` on standard error and exit 1; what earlier merchants wrote stays, nothing more is written; in the server the same defect is `500 INTERNAL` for that merchant | `test_ac185_*` |
| **AC-186 An orphan.** A proposal whose finding the run no longer produces reads changed, is `409 STALE_FINDING` on approval, and the next run supersedes it and creates no replacement | `test_ac186_*` |
| **AC-194 An `ACCEPT_AGENT` row written straight into the store** leaves no approvable proposal and no `500` on any read; the next run supersedes the proposal without a replacement, lists the subject as refused and exits 1; a further run writes nothing and refuses it again | `test_ac194_*` |

## The demonstration situations, end to end (`test_ac_proposals_situations.py`)

Each starts on a database with nothing in it, the command run once; the figures are the situations' and the mini README's.

| Criterion | Tests |
|---|---|
| **AC-109, AC-114 Money at risk.** A cash-on-delivery order not remitted (package MCH-018 ORD-00047, 418,460; mini ORD-0043, 383,000): a loss outside its window, a `CLAIM` to the carrier JNT, one approval, no lines, no reference date, the contract's date in the draft; approved by the accountant, exported; the events are the system's creation, the approval, the export; the pack's head verifies | `test_ac109_and_ac114_*` |
| **AC-110, AC-115 Customer money.** A double capture (package MCH-011 ORD-00373: refund 931,000, lines Dr 112 922,807, Dr 642 8,193, Cr 3387 931,000, the complaint date 13 November 2026, first in the queue; mini ORD-0008): two approvals under `CHANGES_BOOKS` by two different people; the same person twice is refused; both approvals named in the pack | `test_ac110_*`, `test_ac115_*` |
| **AC-111, AC-116 No loss, no chase.** Money still inside its window (package ORD-02186; mini ORD-0028, ORD-0045, ORD-0054) is watched with the date to look again, has no proposal before or after the command, a determination on it is refused and no event names it | `test_ac111_*`, `test_ac116_*` |
| **AC-112, AC-117 Books wrong, money right.** A stale fee schedule (package MCH-030 ORD-02095, 6,712; mini ORD-0009, 1,600): one `BOOK_CORRECTION` (Dr 642, Cr 131), no claim, the designated second approver first and the owner second, both named with their roles in the pack | `test_ac112_and_ac117_*` |
| **AC-113, AC-118 Two identifiers disagree.** A mis-linked payment (package MCH-031 ORD-01482 and ORD-01483, 1,918,000; mini ORD-0036 and ORD-0037, 150,000): one finding on both orders, awaiting a determination, nothing stored before the answer; the accountant's link answer creates the proposal in the same request, named by both orders; two approvals, export; the events of the finding and the proposal read determination, creation, two approvals, export; a second answer is refused; a second run creates nothing | `test_ac113_and_ac118_*` |
| **AC-119 No order id and no merchant id of the data is written in product code** | `test_ac_proposals_conventions.py::test_ac119_*` |
| **AC-135 No recommendation package is added** | `test_ac135_*` |
