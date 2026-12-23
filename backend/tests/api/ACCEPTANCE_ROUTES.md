# The routes behind the rule engine, the action policy and the workflow store: acceptance criteria

The tests named `test_ac_routes_*.py` and `test_ac_not_available.py` in this folder check these criteria. The design is in [`docs/proposal/architecture.md`](../../../docs/proposal/architecture.md) (sections 2.1, 2.4, 3.5, 3.6, 5.1 to 5.4, 8.1 and 8.2), the decisions in [`docs/research/06-decisions.md`](../../../docs/research/06-decisions.md) (D-27 to D-39), the data in the [mini data set's README](../fixtures/mini/README.md) and the package's `04-demo-situations.md`. The numbers in the first column are the ids the test names carry (`test_ac22_...`); the older criteria of [`ACCEPTANCE.md`](ACCEPTANCE.md) keep their own ids.

Each test runs on one of four data sets, named in its name or fixture:

- **mini**: ENGINE mode over `backend/tests/fixtures/mini/`, with a database made for the test (`mini_app`, or `mini_app_shared` for a module that only reads). It needs no organisers' data and runs everywhere. Every figure is worked out by hand in the README or in a comment beside the assertion.
- **org**: ENGINE mode over the organisers' package (`engine_app`, or `org_app_factory` for a test that writes). The tests skip with a visible notice when the package is absent. Only ids, codes and counts are asserted; nothing personal is read or printed.
- **sample**: the app with no data package.
- **contract**: the generated OpenAPI document, compared with the contract as it stood before (`contract_baseline.py`).

An app on a data folder is always built with its own `db_path` (`route_support.build_app`); a convention test fails if one is not. The shared helpers are in `route_support.py`. Where an organisers' figure is "derived here", the test comment says how and it was checked against the package before being written down (81 demo users: 40 merchants x 2 + 1; the merchant-level counts of the mini data set).

Not tested here, with the reason:

- The smoke run in engine mode (**127**), `npm run lint`, `npm test`, `npm run check`, the README text and the diff-shaped checks of the front end (**124**, **125**, **126**, **128** to **133**) are commands, not tests of this folder.

| Id | Criterion, in product words | Data | Tests |
|---|---|---|---|
| 1 | `ROLE_NOT_ALLOWED` is a code of the contract and the four write routes of a user kind (consent, determination, approval, export) document a 403 | contract | `test_ac_routes_contract.py` (`test_ac1_*`) |
| 2 | `NOT_AN_APPROVER` is in no enum, schema or response, and is not a code of the API | contract | `test_ac_routes_contract.py` (`test_ac2_*`) |
| 3 | `DifferenceType` gains `NOT_ASSESSED`; `LabelCode` gains `CONFLICTING_EVIDENCE`, `NOT_YET_ASSESSED`, `CAUSE_PENDING` | contract | `test_ac_routes_contract.py` (`test_ac3_*`) |
| 4 | The investigation start is not in the contract (25 operations on 22 paths) and its path answers 404 in both modes, storing nothing | contract, sample, mini | `test_ac_routes_contract.py` (`test_ac4_*`), `test_ac_openapi.py`, `test_imports.py`, `test_ac_errors.py` (unknown route) |
| 5 | The export pack keeps its fields and gains seven required ones; `ComponentDetail` has its six fields | contract | `test_ac_routes_contract.py` (`test_ac5_*`) |
| 6 | Against the contract before, only `NOT_AN_APPROVER`, `INVESTIGATION_IN_PROGRESS`, the investigation start and its request schema are removed; no field is dropped, and one field changes type: `BankMerchantSummary.recommendation`, from `Recommendation` to `Recommendation\|null` (`CHANGED_FIELD_TYPES`) | contract | `test_ac_routes_contract.py` (`test_ac6_*`) |
| 7 | No path outside the documented ones; the portfolio and questions routes answer 404 | contract, sample | `test_ac_routes_contract.py` (`test_ac7_*`) |
| 8 | In engine mode no answer carries the sample module's ids or content | mini, org | `test_ac_routes_meta.py` (`test_ac8_*`), `test_ac_not_available.py` (`test_ac8_*`) |
| 9 | The recommendation answers the engine's rules-only result and regenerate answers 501 `NOT_AVAILABLE_YET` to a valid request of the merchant's owner; the measures (both groupings) answer the merchant's figures | mini | `test_ac_not_available.py` (`test_ac145_*`), `test_ac_routes_measures.py` (its `test_acN_` numbers are the criteria AC-1 to AC-22 of the table in `backend/tests/core/ACCEPTANCE_MEASURES.md`, not this file's ids) |
| 10 | While nothing is stored the investigation read answers 404 for every id and writes no file; no order names an investigation | mini | `test_ac_not_available.py` (`test_ac10_*`), `test_ac_routes_orders.py` (`test_ac50_*`) |
| 11 | `/api/meta` says which parts are real (engine) or sample (sample mode) and whether writes are stored, and agrees with the routes | sample, mini, org | `test_ac_routes_meta.py` (`test_ac11_*`, with `REAL_IN_ENGINE` holding overview, measures, bank summary, recommendation and investigations), `test_ac_routes.py` (`test_ac2_meta`), `test_ac_engine.py` |
| 12 | In engine mode `/api/meta` carries the run id `mra assess` prints, the rules version, the SHA-256 of the manifest, the cut-off and the empty model fields | mini, org | `test_ac_routes_meta.py` (`test_ac12_*`) |
| 13 | The overview answers every user of a merchant with that merchant's own figures | mini | `test_ac_not_available.py` (`test_ac13_*`) |
| 14 | The catalogue is the package's 22 rows, field for field; every cause served is in it, or `CAUSE_PENDING`, or a merchant-level kind; sample mode keeps its 10 | mini, org, sample | `test_ac_routes_reference.py` (`test_ac14_*`) |
| 15 | The rules list holds every parameter, the two new ones with kind and source, in both modes | sample, mini | `test_ac_routes_reference.py` (`test_ac15_*`) |
| 16 | Demo users carry no trade name and no other value of the merchants table, in every mode | sample, mini, org | `test_ac_routes_users.py` (`test_ac16_*`) |
| 17 | A user's name is the label of its kind (`Owner`, `Accountant`, `Second approver`), a space and the merchant code; the bank user is `Bank staff`; the session carries the same name; the audit events carry it | sample, mini, org | `test_ac_routes_users.py` (`test_ac17_*`), `test_ac_routes_governance.py` (the trail test) |
| 18 | Users per data set: 7 on mini, 81 on org (derived and checked), one owner and one accountant or second approver per merchant | mini, org | `test_ac_routes_users.py` (`test_ac18_*`) |
| 19 | User ids are built from kind and merchant, are unique, and the same after a restart | mini | `test_ac_routes_users.py` (`test_ac19_*`) |
| 20 | Sign-in, session and sign-out answer as before | sample, mini | `test_ac_session.py`, `test_ac_routes_users.py` (`test_ac20_*`) |
| 21 | After sign-in a merchant user sees its own merchant with the package's trade name, business type and channels | mini, org | `test_ac_routes_users.py` (`test_ac21_*`) |
| 149 | Two users of one merchant who share a role get its label, the merchant code and `(<user id>)`; a role not shared in that merchant keeps the plain name; all names differ | none has such a pair; the naming function is called with a list the test builds | `test_ac_routes_users.py` (`test_ac149_*`) |
| 22 | Every order answers the run's assessment (cause, difference, exposure, labels, exception flag); equal to the rows `mra assess --out` writes; org totals 220 / 181 / 30 / 156 / 1,813 and 367 exceptions; mini order by order | mini, org | `test_ac_routes_orders.py` (`test_ac22_*`) |
| 23 | The forecast fields of the list and the detail (net, payout date, grace end, inside-window flag, blank reason, the derivation, the fees) answer as the forecast gives them; on org exactly 82 orders have no net and no date, each with a blank reason | mini, org | `test_ac_engine.py` (`test_ac7_every_listed_order_equals_the_engine_forecast`, `test_ac7_the_known_orders`, `test_ac7_the_detail_carries_the_engines_derivation`, `test_ac7_blank_orders_carry_a_reason_in_every_merchant`), `test_ac_forecast_derivation.py`, `test_ac_routes_orders.py` (`test_ac22_*`, mini) |
| 24 | The orders filters select on served values; org merchant 59 / 8 / 6 / 45; a value outside an enum is 422 | mini, org | `test_ac_routes_orders.py` (`test_ac24_*`) |
| 25 | An order no row of the entitlement table covers is `NOT_ASSESSED`, labelled, with no exposure, no cause and no money position, and in no finding | mini (a changed copy) | `test_ac_routes_orders.py` (`test_ac25_*`) |
| 26 | Money at stake with no catalogue cause is `CAUSE_PENDING` and an exception | mini | `test_ac_routes_orders.py` (`test_ac26_*`) |
| 27 | Money inside its window is a delay with exposure 0, never a loss (org: 220 orders, none an exception) | mini, org | `test_ac_routes_orders.py` (`test_ac27_*`) |
| 28 | The money position of an order (entitlement, basis, received, exposure, labels) for the demonstration orders | mini, org | `test_ac_routes_orders.py` (`test_ac28_*`) |
| 29 | The findings of an order, the primary first; book gaps; the single entry of a cause-pending order | mini, org | `test_ac_routes_orders.py` (`test_ac29_*`) |
| 30 | The order's evidence lists each cited record once with its mapped kind and no personal field | mini, org | `test_ac_routes_orders.py` (`test_ac30_*`) |
| 31 | The two orders of a mis-linked payment name each other and share one finding | mini, org | `test_ac_routes_orders.py` (`test_ac31_*`) |
| 33 | An assumed card rail is labelled on the order and its money position (org: four orders) | mini, org | `test_ac_routes_orders.py` (`test_ac33_*`) |
| 34 | One entry per order finding, cause-pending order and merchant-level record; matched orders have none; a pair is one entry on its deciding order | mini | `test_ac_routes_findings.py` (`test_ac34_*`) |
| 35 | `state=WATCHING` answers exactly the waits, with exposure 0, no proposal and the wait's figures (org merchant: 6) | mini, org | `test_ac_routes_findings.py` (`test_ac35_*`) |
| 36 | A wait carries the amount still due and the date to look again, or the reason there is none | mini, org | `test_ac_routes_findings.py` (`test_ac36_*`) |
| 37 | Merchant-level records, by kind, with their count and sum (mini: 1 / 7 / 3 / 1 / 3 and -50,000 / 435,000 / -33,000 / 5,000,000 / -427,000) | mini | `test_ac_routes_findings.py` (`test_ac37_*`) |
| 38 | The findings filters, paging and sort keys; a value outside its range is 422 | mini | `test_ac_routes_findings.py` (`test_ac38_*`) |
| 39 | The default order is the BRD's queue order: customer money first, the larger amount first; waits last; descending is the reverse | mini, org | `test_ac_routes_findings.py` (`test_ac39_*`) |
| 40 | With nothing stored no finding is proposed or closed; plans sent to a person await an answer; the rest are open | mini | `test_ac_routes_findings.py` (`test_ac40_*`) |
| 41 | A pair awaits a determination and nothing is stored for it (org: 8 pairs) | mini, org | `test_ac_routes_findings.py` (`test_ac41_*`) |
| 48 | A read leaves every row of the database unchanged | mini, sample | `test_ac_routes_seam.py` (`test_ac48_*`) |
| 49 | Starting the server writes nothing and creates no file or folder; sample mode opens no database | mini, sample | `test_ac_routes_seam.py` (`test_ac49_*`) |
| 50 | Before anything is stored no order names a proposal | mini | `test_ac_routes_orders.py` (`test_ac50_*`) |
| 81 | With nothing recorded every purpose is `NOT_ASKED` | mini, org | `test_ac_routes_governance.py` (`test_ac81_*`) |
| 82 | The owner's grant is stored: next read, after a restart, one event | mini, org | `test_ac_routes_governance.py` (`test_ac82_*`) |
| 83 | A withdrawal and a grant after it | mini | `test_ac_routes_governance.py` (`test_ac83_*`) |
| 84 | An accountant or a second approver granting or withdrawing is refused with `ROLE_NOT_ALLOWED` and one `ACCESS_DENIED` event | mini | `test_ac_routes_governance.py` (`test_ac84_*`) |
| 85 | A bad purpose, decision or text version is 422 before the store, with the field and message named; nothing changes | mini | `test_ac_routes_governance.py` (`test_ac85_*`), `test_ac_not_available.py` (sample half) |
| 86 | The two purposes are independent; the pre-check alone does not open the bank summary | mini | `test_ac_routes_governance.py` (`test_ac86_*`) |
| 87 | The merchant list's `sharedWithBank` and the bank's list follow the latest advisory record | mini, org | `test_ac_routes_governance.py` (`test_ac87_*`) |
| 88 | The bank summary is refused with `CONSENT_REQUIRED` until the grant and again after the withdrawal | mini, org | `test_ac_routes_governance.py` (`test_ac88_*`) |
| 89 | The bank summary of an unknown merchant is 404; a merchant user is refused | mini | `test_ac_routes_governance.py` (`test_ac89_*`) |
| 90 | After the grant the bank summary answers the merchant's totals and the same recommendation as the GET without its merchant-level verdicts (`merchantVerdicts` is empty), and writes nothing | mini, org | `test_ac_not_available.py` (`test_ac148_*`), `test_ac_routes_governance.py` (`test_ac88_org_*`) |
| 91 | A merchant's list is its own trail: its events in order, numbered from 1, each entry's `previousHash` the `hash` of the one before it (none for the first), the same whatever other merchants wrote in between; no number or hash of the database's own chain is shown; empty on an empty database | mini, org, sample | `test_ac_routes_governance.py` (`test_ac91_*`), `test_ac_merchant_trail.py` |
| 93 | A refused request leaves no event (except the one `ACCESS_DENIED` of a refused user kind) | mini | `test_ac_routes_governance.py` (`test_ac93_*`) |
| 94 | The trail's filters and paging work on stored events | mini | `test_ac_routes_governance.py` (`test_ac94_*`) |
| 96 | The contract has no PUT or PATCH and its only DELETE is the session | contract | `test_ac_routes_contract.py` (`test_ac96_*`) |
| 97 | A user of one merchant gets 403 on every route under another, read or write, and nothing changes | mini | `test_ac_routes_seam.py` (`test_ac97_*`), `test_ac_errors.py` |
| 98 | Another merchant's order through the own path is 404 | mini | `test_ac_routes_orders.py` (`test_ac98_*`) |
| 99 | The trail of one merchant filtered on another's subject is empty | mini | `test_ac_routes_governance.py` (`test_ac99_*`) |
| 101 | The lists of one merchant hold nothing stored under another; one merchant's consent does not open another's summary | mini | `test_ac_routes_governance.py`, `test_ac_routes_findings.py` (`test_ac101_*`) |
| 102 | A 401 or a 403 `FORBIDDEN_MERCHANT` writes no event | mini | `test_ac_routes_governance.py` (`test_ac102_*`) |
| 103 | Bank staff on a write route get 403 `FORBIDDEN_MERCHANT`, never 501 | sample, mini | `test_ac_not_available.py` |
| 104 | Bank staff on a merchant's read routes get 403 | mini, sample | `test_ac_routes_orders.py` (`test_ac104_*`), `test_ac_errors.py` |
| 106 | No request or response model has a field for a buyer or payer name, phone, e-mail, address, account number, memo or free text of the data package, the new fields included; the one note shown is the reason typed with an approval decision | contract | `test_ac_personal_data.py` (`test_ac10_no_model_has_a_personal_field`, `test_ac10_response_models_do_not_echo_a_submitted_note`) |
| 107 | No answer of any merchant route, before and after the command and the writes of a walk (consent, determination, approvals, export), holds a value of a personal or free-text column of the package (values of 8 or more characters that are not one plain word) | mini | `test_ac_personal_data_package.py` (`test_ac107_*`) |
| 120 | Sample mode keeps every read | sample | `test_ac_routes.py`, `test_ac_routes_meta.py` (`test_ac191_*`) |
| 121 | The sample's five write routes answer 501 to a valid request and the next read is as before | sample | `test_ac_not_available.py` (`test_ac121_*`), `test_ac_routes.py`, `test_ac_errors.py` |
| 122 | The decisions hold in sample mode too: no `NOT_AN_APPROVER`, no investigation start, demo names without a trade name, a reason-less rejection 422 | sample | `test_ac_routes_users.py`, `test_ac_errors.py`, `test_ac_routes_contract.py` |
| 141 | Each enum gains exactly the values named (tie `NONE`, five evidence kinds, two error codes, the difference, the labels and the agreement) and nine new enums (two of the workflow, two of the investigation store, five of the channel recommendation) | contract | `test_ac_routes_contract.py` (`test_ac141_*`) |
| 142 | The new fields with a default are exactly the 41 listed (seven of the investigation store, 27 of the channel recommendation, seven of the workflow), each with its type | contract | `test_ac_routes_contract.py` (`test_ac142_*`) |
| 143 | `NOT_AVAILABLE_YET` (501) is documented on exactly five operations (regenerate, consent, determination, approval, export); the recommendation read documents none | contract | `test_ac_routes_contract.py` (`test_ac143_*`) |
| 144 | `Meta.availability` has twelve required properties | contract | `test_ac_routes_contract.py` (`test_ac144_*`) |
| 145 | On the engine's merchant reads that are not stored (overview, measures, recommendation, regenerate): 401, then 403 for another merchant's user and for bank staff (with or without consent), then 422 for a bad `groupBy`, then the figures (overview, measures, recommendation) or 501 (regenerate only), with nothing written. The investigation read is not on this list: it answers 404 for every id while nothing is stored (row 10) | mini | `test_ac_not_available.py` (`test_ac145_*`, `test_ac10_*`) |
| 146 | The same order on regenerate, in both modes | sample, mini | `test_ac_not_available.py` (`test_ac146_*`, `test_ac145_*`) |
| 147 | The same order on the sample's four other write routes, with every kind of body the request models refuse | sample | `test_ac_not_available.py` (`test_ac147_*`) |
| 148 | The bank summary's order: 401, 403 for a merchant user, 404 for an unknown merchant, 403 `CONSENT_REQUIRED`, then the summary | mini | `test_ac_not_available.py` (`test_ac148_*`) |
| 150 | A finding's priority follows its queue level (levels 1 and 2 high, 3 to 5 medium, 6 and 7 low) | mini, org | `test_ac_routes_findings.py` (`test_ac150_*`) |
| 151 | `GET …/recommendation` answers 200 for a merchant the user may see, in engine mode and in sample mode, and its documented responses hold no 501 | mini, sample, contract | `test_ac_routes_recommendation.py` (`test_ac151_*`, `test_ac31_the_operations_are_as_before_and_the_get_documents_no_501`) |
| 153 | A finding the action does not cover is named under `uncovered` and sends the order to a person | mini | `test_ac_routes_findings.py` (`test_ac153_*`) |
| 154 | A file that is not a workflow database, an altered event or a dropped trigger stops the start, with the fixed message, and the file is not written | mini | `test_ac_routes_seam.py` (`test_ac154_*`) |
| 155 | The first request that opens the store creates the folder (0700) and the file (0600) empty | mini | `test_ac_routes_seam.py` (`test_ac155_*`) |
| 156 | Every `create_app` on a data folder in these tests passes its own `db_path` | repo | `test_ac_routes_seam.py` (`test_ac156_*`) |
| 176 | Every store call in `mra.api` passes the context's merchant, except the bank's loop in `deps.py` | repo | `test_ac_routes_seam.py` (`test_ac176_*`) |
| 181 | A wait ranks at the lowest priority on both data sets | mini, org | `test_ac_routes_findings.py` (`test_ac181_*`) |
| 183 | A pair is decided on the order that carries its exposure (org: all 8) | org | `test_ac_routes_findings.py` (`test_ac183_*`) |
| 191 | In sample mode the "needs a person" flag is true exactly on the finding that awaits a determination; no finding has a wait figure | sample | `test_ac_routes_meta.py` (`test_ac191_*`) |

The front end's checks of the same decisions are in `frontend/src/acceptance/apiDictionary.test.ts` (the two new error texts and three new label texts as approved, the two removed codes gone, the client's list of codes) and `frontend/src/api/fixtures/fixtures.test.ts` (the sample's `availability`).

## Existing tests changed because a decision changed the answer

| Test | What changed |
|---|---|
| `test_workflow_rules.py` | Removed: it tested the sample stub's approval and investigation rules, which the store replaces; the store's own suite covers the rules |
| `test_ac_errors.py` | The first-approval test and the investigation start tests are gone; the sample's write tests now expect 501 and no change; a reason-less rejection keeps its 422 |
| `test_ac_routes.py` | The sample's write routes expect 501 and no change; the investigation start test is gone; the meta test checks `availability` |
| `test_ac_openapi.py`, `test_imports.py` | The path list and count lose the investigation start (22 paths) |
| `test_ac_engine.py` | Meta carries the run, the rules and the data; the orders carry the assessment; the overview answers the merchant's figures and the recommendation its rules-only result; the consent check reads an empty store; the invalid-folder test passes a database path |
| `support.py` | `sample_responses` no longer posts to regenerate or export |
