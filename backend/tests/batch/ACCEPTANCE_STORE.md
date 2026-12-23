# Running and storing a set of cases: acceptance criteria

The tests `test_case_reuse.py`, `test_run*.py` and `test_agent_run_command.py` in this folder check these criteria; the numbers continue those of [`ACCEPTANCE.md`](ACCEPTANCE.md). The design is in [`docs/proposal/architecture.md`](../../../docs/proposal/architecture.md) (sections 2.1, 2.3, 4.5, 4.6 and 4.8).

`mra.batch.run.run_batch` runs `run_case` over one order or a merchant's exceptions and stores each case through the workflow store as it finishes. An investigation already stored under the same id (source, tier, model, effort, prompt version, input hash and order) that is live, completed and was shown unchanged by the checker is not asked again: it is checked again against today's decision. A failed or rejected run is never reused; a later run of the same id is a new attempt. `mra agent run` is the command. The model is a fake client that answers per order, or a stand-in `anthropic` module with a fake SDK for the command; the tools are the real ones over the mini data set (`backend/tests/fixtures/mini/`); every database is a file under a temporary folder. No test reads a key or opens a socket: the fixture of this folder refuses both.

## The case runner

- **AC-103 A reused run.** `run_case(..., reuse=f)`, where `f` gives a stored investigation for a key, sends no request for that run: it is kept with `reused` true and no times, its check and agreement are those `check_live_run` gives against the decision passed now, and a stored result that passed against one decision and fails the action rule against another is rejected and sent to the upper tier for `CHECK_REJECTED`.
- **AC-104 Every key a hit.** With `reuse` giving a hit for both keys of a case that escalates, no request is sent and the case is what it was. With `reuse` left out, every run is new and `reused` is false.
- **AC-105 Times.** Every new run, live and rules-only, has `started_at` and `completed_at`, both values of the injected `now`, the first not after the second; a reused run has none.
- **AC-106 The cost in micro-cents.** `cost_microcents(usage, model)` is an `int`; divided by 10^8 it equals `cost_usd(usage, model)` for the usages of both smoke runs and for a zero usage; a model with no price raises `ValueError`.

## The batch

