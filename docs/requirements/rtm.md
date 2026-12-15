# Requirements traceability matrix, version 1

| Item | Detail |
|---|---|
| Version | 1, draft for review |
| Date | 15 December 2026 |
| Evidence checked against | Commit `5fc8418` of `develop` |
| Companion document | [Use cases and user stories](use-cases.md) |

## How to read this matrix

Each row is one requirement of Part B of the case (sections 6 to 9), in the case's own order and with its section numbers. The digest is [`docs/research/01-assignment.md`](../research/01-assignment.md). Part B opens with "Every item in this part is required. A missing item loses marks directly", so every item has a row. Section 4 closes the trace from the problems and the case's five questions to these rows.

| Column | Content |
|---|---|
| Case requirement | The case section and a short wording |
| BRD | The business requirement in [`docs/brd/brd.md`](../brd/brd.md) section 4 that answers it. "None" means the BRD has no requirement for it; the deliverables of section 8 are documents and trace to tasks instead |
| Feature | The feature codes F01 to F16 (section 2). Most codes have only a group so far, so a range names the group |
| Screen or API route | Screen numbers and names from [`architecture.md`](../proposal/architecture.md) section 8.3; routes from section 8.2 and [`docs/api/openapi.json`](../api/openapi.json). `…` stands for `/api/merchants/{merchantId}` |
| Test or evidence | Something a reader can open or run: a test file and test name, a command and the line it prints, a document section or a diagram file. "(needs the data package)" marks a test that runs only with `MRA_DATA_DIR` set |
| State | **Built and tested**: the evidence exists in the repository now and passes. **Built in part**: what is missing is named. **Planned**: the task id from [`docs/team/tasks/all-tasks.csv`](../team/tasks/all-tasks.csv) or the backlog item of architecture section 11.1. For a document, "built and tested" is never claimed; a document that exists and still has to be reviewed or finished is "built in part" |
| Owner | A role |

### What runs today

These results were taken on commit `5fc8418`, with the organisers' data package in place (`MRA_DATA_DIR` set) after `uv sync --project backend --locked`. The front-end result is from commit `ba23075`; no front-end file changed between the two commits.

| Command | Result |
|---|---|
| `npm run check` | `PRACTICE SET GATE: net 50 of 50, date 50 of 50` |
| `uv run --project backend pytest backend/tests` | `2106 passed` with the data package; `1869 passed, 237 skipped` without it |
| `npm --prefix frontend test` | `Tests  309 passed (309)` |
| `uv run --project backend mra assess --out <file>` | By difference type: `DELAY: 220`, `LOSS: 181`, `EXCESS: 30`, `BOOKKEEPING: 156`, `NONE: 1813`, `NOT_ASSESSED: 0`; `Cause pending 0 orders`; `Not assessed 0 orders`; `Owed to merchants: VND 62,569,719`; `Held for customers: VND 17,436,254`; `All 21 catalogue codes are implemented.` |

The 367 exceptions are the 181 losses, 30 excesses and 156 bookkeeping issues; the 220 delays are the waiting orders.

The organisers' data is not in the repository, so CI skips every test marked "(needs the data package)"; those tests run locally with `MRA_DATA_DIR` set, as `npm run check` does before a pull request.

The built parts are:

- the Appendix A engine and its practice-set gate;
- the rule engine for all 21 cause codes of the catalogue, with bank lines classified and an order typed matched only when it has one of three clean shapes (`backend/src/mra/core/clean.py`, architecture §3.6), and the mini data set in `backend/tests/fixtures/mini/`;
- the API contract with sample answers: with the data package set, the orders list and order detail serve the engine's forecast but not its findings, and the other merchant routes still answer sample figures under the real merchant id (README, "Run the API");
- the web app's sign-in screen, Orders screen and the bank user's landing page `/bank` (`frontend/src/screens/Bank.tsx`). The page lists the merchants `GET /api/merchants` returns to bank staff: only merchants that have granted consent (`get_visible_merchants` in `backend/src/mra/api/deps.py`). With the data package loaded no merchant has, so the list is empty (behaviour present, no backend test), and the summary route answers `403 CONSENT_REQUIRED` for every merchant (`backend/tests/api/test_ac_engine.py`: `test_ac7_no_merchant_has_granted_consent`, needs the data package). Architecture §8.3 has no such page; it is the entry to screen 10, not the cut portfolio;
- the workflow store with its audit trail.

Not built: the rule engine's findings behind the API, the measures by merchant and channel, the action policy and its drafts, the agent, the checker, the channel recommendation, the wiring of the workflow routes to the store, and screens 2 and 4 to 10.

## 1. Case requirements traced

### Section 6.1: scope

| # | Case requirement | BRD | Feature | Screen or API route | Test or evidence | State | Owner |
|---|---|---|---|---|---|---|---|
| RTM-01 | §6.1: an AI agent MVP with a UI that runs the whole workflow end to end | BR-01, BR-35 | F01 to F16 | Screens 1 to 10 | Screen 1 Sign-in and screen 3 Orders: `frontend/src/acceptance/signIn.test.tsx`, `orders.test.tsx` (309 front-end tests pass). End-to-end walk T18 (architecture §9) not written | Built in part: screens 4 to 10 (FS-06, FS-07, FS-08, FS-09, FS-10), screen 2 (in architecture §11.1 item 9 but in no board task), the action policy and drafts (FS-19), the measures (FS-16), the channel recommendation (AI-07), the agent (AI-05) and the checker (AI-04) are missing; end-to-end run ENG-02 | Fullstack engineer; AI and data engineer |
| RTM-02 | §6.1: provider, marketplace, carrier and bank integrations may be simulated | BR-02, BR-44 | F01 to F03 | Loader (no screen); export notice "Nothing was sent." | `backend/tests/core/test_ac_loader.py`: `test_ac2_one_altered_byte_raises_dataset_error`, `test_ac2_a_missing_manifest_raises_dataset_error` (both need the data package); `backend/tests/workflow/test_ac_state_machine.py`: `test_ac3_export_of_an_approved_proposal_returns_the_pack_and_sends_nothing` | Built in part: the product reads every source from the data package and sends nothing, but BR-02 is verified by "The README states it", and the README does not yet say that the integrations are simulated (ENG-02) | Fullstack engineer |

### Section 6.2: required capabilities, Analyze

