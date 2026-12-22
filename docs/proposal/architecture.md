# Architecture: AI Merchant Revenue Assurance Agent (MVP)

This document describes REVIA (Revenue Intelligence Assistant) as built, 22 December 2026, with the figures frozen on 18 December 2026; the design of 15 December is kept where marked. The customer and the user are those of BRD section 1.2; they replace the ones in the team's first product proposal ([`revia-de-xuat-nhom.md`](revia-de-xuat-nhom.md)).

This is the full design that section 11 of the [solution proposal](proposal.md) summarises. The product decisions (the focus, the role of the AI, the protections, the demonstration situations) are made in the proposal. This document says how the product is put together.

Beside this document:

- [`agent-contracts.md`](agent-contracts.md): the exact tool schemas, the agent's output schema, the request parameters and the prompt outline.
- The repository's rules file (`CLAUDE.md`) and CI workflow (`.github/workflows/ci.yml`) are in the repository.

## 0. Decision in one paragraph, and what this design rests on

A Python core computes, with integer arithmetic and no model, what every order was entitled to and when (Appendix A), ties payments, payouts, bank lines and book entries together, keeps every finding on an order with one primary cause, and sizes the money gap at order level. A Claude agent then investigates each exception blind to the core's verdict, through six read-only tools bound to one merchant, and returns hypotheses, cited evidence and a drafted action in Vietnamese and English. The agent never types a number: every figure in its text is a reference to a record field, and a deterministic checker resolves the references, compares the agent's cause with the core's, and rejects anything outside the action policy. The agreement between the two readings is computed, stored and shown; it decides only whether a case is run once more on the upper tier and whether the agent's answer is shown. Proposals do not depend on it: they are made from the rules' plan, with the rules' draft, whatever the agent answered, and only a finding that the rules send to a person (conflicting evidence, or a finding the action leaves out) waits for that person's determination. Actions are proposals only, approved by one or two named people, recorded in an append-only audit trail. A FastAPI service exposes this to a bilingual React front end. The agent command refuses to start without an API key; a case with no live answer that can be shown carries a checked rules-only draft, labelled as such, and the proposals, approvals and export work the same without a model.

**Sources, in the order they win:** the organisers' clarifications (applied so far: at most 12 slides, 20 December 2026; BRD body at most 20 pages), the case, the data package, then the project's own published documents: the [solution proposal](proposal.md) for product decisions, and the research notes for the evidence behind them. Two research notes shape this design most:

| Research note | What it settles here |
|---|---|
| The [dataset study](../research/08-dataset-study.md), with its scripts in [`research/dataset-study/scripts/`](../../research/dataset-study/scripts/) | The dataset study was re-derived independently and agreed on all 2,400 orders (1,813 clean, 220 in transit, 367 exceptions), so the rule structure is safe to build on. (1) A mis-linked payment is an evidence conflict with a provisional exposure, not a zero (section 3.5). (2) Bank lines are classified by structured fields, never by description text (section 3.4). (3) An order can carry several findings with one primary, and money is sized at order level (section 3.6). (4) No positional reads of payments; gross receivable from the order's own fields; medians at their true value; assumed-rail exposure labelled wherever shown; the worked examples reproduce on the 20 that can be tested |
| The [market research](../research/09-market-research.md), with its [source list](../research/09-market-research-sources.csv) | (1) The target customer: household businesses and micro enterprises that sell on several channels and have no finance team; the primary user is whoever keeps the books (BRD section 1.2). The merchant screens therefore state the finding in plain words, with its accounting entries beside it for the person who books it (section 8.3). (2) VPBank's published fee schedule (Q8 of that note): VPBank terms live in a reference table where each row has a source, a date and a status of `PUBLISHED` or `ASSUMPTION` (section 7.3). (3) The payment-complaint clock, and a refund target of our own for cancelled orders, appear as labelled reference dates, not as engine rules (section 5.5) |

The demonstration situations are set in the proposal: the fourth is ORD-02095, and the mis-linked pair ORD-01482 / ORD-01483 is the headline edge case (section 8.4).

Counts quoted in this document are the dataset study's figures. Nothing in the structure depends on a count: expected totals live in one test file (section 9).

## 1. Stack

### 1.1 What was chosen

| Layer | Choice |
|---|---|
| Language (core, agent, API) | Python 3.12 |
| Money | Python `int`, whole VND, everywhere. Rates are integer basis points. Day statistics are exact rationals. No `float` in the core |
| API | FastAPI with Pydantic v2 models; OpenAPI generated from the code |
| Data package | Read from the CSV files with the standard `csv` module into frozen, typed records; checked against `data/_manifest.json` (row counts and MD5); the loader also holds every kept cell to a rule by its kind and keeps file names inside the package folder without following links, and refuses the whole package otherwise |
| Derived results | Recomputed in memory at start-up by pure functions. The dataset study's scripts ([`research/dataset-study/scripts/`](../../research/dataset-study/scripts/)) load the 36,705 rows and classify every order in under a second on the build machine |
| Stored state | SQLite through the standard `sqlite3` module, one file, for what people do: proposals (the system's included), approvals, determinations, consents, audit events, and the agent's investigation, check and agreement events |
| AI | Anthropic Python SDK, Messages API, a hand-written tool loop. As designed, `claude-haiku-5-5` for routine cases and `claude-opus-5-5` for hard ones; as built, every case starts on `claude-haiku-5-5` and only the one re-run reaches `claude-opus-5-5` |
| Front end | React with TypeScript, built by Vite; Tailwind CSS with the project's own components (`frontend/src/components/`); React Router. No component, query or chart library |
| Languages on screen | Two typed dictionaries (`vi`, `en`) with the same keys, checked by the compiler; amounts as `d.ddd ₫` and dates as `dd/MM/yyyy` in both languages (`frontend/src/format.ts`), and the same in the texts the backend writes (drafts, recommendation reasons); a channel or provider is shown by its name, never its code (`core/names.py`, `common.providerNames` and `common.channelNames`) |
| Tests and lint | pytest, ruff (lint and format), mypy; Vitest, ESLint, `tsc`; Playwright for a local end-to-end smoke |
| Tooling | uv for Python, npm for the front end, npm scripts at the repository root as the one task runner, GitHub Actions with one job |

### 1.2 Why, against the five things that matter here

| Consideration | How the choice meets it |
|---|---|
| Exact integer money | Python integers cannot overflow or round. The package's rounding rule `(amount × bps + 5000) // 10000` is integer arithmetic as written. A test walks the syntax tree of the core and fails on any float literal, `float()` call or `/` division |
| Setup a judge can follow | `npm run setup`; then `npm start` (the API on port 8000) and `npm run dev:web` (the web app on port 5173, which passes `/api` on to the API). No database server, no Docker, no API key needed |
| Two engineers, under two weeks | The dataset study's scripts are Python and already pass the practice-set gate, so the rules transfer by restructuring, not by translation. Both engineers work in AI and data, where Python is the common language. The front end is separated by a generated API contract, so one engineer builds screens against stub data while the other builds the core |
| Polished, bilingual UI | The project's own components on Tailwind give the tables, dialogs, tabs and forms. Typed dictionaries make a missing translation a build error |
| Extending live at the Hackathon | The core is pure functions over one merchant's data with the cut-off date, calendar and thresholds as parameters, so a new data drop or rule is a parameter or a function, not a migration |

### 1.3 Options rejected

| Option | What it would give | Why it lost |
|---|---|---|
| Python only, with Streamlit or Gradio | One language, one command, fastest first screen | UX is marked. Approval flows with two named users, a case page with tabs and a language switch fight Streamlit's rerun model, and the result reads as a data notebook. A fallback that needs a different framework is not a fallback |
| FastAPI with server-rendered templates and HTMX | One process, no Node build | The API specification is a deliverable and the front end would consume HTML fragments, not the documented API. It also puts both engineers in the same template and route files |
| TypeScript everywhere (Next.js) | One language across the stack | Throws away working Python rules on the day the engine is due, and moves the data and evaluation work out of the engineers' strongest language. JavaScript integers are exact in this range, so exactness was not the deciding point |
| pandas or polars for loading | Short join code | A nullable integer column becomes floating point in pandas, which is the one failure this product cannot have. 36,705 rows do not need a dataframe |
| Reading the package's SQLite copy | SQL joins | Logic would live in SQL strings that are harder to unit-test, and the core needs typed Python records anyway |
| PostgreSQL | Concurrent writers, richer SQL | Needs a server; Docker is not reliable on the build machine; one demo process writes a few hundred rows |
| An ORM (SQLAlchemy) | Models and migrations | Six small tables with fixed shapes; plain SQL is less code and one less dependency |
| Persisting findings in the database | Queries over findings | Findings are a pure function of the data and the rules. Storing them creates a second copy that can go stale; the audit trail stores a snapshot at the moment a proposal is made instead |
| i18n library (i18next) | Plural rules, lazy loading | Two languages and a few hundred strings; typed dictionaries give compile-time completeness with no dependency |
| Makefile or `just` as task runner | Familiar to many | `make` is not present on Windows by default and `just` is an extra install. Node is already required, and npm scripts run the same on Windows, macOS and Linux |

## 2. Structure

### 2.1 Modules and the direction of dependencies

```mermaid
flowchart TB
  api["mra.api<br/>FastAPI routes, DTOs, sign-in, scope dependency"]
  proposals["mra.proposals<br/>from the action policy's decisions to stored proposals"]
  workflow["mra.workflow<br/>SQLite: proposals, approvals, determinations,<br/>consents, investigations, audit"]
  agent["mra.agent<br/>Claude client, prompt, tools, schema, investigator,<br/>deterministic stand-in"]
  guard["mra.guard<br/>checker and agreement"]
  core["mra.core<br/>records, loader, scope, calendar, money, params, forecast, match,<br/>bank lines, evidence, classify, sizing, measures, recommend, policy, queue, pipeline"]
  eval["mra.agent_eval, mra.agent_eval_store<br/>evaluation report"]
  batch["mra.batch<br/>batch run, started by the command mra agent run;<br/>an entry point beside the API"]
  batch --> agent
  batch --> guard
  batch --> workflow
  batch --> core
  api --> workflow
  api --> proposals
  proposals --> workflow
  proposals --> core
  api --> core
  agent --> core
  guard --> core
  guard --> agent
  eval --> agent
  eval --> guard
  eval --> core
  eval --> workflow
```

As built, the API imports `mra.workflow`, `mra.proposals` and `mra.core`, and never `mra.agent` or `mra.guard`; `mra.workflow` imports no other `mra` package. The design of 15 December drew arrows from the API to the agent and the checker and from the workflow store to the checker and the core; they do not exist. The evaluation harness reads the stored runs through the workflow store and calls no model.

| Package | Responsible for | Must not |
|---|---|---|
| `mra.core` | Everything that produces a number, a date, a cause or a measure. Pure functions over one merchant's records. Also the action policy, the journal lines of a proposed book correction and the action queue (`core/queue.py`: the entries, their state, level and rank, BRD R-26) | Import any other `mra` package, open a network connection, call a model, or write to disk |
| `mra.agent` | Talking to Claude: prompts, tool execution, the loop, returning the investigation and its transcript to its caller, the deterministic stand-in, which `mra.batch` uses when no live answer can be shown | Import `core.classify`, `core.sizing` or anything holding the core's verdict (enforced by a test, section 9). Compute any figure |
| `mra.guard` | The deterministic checker between the agent and the user, and the agreement computation (the web app renders the references) | Call a model, or import from mra.agent anything but the result shape and its types |
| `mra.workflow` | The only code that writes: state machines for proposals, approvals, determinations and consents; the append-only audit log | Change a finding or a figure |
| `mra.proposals` | From the action policy's decisions to stored proposals: the plan behind a stored proposal, what a proposal rests on (its snapshot and the snapshot's current hash), and the creation and superseding of a merchant's proposals. Used by the API and by the command `mra proposals create` | Import any `mra` package but `mra.core` and `mra.workflow`; take the data set or a merchant id |
| `mra.api` | HTTP: validation at the boundary, sign-in, building the merchant scope, mapping to DTOs | Hold business rules |
| `mra.batch` | Running one case (the agent, the checker, the agreement, at most one re-run on the upper tier and the rules-only stand-in), and running a chosen set of cases, storing each through the workflow store as it finishes (section 4.5) | Compute a figure, or hand the model loop the verdict |
| `mra.agent_eval` with `mra.agent_eval_store`; `mra.agent_cases` | Scoring the agent against the core's labels; telling its stored cases as text | Be imported by the product |

Three entry points sit on top of these packages: the API; the batch run, `mra.batch`, which imports agent, guard and core, and the workflow store; and the command `mra proposals create` in `cli.py`, which runs each merchant and stores its proposals through `mra.proposals` (the loop over merchants is in `cli.py`, not in `mra.proposals`). The batch run calls the agent, then the checker; the command `mra agent run` stores each finished case, with its investigations, check reports and agreement, through the workflow store (section 4.5). With no key, `mra agent rules-only` (`mra.batch.rules_only`) stores a case that holds only the checked stand-in, as the product's own system actor, for each exception that has none. The agent package never imports the workflow store, and the model has no tool that writes (D-36).

### 2.2 Interfaces between modules

Signatures are the contract the two engineers build to. Names may be adjusted in the first pull request; shapes may not without a contract change.

```python
# core/loader.py
def load_dataset(root: Path) -> Dataset            # raises DatasetError on a manifest mismatch
class Dataset:
    reference: Reference                            # contracts are per merchant; this holds SLA policies, root causes, chart of accounts
    def merchant_ids(self) -> tuple[MerchantId, ...]
    def scope(self, merchant_id: MerchantId) -> MerchantScope

# core/scope.py — the only object any later stage, tool or route receives
@dataclass(frozen=True)
class MerchantScope:
    merchant: Merchant
    orders: Mapping[OrderId, Order]
    payments: tuple[Payment, ...]
    settlements: Mapping[SettlementId, Settlement]
    settlement_lines: tuple[SettlementLine, ...]
    bank_lines: tuple[BankLine, ...]
    journal: tuple[JournalLine, ...]
    receivables: Mapping[OrderId, ReceivableRow]
    shipments: Mapping[OrderId, Shipment]
    refunds: tuple[Refund, ...]
    cash_days: tuple[CashDay, ...]
    contracts: tuple[ContractRow, ...]
    reference: Reference

# core/calendar.py
def expected_payout_date(start: datetime, cutoff_hour: int, sla_business_days: int, cal: Calendar) -> date

# core/forecast.py
def price_under_contract(order: Order, row: ContractRow, collected_vnd: int | None = None) -> FeeBreakdown
def forecast_order(scope: MerchantScope, order_id: OrderId, links: MatchSet, p: RuleParams) -> Forecast

# core/match.py, core/bank_lines.py
def match_scope(scope: MerchantScope) -> MatchSet
def classify_bank_lines(scope: MerchantScope, links: MatchSet, p: RuleParams) -> tuple[BankLineClass, ...]

# core/evidence.py — facts and comparisons, never a verdict
def build_evidence(scope, order_id, forecast, links, bank, p) -> OrderEvidence

# core/classify.py, core/sizing.py
def find_causes(ev: OrderEvidence, p: RuleParams) -> tuple[Finding, ...]      # every signature that holds
def assess_order(ev: OrderEvidence, findings: tuple[Finding, ...], p: RuleParams) -> OrderAssessment

# core/pipeline.py
def run_merchant(scope: MerchantScope, p: RuleParams) -> MerchantRun
def run_all(dataset: Dataset, p: RuleParams) -> AssuranceRun                  # run_id = hash(manifest, rules version, params)

# agent/investigator.py — the model loop; its tools read through the scope
def investigate(scope: MerchantScope, order_id: OrderId, tier: Tier, *, client: ModelClient) -> Investigation   # one tier; the checker, the re-run and the stand-in are the caller's (mra.batch)

# agent/deterministic.py — the stand-in takes a plain value defined here, filled by its caller, all six fields, from the core's decision;
# the stand-in never works the action out again, and the agent package imports nothing from the modules that hold the verdict.
# The core's own value is DraftFacts, with the same fields
@dataclass(frozen=True)
class StandInFacts:
    cause_code: str
    amounts: Mapping[str, int]                       # whole VND
    dates: Mapping[str, date]
    references: tuple[str, ...]                      # the records the draft cites
    components: tuple[str, ...]                      # the components the core decided on, the lead first
    recipient: str                                   # the lead component's recipient (`NONE` for a wait)
def stand_in(scope: MerchantScope, order_id: OrderId, facts: StandInFacts) -> Investigation

# guard/checker.py
def check(result: InvestigationResult | None, registry: FactRegistry, decision: NoAction | Wait | ProposalPlan, *, scope_record_ids: frozenset[str]) -> CheckReport
def agreement(result: InvestigationResult, assessment: OrderAssessment) -> Agreement

# workflow/store.py — methods of WorkflowStore; every call names the merchant and the actor
def create_proposal(merchant_id: str, new: NewProposal, actor: Actor) -> Proposal
def decide(merchant_id: str, proposal_id: str, actor: Actor, decision: Decision, note: str | None = None, *, current_snapshot_hash: str | None = None) -> Proposal
    # raises RoleNotAllowed, InvalidInput, NotFound, InvalidState, SecondApproverMustDiffer, AlreadyDecided, DeterminationRequired, StaleFinding
def record_determination_and_propose(merchant_id: str, subject_id: str, question: str, answer: DeterminationAnswer, note: str, actor: Actor, new: NewProposal | None, system: Actor) -> tuple[Determination, Proposal | None]
def record_case(merchant_id: str, new: NewCase, actor: Actor) -> RecordedCase   # investigations only; an AGENT or SYSTEM actor (section 4.5)
```

### 2.3 Data model: loaded, derived, stored

**Loaded** (read-only, from the package). One frozen record type per table, fields typed at the edge: money as `int`, timestamps as aware `datetime`, dates as `date`, empty string as `None`. Two normalisations happen once, in the loader, and the raw value is kept beside the normalised one for the evidence trail: `channel_order_ref` is trimmed of surrounding whitespace, and every free-text or personal field is wrapped as described in section 2.5. Identifiers are opaque strings; nothing parses one.

**Derived** (in memory, per run):

| Type | Grain | Content |
|---|---|---|
| `Forecast` | order | The capture used (chosen by status and time, never by position), the contract row in force, fee, commission, payout deduction, contractual net, expected payout date, last day of grace, whether the cut-off is inside the window, the clock's start time and which field it came from, and whether the base day was moved (cut-off hour, non-business day). `labels` such as `ASSUMED_CARD_RAIL` or `PROJECTION`. A reason when there is no figure (`NO_CAPTURE`, `AWAITING_DELIVERY`) |
| `MatchSet` | merchant | Payment to order by gateway reference, with the OMS link kept beside it and a conflict flag; payout line to payment by transaction id; payout to bank line by bank reference |
| `BankLineClass` | bank line | `PAYOUT`, `BANK_INTEREST`, `BANK_FEE`, `OWNER_TOPUP`, `CUSTOMER_TRANSFER` (matched to an order or not), `ACQUIRER_DEBIT` (tied to an order or not), `OTHER` |
| `OrderEvidence` | order | The fact sheet: every record joined to the order and every comparison the rules need (charged fee against the fee of each contract row, sale line against payable, booked amounts against payout lines, money received, delivery against promise, dates against the window). No cause, no exposure |
| `Finding` | cause on an order, or on a merchant | Code from the catalogue, the evidence references that prove it, an explanatory amount, a book-gap amount, the strength of the tie (`STRUCTURAL`, `STRUCTURAL_AND_TEXT`, `CONFLICTING`), related orders |
| `OrderAssessment` | order | Money position (entitlement and its basis, money received, exposure, labels), all findings, the primary code (stored here and not on the finding, because one finding can span two orders and be primary on one and not on the other), the difference type (`DELAY`, `LOSS`, `EXCESS`, `BOOKKEEPING`, `NONE`, or `NOT_ASSESSED` for an order in a state the rules do not cover yet, which carries the label `NOT_YET_ASSESSED` and no exposure), `is_exception`, `always_review` |
| `MeasureRow` | merchant × channel, merchant × provider | Section 6 |
| `RecommendationSheet` | merchant | Section 7 |

**Stored** (SQLite, `var/mra.sqlite3`):

| Table | Key columns | Notes |
|---|---|---|
| `proposals` | id, merchant, state, action components (kind, recipient, owner team, amount, changes-books flag), action amount, changes-books flag, required approvals with the rule and its text, finding snapshot and its hash, draft (vi, en), source, investigation id, determination subject, created by and at, exported at | The findings it covers are in `proposal_findings` |
| `proposal_findings` | proposal, finding id, position | The findings of a proposal in the order given; a row cannot be changed or deleted |
| `approvals` | proposal, user, display name, role, decision, note, time | Unique on (proposal, user); a row cannot be changed or deleted |
| `case_legs` | proposal, leg, status, note, user, role, time | The steps of a reversal; a row cannot be changed or deleted |
| `partner_replies` | proposal, outcome, note, user, role, time | The other side's answer; a row cannot be changed or deleted |
| `determinations` | merchant, subject, question, answer, user, display name, role, note, time | A person's recorded answer where the rules send a finding to a person (as designed, also where the agent disagrees; as built, the agent's agreement is not read); unique on (merchant, subject); a row cannot be changed or deleted |
| `determinations_after_deferral` | the same columns | The answer a person records once the first one was `DEFER`. The latest row is the answer that stands; the deferral stays in `determinations` and in the audit trail; a row cannot be changed or deleted |
| `consents` | merchant, purpose, status, user, display name, role, text version, time | Section 5.4; a row cannot be changed or deleted |
| `investigations` | merchant, investigation id, attempt, order, source, status, failure class, tier, model asked and served, effort, prompt version, input hash, tokens, cost in micro-cents, the checked result and the facts it cites (only when the checker accepted it unchanged), the owner the model named when the checker replaced it, the steps without their messages, started and completed, recorded by and at | One row per attempt; a later run of the same id is a new attempt; a row cannot be changed or deleted |
| `investigation_cases` | id, merchant, order, run id, decision kind, shown, agreement, escalation reasons, the finding's figures, the shown run, recorded by and at | One row per stored case; a row cannot be changed or deleted |
| `investigation_case_runs` | case, position, investigation and attempt, reused, servable, check disposition, the eleven rule outcomes, issue codes, owner replaced, text replaced, agreement | The check and agreement each run got in that case; a row cannot be changed or deleted |
| `audit_events` | sequence, time, actor, merchant, event type, subject, payload JSON, previous hash, hash | Append-only, section 5.3 |