- **AC-107 The selection.** `select_orders(run, order)` returns that order; an order that is not in the run raises `ValueError` and no request is sent; with no order it returns exactly the orders whose assessment is an exception, sorted by id.
- **AC-108 A case stored.** After `run_batch` over a merchant's exceptions each selected order has a `latest_case` for the run id whose shown, agreement and escalation equal those of `run_case` for the same answers, whose decision kind is the type of the decision, and whose runs are in the order routine, upper, rules-only. A routine answer that does not fit the result schema, followed by a good upper answer, is stored with the escalation `BAD_SCHEMA`: the routine run FAILED, the upper run COMPLETED, shown LIVE.
- **AC-109 No rejected text stored.** An answer the checker rejects and an answer whose text the checker replaces, each carrying a sentinel phrase, leave the phrase in no byte of the database files and in no audit payload; the stored run has no result and no facts, and its case run is not servable.
- **AC-110 No error message kept.** An answer that fails validation because a field holds a sentinel value leaves the sentinel in no database file, no audit payload, no log record of any level and neither output stream.
- **AC-111 The steps.** Stored steps have exactly the keys of the design; a sentinel in a tool input and one in an assistant text block are in no stored byte; each step's record ids are ids the run's registry holds; a tool call naming no defined tool is stored as `UNKNOWN`.
- **AC-112 Run again.** A second run over the same orders and run id, with a client that fails on any request, sends none, reports every case unchanged and adds no row and no event.
- **AC-113 Failed and rejected runs are asked again.** A case whose stored run failed and one whose stored run was rejected are asked again on the next run and the new run is attempt 2. A case escalated for `BAD_SCHEMA` asks its failed routine tier again and reuses the stored upper run (same id, tier, model, status, result, check and agreement; no request to the upper model).
- **AC-114 Force.** With `force` every live tier is asked even when every key is stored, each new run is a new attempt, and the rules-only run adds no attempt when its content is unchanged.
- **AC-115 Another run id.** A second run with the same answers and another run id sends no request and stores a new case per order, whose live runs are reused attempts.
- **AC-116 The budget.** A case that may call starts only while the spent cost, the reserve of every case in flight and its own reserve stay within the budget; the report's `stopped` is `BUDGET`, `not_started` counts the rest and the cost is within the budget; a case that costs more than the reserve is counted in `over_reserve` and no case starts after it.
- **AC-117 Budget zero.** With a budget of zero and both keys of every selected case stored, every case runs from the store, nothing is asked and nothing is stopped.
- **AC-118 The limit.** With five orders and a limit of two, two cases that needed the model run and `stopped` is `LIMIT`; the next run with the same limit reuses those two without counting them and runs the next two; a third runs the last.
- **AC-119 Failures in a row.** With a stop after three failed cases, a pool of one and a client that fails every request with a rate-limit error, three cases are stored (failed live run, rules-only shown), `stopped` is `FAILURES` and no fourth case is asked. A case counts as failed by its last live run: a routine `BAD_SCHEMA` followed by a good upper run does not count, and one followed by an upper run that fails for the service does.
- **AC-120 The pool.** With a pool of four no more than four cases' requests overlap and four do; every request of the first case ends before any other case's first request; every store write is on the thread that called `run_batch`.
- **AC-121 Only what it may.** Every audit event a run writes has the actor kind `AGENT` and the merchant; the proposals, approvals, determinations and consents are unchanged by a run that holds disagreeing and partly agreeing cases. No file of `mra/batch/` names a function that records a determination, creates a proposal, exports, appends an event, supersedes or records consent, and the only store methods it calls are those of the investigations: `record_case`, `reusable_investigations` and, for the rules-only cases stored without a model (`mra agent rules-only`), `latest_case`.
- **AC-122 The report's cost.** The cost of the report is the sum of the cost of the new live runs, failed ones included and reused ones counted as nothing, and its token counts sum the new live runs only.

## The command

- **AC-123 A model is needed.** `mra agent run` with no key, an empty key or a blank key prints one line naming the variable and exits 4; without the extra it prints the client's message and exits 4; with a variable that redirects or logs the client set in the environment or only in the `.env` file it prints one line naming the variable only and exits 4. No client is built, the database file is not created and the key is in no output.
- **AC-124 The options.** Without `--data` the command exits 2 even when `MRA_DATA_DIR` is set; an unknown merchant or an order that is not in the merchant's run exits 2 with one line; `--limit 0`, `--pool 0` and a pool above the largest allowed exit 2; no request is sent and the database file is not created.
- **AC-125 One order.** A run over one order prints one `case` line and then the summary lines in the order of the design, exits 0 and leaves the case in the database file; with no `--db` the file named by `MRA_DB_PATH` is used.
- **AC-126 The exceptions.** A run over a merchant's exceptions with a pool of one stores one case per exception and its counts equal the stored rows; the same command again sends no request, marks every case line `unchanged` and exits 0.
- **AC-127 The exit codes.** Exit 5 when every request fails with a rate-limit error, exit 5 when the budget is below one reserve (no case starts, `stopped: BUDGET`), exit 1 on a database whose audit chain is broken, exit 2 on a file that is not a workflow database; in the last two no request is sent.
- **AC-128 What is printed.** A sentinel phrase in an accepted answer, in a rejected answer and in a tool input is absent from both output streams, and no line holds the key.

## An order the rules refuse