| # | Case requirement | BRD | Feature | Screen or API route | Test or evidence | State | Owner |
|---|---|---|---|---|---|---|---|
| RTM-03 | Match rate per merchant and channel | BR-03 | F14 to F16 | Screen 7 Analyze; screen 2 Merchant home; `GET …/measures` | Planned check: the definitions of architecture §6 give the hand-computed answers on the mini data set (architecture §11.1 item 7); the mini data set exists in `backend/tests/fixtures/mini/` | Planned (FS-16, FS-08). `GET …/measures` answers sample data only | Fullstack engineer |
| RTM-04 | Deductions and effective fee per merchant and channel | BR-04 | F14 to F16 | Screen 7 Analyze; `GET …/measures` | As RTM-03 | Planned (FS-16, FS-08) | Fullstack engineer |
| RTM-05 | Settlement speed per merchant and channel | BR-05 | F14 to F16 | Screen 7 Analyze; `GET …/measures` | As RTM-03 | Planned (FS-16, FS-08) | Fullstack engineer |
| RTM-06 | Unresolved differences per merchant and channel | BR-06 | F06, F07, F13; F14 to F16 | Screens 2 and 7; `GET …/measures` | `mra assess` prints the orders by difference type (`LOSS: 181`, `EXCESS: 30`, `BOOKKEEPING: 156`: 367 exceptions, the BRD's figure); `backend/tests/core/test_ac_causes_totals.py`: `test_the_difference_types_equal_the_study` (needs the data package) | Built in part: counted for the whole package only; no split by merchant and channel, no route, no screen (FS-16, FS-08) | Fullstack engineer |
| RTM-07 | Open exposure and ageing per merchant and channel | BR-07 | F08, F09; F14 to F16 | Screens 2 and 7; `GET …/overview`, `GET …/measures` | `mra assess` prints `Owed to merchants: VND 62,569,719` and `Held for customers: VND 17,436,254`, kept apart, with the labelled parts; `backend/tests/core/test_ac_causes_totals.py`: `test_exceptions_owed_to_merchants_and_held_for_customers_equal_the_study`, `test_each_labelled_part_equals_the_study` (both need the data package) | Built in part: totals for the whole package; ageing, the split by merchant and channel, the routes and the screens are missing (FS-16, FS-08); `GET …/overview` answers sample figures even with the data package set (section 3) | Fullstack engineer |
| RTM-08 | Sales separated from non-sales credits where possible | BR-08 | F01 to F03; F14 to F16 | Screen 7 Analyze | `mra assess` prints the merchant-level lines on no order (bank interest 160 lines, VND 12,750,000; owner top-up 4 lines, VND 320,000,000; unexplained 0); `backend/tests/core/test_ac_causes_bank_lines.py`: `test_interest_fees_and_the_owners_money_are_classified_by_counterparty`, `test_every_bank_line_of_the_package_has_one_class_and_the_counts_are_the_studys` (needs the data package); `backend/tests/core/test_ac_causes_totals.py`: `test_merchant_level_totals_equal_the_study_and_nothing_is_unexplained` (needs the data package) | Built in part: bank lines are classified for the whole package; the sales and non-sales figures per merchant, the route and screen 7 are missing (FS-16, FS-08) | Fullstack engineer |

### Section 6.2: required capabilities, Forecast

| # | Case requirement | BRD | Feature | Screen or API route | Test or evidence | State | Owner |
|---|---|---|---|---|---|---|---|
| RTM-09 | For each order, the contractual net amount and the expected payout date from the contract terms and calendar (Appendix A) | BR-09 | F04 to F05 | Screen 3 Orders and its detail panel; `GET …/orders`, `GET …/orders/{orderId}`; screen 4, "What you were owed" tab | `npm run check` prints `PRACTICE SET GATE: net 50 of 50, date 50 of 50`; `backend/tests/core/test_ac_forecast.py`: `test_ac6_forecast_equals_the_practice_set_on_net_and_date`, `test_ac8_known_orders`; `backend/tests/api/test_ac_engine.py`: `test_ac7_the_known_orders`, `test_ac7_the_detail_carries_the_engines_derivation` (all four need the data package); `frontend/src/acceptance/orders.test.tsx` | Built and tested on screen 3. Screen 4's "What you were owed" tab, the second place BR-09 names, is planned (FS-06) | Fullstack engineer; AI and data engineer |

### Section 6.2: required capabilities, Evaluate

| # | Case requirement | BRD | Feature | Screen or API route | Test or evidence | State | Owner |
|---|---|---|---|---|---|---|---|
| RTM-10 | Compare expected with actual across payment, settlement, bank and book records | BR-10 | F06, F07 | Screen 4 Case, Evidence tab; `GET …/orders/{orderId}` | `backend/tests/core/test_assess_match.py` (its four data tests need the data package); `backend/tests/core/test_ac_causes_bank_lines.py`: `test_a_customer_transfer_matches_its_pending_order_and_adds_to_money_received`, `test_a_tied_debit_subtracts_from_the_money_received`; `backend/tests/core/test_ac_causes_totals.py`: `test_every_bank_line_is_classified_in_the_run_and_the_counts_equal_the_study` (needs the data package) | Built in part: done in the rule engine for every order; in engine mode the API returns no findings or evidence yet (`backend/tests/api/test_ac_engine.py`: `test_ac7_the_fields_of_later_stages_are_null`, needs the data package); no Case screen (FS-06) | Fullstack engineer |
| RTM-11 | §2 and §6.2: decide which orders are exceptions, and whether each is a delay, a loss, an excess or a bookkeeping issue | BR-11 | F06, F07, F08, F13 | Screens 2, 4 and 6; `GET …/orders?isException=true`, `GET …/findings` | `mra assess`: 1,813 `NONE`, 220 `DELAY`, 367 exceptions, 0 not assessed, 0 cause pending. `backend/tests/core/test_ac_causes_totals.py`: `test_the_difference_types_equal_the_study`, `test_no_order_is_not_assessed_and_none_is_waiting_for_a_cause` (both need the data package); `backend/tests/core/test_clean_shape.py` (matched only with a clean shape); `backend/tests/core/test_ac_causes_window.py`: `test_money_above_what_is_owed_inside_the_window_is_excess_at_once`, `test_a_short_payout_inside_the_window_is_in_transit_for_the_part_still_due` (decision D-39) | Built in part: decided and tested in the rule engine; not yet served by the API or shown on a screen (FS-06) | Fullstack engineer |
| RTM-12 | Assign a root cause from `reference/root_causes.csv` | BR-12 | F08, F09 | Screen 4 Case, Summary tab | `mra assess` prints `All 21 catalogue codes are implemented.`; `backend/tests/core/test_ac_causes_totals.py`: `test_orders_and_exposure_of_a_code_equal_the_study` (needs the data package); test T2: `backend/tests/core/test_ac_causes_worked_examples.py`: `test_twenty_of_twenty_testable_examples_reproduce_and_the_cash_example_is_listed` (needs the data package) | Built in part: every exception has a catalogue cause in the rule engine; not yet served by the API or shown on the Summary tab (FS-06); the agent's second reading is AI-05 | Fullstack engineer |
| RTM-13 | Size the open exposure with an audit trail | BR-13, BR-26 | F08, F09, F12 | Screen 4 Case, Evidence and History tabs; `GET …/audit-events` | `backend/tests/core/test_assess_signatures.py`: `test_assess_ac5_a_finding_points_to_records_of_the_scope_and_its_id_is_stable`; `backend/tests/workflow/test_ac_audit.py` | Built in part: findings carry their record references and the store's trail works, but no finding is written to the trail yet (proposals FS-19; routes FS-07) | Fullstack engineer |

### Section 6.2: required capabilities, Recommend

| # | Case requirement | BRD | Feature | Screen or API route | Test or evidence | State | Owner |
|---|---|---|---|---|---|---|---|
| RTM-14 | For each exception a proportionate action (claim, refund, book correction or simply waiting) | BR-14 | F10 to F12 | Screen 4, Proposed action tab; screen 5 Actions; screen 6 Watching; `GET …/proposals` | Planned: FS-19 acceptance (one expected action per demonstration situation); checker rule C5, test T12 | Planned (FS-19, AI-04) | Fullstack engineer; AI and data engineer |
| RTM-15 | The accountable owner | BR-15 | F10 to F12 | Screen 4, Proposed action tab | `backend/tests/core/test_assess_signatures.py`: `test_assess_ac5_each_finding_carries_the_catalogue_row_of_its_code` (the row holds the default owner) | Built in part: the owner on the action and checker rule C7 are missing (FS-19, AI-04) | Fullstack engineer; AI and data engineer |
| RTM-16 | The approval path | BR-16, BR-25 | F10 to F12 | Screens 4 and 5 | `backend/tests/workflow/test_ac_proposals.py`: `test_ac2_a_count_that_contradicts_the_rule_or_the_books_is_refused`. Planned test T13 at the VND 1,000,000 boundary | Built in part: the store keeps the number of approvals with its rule and refuses a contradiction; nothing computes the number yet (rule R-27, FS-19) | Fullstack engineer |
| RTM-17 | The evidence | BR-17 | F08, F09; F10 to F12 | Screen 4, Evidence tab; the exported pack | As RTM-13 for the record references | Built in part: the Evidence tab and the drafts are missing (FS-06, FS-19); the store's pack has no list of evidence records, while the API's pack has one (section 3) | Fullstack engineer |
| RTM-18 | Customer-money cases first | BR-18 | F10 to F12 | Screen 5 Actions; screen 2 Merchant home; `GET …/findings` | Planned check: ORD-00373 at the top of the queue (BRD BR-18, rule R-26) | Planned (FS-19, FS-06) | Fullstack engineer |
| RTM-19 | For each merchant, a channel recommendation: keep, change provider, add or drop a channel | BR-19 | F15 | Screen 8 Channel advice; `GET …/recommendation` | Planned: AI-07 and FS-10 acceptance (every channel has one verdict) | Planned (AI-07, FS-10) | AI and data engineer; fullstack engineer |

### Section 6.3: VPBank alternative

| # | Case requirement | BRD | Feature | Screen or API route | Test or evidence | State | Owner |
|---|---|---|---|---|---|---|---|
| RTM-20 | Where a recommendation names or keeps a non-VPBank service: the closest VPBank service from the snapshot (MerchantQR, POS and SmartPOS, SoftPOS or EcomPay) | BR-20 | F14 to F16 (F15) | Screen 8, VPBank block; `GET …/recommendation` | Planned: AI-07; FS-10 | Planned (AI-07, FS-10) | AI and data engineer |
| RTM-21 | How it compares with the top choice | BR-20 | F14 to F16 (F15) | Screen 8, VPBank block | Planned: AI-07 (re-pricing at VPBank's published fees equals a hand computation) | Planned (AI-07, FS-10) | AI and data engineer |
| RTM-22 | What would make it the better choice | BR-20 | F14 to F16 (F15) | Screen 8, VPBank block | Planned: AI-07; FS-10 | Planned (AI-07, FS-10) | AI and data engineer |
| RTM-23 | VPBank fees and settlement times: a dated source or an "assumption" label; the sandbox contracts' fees never reused for VPBank | BR-21 | F14 to F16 | Screen 8, status badges | Planned: AI-07 tests (a `published` row without a source is refused at load; no VPBank value comes from the contracts file); terms table PD-09 | Planned (AI-07, PD-09, FS-10) | AI and data engineer; product and marketing |
| RTM-24 | Not needed for order-level actions such as a claim or a refund | BR-20 (scope of the requirement) | F14 to F16 | The VPBank block appears on screen 8 only, never on an action | Check to add: no VPBank block in any proposal or export pack. No task's acceptance criteria hold this check yet | Planned: no owner task yet (candidates FS-10 or FS-19) | Fullstack engineer |
| RTM-25 | Keep the ranking honest: a VPBank service ranked first needs the same evidence as any other | BR-22 | F14 to F16 | Screen 8 | Planned: AI-07 test (VPBank is not ranked first when its published fee is higher than the current one) | Planned (AI-07) | AI and data engineer |

### Section 6.4: required user protections

| # | Case requirement | BRD | Feature | Screen or API route | Test or evidence | State | Owner |
|---|---|---|---|---|---|---|---|
| RTM-26 | The agent proposes but never executes refunds, chargeback responses, journal entries, write-offs or claims | BR-23 | F10 to F12 | Screen 5; `POST …/proposals/{proposalId}/export` | `backend/tests/workflow/test_ac_state_machine.py`: `test_ac3_export_of_an_approved_proposal_returns_the_pack_and_sends_nothing`; `backend/tests/api/test_ac_openapi.py`: `test_ac2_the_document_has_exactly_the_documented_paths_and_methods` (the fixed route list, in which no route moves money or posts to the books). Planned T14 (the agent package imports no workflow module) | Built in part: the agent and its read-only tools are missing (AI-05) | Fullstack engineer; AI and data engineer |
| RTM-27 | A named human approval for every action | BR-24 | F10 to F12 | Screen 5 Actions; `POST …/proposals/{proposalId}/approvals` | `backend/tests/workflow/test_ac_state_machine.py`: `test_ac3_one_approval_required_goes_proposed_to_approved`; `backend/tests/workflow/test_ac_audit.py`: `test_ac8_approval_writes_one_event_with_the_actor_as_it_was` | Built in part: in the store; the route answers from sample state and the screen is missing (FS-07) | Fullstack engineer |
| RTM-28 | A second named approver for any action above VND 1,000,000 or any change to the books (sandbox control) | BR-25 | F10 to F12 | Screen 5, second-approver flow | `backend/tests/workflow/test_ac_approvals.py`: `test_ac4_the_same_user_cannot_give_both_decisions_of_a_two_approval_proposal`, `test_ac4_race_two_users_on_a_two_approval_proposal_both_count`; `test_ac_proposals.py`: `test_ac2_a_count_that_contradicts_the_rule_or_the_books_is_refused` | Built in part: two different people are enforced by the store; the threshold is not computed (FS-19); the route is not wired, and the API stub still refuses a designated second approver who approves first, against decision D-33 (FS-07) | Fullstack engineer |
| RTM-29 | An audit trail linking each finding and action to its source records and approvers | BR-26 | F12 | Screen 4, History tab; `GET …/audit-events`; command `mra audit verify` | `backend/tests/workflow/test_ac_audit.py`: `test_ac8_update_of_an_event_is_refused`, `test_ac8_a_deleted_middle_event_is_caught`; `backend/tests/workflow/test_ac_anchor.py`; README, "Workflow store" | Built in part: no History tab; the route answers sample data; investigation events wait for the agent (FS-07, AI-05) | Fullstack engineer |
| RTM-30 | A point in the flow where the merchant's consent is recorded before verified revenue is used for financing or any other purpose | BR-27 | F14 to F16; F10 to F12 | Screen 9 Sharing and consent; screen 10 Bank view; `GET`, `POST …/consents`; `GET /api/bank/merchants/{merchantId}/summary` | `backend/tests/workflow/test_ac_consent.py`; `backend/tests/api/test_ac_errors.py`: `test_ac4_a_merchant_that_has_not_consented_is_403_consent_required` (sample state); `backend/tests/api/test_ac_engine.py`: `test_ac7_no_merchant_has_granted_consent` (needs the data package) | Built in part: screens 9 and 10 are missing (FS-10); the routes answer from sample state: with the data package set, the owner's `POST …/consents` answers `201` with `GRANTED` but stores nothing (sample state), `GET …/consents` still answers `NOT_ASKED` and the bank summary stays `403 CONSENT_REQUIRED` for every merchant (FS-07; section 3, point 18); the verified revenue statement is missing | Fullstack engineer |
| RTM-31 | Buyer personal data masked in prompts, logs and the video | BR-28 | F01 to F16 | Every screen; every route | `backend/tests/api/test_ac_personal_data.py`: `test_ac10_no_model_has_a_personal_field`; `backend/tests/core/test_assess_command.py`: `test_assess_ac9_no_buyer_personal_data_is_in_the_file_or_the_output` (needs the data package); `backend/tests/core/test_ac_cli.py`: `test_ac7_no_buyer_name_phone_or_free_text_in_the_file` (needs the data package) | Built in part: the prompts and transcripts (AI-05), checker rule C8 (AI-04), test T11 over transcripts and logs (AI-05), and a review of the video before release (PM-10) are missing; no test can cover the video | AI and data engineer; fullstack engineer; project manager |
| RTM-32 | One merchant's data never shown to another | BR-29 | F01 to F16 | Every route | `backend/tests/api/test_ac_errors.py`: `test_ac4_another_merchant_is_403_forbidden_merchant`, `test_ac4_another_merchants_order_through_the_own_path_is_404`; `backend/tests/core/test_assess_structure.py`: `test_assess_ac12_every_stage_takes_a_merchant_scope`; `backend/tests/workflow/test_ac_tenants.py` | Built in part: the agent's tools scoped to one merchant and checker rule C9 are missing (AI-05, AI-04) | Fullstack engineer; AI and data engineer |

### Section 7: demonstration situations

| # | Case requirement | BRD | Feature | Screen or API route | Test or evidence | State | Owner |
|---|---|---|---|---|---|---|---|
| RTM-33 | Situation 1, money at risk: ORD-00047, MCH-018 | BR-30, BR-32 | F04 to F05, F06, F07, F08, F09, F10 to F12 | Screen 2 → screen 4 Case | Expected: `COD_NOT_REMITTED`, `LOSS`, exposure VND 418,460 (the net after the VND 17,540 carrier fee), expected payout 14 September 2026, grace to 15 September, a claim to the carrier, one approver. Tested: `backend/tests/core/test_assess_data.py`: `test_assess_ac7_money_at_risk_cod_not_remitted_with_the_base_day_moved_by_the_holiday` (needs the data package); `mra assess` row `MCH-018,ORD-00047,COD_NOT_REMITTED,LOSS,418460,CONTRACTUAL_NET,0,418460,,false` | Built in part: the finding is built and tested; the action and its single approval (FS-19, FS-07), the Case screen (FS-06), the README Testing section (ENG-02) and the video (PM-10) are missing | Fullstack engineer |
| RTM-34 | Situation 2, customer money: ORD-00373, MCH-011 | BR-30, BR-32, BR-18, BR-38 | F04 to F05, F06, F07, F08, F09, F10 to F12 | Screen 5 Actions (top) → screen 4 Case | Expected: `DUPLICATE_CAPTURE`, `EXCESS`, VND 1,845,614 received against VND 922,807 owed, exposure −922,807; refund or void one capture of VND 931,000 and a book correction; two approvers because the books change; the payment-complaint clock with its source. Tested: `test_assess_data.py`: `test_assess_ac7_customer_money_duplicate_capture_one_net_too_many` (needs the data package); `mra assess` row `MCH-011,ORD-00373,DUPLICATE_CAPTURE,EXCESS,922807,CONTRACTUAL_NET,1845614,-922807,,false` | Built in part: the finding is built and tested; the action, the queue order, the clock and the two approvals (FS-19, FS-06, FS-07), the README Testing section (ENG-02) and the video (PM-10) are missing | Fullstack engineer |
| RTM-35 | Situation 3, no loss, no chase: ORD-02186, MCH-018 | BR-30, BR-33, BR-11 | F04 to F05, F06, F07, F13 | Screen 6 Watching → screen 4 Case | Expected: `IN_TRANSIT`, `DELAY`, exposure 0; contractual net VND 120,990 expected 2 December 2026, grace to 3 December 2026; no action. Tested: `test_assess_data.py`: `test_assess_ac7_no_loss_no_chase_in_transit_expected_2_december_grace_to_3_december` (needs the data package); `mra assess` row `MCH-018,ORD-02186,IN_TRANSIT,DELAY,120990,CONTRACTUAL_NET,0,0,,false` | Built in part: the finding is built and tested; the Watching screen (FS-06), checker rules C4 and C11 (AI-04), the README Testing section (ENG-02) and the video (PM-10) are missing | Fullstack engineer; AI and data engineer |
| RTM-36 | Situation 4, team-selected: ORD-02095, MCH-030 (household business, the secondary segment) | BR-30, BR-32 | F04 to F05, F06, F07, F08, F09, F10 to F12 | Screen 4 Case → screen 5 Actions | Expected: `STALE_FEE_SCHEDULE`, `BOOKKEEPING`, exposure 0, book gap VND 6,712; correct the books, no claim to the provider; two approvers (merchant owner and designated second approver). Tested: `test_assess_data.py`: `test_assess_ac7_bookkeeping_stale_fee_schedule_with_a_book_gap_of_6712` (needs the data package); `mra assess` row `MCH-030,ORD-02095,STALE_FEE_SCHEDULE,BOOKKEEPING,1652830,CONTRACTUAL_NET,1652830,0,,false` | Built in part: the finding is built and tested; the book correction with its journal lines, the two approvals and the Case screen (FS-19, FS-07, FS-06), the README Testing section (ENG-02) and the video (PM-10) are missing | Fullstack engineer |
| RTM-37 | The merchant view and channel recommendation for MCH-018 and MCH-011, with the VPBank alternative where 6.3 applies | BR-31 | F14 to F16 | Screen 2 Merchant home → screen 7 Analyze → screen 8 Channel advice | Planned: FS-08 and FS-16 acceptance (both merchants have every measure by channel); AI-07 (channel comparison of both merchants in the figures pack) | Planned (FS-16, FS-08, AI-07, FS-10) | Fullstack engineer; AI and data engineer |
| RTM-38 | For each situation, connect the problem, the records used, the method, the finding and the proposed action | BR-32 | F08, F09 | Screen 4 Case tabs; README Testing section | [`docs/research/04-demo-situations.md`](../research/04-demo-situations.md) connects them on paper for the three fixed orders, the fourth and the edge case | Planned in the product and the README (FS-06, ENG-02) | Fullstack engineer |
| RTM-39 | Edge case: two identifiers disagree, ORD-01482 and ORD-01483, MCH-031 (§7 names conflicting identifiers as a possible team situation; §8 item 10 asks the README to cover edge cases) | BR-36 | F06, F07, F08, F09, F10 to F12 | Screen 4 Case, pair view; `POST …/findings/{findingId}/determinations` | Expected: one `ORDER_MAPPING_ERROR` finding over both orders, label `CONFLICTING_EVIDENCE`, always sent to a person, exposure VND 1,918,000 placed provisionally on ORD-01482; no customer contacted before a determination; then a link and book correction with two approvers. Tested: `test_assess_data.py`: `test_assess_ac7_the_pair_is_one_finding_spanning_both_orders_for_review` (needs the data package); `backend/tests/workflow/test_ac_determinations.py`: `test_ac6_a_customer_addressed_proposal_without_a_determination_is_refused` | Built in part: the finding and the store's gate are built and tested; the pair view, the determination on screen and the proposal (FS-06, FS-07, FS-19) and the README's edge-case coverage (ENG-02) are missing | Fullstack engineer |

### Section 8: deliverables

| # | Case requirement | BRD | Feature | Screen or API route | Test or evidence | State | Owner |
|---|---|---|---|---|---|---|---|
| RTM-40 | Deliverable 1: Project Overview (.pptx, at most 10 slides): problem, solution, workflow, system architecture, business value, financial metrics | None | None | None | Slide cuts exist: `docs/diagrams/as-is-flow-slide.png`, `to-be-flow-slide.png`, `sequence-exception-slide.png`, `system-overview-slide.png` | Planned (PD-04, PD-07, PD-08) | Product and marketing |
| RTM-41 | Deliverable 2: BRD (.docx) with the contents of 8.1 | None (the BRD itself) | None | None | [`docs/brd/brd.md`](../brd/brd.md), version 0.1 | Built in part: Markdown draft; section reviews (PD-03, BA-02 to BA-06, PD-06) and the .docx (BA-07) to come | Business analyst |
| RTM-42 | Deliverable 3: Business Flow Diagram, As-Is and To-Be, showing where AI acts and where humans approve | None | None | None | `docs/diagrams/as-is-flow.svg`, `to-be-flow.svg` and their panels; [`docs/diagrams/README.md`](../diagrams/README.md) | Built in part: the files exist; BRD §3.1 and §3.2 still hold "[Diagram placeholder …]" lines (BA-07) | Project manager |
| RTM-43 | Deliverable 4: Use Cases and User Stories, key interactions with acceptance criteria | None | F01 to F16 | None | [`use-cases.md`](use-cases.md) | Built in part: version 1 for review (BA-05) | Business analyst |
| RTM-44 | Deliverable 4: at least one "no action, wait" case | BR-33 | F06, F07, F13 | Screen 6 Watching | [`use-cases.md`](use-cases.md), UC-07 (ORD-02186); finding tested as in RTM-35 | Built in part: the finding and the payout-window rule of decision D-39 are built and tested (`backend/tests/core/test_ac_causes_window.py`); the Watching screen is missing (FS-06) | Business analyst; fullstack engineer |
| RTM-45 | Deliverable 5: Wireframe or UI mockup of the key screens of the working journey | None | None | Screens of architecture §8.3 | None yet | Planned (PD-02 first version, PD-10 final) | Product and marketing |
| RTM-46 | Deliverable 6: Sequence diagram of user, application, AI, rules, data and mocked systems | None | None | None | `docs/diagrams/sequence-exception.svg` and its three panels; [`docs/diagrams/README.md`](../diagrams/README.md), "Sequence: one exception from start to finish" | Built in part: the file exists; review (PM-12) and placement in the slides (PD-07) to come | Project manager |
| RTM-47 | Deliverable 7: API specification: inputs, outputs, errors | None | F01 to F16 | Every route of architecture §8.2 | [`docs/api/openapi.json`](../api/openapi.json); `backend/tests/api/test_ac_openapi.py`: `test_ac8_the_committed_file_equals_what_the_code_generates` | Built in part: the contract is generated and checked against the code, but most routes answer sample data, and several decisions are not in it yet (section 3); the one-page specification is FS-11 | Fullstack engineer |
| RTM-48 | Deliverable 8: Prompt Engineering Document that matches the code | None (BR-35 is the agent it describes) | F08, F09 | None | Planned test T16 (the generated prompt document equals what the code produces) | Planned (AI-08) | AI and data engineer |
| RTM-49 | Deliverable 9: source code on GitHub, the runnable MVP, with the commit hash of the submission | BR-01 | F01 to F16 | None | `uv run --project backend pytest backend/tests`: `2106 passed`; `npm --prefix frontend test`: 309 passed | Built in part: the MVP is not complete (RTM-01); the release commit and its tag are ENG-02 | Fullstack engineer; AI and data engineer |
| RTM-50 | Deliverable 10: README with setup and run steps, assumptions, limitations, and a Testing section on the four situations, the two merchant views and edge cases | BR-30, BR-31, BR-32, BR-36 | None | None | [`README.md`](../../README.md): install, run, API, front end, workflow store | Built in part: the assumptions, limitations and Testing section are missing (ENG-02), and the section "Assess every order" still describes five codes and unclassified bank lines (section 3) | Fullstack engineer; AI and data engineer |
| RTM-51 | Deliverable 11: video, 3 to 5 minutes, of the real product running from the submitted commit (hash stated), covering the four situations | BR-30 | None | Screens of the demonstration (architecture §8.4) | None yet | Planned (PM-09 script, PM-10 recording) | Project manager |
| RTM-52 | §8.1 BRD content: market context, target segment and problem statement | None | None | None | BRD §1 | Built in part: review PD-03 | Product and marketing |
| RTM-53 | §8.1 BRD content: stakeholders and user needs | None | None | None | BRD §2 | Built in part: review BA-02 | Business analyst |
| RTM-54 | §8.1 BRD content: As-Is and To-Be process | None | None | None | BRD §3; the diagrams of RTM-42 | Built in part: diagrams not yet placed (BA-07) | Project manager |
| RTM-55 | §8.1 BRD content: business requirements and their priority | None | None | None | BRD §4 | Built in part: review BA-03 | Business analyst |
| RTM-56 | §8.1 BRD content: business rules and parameters, each with its value and rationale or source | None | None | None | BRD §5 | Built in part: review BA-04. The BRD still calls three values open: the transfer-matching window (R-15), the rest of the cause precedence (R-20) and the verdict thresholds (R-41). The code has settled the first two (`backend/src/mra/core/params.py`: `transfer_match_window_days` is 3, `primary_precedence` lists all 21 codes), so R-15 and R-20 need the code's values (section 3) | Business analyst |
| RTM-57 | §8.1 BRD content: MVP scope, exclusions, assumptions and risks | None | None | None | BRD §6 | Built in part: review BA-06 | Business analyst |
| RTM-58 | §8.1 BRD content: success metrics and expected benefits | None | None | None | BRD §7 | Built in part: review PD-06 | Product and marketing |
| RTM-59 | §8.2: one or two slides with CapEx, OpEx, expected benefits and ROI in low, base and high scenarios, using the Appendix B defaults | BR-40 (model running cost, part of OpEx) | None | None | BRD §5.3 (defaults unchanged), §7.3 (first estimate), §7.4 (model cost) | Built in part: the financial model (PD-05) and the slides (PD-07, PD-08) are missing | Product and marketing |

### Section 9: submission

| # | Case requirement | BRD | Feature | Screen or API route | Test or evidence | State | Owner |
|---|---|---|---|---|---|---|---|
| RTM-60 | Submit every item by 23:59, 23 December 2026, through the official submission form | None | None | None | None yet | Planned (PM-11) | Project manager |
| RTM-61 | No live demo in Round 2: judges assess the video, repository, slides and documents; the committee does not deploy or run the product | BR-30 (the video and the README carry the situations); BR-37 (cites §9: the journey runs without a model, so the video and the README can show all of it) | F01 to F16 | The screens of the demonstration (architecture §8.4) | The judged items are rows RTM-49 (repository), RTM-50 (README), RTM-51 (video), RTM-40 (slides) and RTM-41 to RTM-48 (documents). Running from a fresh clone traces to §8 item 10 and Part C (RTM-C7) | Built in part: the video (PM-10), the slides (PD-07, PD-08) and the README Testing section (ENG-02) are missing | Project manager; fullstack engineer |
| RTM-62 | Binding sources in order (clarifications log, case, data package); where something is unclear, state a consistent assumption and raise it in the official Q&A channel | None (BRD assumption A-13) | None | None | BRD §6.5, A-13; [`proposal.md`](../proposal/proposal.md) §15 | Built in part: the assumptions are stated; sending the questions is PM-03 | Project manager |

Section 9 also says that the top four teams advance and extend the same codebase. That is information about the next round, not a requirement of this one, so it has no row.

### Marking items in Part C that the BRD also traces

Part C is not Part B, but several BRD requirements trace to it and the marking names errors that "materially reduce marks". They are listed so that no BRD requirement looks orphaned. They are not counted in the totals below.

| # | Marking item | BRD | Test or evidence | State | Owner |
|---|---|---|---|---|---|
| RTM-C1 | Presenting money in transit as a loss materially reduces marks | BR-11, BR-33 | As RTM-35 and RTM-44 | Built in part: the Watching screen (FS-06) and checker rules C4 and C11 (AI-04) are missing | Fullstack engineer; AI and data engineer |
| RTM-C2 | Executing money movements or book changes without approval; leaking data between merchants | BR-23 to BR-25, BR-29 | As RTM-26 to RTM-28 and RTM-32 | Built in part: the computation of the number of approvals (FS-19), the wiring of the approval routes to the store (FS-07), the agent's read-only tools scoped to one merchant (AI-05) and checker rule C9 (AI-04) are missing | Fullstack engineer; AI and data engineer |
| RTM-C3 | Rules keyed to description wording, identifiers or row order earn no credit | BR-34 | `backend/tests/core/test_ac_repo.py`: `test_ac11_no_order_id_or_merchant_id_in_the_product_source`; `backend/tests/core/test_assess_signatures.py`: `test_assess_ac10_the_result_does_not_change_when_the_rows_are_shuffled`; `backend/tests/core/test_ac_causes_bank_lines.py`: `test_text_alone_never_classifies_a_line`; `frontend/src/acceptance/apiClean.test.ts` | Built and tested, with two exceptions stated in architecture §3.4 (chargeback text corroborates a structural tie) and §3.6 with `backend/src/mra/core/params.py`, `cash_reporting_convention` (cash-day tie-break); see section 3, point 15 | Fullstack engineer |
| RTM-C4 | Meaningful AI, with handling of wrong or harmful outputs | BR-35 | Planned tests T12 (checker), T14 (agent offline), T15 (agent live) | Planned (AI-04, AI-05, AI-06) | AI and data engineer |
| RTM-C5 | Good UX | BR-39, BR-41 | BR-39: `frontend/src/acceptance/i18n.test.tsx` ("AC-5 Vietnamese and English have exactly the same keys") | Built in part: two languages on the two screens that exist; the other screens are missing (FS-06 to FS-10); BR-41 (Ask) is outside the plan | Fullstack engineer |
| RTM-C6 | Justified rules, tolerances and method | BR-42 | BRD §5; `backend/tests/core/test_ac_params.py`: `test_ac12_each_parameter_has_a_kind_and_a_source` | Built in part: the parameters with their kind and source are in `core/params.py` for the forecast and the rule engine; BR-42's screen is a "Could" outside the plan; BRD R-15 and R-20 lag the code (section 3) | Fullstack engineer; business analyst |
| RTM-C7 | Reproducible setup with clear instructions (with §8 item 10, the README's setup and run steps) | BR-37 | README, "Install and run the engine", "Run the API", "Front end"; `frontend/src/acceptance/shell.test.tsx`: "AC-2 the AI banner says the assistant is not available when GET /api/meta says so". Planned: ENG-02 acceptance (a fresh clone, with the data package placed, runs with three README commands and no API key); test T18 | Built in part: the rules-only journey cannot run end to end yet because most of it is not built (RTM-01) | Fullstack engineer; AI and data engineer |

### Rows for the demonstration orders and the "no action, wait" case

| Case | Order | Expected finding | Where it is tested or will be | Rows |
|---|---|---|---|---|
| Money at risk | ORD-00047, MCH-018 | `COD_NOT_REMITTED`, loss of VND 418,460, claim to the carrier, one approver | Tested: `test_assess_ac7_money_at_risk_cod_not_remitted_with_the_base_day_moved_by_the_holiday` (needs the data package). To come: T3 with the approval count, T18 | RTM-33 |
| Customer money | ORD-00373, MCH-011 | `DUPLICATE_CAPTURE`, excess of VND 922,807, refund and book correction, two approvers | Tested: `test_assess_ac7_customer_money_duplicate_capture_one_net_too_many` (needs the data package). To come: T3, T13, T18 | RTM-34 |
| No loss, no chase ("no action, wait") | ORD-02186, MCH-018 | `IN_TRANSIT`, delay, exposure 0, expected 2 December 2026, grace to 3 December 2026, nothing proposed | Tested: `test_assess_ac7_no_loss_no_chase_in_transit_expected_2_december_grace_to_3_december` (needs the data package). To come: T12 (C4), T18 | RTM-35, RTM-44 |
| Books wrong, money right | ORD-02095, MCH-030 | `STALE_FEE_SCHEDULE`, bookkeeping, exposure 0, book gap VND 6,712, book correction, two approvers | Tested: `test_assess_ac7_bookkeeping_stale_fee_schedule_with_a_book_gap_of_6712` (needs the data package). To come: T3, T18 | RTM-36 |
| Two identifiers disagree | ORD-01482 and ORD-01483, MCH-031 | One `ORDER_MAPPING_ERROR` finding, `CONFLICTING_EVIDENCE`, VND 1,918,000 provisional, a person decides, no customer contact before | Tested: `test_assess_ac7_the_pair_is_one_finding_spanning_both_orders_for_review` (needs the data package); `test_ac6_a_customer_addressed_proposal_without_a_determination_is_refused`. To come: T13, T18 | RTM-39 |

The `test_assess_ac7_*` tests are in `backend/tests/core/test_assess_data.py`, the `test_ac6_*` test in `backend/tests/workflow/test_ac_determinations.py`; tests T3, T12, T13 and T18 are those of architecture §9.

### Requirements the BRD sets as "won't in this round"

| BRD | Requirement | Case clause it answers | Where this matrix meets it |
|---|---|---|---|
| BR-43 | The bank's portfolio view of all consenting merchants, and a live re-run of an investigation | §3 (bank merchant-services staff as users) | Not in Part B; screen 10 keeps one consent-gated merchant page (RTM-30) |
| BR-44 | Live connections to banks, payment providers, marketplaces, carriers or accounting software | §6.1 ("integrations may be simulated") | RTM-02 |
| BR-45 | Lending on verified revenue | Appendix C ("a roadmap idea, not part of the MVP") | Not in Part B; the consent gate for it is RTM-30 |
| BR-46 | Grouping small claims into one claim per provider | The BRD cites §6.2 Recommend; the case does not ask for it (section 3, point 11) | RTM-14 (each small claim on its own line) |
| BR-47 | A mobile app | §6.1 ("A simple user interface is fine.") | RTM-01 |

### Count by state

| State | Rows of Part B (RTM-01 to RTM-62) |
|---|---|
| Built and tested | 1 (RTM-09) |
| Built in part | 42 |
| Planned | 19 (RTM-03 to RTM-05, RTM-14, RTM-18 to RTM-25, RTM-37, RTM-38, RTM-40, RTM-45, RTM-48, RTM-51, RTM-60) |
| Total | 62 |

## 2. Features F01 to F16

The team agreed the six groups and their codes (decision D-22, [`06-decisions.md`](../research/06-decisions.md)); the group descriptions are those of the solution diagram in the team product proposal, §5 (translated). D-22 says "The definitions of the individual features are still to be added", and the list was the first point for the team to settle at its meeting of 15 December ([`backlog-bon-tinh-huong.md`](../team/backlog-bon-tinh-huong.md) §6). Six codes (F06, F07, F08, F09, F12, F15) carry five names from the team product proposal; the other ten have none. None of the sixteen has an agreed definition.

| Code | Group (agreed) | Group description (agreed) | Name used in the team product proposal (not yet agreed) | Wording in the proposal (not a definition) |
|---|---|---|---|---|
| F01 | Data intake | Orders, payments, COD, statements, books | Not agreed yet | Not agreed yet |
| F02 | Data intake | Orders, payments, COD, statements, books | Not agreed yet | Not agreed yet |
| F03 | Data intake | Orders, payments, COD, statements, books | Not agreed yet | Not agreed yet |
| F04 | Forecast | How much is received, and on which day | Not agreed yet | Not agreed yet |
| F05 | Forecast | How much is received, and on which day | Not agreed yet | Not agreed yet |
| F06 | Matching | Matched, waiting or exception | The matching step (shared with F07) | The matching step uses each order's expected amount, expected date and the reasons behind them to place the order in matched, waiting or overdue |
| F07 | Matching | Matched, waiting or exception | The matching step (shared with F06) | The proposal names F06 and F07 together and says nothing that tells them apart |
| F08 | Cause investigation | Rules first, AI for the hard cases | The exception list | The proposal says only where its data comes from: it is read back from the stored records behind each conclusion |
| F09 | Cause investigation | Rules first, AI for the hard cases | The investigation step | The proposal says only where its data comes from: it is read back from the stored records behind each conclusion |
| F10 | Proposal and approval | AI drafts the pack; one or two people approve | Not agreed yet | Not agreed yet |
| F11 | Proposal and approval | AI drafts the pack; one or two people approve | Not agreed yet | Not agreed yet |
| F12 | Proposal and approval | AI drafts the pack; one or two people approve | The audit trail | The proposal says only where its data comes from: it is read back from the stored records behind each conclusion |
| F13 | Matching | Matched, waiting or exception | Not agreed yet | Not agreed yet |
| F14 | Channel analysis | Measures; channel recommendation | Not agreed yet | Not agreed yet |
| F15 | Channel analysis | Measures; channel recommendation | Channel recommendation | For each merchant, a recommendation per channel: keep, change provider, add or drop |
| F16 | Channel analysis | Measures; channel recommendation | Not agreed yet | Not agreed yet |

The wording comes from these sentences of the team product proposal, §5: F06 and F07, "Bước đối chiếu (F06, F07) dùng ba trường này để xếp đơn vào khớp, đang chờ hoặc quá hạn"; F08, F09 and F12, "Danh sách ngoại lệ (F08), bước điều tra (F09) và audit trail (F12) đều đọc lại từ đây"; F15, "Đề xuất kênh cho mỗi người bán: giữ, đổi nhà cung cấp, thêm hoặc bỏ (F15)". The BRD uses the same five names (BRD §3.2 steps 3, 5, 10 and 11; §4, BR-10 to BR-12, BR-19, BR-26).

## 3. Gaps and risks seen while tracing

### Case requirements with no BRD requirement, no feature or no planned evidence

1. **Every Part B row has planned evidence or a task, except RTM-24.** No task's acceptance criteria keep the VPBank block off order-level actions.
2. **The deliverables of section 8 and two items of section 9 have no BRD requirement** (RTM-40 to RTM-43, RTM-45 to RTM-48, RTM-52 to RTM-58, RTM-60, RTM-62). They are documents and trace to tasks. This is a choice for the business analyst: leave it, or add one line to BRD §4 or §6.1 stating that the eleven deliverables are in scope (BRD §6.1 already says so in prose).
3. **Deliverable 8 must "match the code"** and is "checked against the agent at the Hackathon", but no BRD requirement says so; only test T16 and task AI-08 carry it.
4. **Screen 2, Merchant home, has no task on the board.** Architecture §11.1 item 9 lists it with the Case, Actions and Watching screens, but FS-06 names only the Case, Actions ("Việc cần làm") and Watching screens, and FS-08 is the Analyze screen. FS-08's deliverable reads "Màn tổng quan cho từng merchant, theo từng kênh" ("an overview screen per merchant, by channel"), which could be read as screen 2 or as screen 7; the fullstack engineer should confirm whether FS-08 includes screen 2. Screen 2 serves RTM-03, RTM-06, RTM-07, RTM-18 and RTM-37 and the use case "see whether the money has arrived".
5. **Six codes (F06, F07, F08, F09, F12, F15) carry five names from the team product proposal; the other ten have none,** and no code has an agreed definition (section 2). The feature column of this matrix can therefore only name groups.

### Built code or contract that contradicts a later decision

6. **The API contract lacks decisions D-27, D-29, D-33, D-34 and D-38.** In `docs/api/openapi.json`: `ErrorCode` has no `ROLE_NOT_ALLOWED` (D-27); `DifferenceType` has no `NOT_ASSESSED` and `LabelCode` has no `CONFLICTING_EVIDENCE`, `NOT_YET_ASSESSED` or `CAUSE_PENDING` (D-29); `ExportPack` has no audit head (D-34); `POST …/orders/{orderId}/investigations` is still in it (D-38 says it leaves the contract when the routes are wired). The stub in `backend/src/mra/api/workflow.py` refuses a designated second approver who approves first with `403 NOT_AN_APPROVER`, and two tests assert that rule (`backend/tests/api/test_ac_errors.py`: `test_ac4_a_second_approver_cannot_give_the_first_approval`; `backend/tests/api/test_workflow_rules.py`: `test_a_second_approver_cannot_give_the_first_approval`); D-33 says that refusal "goes when the routes are wired". The rule engine already uses `NOT_ASSESSED` and these labels (`mra assess` prints `CONFLICTING_EVIDENCE: 16 orders` and `CAUSE_PENDING: 0 orders`), so the gap shows as soon as its findings are served by the API. All of these must change in FS-07.
7. **The API stub answers decided proposals differently from the store.** It accepts a rejection without a reason: architecture §8.2 says the route answers `422 VALIDATION_ERROR`, but `ApprovalRequest` in `backend/src/mra/api/schemas.py` makes the note optional and the stub does not check it, while the store refuses it (`test_ac3_reject_without_a_reason_is_refused`). And on a decided proposal the stub answers `ALREADY_DECIDED` to anyone, while the store answers `ALREADY_DECIDED` only when the same person repeats the same decision and `INVALID_STATE` to any other decision (`backend/src/mra/workflow/store.py`; tests `test_ac4_repeating_a_rejection_after_the_proposal_is_rejected_reports_already_decided`, `test_ac4_the_opposite_decision_after_the_proposal_is_decided_is_invalid_state`). Both are for FS-07.
8. **The two export packs differ.** The store's pack (`backend/src/mra/workflow/types.py`, `ExportPack`) carries the audit head and the approvals but no journal lines, no reference dates and no evidence record ids; the API's pack carries journal lines, reference dates and evidence record ids but no head and no approvals. A wired export needs both sets.
9. **Nothing computes the number of approvals.** The store keeps the number it is given and refuses only one that contradicts the rule it is given: `test_ac2_the_store_keeps_the_number_of_approvals_it_is_given` stores a proposal of VND 1,000,001 with one approval under the rule `SINGLE_APPROVAL`. Rule R-27 lives only in the planned action policy (FS-19), so until then the VND 1,000,000 threshold is enforced nowhere.

### Points in the BRD and the README

10. **Every BRD requirement traces to some section of the case.** Seven trace outside Part B: BR-34, BR-39, BR-41 and BR-42 to Part C; BR-38 and BR-45 to Appendix C; BR-43 to §3 (users). BR-37 traces to §9 and Part C. The "won't" requirements BR-43 to BR-47 are in their own table in section 1.
11. **BR-46 ("Won't in this round") cites §6.2 Recommend**, but the case does not ask for grouping small claims; the grouping is the team's own idea. The citation reads as if the case required something the MVP drops.
12. **BR-12 counts "the 22 codes"**, and the BRD glossary (Appendix A, "Root-cause catalogue") calls them "22 cause codes". The catalogue has 22 codes, but one of them is `NONE`, which is not a cause; the rule engine and its tests count 21 cause codes (`mra assess` prints `All 21 catalogue codes are implemented.`). The two documents should count the same way.
13. **The BRD does not say who may export.** BRD §2.5 gives the designated second approver "See proposals and approve", and BRD §3.2 step 9 names the reconciliation accountant as the one who exports. The workflow store lets the merchant owner, the merchant accountant and the designated second approver approve, reject and export (`backend/tests/workflow/test_ac_roles.py`, `DECIDERS` and `EXPORTERS`). These documents follow the store; BRD §2.5 and §3.2 should be updated.
14. **BRD rules R-15 and R-20 lag the code.** R-15 gives the transfer-matching window as "0 to 2 days ... or 0 to 3 days ... the value is to be settled"; the code uses 3 days (`backend/tests/core/test_ac_causes_bank_lines.py`: `test_the_default_window_is_three_days`). R-20 says "the rest of the order is still to be set"; `primary_precedence` in `core/params.py` lists all 21 codes.
15. **Two rules read a text or an identifier, each for its own reason.** Part C says rules keyed to description wording or identifiers earn no credit, and BRD rule B-20 and BR-34 state the rule with no exception.
    - A chargeback's bank-line text may choose among a structural shortlist when the structure alone gives no single candidate, and such a tie always goes to a person (architecture §3.4, decision AD-16). This is the team's own corroboration rule: the structure is the evidence, the text only confirms it.
    - A cash day's shortage is shown on the cash order with the largest customer payable, ties to the largest order id (architecture §3.6; `backend/src/mra/core/params.py`, `cash_reporting_convention`). This follows the reporting convention of the data package's `docs/reconciliation-rules.md`, and the order is labelled `REPORTING_CONVENTION`.

    The BRD should state both exceptions with their reasons, so a judge reads each as what it is.
16. **The README is behind the code.** Its section "Assess every order" still says "Five catalogue codes are implemented" and "Bank lines are not classified in this run", while `mra assess` prints `All 21 catalogue codes are implemented.` and classifies every bank line. It also does not say that the provider, marketplace, carrier and bank integrations are simulated, which BR-02 is verified by. The README is deliverable 10 (RTM-50).

### Risks that these rows show

17. **Sample figures under a real merchant id.** With the data package set, `GET …/overview` and the other merchant routes except the orders list and order detail answer the sample template under the signed-in merchant's id (`backend/src/mra/api/deps.py`, `_context`: `ENGINE_TEMPLATE.with_merchant(merchant_id)`; `backend/tests/api/test_ac_engine.py`: `test_ac7_the_other_merchant_routes_answer_for_the_signed_in_merchant`, needs the data package), while `GET /api/meta` says `ENGINE` (`test_ac7_meta_says_the_source_is_the_engine`, needs the data package). The web app's "Showing sample data." note follows `dataSource`, so it would not show: a Merchant home or Analyze screen built on these routes would show wrong figures without warning. The README says so ("The other merchant routes still answer from the sample for now"), but no screen would. To be closed by FS-07 (routes) and FS-16 (measures).
18. **A consent the route reports but does not store.** With the data package set, the merchant owner's `POST …/consents` answers `201` with `status: GRANTED`, yet `GET …/consents` still answers `NOT_ASKED` for both purposes and `GET /api/bank/merchants/{merchantId}/summary` still answers `403 CONSENT_REQUIRED`: the route answers from sample state and stores nothing (`record_consent` in `backend/src/mra/api/routes_governance.py`, "What the change would produce; nothing is stored"). Checked in-process for MCH-018 with the data package. A consent screen built on this route now would show "granted" when nothing is recorded, which breaks the consent protection of §6.4. To be closed by FS-07 (wire the route to the workflow store) before FS-10 builds screen 9 on it.
19. **Schedule.** Most rows that are "built in part" wait on the same six build tasks, due 16 to 20 December: FS-19, FS-06, FS-07, FS-10, AI-04 and AI-05. The four demonstration situations and the edge case each have their finding built and tested, but none has its action, approval or screen yet.

## 4. From problems to rows

Part C marks "Requirements traced from problems to what the MVP implements". The links from problems and questions to BRD requirements are those of BRD §4.1 and §4.2; the rows are this matrix's.

| Problem or question | BRD (BRD §4.1, §4.2) | Rows |
|---|---|---|
| P01 Data takes long to collect and compare | BR-01, BR-02, BR-10 | RTM-01, RTM-02, RTM-10, RTM-49 |
| P02 Hard to know what should have been received | BR-04, BR-09 | RTM-04, RTM-09 |
| P03 Money on its way confused with money overdue | BR-09, BR-11, BR-33 | RTM-09, RTM-11, RTM-35, RTM-44 |
| P04 Cause hard to establish | BR-12, BR-35, BR-36 | RTM-01, RTM-12, RTM-39, RTM-C4 |
| P05 Hard to know what to handle first | BR-06, BR-07, BR-18 | RTM-06, RTM-07, RTM-18 |
| P06 Preparing the action and evidence takes time | BR-14, BR-15, BR-17 | RTM-14, RTM-15, RTM-17 |
| P07 Approvals and follow-up hard to control | BR-16, BR-23 to BR-26 | RTM-13, RTM-16, RTM-26 to RTM-29 |
| P08 Hard to judge each channel | BR-03 to BR-05, BR-19 to BR-22 | RTM-03 to RTM-05, RTM-19 to RTM-25 |
| Q1 How much should the merchant receive for each order, and when? | BR-09 | RTM-09 |
| Q2 Which orders have a difference, and is it a delay, a loss, an excess or a bookkeeping issue? | BR-10, BR-11, BR-33 | RTM-10, RTM-11, RTM-35, RTM-44 |
| Q3 What caused it, who should fix it, and how much money is at stake? | BR-12, BR-13, BR-15, BR-35, BR-36 | RTM-12, RTM-13, RTM-15, RTM-39, RTM-C4 |
| Q4 What should be done, by whom, with what evidence and approval, and where is no action needed? | BR-14 to BR-18, BR-23 to BR-26, BR-33 | RTM-14 to RTM-18, RTM-26 to RTM-29, RTM-35, RTM-44 |
| Q5 Which collection channels serve the merchant best? | BR-03 to BR-05, BR-19 to BR-22 | RTM-03 to RTM-05, RTM-19 to RTM-25 |