The store has no table of users. With the data package set, the demo users are generated from it when the API starts (without it they are the sample users): an owner for every merchant, an accountant for a company or a designated second approver for a household business, and one bank staff user. Each merchant user is named by its role and the merchant code (for example `Owner MCH-001`) and the bank user is `Bank staff`, with no trade name and no invented person; where two users would share a name, the user id is added to both.

### 2.4 Tenant isolation, by construction

One rule carries it: **only the composition root holds the whole dataset; everything else receives a `MerchantScope`.**

1. The loader partitions every table by `merchant_id` once. Order lines, which carry no merchant, are partitioned through their order. Reference tables without a merchant (SLA policies, root causes, chart of accounts) are shared; contracts are per merchant.
2. Every core function takes a scope. There is no function that takes a merchant id and a dataset, so code cannot reach another merchant's rows by passing a different id.
3. Every row-level route sits under `/api/merchants/{merchantId}/…`. One FastAPI dependency, `get_merchant`, checks that the signed-in user may act for that merchant (any other user, bank staff included, gets `403 FORBIDDEN_MERCHANT`) and returns the merchant's context: the user, the actor the workflow store takes, and the merchant's run. Route handlers have no other way to reach data. An order id that is not in the scope is `404`, whether or not it exists elsewhere.
4. Agent tools are built per investigation as closures over one scope. No tool has a merchant parameter, so the model cannot name another tenant. The shared, cached part of the prompt (system prompt and tool definitions) contains no merchant data.
5. Proposals, investigations with their steps, and audit events are stored with their merchant and served only through scoped routes (section 4.5). Application logs carry identifiers, codes and counts, never record payloads. No personal field is loaded, so none can reach a log.
6. Bank staff are a second kind of principal: they reach a merchant only where that merchant has granted consent (section 5.4). The portfolio over many merchants is cut from the plan.

The test in section 9 walks every JSON payload, tool result and transcript produced for merchant A and fails if any identifier in it belongs to another merchant's partition.

### 2.5 Buyer personal data

| Rule | Mechanism |
|---|---|
| Personal fields are not loaded | A column classification marks each sensitive column: buyer name, payer name, phone, account number, account name, tax code, e-mail, address, free text. The loader keeps none of their values. Two narrow exceptions: the merchant's own trade name, city and district are loaded as its business identity; and the loader reads a bank line's counterparty and description, and the merchant's bank account name, only to derive a counterparty kind, a provider code and the merchant's own order references found in the description, and keeps no clear value. As designed on 15 December, the loader wrapped these values in a masking type and kept them; as built, they are not loaded, so nothing is masked and nothing needs unmasking |
| No name is compared | Matching and conflicts use structured keys. A mis-linked payment is a conflict between the gateway reference and the OMS link. The comparison of normalised payer names in the design (`Sensitive.matches`) is not built |
| The model sees no payer | No tool returns a payer or buyer value, not even a pseudonym: the loader keeps none |
| Free text from the data package never reaches the model or a screen | `description`, `memo`, `note`, `reason_text`, `latest_note` and `symptom` are exposed only as derived facts, for example "the bank line's text contains the reference of this order: yes". This also removes the route by which text in a transfer memo could instruct the model. A rejection reason typed by a signed-in user is that user's own record, not the package's, and is shown with the approval on the Proposal tab (D-35) |
| A counterparty is kept as a kind | The loader keeps the counterparty's kind (a provider, the merchant's own bank, the merchant's own account, or other) and the provider code when it is one; never the name |
| Screens carry no personal field, so there is nothing to unmask | The video cannot leak what the screen never has |
| The checker scans output | The checker rejects agent text that carries an e-mail address, a handle, a web address or markup (section 4.7, C8) |

## 3. The pipeline, end to end

```mermaid
flowchart LR
  L[Load] --> F[Forecast] --> M[Match] --> B[Classify bank lines] --> E[Evidence] --> C[Find causes] --> S[Assess and size]
  S --> A[Analyze measures] --> R2[Channel recommendation]
  S --> I[Agent investigation] --> K[Checker and agreement, shown with the case]
  S --> P[Proposal, from the rules' plan] --> AP[Approval] --> AU[(Audit)]
  S -->|the rules send the finding to a person| H[Human determination] --> P
```