- **AC-129 A refused case is left out.** When deciding one order of a run raises the core's `PolicyError`, in the worker or on the calling thread, `run_batch` stores no case, no investigation row and no event for it, asks the model nothing about it, lists it in `BatchReport.refused` (in completion order, empty when none), and runs and stores every other order, with a pool of one and with a pool of four.
- **AC-130 A refused case counts nowhere.** It is not counted toward the limit, the budget, the cost or the failures in a row: with a limit of two the two other cases still run, with a stop after one failed case nothing stops, and the cost and tokens are those of the other cases alone.
- **AC-131 Refused while planning the reuse.** A refused order whose routine run is already stored is refused when the plan decides it: no crash, no request, nothing added, the stored case unchanged and the other orders run.
- **AC-132 The command.** `mra agent run` prints `case <order>: refused by the rules` for it, a summary line `refused: <n>` right after `selected: <n>` (`0` when none), stores the other cases, exits 2 after finishing the rest, and the message of the exception is in no output stream and no log record.

## Checking a stored run again

- **AC-133 The owner the checker replaced.** For an answer whose owner the checker replaces, the live run is stored with the check `PASS_WITH_WARNINGS` and `owner_replaced_with` set, the stored result holds the corrected owner, and the `investigations` row has `answered_owner` equal to the owner code the model wrote. A run whose owner was not replaced, and a run that is not servable, store `answered_owner` NULL.
- **AC-134 Run again after a replacement.** A second and a third run over the same orders and run id, with a client that forbids any request, report the case unchanged and add no row and no event; `get_investigation` still reports `PASS_WITH_WARNINGS`, rule C7 fired and the replaced owner, the served result still shows the corrected owner, and a run under another run id re-checks the stored run to the same disposition, outcomes and replaced owner.

## A refused order with a pool

- **AC-135 The slot and the reserve come back.** With a pool of one and with a pool of four, an order the rules refuse while other cases are in flight uses no limit slot and no reserve: of `[good, refused, good, good]` with a limit of two, the two first good cases are stored, `stopped` is `LIMIT` and one case is not started; with a budget that fits exactly two reserves the same two are stored, `stopped` is `BUDGET` and one case is not started.

## A stored run today's rules cannot read

- **AC-136 Asked again, not fatal.** A stored reusable run whose result today's schema refuses, whose facts name an unknown value type, or whose facts contradict each other does not stop `run_batch`: the order is asked again and the new run is appended as the next attempt; the stored text is in no log record and no output stream; exactly one warning is logged for it, with the merchant, the investigation id and the class name of the refusal; a stored run that is still readable stays reused and logs nothing.
- **AC-142 A malformed fact.** A stored reusable run whose `facts` entry lacks a key, or holds a value of the wrong type, and one that names a replaced owner while its `proposed_action` is not an object (a list, a string), is treated like AC-136: `run_batch` does not raise, the order is asked again, the new run is attempt 2, and one warning names the merchant, the investigation id and the class name (`KeyError`, `TypeError`) only.

## Every request is recorded

- **AC-137 A new attempt per request.** Two runs with a client that fails every request with a rate-limit error store, for each order, attempt 2 of the live key with its `INVESTIGATION_COMPLETED` event and a new case (not unchanged); a third run is attempt 3. The rules-only run adds no attempt when its content is unchanged.

## An error on the calling thread

- **AC-138 The callback raises.** When `on_case` raises, no case starts after it, every case that was running is stored (every asked order has a case row and its live investigation rows), and the first error is raised from `run_batch`.
- **AC-139 A store write fails.** When `record_case` raises once, the other finished cases are stored, the error is raised from `run_batch`, and exactly one log record at warning level or above names the merchant, the order and the class name of the error, and nothing else of it.
- **AC-140 An error while planning.** When deciding the key of a later case raises an error that is not the rules' refusal, on the calling thread, no case starts after it, every asked order has a case row, and that error is raised from `run_batch`.
- **AC-141 An interrupt.** When `on_case` raises `KeyboardInterrupt` with a pool of four, every asked order has a case row and its live investigation rows, and the `KeyboardInterrupt` is raised from `run_batch`.
- **AC-143 An interrupt inside a store write.** When `record_case` is interrupted by `KeyboardInterrupt` after its first write, with a pool of four, exactly one warning names the merchant, that order and `KeyboardInterrupt` (no message, no traceback), no row of the interrupted case is left, every other asked order is stored, and the `KeyboardInterrupt` is raised from `run_batch`.