| Stage | Input | Output | What makes it testable |
|---|---|---|---|
| 1. Load | Path to the package | `Dataset` | Row counts and MD5 against the manifest; every kept cell held to a rule by its kind (identifiers and codes, references, kept text, integers with a sign only where the meaning allows, flags, ranges); manifest names kept inside the package without following links; the whole package refused otherwise; a mini fixture in the same schema runs in CI |
| 2. Forecast | Scope, links, parameters | `Forecast` per order | Practice-set gate, 50 of 50 on both columns; calendar edge cases on synthetic timestamps |
| 3. Match | Scope | `MatchSet` | Counts of joins on the real data (all payouts reach a bank line; payout lines reach a payment); the whitespace and wrong-link cases in the fixture |
| 4. Classify bank lines | Scope, links | `BankLineClass` per line | Every line gets exactly one class; one credit matches at most one order |
| 5. Evidence | Order, forecast, links, bank classes | `OrderEvidence` | Pure function; snapshot tests on fixture orders; a test that no field holds a cause |
| 6. Find causes | Evidence | All findings on the order | One fixture order per code; near-miss orders that must not match; orders built with two problems must return both |
| 7. Assess and size | Evidence, findings | `OrderAssessment` | Every order in exactly one primary bucket; totals per code against one expectations file; 20 worked examples |
| 8. Analyze | Assessments, links | `MeasureRow` | Definitions in section 6 on fixture merchants with hand-computed answers |
| 9. Investigate | Scope, order | `Investigation` (trace and result) | Runs with a scripted fake client in CI; live runs are scored by the evaluation harness |
| 10. Check and compare | Result, fact registry, assessment, policy | `CheckReport`, `Agreement` | One crafted bad output per rule |
| 11. Recommend | Assessment, policy | `Proposal` (the rules' plan and draft, whatever the agent answered); `RecommendationSheet` per merchant | Policy table tests; re-pricing against hand-computed fees |
| 12. Approve | Proposal, signed-in user | New state, approval record | State-machine tests including the threshold boundary |
| 13. Audit | Every event above | Chained events | Update and delete are refused by the database; the chain verifies |

### 3.1 Forecast

The reading of Appendix A in [`../research/03-payout-rules.md`](../research/03-payout-rules.md) is implemented as written there. Points that are easy to get wrong:

- **Which payments belong to an order:** those whose gateway reference equals the order's trimmed reference, within the merchant.
- **Which capture:** among payments with status `success`, or `collected_by_carrier` for COD, the earliest by completion time, falling back to initiation time. If two captures tie on time and the choice would change the contract row or the result, the order is flagged for review; nothing is resolved by position in the file or by comparing identifiers.
- **Contract row:** the row for that merchant and provider in force on the transaction date. Where two rows are in force (card), the row whose fee equals a fee actually charged; otherwise the domestic row, and the forecast carries `ASSUMED_CARD_RAIL`. That label follows the figure into the exposure, the totals, the screens and the agent's fact sheet.
- **Clock:** the capture's completion time, falling back to initiation; the order time for COD.
- **When a figure cannot be given,** the order has no contractual net and no date, and carries the reason: no payment, no capture, a COD order awaiting delivery, two captures tied on time, no contract row in force, overlapping contract rows that the card rule does not settle, or a reference shared by two orders. A payment with a blank reference is linked to no order. None of these is resolved by position in a file.
- **Held payments:** no contractual figure. A projected net and date are computed with the same functions and carry `PROJECTION`.
- **A forecast carries its derivation.** Besides the expected amount and the expected date, every order's forecast carries the reasons behind both: which contract row was used, which time the clock started from, and whether the date was moved past the cut-off hour or a non-business day. This is also the audit trail of the forecast.
- **Gross receivable** for any ratio is seller basis plus platform subsidy plus customer shipping, from the order's own fields. The sub-ledger's invoice column is evidence about the books, never an input to entitlement.

### 3.2 Rule parameters

All thresholds and choices sit in one module, `core/params.py`, each with a value, a kind and a source. `core/params.py` is the authority, and the BRD's selection of the team's rules (section 5.2) is kept in step with it by hand.

| Parameter | Value | Kind | Source or reason |
|---|---|---|---|
| Cut-off date | 2 December 2026 | Binding | Appendix A |
| Business days | Monday to Friday except 2 September 2026 | Binding | Appendix A |
| Grace | 1 business day, held as a parameter; a test checks that it equals every provider's grace in `sla_policies.csv` | Binding | Appendix A |
| SLA and cut-off hour | From the contract row | Binding | Contract file; a test checks it agrees with `sla_policies.csv` |
| Rounding | Half up to whole VND | Binding | Case and package |
| Card rail fallback | Domestic, labelled an assumption | Binding | Appendix A |
| Amount tolerance | 0 VND | Ours | All amounts are integers and reproduce exactly; a tolerance would hide a real difference |
| Extra days before a hold is an exception | 0, per hold reason | Ours | A hold is the provider's act; the case grants no extension |
| Transfer match window | Credit dated 0 to 3 days after initiation | Ours | Observed 0 to 2 days |
| Card dispute handling charge | VND 100,000 | Ours | Sandbox origin: the package's worked example of a chargeback, observed on 15 of 15 debits; not a published tariff |
| Card dispute look-back | 120 days after the payout | Ours | Observed 17 to 35 days |
| Second approver threshold | Above VND 1,000,000 | Binding | Case 6.4: a sandbox control; an action above this amount needs a second approver |
| Refund target for a cancelled order | 7 calendar days from the cancellation | Ours | Our target, not a legal deadline; no general legal deadline for a merchant's own refund was found (section 5.5) |
| Sizing of a false payment success | Customer payable | Package | Worked example |
| Mis-linked payment | Link follows the gateway reference; exposure is one order's payable, placed on the OMS-linked order, labelled `CONFLICTING_EVIDENCE` | Ours | The [dataset study](../research/08-dataset-study.md), "Rule choices" |
| Primary precedence | Ordered list of all 21 cause codes (`primary_precedence`), first to last: `ORDER_MAPPING_ERROR`, `DUPLICATE_CAPTURE`, `CANCEL_NOT_REFUNDED`, `FALSE_PAYMENT_SUCCESS`, `CHARGEBACK`, `REFUND_NOT_SYNCED`, `PAYOUT_NETTING`, `SHIPPING_OMITTED`, `FEE_OVERCHARGE`, `PROVIDER_HOLD`, `PARTIAL_PAYMENT`, `TRANSFER_UNMATCHED`, `COD_NOT_REMITTED`, `SETTLEMENT_LATE`, `CASH_DRAWER_SHORT`, `STALE_FEE_SCHEDULE`, `FEE_NOT_ACCRUED`, `COMMISSION_NOT_ACCRUED`, `WITHHOLDING_NOT_ACCRUED`, `PLATFORM_SUBSIDY_MISSING`, `IN_TRANSIT` | Ours | Section 3.6: a conflict a person must settle first, then findings that move money, then a book gap, then a delay |
| Ageing buckets (`ageing_bucket_upper_days`) | 0–30, 31–60, 61–90, over 90 days, applied to money owed and to money held for customers apart | Ours | The dataset study F.1; how long a customer has waited for a refund matters as much as what the merchant is owed (section 6) |
| Minimum sample for a rate (`measure_min_sample_orders`) | 5 orders of the rate's own sample: settled orders for a fee rate, due orders for a match rate, paid and unpaid-past-grace orders for the on-time rate; 5 settled orders for a channel's or provider's low-volume mark | Ours | Below it a rate is shown with its counts and marked low volume, and a channel or provider is not used to recommend |
| Ageing start date (`ageing_anchors`) | Per primary cause, as BRD R-24: expected payout date for COD not remitted, late payout and hold (the projected date for a hold); payout date for overcharge, missing shipping, penalty and duplicate capture (the latest payout of a duplicate); debit date for a chargeback; cancellation date; payment date for a part payment; order date for an order marked paid with no money; the counted day for cash; for a mis-linked pair, the earliest completion date (else initiation date) of its conflicting payments | Ours | The dataset study F.1; the latest payout of a duplicate is the one that created the excess |
| Ageing start date otherwise (`ageing_fallback_anchor`) | Order date | Ours | A cause with no start date in R-24, or a start date that is absent: the earliest date the difference can have arisen |
| Re-check after grace (`recheck_days_after_grace`) | 1 calendar day after the last day of grace | Ours | The first day on which the cut-off date is later than the expected date plus grace (sections 3.6 and 5.2) |
| Complaint window (`complaint_window_days`) | 60 calendar days from the completion of a transaction | Binding | Circular 15/2024/TT-NHNN, Article 6, as section 5.5 cites it |
| Complaint resolution (`complaint_resolution_working_days`) | 30 working days | Binding | Circular 15/2024/TT-NHNN, Article 6, as section 5.5 cites it |
| Complaint compensation (`complaint_compensation_working_days`) | 5 working days after the resolution | Binding | Circular 15/2024/TT-NHNN, Article 6, as section 5.5 cites it |
| Marketplace escrow methods (`escrow_methods`) | `ESCROW` | Ours | Data dictionary method codes: a marketplace pays the order out of its own escrow, so a claim for money it holds goes to the marketplace |
| Carrier methods (`carrier_methods`) | `COD` | Ours | Data dictionary method codes: the carrier collects cash on delivery and holds it until it remits |
| Payment provider methods (`payment_provider_methods`) | `CARD`, `EWALLET`, `QR_GATEWAY`, `VIETQR`, `TRANSFER` | Ours | Data dictionary method codes paid through a payment provider, the only holder to which section 5.5 ties the legal complaint clock; a method outside the three groups is not known to be a payment provider |
| Legal clock citation (`legal_clock_citation`) | "Circular 15/2024/TT-NHNN, Article 6", with a Vietnamese text | Binding | Section 5.5: the citation of the legal complaint clock, as a text per language |
| Identifier length limit (`identifier_max_length`) | 64 characters | Ours | An identifier or code that reaches a text is one short token; the longest identifier of the data package is far below this, so a longer one is refused |
| Dispute documents (`dispute_document_working_days`, `CaseParams`) | 5 working days from the debit | Ours | An estimate from the shorter of two published card acceptance terms (section 5.5). Held outside `RuleParams`, so it does not change the run id |
| Merchant id length limit (`merchant_id_max_length`, `CaseParams`) | 48 characters | Ours | The demo user id is its longest prefix, `DEMO-ACCOUNTANT-` (16 characters), and the merchant id; it must fit the 64 characters of the sign-in field. Held outside `RuleParams` so the id of a rule run stays as it is |
| Text length limit (`text_max_length`) | 256 characters | Ours | The longest text the loader keeps in the data package is 156 characters; one value stays short in a response or a prompt, so a longer one is refused |
| Integer digits limit (`integer_max_digits`) | 15 digits | Ours | The largest value in the data package has 9 digits; below 10^15 every amount is exact as a JSON number in a browser, so a longer one is refused |
| Business days limit (`business_days_max`) | 30 business days | Ours | The longest SLA in the data package is 7 business days; 30 is six weeks, past any payout term, and bounds the walk over the calendar |
| Basis points limit (`basis_points_max`) | 10,000 basis points | Ours | 100 percent: a rate in basis points cannot be more than the whole amount |
| File size limit (`package_file_max_bytes`) | 67,108,864 bytes (64 MiB) | Ours | The largest file in the data package is 1,564,527 bytes; 64 MiB bounds the memory one file can take |
| Ledger accounts (`ledger_accounts`) | 111 cash, 112 bank, 131 receivable, 138 other receivable, 3331 output VAT, 3387 unclassified excess, 511 revenue, 642 payment fee, 6422 commission, 811 withholding | Ours | The package's chart of accounts and the columns of the sub-ledger in the data dictionary: (name, account code) pairs; no account is checked against a scope's chart |
| Recommendation thresholds and rule choices | `RecommendParams` (`core/params.py`), listed in `docs/generated/rules.md` | Ours | Apart from `RuleParams` so the run id is unchanged |

### 3.3 Match

| Link | Key | When the key fails |
|---|---|---|
| Payment to order | Gateway reference to trimmed order reference, same merchant | The payment is reported at merchant level as unattached |
| Payment to order, as the OMS sees it | `payments.order_id` | Kept as evidence only. When it names a different order than the gateway reference, both orders get a link-conflict fact |
| Payout line to payment | Transaction id | Lines with neither transaction id nor order reference are merchant-level period costs and are never spread over orders |
| Payout to bank line | Bank reference to end-to-end id | Reported as a payout without a bank credit |
| Refund to payment | Payment id | |
| Money received for an order | Sum of all payout lines joined to its payments, plus any bank debit tied to it | |

### 3.4 Bank lines, by structured fields only

| Condition, tested in this order | Class |
|---|---|
| The line's end-to-end id equals a payout's bank reference | `PAYOUT` |
| No payout link; counterparty equals the merchant's own bank; amount positive | `BANK_INTEREST` |
| No payout link; counterparty equals the merchant's own bank; amount negative | `BANK_FEE` |
| No payout link; counterparty equals the merchant's own account name; amount positive | `OWNER_TOPUP` |
| No payout link; amount negative; counterparty equals the provider of a captured card payment of this merchant | `ACQUIRER_DEBIT` (a chargeback candidate, below) |
| No payout link; amount positive; anything else | `CUSTOMER_TRANSFER` candidate |
| Otherwise | `OTHER`, shown as unexplained and flagged |

**Customer transfers.** A candidate credit is matched to an order with a pending bank-transfer payment by merchant, equal amount, and a credit date inside the window. The match is one to one: a credit can settle one order and an order can take one credit; when several pairings are possible the case goes to a person with the candidates listed. Interest and top-ups are classified first, so they can never be matched to an order of the same amount. Payer-name equality is corroboration, a boolean produced inside the core.

**Chargebacks: the structured tie is the evidence, the text only corroborates.**

1. Shortlist, by structure: captured card payments of this merchant through that provider, paid out before the debit and within the look-back, where the debit exceeds the customer payable.
2. Tie: the shortlisted payment for which debit minus payable equals the dispute handling charge.
3. Exactly one candidate: the finding is recorded with tie `STRUCTURAL`. The bank line's text is then tested for corroboration by checking whether any token of it equals the order reference of the tied order (a membership test against known references, with no dependence on the word used or on the shape of an identifier). The result is the fact `text_names_same_order`: yes, no or absent. "No" sends the case to a person.
4. No candidate or several: the text may select among the structural shortlist only, the tie is recorded as `STRUCTURAL_AND_TEXT`, and the case always goes to a person.
5. Text that names an order outside the shortlist never classifies anything. The debit is reported at merchant level as unexplained.

### 3.5 A mis-linked payment is conflicting evidence

Signature: a payment whose OMS order differs from the order named by its gateway reference. No use is made of the fact that the two orders have neighbouring identifiers.

| Aspect | Design |
|---|---|
| What is known | Two delivered orders with the same payable and one payment. The gateway reference and the payout line name one order; the payer's name equals the customer of the other. Exactly one sale is unpaid and the bank received one payment. That conclusion holds whichever key is right |
| Link | Follows the gateway reference (the package's convention) |
| Exposure | The payable of one order, placed provisionally on the OMS-linked order, labelled `CONFLICTING_EVIDENCE`. Totals show it as its own labelled part |
| Finding | One finding spanning both orders, `always_review = true`. It goes to a person whatever the agent says |
| Guard | The action policy forbids `COLLECT_FROM_CUSTOMER`, and any recipient of `CUSTOMER`, on both orders until a determination is recorded. The checker rejects an agent output that proposes it |
| Determination | A named person records which order is unpaid: "gateway reference holds", "OMS link holds" or "cannot tell". Only then can a proposal be created: correct the link and the books (two approvers: the books change, and where the amount is above the threshold that applies too), and, separately and only for the confirmed order, contact the customer |
| On screen | A pair view on the Summary tab: the two orders side by side and the conclusion that holds under both; the two hypotheses with the evidence for each on the AI analysis tab; and the sentence "two identifiers disagree, so nothing is sent to either customer until a person confirms" |

### 3.6 Several findings on one order, one primary, sizing at order level

- **Every signature is tested on every order.** There is no early exit. All findings that hold are kept.
- **Primary cause:** the first finding in the precedence list (a parameter). The primary is recorded on the order's assessment, not on the finding, because one finding can span two orders (the mis-linked payment) and be primary on one and not on the other. The primary decides the bucket, the default owner and the queue position. Secondary findings are shown under it; a finding the decision does not cover is named as not covered and sends the order to a person.
- **Money is a property of the order, not of a cause:**

```text
exposure = 0                                   while the cut-off is inside the window and money is still due
exposure = entitlement − money received        otherwise
```

Inside the window only the money still due is held back, so money inside its settlement window is never shown as a loss. Money received above the entitlement is excess at once, inside the window or outside it. A drawer count is not held by the window: a counted cash shortage is realised on the day it is counted, while a cash order's own money still due is held back like any other.

| Order state, from structured fields | Entitlement | Basis label |
|---|---|---|
| Capture exists, sale stands | Contractual net | `CONTRACTUAL_NET` |
| Capture exists, card rail undetermined | Contractual net on the domestic rail | `CONTRACTUAL_NET` with `ASSUMED_CARD_RAIL` |
| Cancelled, the customer's money never taken or not refunded in full | 0 | `ZERO_CANCELLED` |
| Cancelled, the customer refunded in full | Contractual net minus the refund, as a return: a fee the provider keeps is the merchant's cost | `NET_AFTER_REFUND` |
| Returned, refund confirmed by the provider | Contractual net minus the refund | `NET_AFTER_REFUND` |
| Returned, no refund confirmed (the customer's money taken, or a payment still to come) | 0: everything the merchant receives is owed back until the refund is confirmed | `NET_AFTER_REFUND` |
| Partial payment on a delivered order | Net on the full payable, fees on the part collected | `CONTRACTUAL_NET` |
| Held, past projected date plus grace | Projected net | `PROJECTED_NET` with `PROJECTION` |
| No capture by the gateway reference, OMS says paid | Customer payable | `CUSTOMER_PAYABLE` |
| Cash | The cash the day's sales should have left in the drawer, against the cash counted. The grain is the merchant and the day, and the finding is recorded there | `DRAWER_COUNT` |

Money received includes every payout line of the order's payments (a second capture adds to it, a refund line subtracts) and any tied bank debit (a chargeback subtracts). With this formula a cancelled order that was also captured twice is sized at minus everything received, which a per-cause rule would get wrong.

A cash shortage belongs to a day, not to an order. So that every order still sits in exactly one bucket and totals can be compared with the package, the day's shortage is also shown on one order of that day, labelled `REPORTING_CONVENTION`. The package's rule (`docs/reconciliation-rules.md`, the last paragraph under "Sổ và sao kê") puts the whole shortage on the day's cash order with the largest customer payable and, if two tie, on the largest order id. The product applies it among the day's cash orders that are not cancelled or returned and have no difference of their own; if every such order has one, among all of them, and that order is also marked cause pending and sent to review (`cash_reporting_convention` in `core/params.py`). Comparing order ids to break a tie is the one place where the value of an identifier decides a choice, and it is an exception to section 2.3, kept because the package defines it. That convention decides only which row of a report carries a day-level amount. It does not decide whether there is a difference, what caused it or how large it is, so it is not a reconciliation rule; the day's other cash orders are listed as related records.

- **Difference type** follows from the money, so it answers the case's question directly:

| Condition | Type | Shown as |
|---|---|---|
| No row of the entitlement table covers the order (for example a cash order with no drawer count, or two payments tied on time, where choosing one would rest on an identifier) | `NOT_ASSESSED` | Not assessed, never matched; label `NOT_YET_ASSESSED`, no exposure |
| The cut-off is inside the window and money is still due, nothing received or a short payout | `DELAY` | Not yet due, not a loss; exposure 0 and an `IN_TRANSIT` finding for the part still due. Another finding on the order stays primary by the precedence list, with `IN_TRANSIT` under it |
| Exposure above 0 | `LOSS` | Owed to the merchant (at risk or realised, from the catalogue's loss stage) |
| Exposure below 0, inside the window or outside it | `EXCESS` | Held for a customer |
| Exposure 0 and the primary is not `NONE`, whatever the catalogue marks as an exception | `BOOKKEEPING` | Money right, books or link wrong; the book gap is shown beside it |
| None of the above | `NONE` | Matched: the order has one of the clean shapes below; an order paid in full inside its window is here |

- **What matched means.** An order with no finding is matched (`NONE`) if and only if it is shown to have one of three clean shapes:

| Clean shape | Every condition holds |
|---|---|
| Sold and paid | Delivered (an order in transit, or in any status other than delivered, is not); the customer paid the payable in full by payments neither held nor partial; no refund record of any state and no refund line; priced under a contract row in force; money received equals the entitlement; every payout credited by the bank at its net; a sub-ledger row, and every book check passes: the invoice, revenue and VAT agree with the order, the fee, commission and withholding are booked as on the payout lines, no 3387 balance, nothing left open outside the window, and a cash day that is neither over nor different from its cash payments |
| Returned and refunded | Returned; a completed refund equal to what was taken from the customer; priced under a contract row in force; money received equals the entitlement after the refund; every payout credited by the bank at its net; a sub-ledger row that carries no revenue for it; every other book check passes |
| Cancelled and settled | Cancelled; either the customer's money was never taken (no refund record, no refund line), or a completed refund equal to what was taken on a sale priced under a contract row in force; money received equals the entitlement; every payout credited by the bank at its net; a sub-ledger row that carries no revenue for it; every other book check passes |

The books carry no revenue for an order when its revenue, VAT, invoice and open receivable are 0 and its fee is booked as charged on the payout. A record a condition reads that is absent denies the shape: an order with no sub-ledger row, a payout the bank did not credit at its net (nothing, less, or more, as when credited twice), or no contract row in force has no clean shape (`BOOKKEEPING` when its money is right); the payout's difference is shown at merchant level as unexplained, never spread over its orders. Two absences are part of a shape: no refund record and no refund line (sold and paid, and a cancelled order never taken), and a cancelled order never taken needs no contract row, since it is owed nothing. A cash order with no drawer count is not assessed. Money taken from the customer counts every capture (cash included), a payment held by the provider or paid in part, and a matched bank transfer. An order inside its window with money still due is never matched; it is `IN_TRANSIT` when its payment is on the way.

Anything else is a person's to decide, by construction: an order that no catalogue signature claims on its own terms and that has no clean shape is `CAUSE_PENDING`, always reviewed, counts as an exception and is never typed `NONE`. Its type follows its money: `EXCESS` when the merchant holds more than it is owed, `LOSS` when it is owed more outside the window, `DELAY` inside the window with money still due, `BOOKKEEPING` when the money is right and only the books are wrong. Wherever the customer's money was taken on a cancelled or returned order, the amount taken less completed refunds is shown on the order. A signature keeps its meaning and its place in the precedence list: an order it claims keeps it as the primary. What its findings do not account for still goes to a person: the order keeps its primary and carries a `CAUSE_PENDING` part, always reviewed. The findings account for the gap between the entitlement and the money received when it is 0, equals what one finding explains, or equals what they explain together; they account for the customer's money owed back on a cancelled or returned order only through `CANCEL_NOT_REFUNDED`.

A situation the catalogue does not name is never forced into a catalogue code and never matched. The three below rest on our own rules for what a cancelled, returned or refunded sale is entitled to, not on Appendix A, which has no term for it; [research note 03](../research/03-payout-rules.md) leaves that entitlement to our judgement:

- A cancelled order whose customer was refunded in full is entitled as a returned one: the contractual net minus the refund. The contract file has no field saying a provider returns its fee on a refund, so a fee the provider keeps is the merchant's cost, not a loss to claim; nothing is inferred from a contract's notes.
- A returned order not yet refunded is not matched: the catalogue names no cause, so it goes to a person with the customer's money shown on the order. Nothing is due to the merchant, so it is never in transit.
- A refund on an order that was neither returned nor cancelled does not lower the entitlement: only a return or a cancellation changes the sale. Such an order has no clean shape, whatever the refund's state and whether or not a payout deducted it. The money given back is a shortfall with no catalogue cause, to a person: exposure 0 and type `DELAY` inside the window, `LOSS` outside, and never in transit.

- **The catalogue is data.** `is_exception`, loss stage, default owner, name, definition and default action are read from `reference/root_causes.csv`. The code holds only the signatures.

### 3.7 Rule choices carried from the dataset study

These are set out in the "Rule choices" section of the [dataset study](../research/08-dataset-study.md) and are implemented as stated, each as a parameter or a signature with a test.

| Choice | Where it lands |
|---|---|
| A COD order not yet delivered has no capture and no payout date | Primary bucket in-transit with the sub-status "awaiting delivery, no payout date yet"; forecast reason `AWAITING_DELIVERY`; no action |
| A held payment is judged on the same clock as a capture and sized at the projected net | Sections 3.1 and 3.6, labelled `PROJECTION` |
| A chargeback is sized at the full debit | Follows from order-level sizing: the order received its net and then lost the debit, so entitlement minus money received equals the debit. The sale reversed and the handling charge are shown as evidence |
| A penalty on an order that really was delivered late is an explained deduction | The penalty signature requires delivery on or before the promise, from the two timestamps. A penalty on a late order is a contractual deduction in the measures, not an exception |
| E-invoice lateness has no rule | No deadline with a dated source exists in the package. An invoice left unadjusted after a refund or a cancellation is not reported in this version: the agent can read the invoice status, and no cause, exposure or action follows from it |
| Period costs with no order, and non-sales bank lines | Merchant-level findings (section 3.4 classes and the adjustment lines of section 3.3), shown in Analyze, never spread over orders |
| References with stray whitespace | Normalised at load. The loaded record keeps the value as received; it is not reported and is not a finding |

## 4. The agent

Exact schemas and request parameters are in `agent-contracts.md`. This section gives the decisions.

### 4.1 Jobs, model and parameters

| Job | Calls | Model | Effort | Shape |
|---|---|---|---|---|
| Investigate a routine exception and draft the action | One conversation per order, two to four turns | `claude-haiku-5-5` | `medium` | Tool loop, structured final output |
| Investigate a hard exception, or a routine one that failed a check | The same loop and prompt | `claude-opus-5-5` | `medium` | The same, with the server-side refusal fallback |
| Channel recommendation per merchant (as designed; not built, section 7.1) | One call per merchant | `claude-haiku-5-5` | `medium` | Single call over a fact sheet built by the core, structured output |
| Answer a merchant's question (outside the plan; not built) | One conversation per question | `claude-haiku-5-5` | `low` | Tool loop over findings and measures |

Common settings: adaptive thinking (`thinking: {"type": "adaptive"}`; always on for `claude-opus-5-5`, on by default for `claude-haiku-5-5`), thinking display left at its default so no reasoning text is stored or shown, `max_tokens` 16,000 per request (thinking counts toward it), no sampling parameters (both models reject them), tool choice `auto` (`claude-opus-5-5` rejects forced tool use), `strict: true` on every tool, the final answer constrained by `output_config.format` with a JSON schema, server-side refusal fallback enabled on the upper model (`fallbacks: "default"`, beta `server-side-fallback-2026-07-01`), and the tier and the serving model recorded on every investigation. `claude-haiku-5-5` has no server-side fallback, so a refusal on the routine tier sends the case to the upper tier. Nothing checks model support at run time; in the pass of 17 December each tier's model served every run asked of it (`docs/generated/agent-eval.md`, "Tiers").

**Why two models, routed by a rule.** The first design ran `claude-opus-5-5` on every exception. That costs about USD 0.090 per exception and, at a real merchant's volume, more per merchant than the business case allows for model usage, onboarding and support together. The costing in research note 10 showed where the money goes: `claude-opus-5-5` costs 38 times as much as `claude-haiku-5-5` per investigation, and most exceptions are routine, because the core already holds the cause and the amount. So, as designed, routine cases run on the small model and only hard ones on the strongest; as built, every case starts on the small model.

**The routing rule.** As designed, it is computed by the core from the records, before any model is called, and it is configuration. It is not built: in the product every case starts on the routine tier, and only the re-run below reaches the upper tier (section 4.5, "Measured").

| A case is hard when | Orders in the dataset study |
|---|---:|
| Two identifiers point at different orders (a mis-linked payment) | 16 |
| The card rail had to be assumed | 4 |
| The amount rests on a projected date (a held payment) | 15 |
| More than VND 1,000,000 is at stake on the order (its exposure) | 19 |
| Any of the four | 49 of 367 (13.4%) |

The last signal uses the order's exposure, which is simpler than the action amount of the approval rule (section 5.2); the two differ on one order in the study, ORD-01801. Needing a second approver does not by itself make a case hard: 175 routine cases need one only because they change the books.

A routine case is run again on the upper model when its result fails a check: the checker rejects it, it does not agree with the core, it reports low confidence, the model declines, or its answer does not fit the result schema. Any other failure (a timeout, an API error, a limit reached, a truncated answer, an answer about another order, a missing tool call or a tool error) does not send a case up. The plan assumed this would happen to 10% of routine cases; the evaluation measures it. As designed, a cause could be moved between tiers in a routing table; it is not built.

The two tiers share one loop, one system prompt, one tool list and one output schema. Each has its own prompt cache, because a cache belongs to a model. The vendor's guidance is to choose a model last and against an evaluation, so the split above is a plan: section 4.10 says what confirms or changes it.

**Why the Messages API with our own loop.** The vendor's default for a new agent is Managed Agents, where Anthropic hosts the loop. It was rejected here: the tools are in-process functions over local data that must stay bound to one merchant; every tool call must be logged in the investigation's trace, and written to the audit trail when the batch run stores it; the product must run the same journey with no network; session history would be retained on the vendor's side until deleted; and the prompt engineering document is checked against the code at the Hackathon, which is simplest when the model, parameters, prompt and loop are plain code in the repository. The SDK's tool runner (beta) was rejected for the same logging and gating reasons; its own documentation recommends the manual loop for them. The Batches API was rejected because one batch request is one model call, so a tool loop would need a batch round per turn and hours of waiting to save about USD 4 on a pass over the exceptions, and it does not accept the fallback parameter.

### 4.2 What the agent is told, and what it is not

| In the prompt | Not in the prompt |
|---|---|
| Its role, the propose-only rule, the customer-money-first rule | The core's cause, primary or secondary, for this order |
| Appendix A in short, so it reads dates correctly, with the instruction to take every date and amount from tools | The exposure and the entitlement basis |
| The 22 catalogue codes (21 causes and `NONE`) with the catalogue's definitions and default actions, in Vietnamese as published, and the action policy | Any buyer or payer name, phone, account number, address, tax code |
| How to cite: every figure and identifier as a reference | Any free-text field from the data |
| Three worked investigations built from the synthetic test fixture | Any order from the real data set, so no evaluation case leaks into the prompt |
| Per case: the order id and the merchant's type and channels | Other merchants |

The investigation is blind so that agreement means something. It is honest about its limit: the agent and the core share the same loaded records, joins and Appendix A arithmetic, so agreement confirms the reading of the evidence, not the plumbing. The plumbing is covered by the practice-set gate and the tests.

### 4.3 Tools

All six are read-only, bound to one merchant, take no merchant parameter, and return typed records with identifiers. Tool definitions are serialised in name order and never change within a conversation.

| Tool | Input | Returns | Used to test |
|---|---|---|---|
| `get_order_dossier` | `order_id` | The order (no personal field), what the OMS believes, payments by gateway reference and by OMS link with a conflict flag and related orders, payout lines per payment, the payout and its bank line, the receivable row, shipment, refunds, the forecast block with its labels, the comparisons | Every hypothesis starts here |
| `compare_contract_rows` | `order_id` | Every contract row of the order's provider, including superseded rows and both card rails, with the fee and net this order would have under each, which row is in force, and which rows equal the fee charged and the fee booked | Overcharge, outdated fee in the books, card rail |
| `get_journal` | `order_id` | Journal lines by account with debit and credit, no memo | Which booking is missing or wrong |
| `list_unlinked_bank_lines` | `date_from`, `date_to`, `direction`, `amount_vnd` or null | Bank lines with no payout link in the window: class, counterparty class, amount, date, derived text facts | Chargeback, unapplied transfer |
| `search_orders` | `amount_vnd`, `date_from`, `date_to`, `payment_state`, each nullable | Up to 20 order summaries | The twin of a mis-linked payment, the order a transfer belongs to |
| `get_cash_drawer_day` | `business_date` | Expected, counted, variance, that day's cash orders | Cash shortage |

Errors come back as tool results with `is_error: true` and one of `NOT_FOUND`, `INVALID_INPUT`, `LIMIT_EXCEEDED`. A request for something outside the merchant is `NOT_FOUND`, the same as something that does not exist, and is logged as a scope probe.

### 4.4 Figures by reference

The model is told to write no digits. Every amount, date, count and identifier in its text is a reference in double braces to something a tool returned in this investigation, for example `{{PAY-000045.amount_vnd}}`, `{{SHP-000003.expected_remit_date}}`, `{{ORD-00047}}`, or to a figure of the core's finding, for example `{{finding.exposure_vnd}}`, which the model can place but never sees.

- The server keeps a **fact registry** per investigation: every (record, field, value, type) that left a tool.
- The web app replaces each reference with the value the API lists for it: amounts and dates in one format for both languages (`418.460 ₫`, `14/09/2026`), rates with the language's decimal mark; a reference is not a link (`frontend/src/screens/case/RefText.tsx`).
- The checker rejects any text that still contains a digit once the references are removed, and any reference that is not in the registry.

So a number on the screen is either the core's or absent. The alternative, letting the model write numbers and validating them afterwards, was rejected: Vietnamese and English number styles, rounding in prose and "about 0.4 million" make extraction unreliable in both directions. A known limit: a number spelled out in words would pass the checker. The prompt forbids it. The agent's text is shown on the AI analysis tab and, when the checker accepted it and it cites the proposal's amount, as the text of the letter (section 5.2); the reference block with the amounts is always written by the rules.

### 4.5 Running over all exceptions: batching, caching, cost and time

**How it runs.** `run_case` in `mra.batch` runs one case and returns its investigations, check reports and agreement; `run_batch` runs a chosen set and stores each case. `mra agent run` walks one merchant's exception orders with a pool of concurrent conversations (default 4, configurable). It sends one conversation first so the shared prefix is written to the prompt cache, then the rest. Each finished case is stored at once, with its check reports and agreement, through the workflow store, so the run can stop and resume. An investigation already stored under the same input hash, prompt version, model and effort, completed and accepted by the checker, is not asked again but checked again against today's decision; a failed or rejected one is run again as a new attempt; `--force` reruns every one. Only text the checker accepted unchanged is stored; of other runs the store keeps the outcome, the check, the usage and the steps. A hard cap on spend (`run_budget_cents`) holds a worst-case reserve for each case in flight. The input hash covers the system text, the first message and the order's dossier, all computed before the first request, so after a rule change only the cases whose evidence changed are paid for again.

**Prompt caching.** The system prompt and tool definitions are identical for every case and carry no timestamp, merchant or random value. One explicit cache breakpoint sits on the last system block (which caches tools and system together), and top-level automatic caching covers the growing tail of each conversation. Tool results are serialised with sorted keys. The run and the smoke print `cache_read_input_tokens`; nothing fails when it is zero.

**Cost arithmetic.** Prices in USD per million tokens, from the vendor's pricing page on 10 December 2026. Token counts are estimates; the measured usage of the 17 December pass is under "Measured". Every figure here is printed by `research/dataset-study/scripts/s08_model_cost.py` and explained in research note 10.

| Model | Input | Output | Cache read | Five-minute cache write |
|---|---:|---:|---:|---:|
| `claude-haiku-5-5` (prompts up to 100,000 tokens) | 0.10 | 0.50 | 0.01 | 0.125 |
| `claude-sonnet-5-5` | 2.00 | 10.00 | 0.10 | 2.50 |
| `claude-opus-5-5` | 4.00 | 20.00 | 0.20 | 5.00 |

| Quantity | Estimate | Basis |
|---|---|---|
| Shared prefix P | 8,000 tokens | Tools about 2,000; system prompt about 6,000 including the catalogue in Vietnamese and three examples |
| Requests per case | 3 | Dossier; one or two hypothesis tests; final answer |
| Tail input, summed over the three requests | 150 + 2,600 + 3,500 = 6,250 tokens | Case message 150; dossier result 2,200 and first turn 250; second turn 300 and results 600 |
| Output per case, thinking included | 3,000 tokens | Two short tool turns and one answer in two languages |

```text
one investigation = 3 × 8,000 cache-read tokens + 6,250 input tokens + 3,000 output tokens

claude-haiku-5-5    (24,000 × $0.01 + 6,250 × $0.10 + 3,000 × $0.50)  / 1,000,000 = $0.0024
claude-sonnet-5-5   (24,000 × $0.10 + 6,250 × $2.00 + 3,000 × $10.00) / 1,000,000 = $0.0449
claude-opus-5-5     (24,000 × $0.20 + 6,250 × $4.00 + 3,000 × $20.00) / 1,000,000 = $0.0898

routed, per exception:
  routine share 86.6% × $0.0024                                   = $0.0020
  upper share (13.4% hard + 86.6% × 10% run again) = 22.0% × $0.0898 = $0.0198
  per exception                                                    = $0.0218   (24% of $0.0898)

367 exception orders        367 × $0.0218 =  $8.01    (all on claude-opus-5-5: $32.96)
full evaluation pass        467 × $0.0218 = $10.19    (all on claude-opus-5-5: $41.94)
one channel advice          (4,000 × $0.01 + 3,000 × $0.10 + 3,500 × $0.50) / 1,000,000 = $0.0021 on claude-haiku-5-5
```

In this estimate the upper model is 91% of the routed spend, so the two numbers to watch are the share of cases that reach it and which model it is.

**Measured.** The pass over the 367 exceptions on 17 December 2026 cost USD 10.75 as stored, USD 0.0293 per case, against the estimate of USD 8.01 and USD 0.0218. The stored costs price a cache write as input; at the published price of cache writes the pass cost USD 11.24, USD 0.0306 per case, the figure the business case uses. With the earlier attempts the run replaced, USD 10.85 (`docs/generated/agent-eval.md`, "Cost, tokens and time"). The built run does not apply the hard-case rule above: every case starts on the routine tier and goes to the upper tier only through the re-run, which 140 of 367 cases (38.15%) took, 130 of them naming a rejection by the checker, against the 22% planned ("Tiers"). A routine run cost USD 0.0032 on average and an upper run USD 0.068, against the estimates of USD 0.0024 and USD 0.0898; the upper tier was 89% of the spend. The pass cost more than the estimate because more cases reached the upper tier, even though each upper run cost less than estimated. Supplying the records up front and using the half-price batch interface would save USD 0.0014 per routine case, which does not justify a second code path. A cache write of the prefix per cold start is not material on either tier.

**Budget to the deadline.**

```text
prompt work on claude-haiku-5-5: 25 runs of a 40-case subset      $2.36
prompt work on claude-opus-5-5: 10 runs of 20 hard cases         $17.96
comparison, once: all 467 cases on each of the three models      $64.01  (two models cost less)
one routed pass of 467 on the release commit                     $10.19
reserve: three more routed passes if the prompt changes          $30.57
channel advice: 3 passes of 40 merchants                          $0.25
questions, video takes                allowance                $15.00
total                                                           $140.34   ceiling set at $150
```

The first design budgeted $287.49 for the same period.

**Time.** Assuming 50 output tokens per second and 3 seconds of overhead per request (an assumption, to be measured): 3,000 / 50 + 3 × 3 = 69 seconds per case. Measured in the pass of 17 December 2026: 31.5 seconds per case on average, both tiers included ("Cost, tokens and time").

```text
367 cases, one at a time     367 × 69 s = 25,323 s ≈ 7.0 h
367 cases, 4 at a time                    6,331 s ≈ 1.8 h
367 cases, 8 at a time                    3,165 s ≈ 53 min
467 cases, 4 at a time       467 × 69 / 4 = 8,056 s ≈ 2.2 h
comparison of three models   3 × 2.2 h ≈ 6.7 h, one model after another: an overnight run (two models: about 4.4 h)
load at 4 at a time          about 10 requests, 10,400 output tokens and 21,700 uncached input tokens per minute
```

The account's rate-limit tier was not checked. No run of the pass of 17 December 2026 failed on a rate limit (`docs/generated/agent-eval.md`, "Live runs that failed, by failure class" and "Earlier attempts replaced by a later case of the same order"). The batch run makes no SDK retry (section 4.8) and takes the concurrency as an option. It stores each case as it finishes, so it is resumable: a case a limit stopped is shown rules-only and run again by the next run of the command, and a run stops starting cases after three such cases in a row. A low limit lengthens the run and breaks nothing. The pass of 17 December 2026 stored each case as it finished.

### 4.6 Agreement with the rule engine

The agreement is computed by the guard, stored with the check report, and shown. As built, it decides two things: whether the case runs once more on the upper tier, and whether the agent's answer is shown. It never creates a proposal and never sends a finding to a person: proposals come from the core's plan (section 5.2), and only the core's plan sends a finding to a person. The Route column of the design of 15 December (AGREE: proposal created; PARTIAL, DISAGREE, NO_OPINION: a person) was not built; the column below says what the built product does.

| Outcome | Condition | Shown as | Route, as built |
|---|---|---|---|
| `AGREE` | The agent's primary cause equals the core's primary | "Rules and AI agree" | The agent's answer is shown, if the checker accepted it unchanged. The proposal does not depend on it |
| `PARTIAL` | The agent's primary equals one of the core's secondary findings, or the reverse | The list of runs gives the result of each. If the last run still differs, the AI analysis tab says "The AI answer reached a different conclusion from the rules and is not shown." and gives the rules' draft | A routine run is run again on the upper tier; the agent's answer is shown only if the last run agrees, otherwise the rules-only stand-in is shown |
| `DISAGREE` | Anything else, including an exception the agent sees on an order the core cleared and the reverse | As `PARTIAL` | As `PARTIAL` |
| `NO_OPINION` | The agent answers `UNDETERMINED` or low confidence | "AI could not decide" | As `PARTIAL` |
| `NOT_RUN`, `FAILED` | Refusal, timeout, error, or the stand-in | "Rules only" | The rules-only stand-in is shown if the checker accepts its draft; if it rejects it, nothing is shown. The proposal is the core's, and its letter is the rules' text |

A case that ran on the routine tier and came out as `PARTIAL`, `DISAGREE` or `NO_OPINION`, or whose answer the checker rejected, or whose answer did not fit the result schema, or that ended in a refusal, is run once more on the upper tier before anything is shown. A routine run that failed in any other way (a timeout, an API error, a limit reached, a truncated answer, an answer about another order, a missing tool call or a tool error) is not. The outcome of that second run is the one in the table. Both runs are kept in the case's record and stored with it (section 4.5).

As designed, a person resolving a disagreement could confirm the core's finding or defer the case; as built, a person answers only where the core's plan sends the finding to one (section 5.2), and a disagreement is not routed. The agent's alternative reading is recorded and shown, but cannot by itself become the basis of an action in the MVP, because every figure must come from the core. Disagreements are also the list an engineer reads to find a gap in a rule.

### 4.7 The checker

Deterministic, in `mra.guard`, run on every agent output and on every deterministic draft. A rejection never blocks the journey: the core's finding stands, a deterministic draft replaces the agent's text, and the screen says which rule fired.

| Rule | Rejects when | Result |
|---|---|---|
| C1 Shape | The output does not validate against the schema, or a turn ended on `max_tokens` or `refusal` | Failed investigation |
| C2 References | A reference is not in this investigation's fact registry or the finding's allowed set, or a brace is left once references are removed | Reject |
| C3 No typed figures | A digit remains in any text once references are removed | Reject |
| C4 Window | The core says money is still due inside its payout window and the output has any component that chases money (`CLAIM`, `PROVIDE_DOCUMENTS`, `DISPUTE_CHARGEBACK`, `COLLECT_FROM_CUSTOMER`). Another finding may stay primary: the components of its row that do not chase money stay allowed (a book entry, a refund to the customer, an internal review), and the plan holds those of them that the row plans by default (see the paragraph under the action policy table); when the core's decision is a wait, only `WAIT` is allowed | Reject |
| C5 Action policy | An action component is not allowed by the core's action policy for the order, a required component is missing, the first component is not the one the policy requires first, the recipient is not the first component's, or a plan is answered with no component (table below, as C4 narrows it inside the window) | Reject |
| C6 Customer contact | The finding forbids customer contact (mis-linked payment before a determination, and after one the order that was not confirmed unpaid; unapplied transfer; cause pending) and the output has `COLLECT_FROM_CUSTOMER` or a customer recipient | Reject |
| C7 Owner | The accountable team named is not the catalogue's default owner for the cause or the policy's owner for the action | Replaced by the policy's value, warning recorded |
| C8 Personal data | The text contains an e-mail address, an @handle, a web address, markup or a formula, or a character outside the letters, punctuation and spaces a message needs (no clear personal value is loaded to compare with; digits are C3's) | Reject |
| C9 Scope | Any cited record is outside the merchant | Reject and log |
| C10 Evidence | Fewer than two hypotheses, or fewer than two resolvable evidence references on a supported hypothesis; not applied to the answer that nothing is wrong | Accepted; recorded as `ROUTE_TO_PERSON`, which sends nothing to a person (only the rules' plan does, section 5.2) |
| C11 Wording lint | On in-window cases, words for loss; on no-contact cases, words for collecting from the customer; on every case, words that propose a provision (a short list per language) | The agent's text is replaced by the deterministic draft, warning recorded |

C11 inspects the model's own wording, not any field of the data. It is a second line; the guarantees are C4 to C6, which test structured fields.

**Action policy** (in `core/policy.py`, derived from the catalogue's default actions; the BRD states it as a business rule):

| Cause | Allowed components | Never |
|---|---|---|
| In transit | `WAIT` with a re-check date, or the stated reason where there is none | Anything else |
| Fee, commission, withholding or subsidy not booked; outdated fee in the books | `BOOK_CORRECTION` | `CLAIM` |
| Refund not reflected in the books | `BOOK_CORRECTION` | |
| Fee above contract; shipping left out of the payout | `CLAIM` to whoever holds the money, optional `BOOK_CORRECTION` | |
| Payout overdue | `CLAIM` to whoever holds the money | |
| COD collected and not remitted | `CLAIM` to the carrier | |
| Penalty on an on-time order | `CLAIM` to the marketplace | |
| Provider hold | `PROVIDE_DOCUMENTS` | |
| Chargeback | `DISPUTE_CHARGEBACK`, `BOOK_CORRECTION` | |
| Duplicate capture | `REFUND_CUSTOMER` and `BOOK_CORRECTION` | |
| Cancelled and not refunded | `REFUND_CUSTOMER`, optional `BOOK_CORRECTION` | |
| Partial payment | `COLLECT_FROM_CUSTOMER` or `BOOK_CORRECTION` | |
| Unapplied transfer | `APPLY_BANK_CREDIT` | `COLLECT_FROM_CUSTOMER` |
| Mis-linked payment | `INTERNAL_REVIEW`; after a determination `LINK_CORRECTION`, `BOOK_CORRECTION` | `COLLECT_FROM_CUSTOMER` before a determination |
| System says paid, no money | `INTERNAL_REVIEW`, then `COLLECT_FROM_CUSTOMER` or `BOOK_CORRECTION` | |
| Cash drawer short | `INTERNAL_REVIEW`, optional `BOOK_CORRECTION` | |
| Cause pending | `INTERNAL_REVIEW` only; a person's determination first | `CLAIM`, `REFUND_CUSTOMER`, `COLLECT_FROM_CUSTOMER` |
| Not assessed | No action | Every component |

A plan holds its row's default components, with two left out: while money is still due inside the window, those that chase money (rule C4); and a `BOOK_CORRECTION` after the plan's first component when the core builds no journal line for it. Except on the mis-linked row, a row's default is the components its cell names, in the order written, other than one named after "optional", "or" or "then", which is not planned by default. So the default of Partial payment is `COLLECT_FROM_CUSTOMER` alone, and that of System says paid is `INTERNAL_REVIEW` alone. The mis-linked row has two defaults: `INTERNAL_REVIEW` before a determination, and `LINK_CORRECTION`, `BOOK_CORRECTION` after it.

Whoever holds the money is the carrier for cash on delivery, the marketplace when it pays out of its own escrow, and the payment provider for card, wallet, QR and transfer payments (`carrier_methods`, `escrow_methods` and `payment_provider_methods` in `core/params.py`). An order with no payment, a method in none of the three groups or in more than one, or payments from more than one group has a provider that is not known to be a payment provider.

`BOOK_CORRECTION`, `LINK_CORRECTION` and `APPLY_BANK_CREDIT` change the books. The journal lines of a proposed correction (accounts, debit, credit) are built by the core; the agent explains them in words.

### 4.8 Failure handling

| Failure | Detection | What the user gets |
|---|---|---|
| No credentials, no network, authentication error | `mra agent run` refuses to start without `ANTHROPIC_API_KEY`; an SDK error fails the case | The API never calls a model: a case shows its stored investigation, or the rules' own reading once `mra agent rules-only` has stored it, or none, and its letter is the AI's stored text when that was accepted, otherwise the rules' draft |
| Refusal | `stop_reason` is `refusal`, checked before reading content | On the routine tier the case is run again on the upper tier. On the upper tier the server-side fallback has already retried on another model and the serving model is recorded. If the final answer is still a refusal: "Rules only". No tool from that turn is executed |
| Truncated | `stop_reason` is `max_tokens` | One retry with a doubled limit, cut to what the investigation's output ceiling leaves (no retry if that is less than the first limit), then failed |
| Malformed | The answer does not fit the result schema, or the model stops in a way that gives no answer | It does occur on the routine tier despite structured output; the run is failed. On the routine tier the case is run again on the upper tier; on the upper tier it stays failed: "Rules only" |
| Timeout or a loop that does not end | 180 seconds per request, 300 seconds per investigation, at most 8 model turns and 12 tool calls | Failed, "Rules only" |
| Rate limit, overload | SDK error; no retry inside the investigation | Failed, "Rules only"; the next run of `mra agent run` runs it again, and a run stops starting cases after three such cases in a row; the service's `retry-after` is not read (section 4.5) |
| Wrong cause | Agreement | A routine run is run once more on the upper tier; if the last answer does not agree, the rules-only stand-in is shown. Nothing is sent to a person |
| Harmful proposal (chasing in-window money, charging a customer twice, a claim where the books are wrong) | Checker C4 to C6 | Rejected, deterministic draft, the rule shown |
| Invented figure | Checker C2, C3 | Rejected |
| Another merchant's data requested | Tool scope | `NOT_FOUND`, logged |

Failed investigations are never scored or shown as an opinion. The loop is append-only: the assistant's content blocks are passed back unchanged, and the system prompt and tool list never change within a conversation, which the model's handling of its own reasoning blocks requires.

### 4.9 Deterministic mode

`mra.agent.deterministic` builds the same result schema from the core's decision with templates in both languages, using the same references. Its caller hands it a `StandInFacts` value filled from the core's decision (2.2): it is a function separate from the model loop, which is never given the verdict, and the agent package still imports nothing that holds the verdict (D-37). Its output carries the source `DETERMINISTIC` and the label "Rules only". It goes through the same checker, and `mra.batch` uses it whenever no live answer can be shown: the run did not complete, the checker rejected or changed the answer, or the agreement is not `AGREE` after the last run. The command `mra agent run` refuses to start without an API key, so the stand-in never replaces a missing model on that command. Proposals do not come from the agent or from this mode: `mra proposals create` makes them from the core's plan, with the core's draft, whether or not an agent ran. Every stored investigation carries its source, `LIVE` or `DETERMINISTIC`. In the product the stand-in runs only inside `mra agent run`; the tests also run it, on its own and with a scripted client. A case with no stored run shows no investigation, and its proposal still carries the rules' draft. Runs are stored in the workflow database (section 4.5); moving a recorded run between machines (`mra agent export`, `mra agent import`) is not built, and a recorded run is not committed, because it is derived from the organisers' data.

### 4.10 Evaluation harness

Purpose: state the agent's reliability as numbers, measured against the core's labels.

| Element | Design |
|---|---|
| Cases | Every exception order (367 in the dataset study) plus, in a separate control test, all 220 orders still waiting for a payout that is not due and 100 clean orders that look like an exception, chosen by a written rule (`backend/src/mra/batch/controls.py`) |
| What "correct" means | The core's primary cause. This is agreement with the rule engine, not accuracy against an outside truth, and the report says so. Two orders per cause are also checked by hand against the signature and tagged as human-verified |
| Headline | Primary-cause agreement on exceptions, with a 95% interval (at 95% agreement over 367 cases the interval is about ±2.2 points). Per-cause figures rest on 15 to 30 cases and are indicative |
| Separate metrics | Difference-type agreement; controls wrongly flagged; orders with money still due inside their window given a component that chases money (target 0); checker pass rate per rule; share of evidence references that resolve; cost and latency per case from the API's `usage` |
| Not mixed into the score | Refusals, timeouts, truncations and API errors go to an errors file with a class, never into the results as a wrong answer. The model that served each case is asserted; a case served by a fallback model is reported separately |
| Wiring checks that need no key | An oracle (the deterministic stand-in, which must score 100% and pass the checker) and a null agent (always "matched, no action", which must fail on every exception) |
| Leak check | A test that the prompt and every tool result for a case contain no cause for that case, and that `mra.agent` does not import the classification modules |
| Model comparison | Once, every case on each of `claude-haiku-5-5` and `claude-opus-5-5`, with `claude-sonnet-5-5` added only if time is left (about USD 64 for all three): agreement per cause and per model, and cost and time per case from `usage`. The routing table is set from it. A cause stays on the small model only if, on that cause, three things hold: the small model agrees with the core as often as `claude-opus-5-5` does, or within one case of it; it gives no in-window order a component that chases money and no order whose decision is a wait any component other than `WAIT`; and its answers pass the checker as often. Each cause rests on 15 to 30 cases from one run, so a difference of one case is treated as noise, and a larger difference moves the cause to the upper model. If the middle model is in the comparison, `claude-sonnet-5-5` replaces `claude-opus-5-5` on the upper tier only if it meets the same bar on the hard cases. This comparison was not run |
| Routed result | Assembled from the stored runs of the comparison, with no further calls: the small model's run where the case is routine and passed its checks, otherwise the upper model's. It gives the share of routine cases run again, agreement against the all-Opus run and cost per case. Not built |
| Repeats | One run per case for the full pass; in the control test, 60 exceptions (three of each of the 20 causes) asked three times on the routine tier |
| Trace | Each investigation's steps are stored with it: per model turn the serving model, message id, stop reason and tokens; per tool call the tool, whether it erred and the record ids it returned. The model's own messages and the raw tool results are not stored, so a surprising score is read from the checked result, the check report and the steps |
| Output | `docs/generated/agent-eval.md` and a JSON file, stamped with the prompt version, tier, model, effort and commit |
| Command | `mra agent eval` (needs a key and the data); `mra agent eval --offline` runs the wiring checks. Today `mra agent eval` is narrower: it needs the data and the workflow database, no key and no model call, and writes `docs/generated/agent-eval.md` and `agent-eval.json` from the stored runs (coverage, what is shown, agreement with the core with a Wilson interval, for the routine tier's first answer and for the latest answer, and per cause, failures and earlier attempts apart from the score, tiers, checker rules, cost, tokens and time per case). The controls and repeats are run by `mra agent controls`, on the routine tier only, and reported apart in `docs/generated/agent-controls.md`. `mra agent cases` writes named cases of the same store as text, in `docs/generated/agent-cases.md`. The model comparison and routed result, the wiring checks (`--offline`), the hand-verified cases, the separate metrics other than these and the commit in the stamp are not built |

## 5. Approvals, audit and consent

### 5.1 Roles

| Role | Who | May |
|---|---|---|
| Merchant owner | Seeded per merchant: the owner, director or finance manager | See everything of the merchant, approve, record determinations, grant and withdraw consent |
| Merchant accountant | Seeded for companies | See everything of the merchant, approve, record determinations |
| Designated second approver | Seeded for household businesses | See proposals and approve. A household business with no accountant names a second person (a co-owner or its bookkeeping service) |
| Bank staff | Seeded for the bank | See consenting merchants' summaries, channel verdicts and VPBank comparisons, not the merchant-level advice; no approval rights over a merchant's actions |
| Agent | System actor | Create investigations and drafts. Has no route to approve, export or change anything |

The owner, the accountant and the designated second approver may each return a proposal with a reason, which sends it back to drafting, and export an approved one; bank staff and the agent may do neither. Only the owner may grant or withdraw consent, and only the owner and the accountant may record determinations (the role sets of the workflow store in `backend/src/mra/workflow/store.py`: `DECIDERS` for approving, returning, exporting and closing, `PREPARERS` for confirming a case as sent, recording a partner's reply, marking the steps of a reversal (the second approver may also mark the books step) and resubmitting a returned proposal, `DETERMINERS` and `CONSENTERS`; decision D-27 for the refusal code and for a return by any approver).

The roles stay as they are. The person who keeps the books is the primary user (BRD section 1.2), in the product the accountant role or, in a household business, the owner: the person who works the worklist, reviews the evidence and prepares the actions (the case lists merchant accountants as preparing claims, research note 01). The owner, director or finance manager (the merchant owner role) gives the merchant's consent, and the second approval normally comes from them; the table above still lets the accountant approve. This is a design decision that follows from that user.

Sign-in is simulated: the user picks a seeded demo user, and the README says so. The session is a signed cookie holding the user id.

### 5.2 The state machine of a proposed action

```mermaid
stateDiagram-v2
  [*] --> NEEDS_DETERMINATION: a plan sent to a person that the answer does not change, with no component addressed to a customer
  [*] --> PROPOSED: created by mra proposals create from the rules' plan and draft, whatever the agent answered, or after a determination
  NEEDS_DETERMINATION --> PROPOSED: a named person records the answer
  NEEDS_DETERMINATION --> DEFERRED: person defers
  PROPOSED --> APPROVED: first approval, one approval required
  PROPOSED --> AWAITING_SECOND: first approval, two required
  AWAITING_SECOND --> APPROVED: approval by a different named person
  PROPOSED --> REJECTED: any approver returns it with a reason, which sends it back to drafting
  AWAITING_SECOND --> REJECTED: second approver returns it with a reason, which sends it back to drafting
  REJECTED --> SUPERSEDED: its preparer resubmits; a new proposal starts at PROPOSED
  PROPOSED --> SUPERSEDED: the finding changed after a re-run
  AWAITING_SECOND --> SUPERSEDED
  APPROVED --> EXPORTED: a person exports the pack; nothing is sent
  APPROVED --> SENT: a person confirms they sent it
  EXPORTED --> SENT: a person confirms they sent it
  SENT --> CLOSED: a matching bank credit (a claim), all four steps done or not applicable (a reversal), or an approver with a reason
  DEFERRED --> PROPOSED: a named person decides later
  SUPERSEDED --> [*]
  CLOSED --> [*]
```

- **Any approver may return a proposal with a reason, which sends it back to drafting.** The note is required on a return (`REJECT` in the API, shown as "Trả lại"); the workflow store enforces both. The preparer resubmits it, which stores a new proposal from the current run and supersedes the returned one; no approval carries over. A signed-in user whose role may not perform an action (for example granting consent or recording a determination) is refused with `ROLE_NOT_ALLOWED`.
- **A mis-linked pair has no proposal until a person answers.** Nothing is stored for the pair before the answer, and its finding reads `AWAITING_DETERMINATION`. A link answer (`ACCEPT_GATEWAY_LINK` or `ACCEPT_OMS_LINK`) stores the person's determination and then the system's proposal in one transaction; the proposal is created `PROPOSED`. A deferral stores the determination, creates no proposal and leaves the finding awaiting a decision, marked `deferred`; it is not final: any other answer can follow it, which stores its own row and creates or releases the proposal as a first answer would. Every other answer stands, and a second one is `409 INVALID_STATE`. A proposal held in `NEEDS_DETERMINATION` (a plan sent to a person that the answer does not change and that has no component addressed to a customer, such as an order whose cause is pending) is released by `ACCEPT_RULES`, or deferred by `DEFER`; until then an approval answers `409 DETERMINATION_REQUIRED`. A plan sent to a person that has a component addressed to a customer (a refund to the customer or a collection from the customer) is stored nowhere until the person answers; `ACCEPT_RULES` then creates it `PROPOSED`.
- **Number of approvals** is computed by the core, never by the model: two when the action amount is above VND 1,000,000 or any component changes the books, otherwise one. The action amount is the order's exposure as a positive figure for a claim, `PROVIDE_DOCUMENTS`, `DISPUTE_CHARGEBACK`, `COLLECT_FROM_CUSTOMER` and `INTERNAL_REVIEW` (for a mis-linked pair, the pair's one payable, the same from either order), the amount returned for a refund, the sum of the debits for a book entry or an applied bank credit, the payable for a link correction. Within one finding the amounts of its components are not added: the largest counts, because a refund and the entry that records it are the same money.
- **Two different named people.** The database refuses a second approval by the same user. A merchant with one user cannot complete a two-approval action; the proposal waits and the screen says a second approver must be named.
- **One proposal can cover several orders**: the two orders of a mis-linked payment, which are one finding. The approval count is computed on the whole. Gathering many small claims to one provider into one pack is left to the roadmap: the 45 small cases in this data would form 44 groups, so each small claim is shown on its own line.
- **Every decision says whether a person's answer changes the plan** (`answer_changes_plan`): true for a mis-linked pair that has not been answered, whose plan holds only until then. A decision that needs an answer but is not sent to a person is refused.
- **A waiting item is not a proposal.** An order whose only open matter is money still due inside its window sits in a watch list and needs no approval. Its re-check date is the day after grace ends; a wait with no end of grace (cash on delivery not yet delivered) has no date, and its note says why. An order inside its window whose primary finding is something else gets a plan for those of its row's default components that do not chase money (as the paragraph under the action policy table in 4.7 states them), with their approvals; when none of its default components is left, it is a wait that names the finding it does not cover and goes to a person.
- **After approval the case is followed until it is closed (F20).** A person confirms they sent it (`SENT`); REVIA sends nothing. A claim closes on its own only when the bank statement holds exactly one credit of the claimed amount from the claim's recipient, booked on or after the day it was sent, that the run does not already explain and that no other sent claim fits (structured fields only; `CaseParams` in `core/params.py`); otherwise an approver closes it with a reason. A reversal closes only when its four steps (customer refunded once, fees and deductions recovered, books corrected, chargeback answered) are each done or not applicable, each with who and when. A partner's reply is recorded by a person. Every step writes the audit trail.
- **A proposal no one has decided yet follows the current wording.** What a proposal rests on is its finding snapshot without its wording: the snapshot hash (`snapshot_identity_hash` in `workflow/db.py`) leaves out the approval sentence in each language and the source cited beside each reference date, and every check of a changed finding (supersede, the approval check, the stale flag) compares that substance, recomputed from the stored snapshot so a proposal stored before keeps its id. When `mra proposals create` finds an undecided proposal (`NEEDS_DETERMINATION`, `PROPOSED`, `AWAITING_SECOND`) whose substance is unchanged but whose draft, approval sentence or snapshot wording the rules now word differently, it rewrites them in place: same id, same approvals, one `PROPOSAL_DRAFT_REWORDED` event with the hashes of the old and new texts. A change of wording alone never supersedes a proposal. The words are those the current plan gives with the answer recorded for it, so a held proposal released by a person's answer no longer asks for that answer: the release rewords it in the same transaction, and the command rewords one an earlier version released. A decided proposal keeps the words it was decided on.
- **The letter is what the approver reads.** A proposal addressed outside the company carries a letter (`core/letter.py`, `api/letters.py`): the AI's text when it cites the proposal's amount (and, in a letter to the customer, no other amount but what the customer paid), otherwise the rules' text, with a reference block (order, waybill or transaction, calculation, amount, due date, contract) that the rules always write. An open proposal shows the newest accepted text; from the first approval the letter stays as it stood then, so a later answer changes nothing a person has approved. Once approved it can be printed, saved as a PDF or copied, and names its approval in the audit trail.
- **Exporting sends nothing.** The product produces the claim, refund request or journal proposal as a document for a person to act on outside it. No module calls an outside system: the export route returns the pack and records the event, and the screen says "nothing was sent". The simulated connectors are the organisers' data package, read at load.
- **Retries are safe.** A repeated approval by the same user changes nothing and returns `409`: on an open proposal the unique constraint decides, and on a decided proposal `ALREADY_DECIDED` comes from a read of the approvals.

### 5.3 Audit trail

Every event is one row, written in the same transaction as the change it records.

| Field | Content |
|---|---|
| Sequence, time | Monotonic number; UTC timestamp |
| Actor | Kind (`USER`, `AGENT`, `SYSTEM`), id, display name, role at the time |
| Merchant | Always present for merchant events |
| Event type | `INVESTIGATION_COMPLETED`, `CHECK_REPORTED`, `AGREEMENT_COMPUTED`, `DETERMINATION_RECORDED`, `PROPOSAL_CREATED`, `APPROVAL_GRANTED`, `APPROVAL_REJECTED`, `PROPOSAL_SUPERSEDED`, `PROPOSAL_EXPORTED`, `PROPOSAL_SENT`, `PARTNER_REPLY_RECORDED`, `LEG_RECORDED`, `PROPOSAL_CLOSED`, `PROPOSAL_RESUBMITTED`, `PROPOSAL_DRAFT_REWORDED`, `CONSENT_GRANTED`, `CONSENT_WITHDRAWN`, `RECOMMENDATION_GENERATED`, `CREDIT_MATCH_RECORDED`, `CREDIT_MATCH_UNDONE`, `ACCESS_DENIED` (`RECOMMENDATION_GENERATED` is defined and never written: the recommendation is not stored) |
| Subject | Type and id (finding, proposal, consent, …) |
| Payload | The finding snapshot and its hash; the source record ids (table, record, fields) that the finding and the proposal rest on; run id, rules version; for agent events the prompt version, model asked, model served, API message ids, check report; for approvals the amount and the rule that set the number of approvals |
| Chain | Hash of the previous event and hash of this one |

Triggers refuse `UPDATE` and `DELETE` on the table. `mra audit verify` recomputes the chain and prints its head (`<sequence>:<hash>` of the last event). A merchant's audit list is that merchant's own trail: its events only, numbered from 1 (`sequence`), each with the hash of the one before it (`previousHash`) and a hash of its own, none of which depends on what other merchants wrote; the database's own numbers and hashes are shown to no merchant. Every exported pack carries a head written `<position>:<hash>`: the position and hash of its export event in the merchant's own trail, the two values the merchant's audit list shows for that event. `mra audit verify --merchant <id> --expect <position>:<hash>` checks it against that merchant's trail. Given a head of the whole database recorded outside it, `mra audit verify --expect <sequence>:<hash>` (without `--merchant`) detects a change or removal of any event up to that head. Events written after the last recorded head are protected by the triggers only: the chain has no key, so a person with write access to the file can rewrite them undetected. The case page shows the trail for one finding: source records, investigation, checks, determination, proposal, each approval with the person's name.

### 5.4 Consent

| Purpose | Granted by | Gates |
|---|---|---|
| `BANK_ADVISORY` | Merchant owner | Bank staff opening this merchant at all: summary measures, the channel verdicts and the VPBank comparison; not the merchant-level advice (such as a separate business account, whose evidence is the owner's own top-ups), which the consent text does not name. Without it the route returns `403 CONSENT_REQUIRED` |
| `FINANCING_PRECHECK` | Merchant owner | Nothing yet: the grant or withdrawal is recorded and audited; no route or screen shares data for this purpose (the verified revenue statement and lending are outside the MVP) |

The consent screen shows the purpose, exactly which figures are shared, and how to withdraw. Each grant and withdrawal stores the user, the time and the version of the text shown, and writes an audit event. In engine mode the bank route reads the latest advisory consent through `consent_status`, and the bank list through `has_active_consent`; in sample mode it reads the sample merchant's flag; `get_merchant` does not check consent. The owner gives or withdraws consent on Channel analysis, tab Sharing with the bank (screen 11).

### 5.5 Reference dates

One legal clock, one estimate and one target of our own are shown as dates on a case. They are kept apart, and each says which of the three it is.

**The legal clock** is three rule parameters in `backend/src/mra/core/params.py` (`complaint_window_days`, `complaint_resolution_working_days`, `complaint_compensation_working_days`), each with the circular as its source. It is the payment-complaint clock of Circular 15/2024/TT-NHNN, Article 6, confirmed against the consolidated text (sources in the [market research](../research/09-market-research.md) and its [source list](../research/09-market-research-sources.csv)). It has three steps:

| Step | Duration | Counted from |
|---|---|---|
| The customer may raise a complaint | At least 60 days | The transaction |
| The provider resolves the complaint | Within 30 working days | Receipt of the complaint |
| Compensation follows | Within 5 working days | Notification of the result |

| Applies to | Shown as |
|---|---|
| A double charge: `REFUND_CUSTOMER` on a duplicate capture | "The customer can raise a payment complaint until at least <date>. Once one is received, the provider must resolve it within 30 working days and compensate within 5 working days of giving the result." With the source |
| `CLAIM` whose holder is a payment provider | "If filed today, a resolution is due by <date> and any compensation by <date>." With the source |

Working days use the sandbox calendar and the screen says so.

**A card dispute runs on another clock**, and it runs against the merchant: the bank asks for the card slip, the sales invoice and the proof of delivery, and a merchant that is late carries the whole loss. The complaint clock above is what the cardholder's bank owes the cardholder, so showing it on a dispute would read as time the merchant does not have. No regulation sets the merchant's time; the card acceptance contract does. Two banks publish theirs, both counted from the bank's request: 5 working days ([S67](../research/09-market-research-sources.csv), Vietbank, clause 3.3) and 7 (S68, Techcombank Smart POS, clause 6.2). The data holds the day of the debit and not the day of a request, so the case shows an estimate:

| Applies to | Estimate | Shown as |
|---|---|---|
| `DISPUTE_CHARGEBACK` | 5 working days from the day of the debit (`dispute_document_working_days`, `CaseParams`) | "Estimated date, not a legal deadline: send the card slip, the sales invoice and the proof of delivery by <date>." Once the date is before the data date: "ask the payment provider at once whether it still takes them." Both say that the merchant's own contract sets the real date |

An AI letter on a dispute that promises this date to the bank gives way to the letter of the rules: an estimate is for the merchant to work to, not for its bank.

**Our own target** is a rule parameter (section 3.2), `refund_target_days`:

| Applies to | Target | Shown as |
|---|---|---|
| A merchant's own refund of a cancelled order: `REFUND_CUSTOMER` on a cancellation with no refund | 7 calendar days from the cancellation | "Our target, not a legal deadline: refund by <date>" |

No general legal deadline for a merchant's own refund was found. Article 38 of the Consumer Protection Law 19/2023/QH15 is not used: it gives a 30-day refund by the original payment method only when a consumer ends a distance contract because the seller's information was inaccurate or incomplete, so it is not a general refund deadline.

Both kinds of date are labelled on the case and the proposal and serve as a tie-break in the queue. Neither decides a cause, an exposure or an exception. Carriers are not payment intermediaries, so no statutory date is shown on a carrier claim; the contract date is. Among claims, the legal clock is shown only for one whose holder is a payment provider: a claim to a marketplace, or to a holder not known to be a payment provider, carries none.

## 6. The Analyze measures

The measure definitions proposed in the [dataset study](../research/08-dataset-study.md), decided one by one. All are computed per merchant and channel, per merchant and provider, for the merchant and for the whole package (`backend/src/mra/core/measures.py`); the figures are in `docs/generated/figures.md`.

| Measure | Decision | Definition used | Reason |
|---|---|---|---|
| Due orders | Adopt | Orders neither in transit nor not yet assessed (a not-assessed order is counted beside the rates, never in them) | Money still due inside its payout window is not a difference and must not enter any rate |
| Match rate | Adopt, renamed, two figures | **Money matched** = orders whose money is right (clean, plus bookkeeping exceptions other than an order of a mis-linked pair, whose exposure 0 is only where the pair's exposure was placed) ÷ due orders. **Fully matched** = clean orders ÷ due orders | An owner asks first whether the money arrived; the books are a second question. One blended rate punishes a merchant twice for a book gap |
| Deductions | Change | A breakdown by type of what the payout lines of the capture used took, over paid orders: payment fee, commission, withholding, merchant-paid shipping, penalties; plus period costs with no order (advertising) at provider level, never spread over orders. Shown twice: as taken, and as the contract says | The study's single figure mixed contractual cost with disputed amounts and halved duplicate captures as a patch. Separating them shows leakage as the gap between the two columns. A second capture's fee is reported beside the deductions as the duplicate's, not in the channel's cost; any other deduction line (on an order not yet paid out, on an order where no single capture can be chosen, or on a payment that is no capture) is reported beside them as other deductions, so every deduction line is counted once |
| Effective fee | Change | (Payment fee + commission) ÷ gross receivable, over settled non-cash orders that were not refunded, in basis points, beside the contract rate. **Total deduction rate** = all deductions ÷ gross receivable is shown next to it | Withholding and shipping are not what a channel charges to collect; including them made food delivery look like a 27% fee. Both rates are shown so nothing is hidden |
| Gross receivable | Change of source | Seller basis + platform subsidy + customer shipping, from the order | The sub-ledger's invoice column is wrong on the orders where the subsidy was not booked |
| Settlement speed | Adopt and extend | Median calendar days from transaction to payout over paid non-cash orders (the capture used, so a duplicate is not counted twice), at its true value (2.5 stays 2.5), with the count and the maximum; plus **on-time rate** = paid on or before the expected date ÷ (paid + unpaid past grace) | A median over paid items alone ignores the items that never arrived. The on-time rate counts them |
| Unresolved differences | Adopt | Count of exception orders at the cut-off, by difference type | The data holds no resolution records, so every exception is open |
| Open exposure | Adopt and label | Owed to the merchant and held for customers, never netted; each total split into contractual, projected (holds), assumed card rail, conflicting evidence, and reporting convention (a cash day's shortage shown on one order) | Netting hides customer money behind merchant money. A projected or assumed figure must be recognisable wherever it appears |
| Ageing | Change | The anchors of BRD R-24 per primary cause, as the dataset study used them (a hold from its projected expected payout date; a duplicate capture from its latest payout; a mis-linked pair from the earliest completion date (else initiation date) of its conflicting payments; a cause with no anchor, or an absent date, from the order date; every date a local calendar date); the same four buckets (0 to 30, 31 to 60, 61 to 90, over 90 days); applied to money owed **and** to money held for customers, shown separately | How long a customer has waited for a refund is the ageing that matters most |
| Sales and non-sales credits | Adopt with the new classification | Sales: payouts and matched customer transfers. Shown apart: refund batches and chargebacks. Non-sales: bank interest, owner top-ups, other unexplained credits. At merchant level only | Non-sales credits cannot be assigned to a channel; classification is by structured fields (section 3.4) |

Rates are integers in basis points; medians are exact and serialised as decimal strings. A rate is shown with its counts; a rate over fewer than five orders of its own sample (settled orders for a fee rate, due orders for a match rate, paid and unpaid-past-grace orders for the on-time rate) is marked low volume, and a channel or provider with fewer than five settled orders is marked low volume and not used to recommend.

## 7. Channel recommendation and the VPBank alternative

### 7.1 Method

The core builds a fact sheet per merchant and the candidate verdicts of each listed channel, and chooses one verdict per channel by a fixed precedence, with a reason written from fixed phrases in both languages. The result is served with `source` `DETERMINISTIC`. The agent step, which would order the candidates and write a narrative, is not built, and neither is the checker that would confirm the agent's choice; the core's own completeness check (one verdict per listed channel and for nothing else) runs before the result is served.

**Listed channels** are the channels of the merchant's record together with the channels of its orders, sorted by code. A listed channel with no orders has no settled order and is "not enough data". Share of gross sales is the channel's gross sales divided by the merchant's, in basis points; gross sales are the sum, over the assessed orders of the channel (cash orders included), of seller basis, platform subsidy and shipping paid by the buyer.

1. **Per channel and provider:** share of sales, contract cost in basis points, total deduction rate, on-time rate, median days to cash, money exceptions attributable to the provider (overdue payout, COD not remitted, hold, overcharge, shipping left out, penalty on time, chargeback), open exposure, count. Two measures are added, so that each provider is judged on cost, speed, reliability, counterparty risk and reconciliation burden:
   - **Counterparty risk:** computed from the kind of provider. A carrier holding COD money is not a licensed payment intermediary, so that money is protected only by the contract (Appendix C of the case): the provider is flagged. The other kinds of provider are not flagged.
   - **Reconciliation burden:** computed as the number of orders divided by the number of payouts for the provider in the period, as an exact rational. A provider that pays one payout for many orders sends money as a lump that has to be split; one payout per order is paid per order.
   The first is shown beside the verdict. The second is served by the API (`ordersPerPayout`) and shown on no screen. Both are available to the advice. The verdict rules below are unchanged.
2. **Re-pricing.** `price_under_contract` can price any order under any contract row. For each pair of comparable rails the merchant already has a contract for, the core re-prices the period's orders on the alternative and reports the exact fee difference and the difference in contractual days to payout. Comparable groups (`comparable_rail_groups`): carriers for COD; QR gateway, VietQR and bank transfer; e-wallets; cards. A pair is compared only when both providers have exactly one contract row in force on the cut-off date, and a change of provider is recommended only when both have at least five settled orders across the merchant's channels. The figure is exact arithmetic on the merchant's own contracts; that the buyer would accept the other method is an assumption and is labelled (`BUYER_ACCEPTANCE`, status assumption, no value).
3. **Candidate verdicts,** each with the rule that produced it. Thresholds are parameters of `RecommendParams`, listed with their sources in [`docs/generated/rules.md`](../generated/rules.md); `m` is the minimum sample of five.

| Rule | Verdict | Predicate |
|---|---|---|
| `NOT_ENOUGH_DATA_LOW_VOLUME` | Not enough data | The channel has fewer than `m` settled orders. No other rule is evaluated; the figures are shown |
| `DROP_SMALL_AND_COSTLY` | Drop | Share of gross sales below `drop_share_max_bps`, and either the total deduction rate above `drop_deduction_min_bps` or the share of due orders whose money is not right above `drop_money_not_right_min_bps` |
| `CHANGE_PROVIDER_COD_TO_PREPAID` | Change provider | The COD condition below holds and at least one prepaid provider qualifies; the move names that provider and every carrier of the channel |
| `ADD_PREPAID_AT_CHECKOUT` | Add | The COD condition holds and no prepaid provider qualifies |
| `CHANGE_PROVIDER_FEWER_EXCEPTIONS` | Change provider | A comparable pair p to q where p has at least `fewer_exceptions_min_orders` provider-attributable orders on the channel and q has none across the merchant |
| `ADD_ORDER_REFERENCE_QR` | Add | Unapplied transfers plus part-paid orders on the channel (the causes in `reference_causes`) reach `reference_min_orders`: a payment reference per order (dynamic QR) |
| `CHANGE_PROVIDER_CHEAPER_RAIL` | Change provider | A comparable pair p to q where re-pricing p's settled orders on q's row saves more than `change_saving_min_bps` of the amount paid |
| `KEEP_SOUND` | Keep | No provider-attributable order on the channel, on-time rate at or above `keep_on_time_min_bps`, and no comparable pair, at any volume, saves more than `change_saving_min_bps` |
| `KEEP_NO_SUPPORTED_ALTERNATIVE` | Keep | Whenever `KEEP_SOUND` does not hold; the reason says why (exceptions, late payouts, or a cheaper rail held back by too few settled orders) |
| `ADD_SEPARATE_BUSINESS_ACCOUNT` | Add (merchant level) | Owner top-ups plus other unexplained credits reach `add_account_min_vnd`; bank interest is not counted. It is served beside the channel verdicts, not instead of one |

   **Cash on delivery.** The carriers of a channel are judged together as one method. The COD condition holds when the carriers' paid and unpaid-past-grace COD orders together reach `m` (COD orders whose payout is known), COD is at least `cod_share_min_bps` of the channel's gross sales, and at least `cod_late_min_orders` COD orders were paid late or are unpaid past grace. A prepaid provider qualifies when its method is in `prepaid_methods`, the channel already has a settled order of it, it has at least `m` settled orders across the merchant, and it has a row that can price an order of unknown rail (one row in force, or a domestic and an international card row, in which case the domestic row is used and labelled `ASSUMED_CARD_RAIL`). Among those the cheapest on the priced COD orders is chosen, then the lower not-right rate, then the shorter payout term, then the code. The delivery cost stays in the order's own shipping fields, so the move avoids only the carrier's COD fee; a COD order whose carrier has no row or several rows in force is not priced and is counted in `COD_NOT_PRICED`. That COD buyers will pay before delivery is the labelled assumption. Where no prepaid provider qualifies, the verdict is to add payment at checkout, with a reason that says whether the channel has no prepaid method, too few settled orders, or none that can be compared.
4. **Every listed channel gets one verdict.** When several rules hold, the verdict is that of the first in the precedence (`verdict_rule_precedence`): not enough data, drop, COD move, add payment at checkout, fewer exceptions, per-order QR, cheaper rail, keep sound, keep. Within one rule the candidate with the larger money at stake wins, then the lower not-right rate of the alternative (compared exactly), then the shorter payout term, and only then the codes; a test counts the verdicts the codes decided and the data has none. The other rules that hold are listed in the candidates and named in the last sentence of the reason. An add verdict names the method (`PREPAID_AT_CHECKOUT`, `DYNAMIC_QR_PER_ORDER`, `SEPARATE_BUSINESS_ACCOUNT`) and no provider; `CHANGE_PROVIDER_CHEAPER_RAIL` and `CHANGE_PROVIDER_FEWER_EXCEPTIONS` name the current provider in `provider` and the other in `alternativeProvider`; a COD move leaves `provider` empty, names the carriers in `movedProviders` (set only for a COD move) and the prepaid provider in `alternativeProvider`. The completeness check raises an error, and the engine does not serve a partial recommendation, when a listed channel has no verdict or a verdict has no channel.

### 7.2 The closest VPBank service

A small mapping, the file `backend/src/mra/reference/vpbank_service_map.csv` written from the organisers' snapshot, gives the closest service for each channel, transaction type and, for a card, rail, and how close it is. The terms of each row are named by id in the terms file of section 7.3:

| Merchant's current method | Closest VPBank service | Fit |
|---|---|---|
| VietQR, bank transfer (counter and website) | MerchantQR / QR Payment | Direct |
| QR gateway, at the counter and on the website | MerchantQR / QR Payment, because the gateway is in VietQR's comparable group and the standard used for moves between them is the same; the buyer changes how they pay | Direct, published |
| Card at the counter | POS and SmartPOS; SoftPOS for micro and household merchants (no extra hardware) | Direct |
| Card on the website | EcomPay Gateway | Direct |
| E-wallet on the website | EcomPay Gateway; VPBank publishes no e-wallet fee, so the orders are not priced | Direct |
| E-wallet at the counter | MerchantQR, a bank-app QR instead of a wallet | Substitute |
| COD through a carrier | MerchantQR with a QR per order paid at the door | Substitute by process change; VPBank NEOBiz creates a dynamic QR, but VPBank does not publish whether the order reference comes back with the credit, so matching a payment to its order through it is an `ASSUMPTION` |
| Payment at checkout added in place of COD | EcomPay at checkout | Direct, assumption (card type unknown) |
| A QR per order added for unapplied and part-paid transfers | MerchantQR | Direct |
| Marketplace or food-delivery escrow | None replaces it; EcomPay for buyers moved to the own website | Adjacent |
| Cash | No block | |

The blocks are built for every channel verdict that keeps, changes or adds (`vpbank_block_verdicts`); a drop, a not-enough-data verdict and a merchant-level verdict have none. A channel has one block for each pair of service, fit and covered transaction type, and each settled order of the channel is in exactly one block. Each has three parts, as the case asks: the service, how it compares with the top choice, and what would make it the better choice.

### 7.3 VPBank terms, and keeping the ranking honest

The loader's file, `backend/src/mra/reference/vpbank_terms.csv`, holds one figure per row. It is a byte-identical copy of `docs/business/vpbank-terms.csv`, and a test fails when the two differ ([`vpbank-terms.md`](../business/vpbank-terms.md) settles the format points). Every code column holds the upper snake case value of the enum the loader reads; an empty value means the term is not published.

| Column | Meaning |
|---|---|
| `term_id`, `service` | Which VPBank service |
| `term_type` | `PERCENTAGE_FEE`, `FEE_PER_TRANSACTION`, `MONTHLY_FEE`, `SETTLEMENT_TIME`, `ELIGIBILITY`, `RECONCILIATION_DATA` |
| `applies_to` | Channel, method, and card type and place of issue the figure applies to; product text that is shown and never read by a rule (the service map names the term ids) |
| `value_min`, `value_max`, `unit` | `BASIS_POINTS`, `VND`, `BUSINESS_DAYS`, or `TEXT`. A single figure has the same minimum and maximum; a published range keeps both ends |
| `waived_at_monthly_turnover_vnd` | For a monthly fee, the monthly turnover at which the schedule waives it; empty otherwise |
| `status` | `PUBLISHED` or `ASSUMPTION` |
| `source_title`, `source_url`, `effective_date`, `retrieved_on` | Required when the status is `PUBLISHED` |
| `note` | For example "excludes VAT" |

**Published rows.** The fee schedule is confirmed against the bank's own PDF and notice: notice dated 24 July 2026, effective 1 August 2026, fees exclude VAT. Source for every row: vpbank.com.vn, "BIỂU PHÍ DỊCH VỤ CHẤP NHẬN THANH TOÁN CỦA VPBANK", the title printed on the first page of the PDF (S27 in the sources file). The schedule is set out in Q8 of the [market research](../research/09-market-research.md). The exact address of the PDF and of the notice, and the retrieval date, are held in the rows of the file below, taken from that note and its [source list](../research/09-market-research-sources.csv); the loader requires an `https://` address on every published row.

The full table is the file [`docs/business/vpbank-terms.csv`](../business/vpbank-terms.csv), explained in [`vpbank-terms.md`](../business/vpbank-terms.md); these rows are examples taken from it.

| Service | Term type | Value | Unit | Status | `applies_to` |
|---|---|---|---|---|---|
| MerchantQR | `PERCENTAGE_FEE` | 30 | `BASIS_POINTS` | `PUBLISHED` | QR payment; VietQR Pay |
| MerchantQR | `PERCENTAGE_FEE` | 60 | `BASIS_POINTS` | `PUBLISHED` | QR payment; VietQR Global |
| POS and softPOS | `PERCENTAGE_FEE` | 70 | `BASIS_POINTS` | `PUBLISHED` | Card at the counter; domestic debit card |
| POS and softPOS | `PERCENTAGE_FEE` | 120 to 220 | `BASIS_POINTS` | `PUBLISHED` | Card at the counter; international-scheme card issued in Vietnam |
| POS | `MONTHLY_FEE` | 160,000, waived at VND 60,000,000 monthly turnover | `VND` | `PUBLISHED` | Card at the counter; rental of a 3G POS |
| EcomPay | `FEE_PER_TRANSACTION` | 1,500 | `VND` | `PUBLISHED` | Website gateway; domestic gateway |
| EcomPay | `MONTHLY_FEE` | 700,000 | `VND` | `PUBLISHED` | Website gateway; international gateway, per merchant ID |
| Any service | `SETTLEMENT_TIME` | (empty) | `BUSINESS_DAYS` | `ASSUMPTION` | Every acceptance service |
| Any service | `RECONCILIATION_DATA` | (empty) | `TEXT` | `ASSUMPTION` | Reconciliation files or data given to the merchant |
| MerchantQR | `ELIGIBILITY` | (empty) | `TEXT` | `ASSUMPTION` | A QR per order whose order reference returns in a statement or file |

- The loader refuses a `PUBLISHED` row with a missing source, date or retrieval date, and an `ASSUMPTION` row with no retrieval date. It also refuses a minimum above a maximum, a duplicated id, a map row that names a term that does not exist or is of the wrong kind, and published terms named by the map that do not share one source (a figure carries one source). It refuses a `source_url` that does not start with `https://`, a field over the csv module's size limit, and an integer cell of more than 18 digits, each naming the row or the line. A computed figure of a published block (fees, monthly fees, difference, orders not priced) carries that one source; where a published block names no published fee or monthly term, it takes the source of the reference's first published term.
- The module that reads this file has no access to the data package, and a test asserts that no value in the table was read from the contracts file. Sandbox fees cannot populate it.
- **Fees exclude VAT**, and every figure computed from them says so on screen.
- **Ranges stay ranges.** A comparison that uses a published range gives a low and a high result, never a midpoint.
- **Blocks.** A channel's settled orders are grouped by the pair of service and fit that the service map gives their covered type (the key is service, fit and covered type), and each order is in exactly one block. A cash order has no block.
- **The top choice of a block** is the cheapest supported contracted option for its orders: an order that the verdict moves is priced on the contract row of the provider it moves to; an order whose provider has a cheaper rail that the rules support (a comparable pair that saves more than the threshold with enough settled orders on both sides) is priced on that provider's row, whether or not the verdict chose that move; any other order, including one an added method would take, is priced on its own row in force on the cut-off date. A block that prices an order on another provider's row says so in its text and in `pricedOn`, and carries the cost of the same orders on today's rows as `CURRENT_CONTRACT_COST`. An order the verdict moves is priced on the alternative's row even when its own row is missing or ambiguous; it is then left out of `CURRENT_CONTRACT_COST`, whose `valueCount` shows the difference. An order is not priced, and is counted in `VPBANK_NOT_PRICED`, when its VPBank service publishes no fee, or when it is not moved and has no single own contract row.
- **Date basis and period.** A transaction belongs to the month of its local order date, and the period runs from the merchant's first order date to the cut-off date.
- **Monthly fees and waivers.** A monthly fee is charged for every calendar month the period touches, in full, and once per channel verdict, in the first block that lists it. It is waived for a month when the turnover of the channel's covered orders in that month reaches the waiver. Counting a part-month in full errs against VPBank by up to one month's fee and never in its favour. Where the merchant may choose among devices the fee is a range: low the cheapest device, high the dearest.
- **Status propagates.** A figure computed from several inputs takes the weakest status among them, from strongest to weakest: contract, published, assumption. Re-pricing a merchant's card orders at the published domestic-debit rate is an `ASSUMPTION` because the data separates domestic from international rails but not debit from credit; the same holds for an order priced on an assumed card rail and for a mapping that is itself an assumption.
- **Ranking rule.** A block is ranked only on figures whose status is contract (the merchant's own contract in the data) or `PUBLISHED`. The difference is VPBank's fees plus its monthly fees minus the top-choice cost, as a low and a high. The block is `NOT_RANKED` whenever any reason holds: `NOT_DIRECT` (the fit is not direct), `NOT_ALL_PRICED` (an order of the block could not be priced), `RESTS_ON_ASSUMPTION` (the block's status is an assumption), or `LOW_VOLUME` (the provider whose row gives the top choice has fewer than five settled orders across the merchant; COD carriers are judged together on the COD pool). Otherwise it is `VPBANK_CHEAPER` when even the high is below zero, `VPBANK_COSTLIER` when even the low is above zero, and `NOT_DECIDED` when the range spans zero. The API's list of reasons also holds `MONTHLY_FEES_NOT_COMPUTED`, which this build never sets because monthly fees are computed. A VPBank service ranked first therefore rests on the same kind of evidence as any other.
- **"How it compares"** is direct on fees: the core re-prices the period's orders at the published VPBank terms, with the same arithmetic it uses for the merchant's own contracts, and shows the difference with its status.
- **"What would make it the better choice"** is stated on what is still assumed or uncertain: "better for these orders only if it pays out within T business days", where T is the shortest payout term among the contract rows that price the block's orders, and, where the fit is direct or a substitute and orders were priced, "cheaper only if the total it charges stays below B of these orders", where B is the top-choice cost as a percentage of the amount the buyers paid. Where T is 0 the first reads "only if it pays out the same business day", and where the top-choice cost of these orders is VND 0 the second is replaced by "it cannot be cheaper for these orders". Both are computed by the core and rest on no assumed VPBank figure; where the top choice is another provider's row the phrases name that option instead of "your contract".
- Every figure on screen carries a badge: "contract", "published, <date>, source", or "assumption".

## 8. Interfaces

### 8.1 Conventions

- JSON over HTTP under `/api`, camelCase fields, enum values in upper snake case, money as integers in VND, dates as `YYYY-MM-DD`, timestamps in ISO 8601 with offset.
- One error shape everywhere: `{"error": {"code": "…", "message": "…", "details": …}}`.
- Lists are paginated: `page`, `pageSize` (default 25, maximum 100), `sortBy`, `sortOrder`; the response has `data` and `pagination` (`page`, `pageSize`, `totalItems`, `totalPages`).
- Validation happens once, at the route, with Pydantic. Inside, types are trusted.
- Changes are additive: new fields, never a removed field or a changed type. One recorded exception: `BankMerchantSummary.recommendation` became nullable when the bank summary began to answer the merchant's totals from the engine before any recommendation is computed; no client read the field. The recommendation's figure, block, verdict and provider fields were added under this rule: every one has a default, and `Figure.caption` carries a figure's bilingual name (not `name`, which the personal-data guard forbids as a key). There is one version.
- State-changing routes are safe to retry through natural keys and unique constraints, as stated per route.
- The OpenAPI document is generated from the code into `docs/api/openapi.json`, and the front end's types are generated from it. A test fails when the committed file differs from the code.

| Status | Codes |
|---|---|
| 401 | `NOT_SIGNED_IN` |
| 403 | `FORBIDDEN_MERCHANT`, `CONSENT_REQUIRED`, `ROLE_NOT_ALLOWED` |
| 404 | `NOT_FOUND` (also for an order of another merchant) |
| 405 | `METHOD_NOT_ALLOWED` |
| 409 | `INVALID_STATE`, `SECOND_APPROVER_MUST_DIFFER`, `ALREADY_DECIDED`, `STALE_FINDING`, `DETERMINATION_REQUIRED`, `BOOKS_NEED_SECOND_PERSON` |
| 422 | `VALIDATION_ERROR` |
| 500 | `INTERNAL` (no internal detail) |
| 501 | `NOT_AVAILABLE_YET` |

`ROLE_NOT_ALLOWED` is answered in engine mode when the signed-in user belongs to the merchant but the role may not do what is asked: only the owner and the accountant may record a determination, only the owner may grant or withdraw consent, and only the owner, the accountant and the designated second approver may approve, return, export or close. It writes one `ACCESS_DENIED` event. `NOT_AVAILABLE_YET` is answered to a user who has passed the access checks, by a route whose content this version does not compute or whose write it does not store. It is checked after 401, 403 `FORBIDDEN_MERCHANT` or `CONSENT_REQUIRED`, and 422, so a request that is not signed in, not allowed to reach the merchant or not valid is refused with its own code first, and nothing is written. In sample mode every write answers 501 to a user who has passed those checks, whatever the user's role, so `ROLE_NOT_ALLOWED` and its event arise only in engine mode.

### 8.2 Endpoints

| Method and path | Input | Output | Errors beyond 401 and 403 |
|---|---|---|---|
| `GET /api/meta` | | Data source (`ENGINE` or `SAMPLE`), rules version, run id, cut-off date, data checksum, and `availability`: for each part of the product `REAL`, `SAMPLE` or `NOT_AVAILABLE`, with the field `writesStored` inside it, whether a write is stored. The API itself calls no model. `aiAvailable` is `true` when the workflow store holds at least one completed investigation written by the model (source `LIVE`), shown on a case of the run the API is serving (`runId`), and `false` in sample mode, with no store, or with only rule-based stand-ins; during a store write, or when the store cannot be read, it answers `false`. It is read from the store and does not depend on any key or environment variable. `model` and `commit` are `null` and `promptVersion` is `"none"` | |
| `GET /api/demo-users` | | Seeded users with their roles | |
| `GET /api/session`, `POST /api/session`, `DELETE /api/session` | `{userId}` | The signed-in user | 404 |
| `GET /api/merchants` | | Merchants the user may open | |
| `GET /api/merchants/{merchantId}/overview` | | Earned (the contract's entitlement of the assessed orders, with its labelled parts) against received (the money recorded for them); three piles (matched, on the way, needs action) with counts, amounts and labelled parts, and a fourth for orders not yet assessed; owed and held with their labelled parts; priorities (the head of the action queue) | |
| `GET /api/merchants/{merchantId}/orders` | Filters: `differenceType`, `rootCause`, `channel`, `provider`, `orderId`, `isException`, `isDue`; paging | `OrderSummary[]`: contractual net, expected payout date, labels, primary cause, difference type, exposure | 422 |
| `GET /api/merchants/{merchantId}/orders/{orderId}` | | `OrderDetail`: entitlement breakdown, the amount due part by part (`dueLines`) and what the books miss (`booksGap`), date steps, records in the evidence trail with their time, amount, partner reference and status (no personal field), all findings, money position, related orders, latest investigation, proposal | 404 |
| `GET /api/merchants/{merchantId}/findings` | Filters: `state`, `differenceType`, `priority`; paging | The action queue, customer money first, including merchant-level findings | 422 |
| `GET /api/merchants/{merchantId}/investigations/{investigationId}` | | Status, tool steps, result with the facts its references cite (only text the checker accepted unchanged), check report, agreement, source, model served, usage | 404 |
| `POST /api/merchants/{merchantId}/findings/{findingId}/determinations` | `{answer, note}` | The determination, the finding's state after it, and the proposal it creates or releases, if any | 404, 409 `INVALID_STATE`, 422 `VALIDATION_ERROR` (an answer that does not apply to the finding), 501 in sample mode. After a deferral another answer is accepted |
| `GET /api/merchants/{merchantId}/proposals`, `GET …/proposals/{proposalId}` | Filters: `state`, `awaitingMe`, `open`; paging | `Proposal`: components, recipient, owner team, amount, approvals required and given, plain explanation, journal lines, draft in both languages with references resolved, reference dates and, for one proposal addressed outside the company, its letter | 404 |
| `POST /api/merchants/{merchantId}/proposals/{proposalId}/approvals` | `{decision, note?}` with `decision` either `APPROVE` or `REJECT`; the note is required on `REJECT` (a return, which sends the proposal back to drafting) | `201` approval and the new state | 404, 409 `INVALID_STATE`, `SECOND_APPROVER_MUST_DIFFER`, `ALREADY_DECIDED`, `STALE_FINDING`, `DETERMINATION_REQUIRED`, 422 `VALIDATION_ERROR` (a rejection without a note), 501 in sample mode |
| `POST /api/merchants/{merchantId}/proposals/{proposalId}/export` | | The pack as a document: proposal id, state `EXPORTED`, title, draft and notice in both languages, components, action amount, finding ids, snapshot hash, approvals, journal lines, reference dates, evidence record ids, time of export and `head` (`<position>:<hash>` of the export event in the merchant's own trail). Repeating it returns the same pack | 404, 409 `INVALID_STATE`, 501 in sample mode |
| `POST /api/merchants/{merchantId}/proposals/{proposalId}/sent`, `/replies`, `/legs`, `/close`, `/resubmit` | `{note?}`; `{outcome, note}`; `{leg, status, note?}`; `{reason?}`; `{note?}` | `200` the proposal with its stage (`201` for the new proposal of a resubmit) | 404, 409 `INVALID_STATE`, 403 `ROLE_NOT_ALLOWED`, 422 `VALIDATION_ERROR` (a reply without words, a step marked not applicable without a note, a claim or another action closed without a reason), 501 in sample mode |
| `GET /api/merchants/{merchantId}/measures` | `groupBy=CHANNEL` (default) or `PROVIDER` | `MeasureRow[]`, the merchant's own row and merchant-level credits | 422 |
| `GET …/receivables/holders` | | Money not yet received, by holder and age | |
| `GET …/period-revenue` | | The period's revenue rebuilt from money received, per channel | |
| `GET …/unmatched-credits` | `status`, sort, paging | Credits tied to no order, with suggested orders | |
| `POST …/unmatched-credits/{statementLineId}/decision`, `DELETE` the same | `{decision, orderId}` | The credit with its decision; `DELETE` undoes the latest | 404, 409, 422, 501 in sample mode |
| `GET …/books-without-credit` | | Orders booked as received with no bank credit | |
| `GET /api/merchants/{merchantId}/recommendation` | | One verdict per listed channel and the merchant-level advice, each with its evidence, provider facts and VPBank blocks with their statuses; `source` is `DETERMINISTIC`. The answer is the same on every read. in engine mode it answers the engine's result and in sample mode the invented sample, and it never answers `501`, so the contract no longer documents that response for it | |
| `POST /api/merchants/{merchantId}/recommendation/regenerate` | | `Recommendation` (`200`); never reached, because the route answers 501: the rules-only recommendation is computed once from the loaded data and not stored, so there is nothing to regenerate | 501 in both modes |
| `GET /api/merchants/{merchantId}/consents`, `POST …/consents` | `{purpose, decision, textVersion}` with `decision` either `GRANT` or `WITHDRAW` | Consent records | 422; the `POST` 501 in sample mode |
| `GET /api/merchants/{merchantId}/audit-events` | Filters: `subjectType`, `subjectId`; paging | `AuditEvent[]` of the merchant's own trail: its events only, `sequence` from 1, each with its `previousHash` and `hash` | |
| `GET /api/bank/merchants/{merchantId}/summary` | | Bank staff only: one merchant's totals (as its overview, without the queue) and its rules-only recommendation, once that merchant has consented; the recommendation is the merchant's own, with the channel verdicts and VPBank blocks but `merchantVerdicts` empty, because the merchant-level advice is not shared. The portfolio over many merchants is cut from the plan | 403 `CONSENT_REQUIRED`, 404 |
| `GET /api/reference/root-causes`, `GET /api/reference/rules` | | The catalogue; the parameter table with sources | |
| `POST /api/merchants/{merchantId}/questions` (outside the plan; not built) | `{question, locale}` | An answer with references resolved | 422 |

The live re-run from the screen is cut; the investigation tab reads the stored investigation (section 4.5). There is no route that starts an investigation. In engine mode `GET /api/meta` says in its `availability` part by part what is real: the orders, findings, proposals, consents, audit events, cause catalogue, overview, measures, recommendation, bank summary and investigation read answer from the engine, the action policy and the store, and only the regeneration of the recommendation answers `501 NOT_AVAILABLE_YET` (in both modes). In sample mode the routes read invented content, and every write route answers `501 NOT_AVAILABLE_YET` and change nothing, and `GET /api/meta` reports `writesStored` as false. Twelve operations document `501`: the eleven writes, which answer it in sample mode only, and the regeneration of the recommendation, which answers it in both modes.

### 8.3 Screens

Principle for every merchant screen: **the plain finding, with its evidence and its accounting entries side by side.** The user is whoever keeps the books (the owner, a relative or an accountant; BRD section 1.2), so accounts, debits and credits, contract rows and record ids are shown directly beside the sentence that states the finding, not behind a click. This is a design decision that follows from that user. A journal correction is explained in words and shown as lines together.

| # | Screen | Shows | Serves |
|---|---|---|---|
| 1 | Sign in | Demo user chooser; the note that the AI assistant is off, while `aiAvailable` is false | |
| 2 | Overview | Shortfall, due under contract, received and excess received; orders by status; expected receipts by day; automatic matching by sales channel | Merchant view MCH-018, MCH-011 |
| 3 | Orders | Every order with what it should pay and when, and its status | Forecast on all orders |
| 4 | Case file | Tabs Summary, Evidence, AI analysis (with every run of the case), Proposal (with the letter) and History; a pair view for a mis-linked payment | The four situations and the edge case |
| 5 | To do; Proposals and approvals | To do: the action queue, customer money first. Proposals and approvals: proposals by state and the open cases by days open; approve, or return with a reason, which sends it back to drafting; the second approver; export | Approvals |
| 6 | Receivables | Orders with money still due inside their window, with the date to look again, and the sentence that nothing should be chased | No action, wait |
| 7 | Untied credits | Customer credits no order is tied to, with suggested orders; books entries with no bank credit | Order matching |
| 8 | Period revenue | The period's revenue rebuilt from the money received, per channel; credits that are not sales apart | Period close |
| 9 | Channel analysis, tab Measures | Measures per channel and provider: money right and fully matched, fee taken against the contract fee, total deductions, days to cash and on-time rate, owed and held | Analyze |
| 10 | Channel analysis, tab Advice | A verdict per channel with its evidence and the reference comparison with VPBank, with status badges | Recommendation, section 6.3 of the case |
| 11 | Channel analysis, tab Sharing with the bank | Purposes, what is shared, grant and withdraw | Consent |
| 12 | Businesses; Business summary | For bank staff: the list of businesses, and one business's totals and the verdict for each channel, opened only with its consent (no merchant-level advice). The portfolio of consenting merchants is cut | Bank staff |

Numbers are those of BRD section 4.1. Not built: 13 Rules and method; 14 Ask.

### 8.4 The demonstration, mapped

| Situation | Order, merchant | Path through the screens | What must be visible |
|---|---|---|---|
| 1. Money at risk | ORD-00047, MCH-018 | Overview → Case file | The holiday moves the base day; expected 14 September; past grace; carrier collected, nothing remitted; amount is the net after the carrier fee; claim to the carrier; one approver (below the threshold, no book change) |
| 2. Customer money | ORD-00373, MCH-011 | Top of To do → Case file → second approver signs in | Two captures three minutes apart, both paid out; the merchant holds one net too many; refund proposal and book entry; two approvers because the books change; the end of the customer's complaint window with its source |
| 3. No loss, no chase | ORD-02186, MCH-018 | Receivables → Case file | Same surface as situation 1; expected 2 December, grace to 3 December; inside the window; no action; the checker rule that forbids anything else |
| 4. Books wrong, money right | ORD-02095, MCH-030 (a household business) | Case file → Proposals and approvals | The payout fee is right under the contract row in force; the books used the superseded rate; explanation in words with the journal lines beside it; internal correction, no claim to the provider; two approvers (owner and designated second approver) |
| Edge case: two identifiers disagree | ORD-01482 / ORD-01483, MCH-031 | Case file, pair view | Two hypotheses with evidence for each; the conclusion that holds under both; nothing sent to either customer; a named person decides; then link and book correction with two approvers |
| Merchant views | MCH-018, MCH-011 | Overview → Channel analysis (Measures, Advice) | Measures, verdict per channel, the VPBank block for both |

No screen links these cases, and no order or merchant id appears in `backend/src` (T4).

## 9. Testing

| # | What | How | Needs the data package | Needs an API key |
|---|---|---|---|---|
| T1 | Practice-set gate | 50 of 50 on contractual net and on expected date, blanks included; an assumed-rail net compares as blank. Printed first by `npm run check`; a failure stops everything | Yes | No |
| T2 | Worked examples | Parse the package's examples; recompute each net from its inputs; apply order-level sizing; expect 20 of 20 testable examples, with the cash-drawer example listed as not testable | Yes | No |
| T3 | Fixed orders and the edge case | ORD-00047, ORD-00373, ORD-02186, ORD-02095 and the pair ORD-01482 / ORD-01483 produce the figures, causes, labels and approval counts of section 8.4 through the general pipeline | Yes | No |
| T4 | No special-casing | A test searches `backend/src` for any order or merchant id and allows none (`test_ac_repo.py`) | No | No |
| T5 | Classification totals | Every order has exactly one primary bucket; the buckets sum to the order count; totals per cause and per label equal `backend/tests/data_expectations.toml`, the one place a changed count is edited | Yes | No |
| T6 | Calendar edges | Synthetic timestamps: the holiday; weekends; exactly at the cut-off hour and one second before; cut-off hours 15, 17 and 24; SLA 0 and 7; the last overdue day and the first day inside grace; a contract change at midnight | No | No |
| T7 | Money exactness | Syntax-tree test: no float in the core. Property: gross receivable minus the fee breakdown equals the net | No | No |
| T8 | Signatures | The mini fixture: one order per cause, the dataset study's near-misses that must not match, orders with two problems that must keep both findings, no result that changes when the rows of a file are shuffled | No | No |
| T9 | Bank lines | Each line gets one class; one credit to one order; an interest credit equal to an open order's amount is not matched; chargeback tie by structure with text as corroboration; text alone never classifies | No (fixture); counts on real data: Yes | No |
| T10 | Tenant isolation | Each scoped route asked for another merchant's order returns 404; a user of merchant A on merchant B returns 403; a walker over every response, tool result and transcript for A finds no identifier of another merchant; tools have no merchant parameter; bank staff without consent get `CONSENT_REQUIRED` | No | No |
| T11 | Personal data | No clear value of a sensitive column appears in any response, tool result, transcript or log line produced by the fixture run | No | No |
| T12 | Checker | One crafted output per rule C1 to C11 is rejected with that rule; a good output passes | No | No |
| T13 | Workflow | One approval at exactly 1,000,000 with no book change; two at 1,000,001; two for any book change; the same user twice is refused; a mis-linked payment cannot reach a customer action before a determination; audit rows cannot be updated or deleted; the chain verifies; consent gates | No | No |
| T14 | Agent, offline | Loop with a scripted fake client; leak check; import rule; `mra.agent` imports no `mra.workflow`; the stand-in through the checker. The oracle and null agents are not built | No | No |
| T15 | Agent, live | `mra agent smoke` on one order, once on each tier (prints the cache reads and the served model); `mra agent run`; `mra agent eval` writes the report from the stored runs | Yes | Yes |
| T16 | Contracts | The committed OpenAPI file and the generated prompt document equal what the code produces; every error has the one shape | No | No |
| T17 | Front end | Type check (also proves both dictionaries have the same keys); unit tests for money and date formatting (one format for both languages); component tests for the approval flow | No | No |
| T18 | End to end | Playwright walks the four situations and the edge case on the organisers' data in engine mode against a stored run, or against a store made with no model (`npm --prefix frontend run test:walk`, `MRA_WALK_NO_MODEL=1`), with the two merchant views, and the copies of the situations on the mini data set in CI (`test:smoke`) | Yes | No |

**The mini fixture** (`backend/tests/fixtures/mini/`) is a small invented data set in the package's schema: three merchants (one a household business), 55 orders, written by `backend/tests/core/mini_scenarios.py`, with every expected figure worked out by hand. It exists because the organisers' data is not in the repository, so CI cannot use it; and because the real data never exercises some edges (no unpaid item falls between 12 and 30 November; no capture lands exactly on the cut-off hour; no order has two problems).

**Which tests run where.** CI runs everything marked "No" in both columns. Tests that need the data package skip with a visible notice when it is absent; with the package set, `npm test` runs them and `npm run check` prints the gate line. Only T15 needs a key.

## 10. Repository layout and commands

### 10.1 Folders

```text
.
├── package.json                 root scripts only (the task runner)
├── README.md                    setup, run, assumptions, limitations, Testing section
├── CLAUDE.md                    project rules
├── .env.example                 MRA_DATA_DIR=, ANTHROPIC_API_KEY=, MRA_SESSION_SECRET=
├── .github/workflows/ci.yml     one CI job
├── assignment/                  the case; the data package (git-ignored)
├── research/dataset-study/      scripts/ of the dataset study
├── backend/
│   ├── pyproject.toml, uv.lock
│   ├── src/mra/
│   │   ├── core/                records, loader, scope, calendar, money, params, forecast, match, comparisons,
│   │   │                        bank_lines, tie, identifier_rule, evidence, entitlement, clean, classify, sizing,
│   │   │                        measures, recommend, recommend_text, vpbank, policy, policy_table, policy_types,
│   │   │                        policy_draft, policy_journal, queue, pipeline, letter, closure, holders,
│   │   │                        period_revenue, credit_suggest
│   │   ├── agent/               client, prompt, schema, tools, types, investigator, deterministic
│   │   │   └── prompts/         investigator.system.md
│   │   ├── batch/               the batch run, started by `mra agent run`
│   │   ├── guard/               checker (the checker and the agreement)
│   │   ├── workflow/            store, db (the schema), types, errors, audit, credit_match
│   │   ├── api/                 app, assembly, deps, engine, errors, investigations, measures_assembly, paging,
│   │   │                        recommendation_assembly, sample_data, schemas, session, letters, routes_*.py
│   │   ├── reference/           vpbank_terms.csv, vpbank_service_map.csv
│   │   ├── agent_eval.py, agent_eval_store.py, agent_cases.py   the evaluation report and the casebook
│   │   ├── agent_controls.py    the control test's report
│   │   ├── figures.py, prompt_document.py       the figures pack and the prompt document
│   │   ├── env.py               reads the root .env file
│   │   ├── proposals.py         the action policy's decisions as stored proposals
│   │   └── cli.py
│   └── tests/                   core/, agent/, batch/, guard/, workflow/, api/, fixtures/mini/, data_expectations.toml
├── frontend/
│   ├── package.json, vite.config.ts
│   └── src/                     api/ (generated types, client), i18n/vi/, i18n/en/, components/, layout/, screens/, acceptance/, assets/
├── docs/
│   ├── proposal/                proposal.md, architecture.md (this document), agent-contracts.md
│   ├── research/                research notes 01 to 11 and the decision log
│   ├── api/openapi.json         generated
│   ├── generated/               figures.md, rules.md, agent-eval.md, agent-cases.md, agent-controls.md, prompt-engineering.generated.md
│   └── …                        BRD, slides, diagrams, wireframes (authored)
├── var/                         SQLite file (git-ignored)
└── out/                         exports (git-ignored)
```

### 10.2 Commands

| Purpose | Command | Does |
|---|---|---|
| Install | `npm run setup` | `uv sync` in `backend`, `npm ci` in `frontend` |
| Build the UI | `npm run build` | Vite build into `frontend/dist` |
| Run | `npm start` | `mra serve`: the API on port 8000. The web app runs under Vite (`npm run dev:web`, port 5173); `npm run build` writes `frontend/dist`, which `mra serve` does not serve |
| Develop | `npm run dev:api`, `npm run dev:web` | API with reload on 8000; Vite on 5173 proxying `/api` |
| Test | `npm test` | pytest and Vitest; data tests skip with a notice when the package is absent |
| Lint | `npm run lint` | ruff check, ruff format check, mypy, ESLint, `tsc --noEmit` |
| Fast check | `npm run check` | `mra check`: the practice-set gate on the real data, 50 of 50 on net and on date; fails when the package is absent |
| Agent | `uv run --project backend mra agent run --data <folder> --merchant <id>`; `npm run gen:agent-eval` | Investigates one merchant's exceptions (needs `ANTHROPIC_API_KEY`); writes the evaluation report from the stored runs |
| Rules only | `uv run --project backend mra agent rules-only` | With no key: stores the rules' own reading of every exception that has no case, labelled as the rules' |
| Generated documents | `npm run gen:api`, `gen:figures`, `gen:prompt-document`, `gen:agent-eval`, `gen:agent-cases`, `gen:agent-controls` | OpenAPI and front-end types; figures pack and rules table; prompt document; agent evaluation; control test |
| End to end | `npm --prefix frontend run test:smoke`; `npm --prefix frontend run test:walk` | Playwright: the smoke against the API (also in CI), and the walk of the four situations, the edge case and the two merchant views on the organisers' data |

Credentials for the agent: set `ANTHROPIC_API_KEY` (for example in `.env`); `mra agent run` refuses to start without it. The product needs no key to run: `mra agent rules-only` stores the rules' own reading of each exception instead.

**CI** is one job (`.github/workflows/ci.yml`): install, lint, type-check, test and build of both halves, and the Playwright smoke against the API in sample mode and over the mini data set. It has no key and no data package.

## 11. Work breakdown

This is the plan of 15 December 2026, kept as a record. Not built from it: the routing rule (item 11), the model comparison and routed pass (item 12; the control test was run later, `docs/generated/agent-controls.md`), the recommendation narrative (item 15), a single `npm run gen` (item 17), and items 20 and 21.

Sizes: Light is about half a day, Standard one to one and a half days, Full two to three. Engineer A is the full-stack engineer; engineer B is the AI, data and QA engineer.

### 11.1 Backlog, in build order

| # | Item | Size | Who | Depends on | Owns | Accepted when |
|---|---|---|---|---|---|---|
| 1 | **Appendix A engine** (due 11 December) | Standard | A and B | — | `backend/pyproject.toml`, `core/{records,loader,calendar,money,params,forecast}.py`, `cli.py`, `tests/core/`, root `package.json`, CI file | `npm run check` prints the gate at 50 of 50 on both columns; `mra forecast --out` writes all orders; calendar and rounding tests pass with no data; lint clean |
| 2 | Mini fixture | Standard | A | 1 | `backend/tests/fixtures/mini/` | The loader reads it; it holds one order per cause, the near-misses, two-problem orders and the calendar edges |
| 3 | API contract and stub | Standard | A | 1 | `api/`, `tests/api/samples/`, `docs/api/openapi.json`, `frontend/src/api/` | Every route of section 8.2 answers with canned sample data of the right shapes and the right errors, so it needs nothing from items 2 and 4; types generate; drift test passes |
| 4 | Match, bank lines, evidence, causes, sizing | Full | A | 1 for the first step; 1 and 2 for the second step | `core/{match,bank_lines,evidence,classify,sizing,pipeline}.py`, `tests/data_expectations.toml` | T2, T3, T5, T8, T9 pass |
| 5 | UI shell | Standard | A | 3 | `frontend/` scaffold, layout, i18n, sign-in, Orders screen | Both languages switch everywhere; orders list pages and filters against the stub |
| 6 | Workflow store | Standard | A | 3 | `workflow/` | T13 passes |
| 7 | Measures and merchant-level findings | Standard | A | 4 | `core/measures.py` | Section 6 definitions reproduce hand-computed fixture answers |
| 8 | Policy, deterministic drafts, checker | Standard | A (policy, deterministic drafts), B (checker) | 4 | `core/policy.py`, `agent/deterministic.py`, `guard/` | T12 passes; every exception has a deterministic draft that passes the checker |
| 9 | Case, Actions and Watching screens | Standard | A | 4, 5, 6 | `frontend/src/screens/{case,actions,watching,home}` | The four situations and the pair can be walked in deterministic mode, plain view first |
| 10 | Approval, determination, consent and history on screen | Standard | A | 6, 9 | Same screens, `routes_findings.py`, `routes_proposals.py`, `routes_governance.py` | Two-approver flow with two users; determination gate; consent gate; history shows sources and names |
| 11 | Agent: tools, registry, loop, prompts, the batch run (`batch/`), the routing rule with one re-run on the upper tier, and the list of the 467 evaluation cases (the exceptions and the 100 chosen controls) that the first full run walks | Full | B | 4, 8 | `agent/`, `batch/` | T14 passes; the five-case live smoke passes on each tier with cache reads above zero; a routine case that fails a check is run again on the upper tier |
| 12 | Evaluation harness, with the model comparison (two models; the middle model only if time is left) and the routed pass | Standard | B | 11 | `eval/` | Oracle 100%, null fails; a full pass writes the report per tier and per model, with cost per case |
| 13 | Analyze screens | Standard | A | 7, 5 | `frontend/src/screens/analyze` | Both merchant views show every measure with labels |
| 14 | Investigation tab (stored result; the live re-run is cut) | Standard | A | 11, 9 | case screen tab (the read route is in `routes_orders.py`) | Trace, hypotheses, checks and agreement render from the stored result |
| 15 | Recommendation engine and narrative | Standard | B | 7, 11 | `core/recommend.py`, `agent/recommender.py`, `reference/` | Every channel has a verdict; re-pricing equals hand computation; a `PUBLISHED` row without a source is refused |
| 16 | Channel advice and bank screens (the bank view is one consent-gated merchant page) | Standard | A | 15 (stub first), 10 | `frontend/src/screens/{advice,bank,consent}` | The VPBank block with status badges on both demo merchants; bank view locked without consent |
| 17 | Generators (the figures and rules export is built with item 7 on 19 December; the rest follows the agent) | Light | A (figures and rules export), B (prompt document) | 4, 11 | `cli.py` commands, `docs/generated/` | `npm run gen` writes the rules table, figures pack, prompt document and README tables; drift test passes |
| 18 | Polish, end-to-end smoke, release | Standard | A and B | all | README, Playwright spec | T18 passes on the release commit |
| 19 | Claim packs for small amounts (outside the plan; roadmap) | Standard | A | 10 | | Several small claims to one provider approve as one pack |
| 20 | Rules and method screen (outside the plan; only if time is left) | Light | A | 3 | | |
| 21 | Ask (outside the plan; only if time is left) | Standard | B | 11 | | |

Item 4 is built in two steps. First the signatures of the demonstration situations go through the general pipeline: `IN_TRANSIT`, `COD_NOT_REMITTED`, `DUPLICATE_CAPTURE`, `STALE_FEE_SCHEDULE` and `ORDER_MAPPING_ERROR`. Then come the other 16 codes, the bank lines and the totals. The `frontend/src/api/` types of item 3 are generated from the OpenAPI file, and an end-to-end smoke against the real API runs on every pull request.

**The smallest acceptable engine (item 1).** A package that loads orders, payments, payout lines and contracts; the calendar, rounding and forecast functions; a command that prints the practice-set gate and writes one row per order with contractual net, expected payout date, the blank reason or the assumption label; unit tests for the calendar and rounding that run without the data; lint and CI green. No causes, no API, no screen. It is a restructuring of logic that already reproduces 50 of 50, so one day is realistic for two people: A takes the project files, loader, command and CI; B takes the calendar, money and forecast modules and their tests.

### 11.2 What can be built side by side

| Days | Engineer A | Engineer B | Shared files |
|---|---|---|---|
| 15–16 December | 5 UI shell, 6 Workflow store, 8 Policy and drafts, 4 first step (the demonstration situations), 9 Screens start | The agent contract read against the rule engine's output, 8 Checker and 11 Agent start | `agent/`: `agent/deterministic.py` is engineer A's (item 8), the rest of the folder is engineer B's (item 11) |
| 17 December | 9 Case screens, 10 Approvals on screen, 4 other causes start | 8 Checker, 11 Agent | `api/schemas.py` only through A |
| 18 December | 14 Investigation tab, 4 other causes, bank lines and totals, 2 Mini fixture, 9 Measures start | 11 Agent on the four situations and the edge case | None |
| 19 December | 9 Measures with the figures export, 13 Analyze, 16 Advice and bank screens (against a stub) start | 11 Agent over every exception, 15 Recommendation starts | None |
| 20 December | 16 wired to the recommendation, the API specification, 18 end-to-end checks | 12 Evaluation, 15 Recommendation | None |

### 11.3 Day by day to 23 December

Four days were lost between 10 and 14 December: only item 1, the Appendix A engine, was built. Building restarts on 15 December and the end dates do not move. The deterministic engine is now the fullstack engineer's (items 2, 4, 7 and 8, with the checker staying with the AI and data engineer), and the build goes situation by situation. The four situations and the edge case run end to end without AI by the end of 17 December and with AI by the end of 18 December; every order and every cause follow on 18 and 19 December.

| Day | Engineer A (fullstack) | Engineer B (AI and data) | Documents (product, operations, marketing) | Milestone |
|---|---|---|---|---|
| Mon 14 | Plan re-dated; documents aligned with the agreed proposal; 3 merged (API contract with sample answers) | | Workshop listed at 19:00, time to be confirmed | **Product idea agreed by the team; API contract fixed; API key ready** |
| Tue 15 | 5, with the Orders screen on the real API; the first step of 4: rules for the demonstration situations (match, evidence, five signatures, order-level sizing) | Reads the agent contract against the rule engine's output | BRD first full draft and the SME market note (merged); As-Is flow; requirements traceability table with the feature list; backlog for the four situations; team meeting 22:00 | **BRD draft ready for review** |
| Wed 16 | 6; 8 (action policy and deterministic drafts); real findings behind the API; the start of 9 (Case, Actions and Watching screens) | The start of 8 (checker); the start of 11 | To-Be flow; wireframes; BRD section 2 reviewed; slides storyline starts | |
| Thu 17 | 9, with 10 (approvals, determination and consent on screen); the start of the second step of 4: the other 16 causes and the bank lines | 8 (checker); 11 | BRD sections 1, 4 and 5 reviewed; sequence diagram from section 3; slides storyline; financial case and VPBank terms table start | **Four situations and the edge case end to end, without AI** |
| Fri 18 | 14; the second step of 4 (the other causes, bank lines and totals); 2 (mini data set); the start of 7 | 11: the agent investigates the four situations and the edge case on the real data | Use cases and stories with acceptance criteria, including "no action, wait"; BRD sections 6 and 7 reviewed; financial case; VPBank terms table; slides draft starts | **The same journey with AI; totals reproduce on every order** |
| Sat 19 | 7 with the figures and rules export from item 17; 13; the start of 16 | 11 over every exception: the first full run starts in the evening, every case on each model, unattended overnight; the start of 15 | Slides draft; video script | Every order classified; first full run starts |
| Sun 20 | 16 wired to the recommendation; the API specification page from `openapi.json`; end-to-end checks | 12; 15, with the channel comparison added to the figures pack by 15:00 | Video script; BRD assembly and final slides start | **Feature freeze** (the figures pack was frozen on 18 December) |
| Mon 21 | Fixes only; README with the Testing section; release pull request and tag | Prompt engineering document, generated part plus guardrails and edge cases; final agent run on the release commit | BRD and slides final; mock-ups from the real screens | **Release commit** |
| Tue 22 | Stand by for the recording | Stand by for the recording | Every document checked against `docs/generated/figures.md`; video recorded from the tagged commit, hash on screen; edit | |
| Wed 23 | | | Final check; submit by 15:00 | Spare until 23:59 |

Against the plan of 14 December: the journey without AI moves from "every order on 18 December" to "the four situations and the edge case on 17 December, every order on 18 December". The first live investigations move from 19 to 18 December, because the API key was ready on 14 December instead of 16. The dates of 20 to 23 December do not move.

### 11.4 Where there is no slack

1. The fullstack side now carries the deterministic engine and the screens. Each is one queue; they run side by side only because they touch different folders.
2. 17 December rests on four items landing in two days: the workflow store (6), the action policy and drafts (8), real findings behind the API (the first step of 9) and the three screens (9).
3. The first full agent run on the evening of 19 December needs every exception classified by that afternoon. If the other 16 causes slip, the run covers the causes that exist, and the report says which.
4. The figures pack was frozen once, on 18 December, from the generated files. A cause or a rule changed after that means regenerating the pack and re-checking every document.
5. The order of cuts in section 12 does not change. One line is added there: if the other 16 causes are not done by the evening of 19 December, the channel screens are built on the measures that exist and the agent's evaluation is reported for the implemented causes only.

## 12. Risks and fallbacks

This is the risk plan of 15 December 2026, kept as a record. How the agent pass of 17 December went is in sections 4.5 and 4.10.

| Risk | Sign | What the team does |
|---|---|---|
| The API key fails or runs out | No working key when a run starts | The key has been in place since 14 December. Without it the journey still runs on the rules: proposals, approvals and export need no model, and a case shows its stored investigation or the rules' own reading (`mra agent rules-only`). But a submission with no live AI would lose most of the "meaningful AI" credit. If the key is lost, item 11 moves and item 15's narrative is cut to rule-based text |
| The agent disagrees with the engine on many orders | Agreement below 90% on the first full pass | Read the disagreements by cause: a missing fact in a tool, an unclear definition in the prompt, or a rule in the engine that is wrong. Fix the first two on the 40-case subset, with a cap of two days. Fix the third with a test. Never tune the engine toward the model without evidence. If agreement is still low, ship it: a disagreement is run once more on the upper tier and shown with the case, and the measured number is reported as it is (as designed, disagreements also went to a person; as built, only the rules' plan sends a finding to a person). The video shows one disagreement being handled |
| An in-window order is given a component that chases money, or an order whose decision is a wait is given any component other than `WAIT` | Any count above zero in the evaluation | The checker already rejects it under C4; the count is still treated as a release blocker for the prompt |
| Time runs out before the UI is polished | Item 10 not done on 17 December | Items 19, 20 and 21 are outside the plan already. Two cuts are applied now: the bank portfolio (one consent-gated merchant page stays) and the live re-run (the stored trace stays). If time still runs short, cut in this order: charts (tables stay); AI narrative for merchants other than the three in the demonstration (deterministic text stays); the automatic re-run of a routine case on the upper tier (a failed case then goes to a person with a deterministic draft). One case is added to this order: if the other 16 causes are not done by the evening of 19 December, the channel screens are built on the measures that exist and the agent's evaluation is reported for the implemented causes only. Never cut: the four situations, the edge case, both merchant views with the VPBank block, approvals with two people, the audit trail, the consent gate, no personal data loaded, tenant isolation, deterministic mode, the README's Testing section |
| A late clarification changes a rule | A new entry in the organisers' log | Every rule choice is a parameter with a test. Change it, run `npm run check`, update the expectations file in a reviewed pull request, run the `gen:` scripts (section 10.2). The agent reruns only the cases whose evidence changed. After the freeze, a clarification that is not a one-parameter change is documented as an assumption in the README |
| The dataset study's counts change | A total differs | One expectations file; the structure does not depend on any count |
| Rate limits on a new account | 429 responses during the run | Lower the concurrency; the run resumes; run overnight |
| A beta parameter combination is rejected (fallback with structured output) | 400 on the smoke call | Drop the fallback parameter; a refusal then goes straight to "Rules only", which is already designed |
| Personal data in the video | A name on screen | No personal field is loaded, so none can be shown; T11 |
| A VPBank term changes after the schedule effective 1 August 2026, or a row was entered wrongly | A new notice from the bank; a check against the PDF | It is one row in a table with a status and a source; correct it or set it to `ASSUMPTION`, and the screen and ranking follow |

## 13. Left to the builders

- Internal names of classes, functions and files inside a module, within the interfaces of section 2.2.
- The exact wording of the prompts, within the outline and the rules in `agent-contracts.md`; the three worked examples from the fixture.
- The visual design: colours, typography, spacing, the chart types, the wording of every string in both languages.
- Nothing on the form of a name on screen: no name is loaded, so there is no masked form and no pseudonym to settle.
- The SQL of the stored tables, within the columns of section 2.3.
- Threshold values of the recommendation rules, as parameters with a reason each.
- Versions of dependencies and of the CI actions, pinned at build time to current stable releases.
- The exact flags of `uv` and `npm` behind the root scripts.
- The precedence order of causes is no longer left open: it is the parameter `primary_precedence`, all 21 cause codes, listed in section 3.2.

## 14. Where each requirement lives

### 14.1 What the MVP must do (case, section 6)

| Requirement | Part of the design |
|---|---|
| **Analyze:** match rate | Section 6, money matched and fully matched; screen 9 (Channel analysis, tab Measures); `core/measures.py` |
| Deductions and effective fee | Section 6, deductions as taken and as contracted, effective fee and total deduction rate |
| Settlement speed | Section 6, true median, maximum, on-time rate |
| Unresolved differences | Section 6; screens 2 (Overview) and 9 (Measures) |
| Open exposure and ageing | Section 6, owed and held apart with labelled parts; ageing on both |
| Sales apart from non-sales credits | Sections 3.4 and 6 |
| **Forecast:** contractual net and expected payout date for each order | Sections 3.1 and 3.2; `core/forecast.py`; screen 3 (Orders); test T1 |
| **Evaluate:** compare expected with actual across payment, settlement, bank and books | Sections 3.3 to 3.6; `core/match.py`, `bank_lines.py`, `evidence.py` |
| Decide which orders are exceptions | Section 3.6; `is_exception` from the catalogue; the window rule |
| Assign a root cause from the catalogue | Section 3.6, signatures over structured fields; the agent's blind second reading, section 4 |
| Size the open exposure with an audit trail | Section 3.6 order-level sizing with basis labels; evidence references on every finding; section 5.3 |
| **Recommend,** per exception: a proportionate action | Section 4.7 action policy; watch list; each small claim on its own line at low priority, section 5.2 |
| The accountable owner | Catalogue default owner, checker rule C7 |
| The approval path | Section 5.2, computed by the core |
| The evidence | Evidence tab; references in every draft, section 4.4 |
| Claim, refund, book correction or simply waiting | Action components, section 4.7 |
| Customer-money cases first | Queue order, section 8.2 findings route; screen 5 (To do) |
| Per merchant: keep, change provider, add or drop a channel | Section 7.1 |
| **VPBank alternative:** closest service, comparison, what would make it better | Sections 7.2 and 7.3 |
| VPBank figures sourced or labelled; sandbox fees never reused | Section 7.3 terms table, loader checks, status badges |
| Ranking stays honest | Section 7.3 ranking rule |
| A UI that runs the whole workflow; integrations simulated | Sections 8.3 and 8.4; export is a document, section 5.2 |

### 14.2 Required user protections (case, section 6.4)

| Protection | Part of the design |
|---|---|
| The agent proposes and never executes | The agent has six read-only tools and no route that writes (section 4.3); a proposal is exported as a document and a person sends it (section 5.2); the output schema has no field for execution |
| A named human approval for every action | Section 5.2; approvals table with the user; no proposal leaves `PROPOSED` without one |
| A second named approver above VND 1,000,000 or for any change to the books | Section 5.2, computed by the core; unique constraint on (proposal, user); the threshold is tested in the rule engine (`backend/tests/core/test_ac_policy_approval.py`), the workflow store refuses a single approval above it, and the workflow test T13 is built (`backend/tests/workflow/test_t13_approvals_at_the_boundary.py`) |
| An audit trail linking each finding and action to its source records and approvers | Section 5.3; evidence references on findings; history tab |
| Consent recorded before verified revenue is used for financing or any other purpose | Section 5.4: two purposes; bank staff refused without the advisory consent; the financing purpose only recorded; audit events |
| Buyer personal data kept out of prompts, logs and the video (not loaded at all) | Section 2.5; checker C8; test T11 |
| One merchant's data never shown to another | Section 2.4; checker C9; test T10 |

### 14.3 What loses marks or earns none

| Item | Part of the design |
|---|---|
| Money in transit presented as a loss | The window rule in sizing (section 3.6); checker C4 and C11; evaluation metric with a target of zero |
| Money movement or book change without approval | Sections 4.3 and 5.2 |
| Data leaking between merchants | Section 2.4 |
| Rules keyed to description wording, identifiers or row order | Sections 2.3 (opaque identifiers), 2.5 (free text never read by a rule), 3.1 (no positional reads), 3.4 (structured ties, text as corroboration); 3.6 (the cash day's reporting convention); tests T4 and T8 |
| A number in a document that differs from the code | Generators (section 10.2), figures pack, drift tests |

## 15. Decision log

In the format of the decision log, [`../research/06-decisions.md`](../research/06-decisions.md).

| No. | Decision | Why | Alternatives considered |
|---|---|---|---|
| AD-01 | Python 3.12 with FastAPI and Pydantic for the core, the agent and the API | Exact integers; the working rules are already Python; the engineers' common language; OpenAPI for free | TypeScript everywhere; Python with Streamlit |
| AD-02 | Money is `int` VND; rates are integer basis points; no float in the core, enforced by a test | Wrong arithmetic loses marks directly | `Decimal`; floats with rounding |
| AD-03 | Load the CSV files with the standard library into frozen typed records, checked against the manifest | No silent type coercion; 36,705 rows | pandas or polars; the package's SQLite copy |
| AD-04 | Derived results in memory per run; only workflow state in SQLite | Findings are a pure function of data and rules; one source of truth; no server to install | PostgreSQL; an ORM; storing findings |
| AD-05 | React, TypeScript and Vite with Tailwind and the project's own components; typed dictionaries for Vietnamese and English | UX is marked; a missing translation fails the build | Streamlit; server-rendered templates with HTMX; Next.js; an i18n library |
| AD-06 | REST with one error shape, pagination, generated OpenAPI and generated front-end types | The API specification is a deliverable and must match the code; two people build either side of it | Hand-written specification; GraphQL |
| AD-07 | Root npm scripts as the task runner; one CI job; CI runs on an invented mini data set | Runs the same on Windows, macOS and Linux; the organisers' data is not in the repository | Makefile; `just`; committing the data |
| AD-08 | Messages API with our own tool loop | Tools are local and bound to one merchant; every call is logged and audited, and its records carry no personal field; the product must run offline; the prompt document must match the code | Managed Agents (the vendor's default for agents); the SDK tool runner; the Batches API |
| AD-09 | Two models routed by a rule: `claude-haiku-5-5` for routine exceptions (as designed, also channel advice and questions; neither is built); `claude-opus-5-5` for the exceptions a rule marks as hard (as designed; the rule is not built, section 4.1) and for routine cases that fail a check. One loop, one prompt, a model name per tier | About USD 0.022 per exception instead of USD 0.090, and about VND 54,000 per merchant a year instead of VND 244,000 in the base case (research note 10). The hard 13% keep the strongest model | `claude-opus-5-5` on every exception: four times the cost, and more than the business case allows per merchant. `claude-haiku-5-5` on everything: cheapest, but the hard cases are where a wrong reading costs most. A second code path with batching: saves USD 0.0014 per case |
| AD-10 | The agent writes references, never figures; the checker rejects any digit | A number on screen is the core's or absent; formatting per language comes free | Letting the model write numbers and validating them afterwards |
| AD-11 | The agent investigates without seeing the core's cause or exposure | Agreement then carries information | Giving the model the core's verdict to explain |
| AD-12 | Tenant isolation by a per-merchant scope object passed to every stage, tool and route | A leak materially reduces marks; isolation by construction is testable | Filtering by merchant id inside each query |
| AD-13 | Personal and free-text fields are not loaded: as decided on 15 December they were wrapped at load, masked everywhere and compared only inside the core; as built they are not loaded at all, so none reaches the model or a screen (a reason typed by a signed-in user is that user's own record) | Required protection; removes instruction text hidden in data | Masking at the prompt boundary only; an unmask switch |
| AD-14 | Every signature is tested on every order; one primary by precedence; exposure is entitlement minus money received at order level | First-match precedence can hide one problem behind another; a per-cause amount is wrong when two causes meet | First match wins; sizing per cause |
| AD-15 | Bank lines are classified by counterparty and link fields; transfers match one credit to one order | No dependence on description text; an interest credit can otherwise match an order | Classifying by the description |
| AD-16 | A chargeback is tied by structure (acquirer, timing, amount relation); the text only corroborates and can never classify alone | Text ties fail silently when a format changes | Reading the order reference from the description |
| AD-17 | A mis-linked payment is one finding over two orders with conflicting evidence, a provisional exposure, a mandatory human determination and no customer contact before it | Exactly one sale is unpaid and the two keys disagree about which | Exposure 0 on both; trusting the gateway reference without review |
| AD-18 | Difference type is derived from the order's money position | It answers the case's question for every order, including one with several causes | Mapping each cause to a type |
| AD-19 | Approvals computed by the core; two different named people enforced by the database; nothing is executed: a person exports, sends and closes | The model must not be able to lower a control | Letting the agent state the approval path |
| AD-20 | Append-only audit table with a hash chain, written in the same transaction as each change | The trail must be trustworthy and cheap to verify | A log file; mutable history |
| AD-21 | Two consent purposes; bank staff reach a merchant only with consent | Bank access refused without the advisory consent, tested on the route and on the list; it places consent at a real point in the journey | A single checkbox with no effect |
| AD-22 | VPBank terms in a table with a status per figure; ranking uses contract and published figures only; a break-even states what would make VPBank better | Keeps the ranking honest whatever the state of the sources | Hard-coding fees; ranking on assumed figures |
| AD-23 | The payment-complaint clock (Circular 15/2024/TT-NHNN, Article 6) is a labelled reference date from a table, used for double charges and provider claims. A card dispute shows an estimated day to send its documents instead, from the shortest period two banks publish, labelled as an estimate. A merchant's own refund of a cancelled order gets a target of our own, 7 days from the cancellation, held as a parameter and labelled "our target, not a legal deadline" | Dates inform priority without becoming rules the case did not set; no general legal deadline for a merchant's own refund was found | Engine rules on statutory dates; Article 38 of the Consumer Protection Law 19/2023/QH15 as a general refund deadline (it covers only a consumer ending a distance contract over inaccurate or incomplete seller information) |
| AD-24 | Deterministic mode builds the same result through the same checker; recorded runs stay in the machine's workflow database and are not committed (export and import are not built, section 4.9). Seven named cases are written out as text in `docs/generated/agent-cases.md` (22 December 2026), so that the agent's work can be read without a key | The journey must run with no key and no network; derived data stays out of the repository | Committing a recorded run; a separate demo path |
| AD-25 | Merchant screens show a plain sentence with its evidence and accounting entries side by side; a journal correction is explained in words and shown as lines | The person who keeps the books needs both: the sentence to understand the case and the lines to book it (BRD section 1.2) | Plain language first with the accounting one click away |
| AD-26 | The deterministic engine is built by engineer A (matching, evidence, causes and sizing, the action policy and the non-AI drafts, the measures and the figures export, the mini fixture); engineer B keeps the checker, the agent, the evaluation, the recommendation and the prompt document (14 December; D-23) | After four lost days everything from matching to the agent sat with one person, so the product's whole journey depended on one queue | Keep the split and accept the risk; pair on every item |
| AD-27 | Build situation by situation: the four situations and the edge case end to end without AI by the end of 17 December and with AI by the end of 18 December, then every order and cause on 18 and 19 December (14 December; D-24) | A journey that runs early is what the video, the judges' checklist and the documents all need; building layer by layer for all 2,400 orders first risks having nothing that runs | Finish each layer for every order before joining them |
| AD-28 | A 403 `ROLE_NOT_ALLOWED` when a signed-in user's role may not perform an action; any approver may return a proposal with a reason, which sends it back to drafting; the workflow store enforces both (15 December; D-27; the return to drafting 21 December, F20) | The code table had no code for "wrong role", and section 5.2 already says a return comes with a reason | Reuse `NOT_AN_APPROVER` for every role refusal |
| AD-29 | The front end's API types are generated from the OpenAPI file, and an end-to-end smoke against the real API runs on every pull request (15 December; D-28) | The API and the front end were built in parallel from the same design text and diverged on fifteen names and values; each passed its own tests | Hand-written types kept in step by review |
| AD-30 | **Superseded in part by section 3.6 as built; see D-39.** All 21 catalogue codes are implemented, `NOT_ASSESSED` now covers only an order that no row of the entitlement table covers, and an order is matched only when it has one of the three clean shapes. Three shape notes for the rule engine as built (15 December; D-29). The primary cause is recorded on the order's assessment, not on the finding. A sixth difference type, `NOT_ASSESSED`, with the label `NOT_YET_ASSESSED` and no exposure, covers an order in a state the rules do not cover yet. An order with a non-zero exposure and no finding from the implemented signatures carries `CAUSE_PENDING`, counts as an exception and is never typed `NONE`; `DELAY` means the cut-off is inside the window and money is still due | One finding can span two orders (the mis-linked payment) and be primary on one and not on the other; an order the rules do not cover must never be shown as matched; money at stake with no cause yet must not read as matched, and an order paid in full inside its window is not late | A primary flag on the finding; treating uncovered orders as matched; typing every order inside its window as `DELAY` |

## 16. Points raised at the proposal review

16.1 lists the choices this design put to the team at the proposal review; 16.2 lists the assumptions that stand.

### 16.1 Decisions

| Point | Options | Recommendation |
|---|---|---|
| The stack | As section 1; or Python with Streamlit; or TypeScript everywhere | As section 1 |
| API spending and the models | Routed: `claude-haiku-5-5` for routine cases and `claude-opus-5-5` for hard ones, ceiling USD 150 (section 4.5). Or `claude-opus-5-5` on everything: about USD 290. Or `claude-sonnet-5-5` on the hard cases: lower again, if the middle model is added to the comparison and it supports it. Or no live AI | Routed, with the ceiling of USD 150. The comparison run decides whether `claude-sonnet-5-5` takes over the hard cases |
| Refusal fallback | Enabled: a request the model declines is retried by the vendor on another Claude model, and the serving model is recorded. Or disabled: a refusal goes straight to "Rules only" | Enabled |
| Merchant data sent to the model provider | Order, payment and book figures of synthetic merchants, with no personal or free-text field, go to the Anthropic API. Or deterministic mode only | Send; state it in the README and as a production risk in the BRD |
| Who hosts the agent loop | Our own loop on the Messages API; or Managed Agents, in beta, hosted by the vendor, billed for session time and keeping session history until deleted | Our own loop |
| Buyer names on screen | None loaded, so none shown and no unmask; or an unmask switch for the merchant's own users | None loaded in the MVP |
| Second approver for a household business | A second person named by the merchant owner; or the bank; or one approver for households | A second named person; without one, two-approval actions wait |
| CI without the organisers' data | An invented mini data set; or committing the data to the private repository | Mini data set |
| The dates in section 11.3 | As proposed; or a later freeze with less spare time before submission | As proposed |
| Who records a determination | Any approver; or the owner and the accountant | The owner and the accountant; the one who records may also approve, and a second approval must come from someone else |

### 16.2 Assumptions that stand

1. The dispute handling charge of VND 100,000 is taken from the package's worked example and used as a sandbox parameter.
2. Seven days from the cancellation is our own target for a refund of a cancelled order (BRD R-29).
