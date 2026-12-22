# REVIA: AI Merchant Revenue Assurance Agent

![REVIA](docs/brand/revia-horizontal.svg)

REVIA (Revenue Intelligence Assistant) tells a household business or micro enterprise selling on several channels what each order should have paid and when, explains each difference and drafts an action for named people to approve; it never moves money or changes the books.

- **Video:** [demo with English subtitles](https://github.com/hoanghero125/hack4biz-r2-topic2-5braincells/releases/tag/r2-submission), recorded from the submitted commit
- **Status:** the rule engine classifies all 2,400 orders, the API runs on it, and the web app runs on the API.
- Hack4Biz Season 1, Round 2, Topic 2 · Team 5 braincells · case sponsor VPBank

![The case file of ORD-00047: its progress, the letter to the carrier, and the approval beside it](docs/images/case-ord-00047.png)

## Where to look

| What | In one line | Video | Read | Proof |
|---|---|---|---|---|
| Business Analysis (30%) | Five merchant pains, dated sources, rules with reasons, traced to tests | 0:15 | [BRD 1.10](docs/brd/brd.md), sections 1 to 5 | [`rtm.md`](docs/requirements/rtm.md), [`figures.md`](docs/generated/figures.md) |
| Solution Design (25%) | Rules compute every figure; the AI investigates and is checked; people approve | 1:02, 2:54 | [BRD 3.2.2](docs/brd/brd.md#322-to-be-process-description), what the agent adds; [Architecture, section 4](docs/proposal/architecture.md#4-the-agent) | [`agent-cases.md`](docs/generated/agent-cases.md): seven cases as the AI worked them; [`prompt-engineering.generated.md`](docs/generated/prompt-engineering.generated.md), [`backend/tests/guard/`](backend/tests/guard/) |
| MVP quality (25%) | Every order, from the finding to the approval, the letter and the follow-up | 0:42 | [Testing](#testing) | [`situations.spec.ts`](frontend/e2e-walk/situations.spec.ts), [`test_proposal_letter.py`](backend/tests/api/test_proposal_letter.py) |
| Documentation and Presentation (20%) | The eleven deliverables | All | [Deliverables](#deliverables) | [`status.md`](docs/status.md) |
| Money at risk: ORD-00047 | Cash on delivery 79 days overdue: claim VND 418,460 from the carrier | 0:42 | BRD Appendix F.2, example 1 | `test_ac10_situation_1_*` in [`test_ac_policy_data.py`](backend/tests/core/test_ac_policy_data.py) |
| Customer money: ORD-00373 | Charged twice: refund VND 931,000 to the customer first | 2:14 | BRD Appendix F.2, example 2 | `test_ac10_situation_2_*`, same file |
| Wait, no claim: ORD-02186 | The money is still inside its payout window | 1:39 | BRD Appendix F.2, example 3 | `test_ac10_situation_3_*`, same file |
| Our own: ORD-02095 | The first AI answer was refused by the checker; the books are wrong and no money is owed | 2:54 | BRD Appendix F.2, example 4 | `test_ac10_situation_4_*`; [`agent-cases.md`](docs/generated/agent-cases.md) |
| Channel advice: MCH-018, MCH-011 | Which channel to keep or change, beside the closest VPBank service and its cost | 3:29, 3:56 | [The two merchant views](#the-two-merchant-views); BRD 4.2, BR-20 | [`test_ac_vpbank.py`](backend/tests/core/test_ac_vpbank.py) |

## The result

| Figure | Source |
|---|---|
| Practice set: 50 of 50 on net amount and 50 of 50 on payout date | `npm run check` |
| 2,400 orders: 1,813 matched, 220 not yet due, 367 exceptions (181 loss, 30 excess, 156 bookkeeping) | [`figures.md`](docs/generated/figures.md), sections 1, 5 and 7 |
| VND 62,569,719 owed to merchants and VND 17,436,254 held for customers, never netted | [`figures.md`](docs/generated/figures.md), section 5 |
| AI: the first answer agrees with the rules on 335 of 360 cases (93.06%; agreement, not accuracy) | [`agent-eval.md`](docs/generated/agent-eval.md) |
| AI control test: 320 orders that need no action (220 still waiting for their payout, 100 clean look-alikes); the agent proposed chasing money on none. 60 exceptions asked three times gave the same cause all three times in 43 | [`agent-controls.md`](docs/generated/agent-controls.md) |
| 333 of 367 cases show the AI's answer, 34 the rules' text; the run cost USD 10.75 | [`agent-eval.md`](docs/generated/agent-eval.md) |

## How it works

1. A rule engine (code, no AI) computes each order's net amount and payout date from the contract and the calendar.
2. It matches them with payment, settlement, bank and book records, and names each difference, cause and amount.
3. An AI agent investigates each exception with read-only tools; a checker refuses unsafe answers, and the rules' text stands in.
4. Named people approve: two above VND 1,000,000 or for any change to the books. The approved case gives a letter to print or save as PDF, with JSON beside it; nothing is sent.
5. The case is followed until money and books agree. The bank sees one business only after its owner agrees.

![System overview](docs/diagrams/system-overview-slide.png)

## Status

| Part | State | Detail |
|---|---|---|
| Rule engine | Built and tested | All 21 causes, bank lines classified |
| Workflow store | Built and tested | Two-person approvals, audit trail in which each entry carries a fingerprint of the one before, so a changed entry is detected |
| API behind the contract | Built and tested | Every read and write of the screens answers from the engine and the store; the recommendation is worked out from the loaded data at each start, so there is nothing stored to regenerate |
| Web app | Built | Screens 1 to 12 of BRD section 4.1, among them Receivables, Untied credits and Period revenue; screens 13 (rules and method) and 14 (Ask) are out of this round. The case file shows the evidence with time, amount, partner reference and status, every AI run and the question to confirm |
| Case follow-up | Built and tested | Sent, replies, the steps of a reversal (a step is recorded done once; the books need a second person), closing and days open |
| Investigation agent and its checker | Built and tested | Asks the small model first and the larger one once when needed; a checked answer or the rules' text is stored for every exception of the organisers' data ([`agent-eval.md`](docs/generated/agent-eval.md)) |

Full detail: [`docs/status.md`](docs/status.md).

## Run it

You need [uv](https://docs.astral.sh/uv/) and Node.js with npm (tested with Node 24 and uv 0.13.6; the browser tests also need `npx playwright install chromium` in `frontend/`). Unzip the organisers' data package (not committed) into `assignment/dataset/` and check it against [`assignment/README.md`](assignment/README.md). From the repository root:

```bash
npm run setup
export MRA_DATA_DIR="$PWD/assignment/dataset/ai-merchant-revenue-assurance"
uv run --project backend mra proposals create   # store the proposed actions once
uv run --project backend mra agent rules-only   # no API key: store the rules' own reading of each exception
npm run dev:api                                 # terminal 1
npm run dev:web                                 # terminal 2: http://localhost:5173
```

Sign in as a demo user, with no password. Screens are Vietnamese; English is chosen in Settings. Without the data package the app runs on sample data.
The `mra` commands and the API read a `.env` file at the repository root when there is one; a variable already set in the environment wins over the file. Start from [`.env.example`](.env.example). Details: [`docs/running.md`](docs/running.md).

### Run the API

`npm run dev:api` serves on http://127.0.0.1:8000. `MRA_SESSION_SECRET` signs the sign-in cookie (set your own outside development); `npm run gen:api` rewrites `docs/api/openapi.json` after a route change. Specification: [`docs/api/README.md`](docs/api/README.md).
With the data package, every read answers from the engine and the workflow store, and only the regeneration of the recommendation answers `501 NOT_AVAILABLE_YET`. There is nothing to regenerate: the recommendation is worked out again at each start. On sample data every write route answers `501`. An AI text is served only when the checker accepted it unchanged.

### Front end

`npm run dev:api` and `npm run dev:web` run the API and the web app; the web app proxies `/api`. `npm --prefix frontend run test:smoke` runs the end-to-end smoke against the real API.

## Run the agent

```bash
uv sync --project backend --extra ai
uv run --project backend mra agent run --data DIR --merchant ID [--order ID] [--limit N] [--pool N] [--force] [--db PATH]
```

It needs `ANTHROPIC_API_KEY`; the spend is capped at USD 15 (`run_budget_cents`). Without a key the product works on rules only: `mra agent rules-only` gives every exception the rules' own reading, checked like an answer of the AI and labelled "Rules only" on the AI analysis tab. Our stored run is not committed; [`agent-cases.md`](docs/generated/agent-cases.md) tells seven of its cases: what the AI read, the causes it weighed, what the checker refused and the letter it drafted.
Three commands use it: `mra agent smoke` investigates one order with a real model call on each tier (or on one, with `--tier`) and prints the cost; `mra agent run` investigates one order or a merchant's exceptions and stores each case; `mra agent controls` runs the control test and asks only the calls missing from its results file (none, as committed).
Proposals, approvals, determinations, consent, the agent's investigations and the audit trail live in one SQLite file, `var/mra.sqlite3` by default.

## Testing

### Steps a judge can repeat

1. Run `npm run check`: the first line is `PRACTICE SET GATE: net 50 of 50, date 50 of 50`.
2. Run `npm run lint` and `MRA_DATA_DIR=<absolute path> npm test`. Result on 22 December 2026: back end 9,677 passed and 10 skipped, front end 1,305 passed.
3. Start the product as above and walk the four situations below.
4. Consent: sign in as `Owner MCH-018`, open Channel analysis, "Sharing with the bank", choose "Agree to share" for payment channel advice. Sign out, sign in as `Bank staff`: Businesses lists that one business, and its summary shows totals and channel verdicts, no single order.

### The four situations and the edge case

| Order, sign in as | Records | Finding, and why it is right | What to do on screen |
|---|---|---|---|
| ORD-00047, MCH-018 | Cash on delivery placed on a holiday; `JNT` holds VND 436,000 | `COD_NOT_REMITTED`, loss VND 418,460: 79 days past its date, net of the carrier fee | Approve the claim (one person), then print the letter |
| ORD-00373, MCH-011 | Two paid `VNPAY` captures of VND 931,000 | `DUPLICATE_CAPTURE`, excess: one sale's net is VND 922,807 and twice that arrived; the customer is owed VND 931,000 | Two different people approve the refund and book entry |
| ORD-02186, MCH-018 | Cash on delivery placed on a Saturday; `GHTK` holds VND 134,000 | `IN_TRANSIT`, delay, exposure 0: inside the payout window at the cut-off | Receivables lists it; there is no button |
| ORD-02095, MCH-030 | `MOMO` fee at the contract's 150 bps; books at the old 110 bps | `STALE_FEE_SCHEDULE`, bookkeeping: money is right, books differ by VND 6,712 | AI analysis tab: first run refused, second passed. Two people approve the correction |
| Edge: ORD-01482 and ORD-01483, MCH-031 | One `MOMO` payment of VND 1,918,000; gateway and merchant system name different orders | One `ORDER_MAPPING_ERROR`, `CONFLICTING_EVIDENCE`: a person decides before any customer is contacted | Record the determination, then two approvals |

Both blocks below walk them on screen by themselves (free ports 8000 and 5173 first). With the data package, no API key and the store made by the steps of [Run it](#run-it), the two merchant views included; the walk works on a copy of the store:

```sh
MRA_WALK_STORE_SOURCE="$PWD/var/mra.sqlite3" MRA_WALK_NO_MODEL=1 npm --prefix frontend run test:walk
```

Without the package, on the invented mini data set:

```sh
MRA_DATA_DIR="$PWD/backend/tests/fixtures/mini" MRA_DB_PATH="$(mktemp -d)/mra.sqlite3" npm --prefix frontend run test:smoke
```

### The two merchant views

| | MCH-018 | MCH-011 |
|---|---|---|
| Orders: matched / not yet due / needing action | 45 / 6 / 8 | 46 / 5 / 8 |
| Due orders fully matched | 45 of 53 (84.91%) | 46 of 54 (85.19%) |
| Fees and commission taken, share of settled orders' value | 1.94% | 7.24% |
| Median days to be paid; paid on time | 2.0; 39 of 42 | 3.5; 52 of 53 |
| Shortfall | VND 1,853,890 | VND 1,838,585 |
| Overpayments to refund, never netted | none | VND 1,720,047 |
| Advice by channel | Website: change provider. POS: keep | Website: change provider. Shopee and TikTok Shop: keep |
| Advice for the business | Open a separate business account | none |

The figures are in [`figures.md`](docs/generated/figures.md), sections 1 to 7; the verdicts are computed by rules, each shown with the closest VPBank service (section 9).

Recommended move for both websites: offer cash-on-delivery buyers VietQR, which each shop already accepts. MCH-018 has 2 website cash-on-delivery orders past due (VND 1,161,970), MCH-011 has 1 (VND 1,723,585). The closest VPBank service, MerchantQR (published fee 0.30% before VAT), costs more than VietQR, which is free under the current contract, so it is the better choice only if it pays within 1 business day and carries the order reference; VPBank publishes no settlement time. MCH-018's store keeps its provider (closest VPBank services: MerchantQR 0.30%, POS and SoftPOS 0.70% on domestic debit cards). No VPBank service replaces marketplace escrow.

### Edge cases covered by tests

Holidays, weekends and the cut-off hour to the second; a short payout inside and outside its window; an order matched only in one of three clean shapes; no second approval by the same person; a cut or rewritten audit trail detected against a recorded head. Details: [`docs/testing.md`](docs/testing.md).

## Assumptions and limitations

- The rules of the case's Appendix A and the contract file are taken as given; where silent, our own rule choices stand ([BRD 1.10](docs/brd/brd.md), section 6.3). The 4 card orders whose rail matches neither contract fee are priced on the domestic rail and labelled `ASSUMED_CARD_RAIL`.
- The data is synthetic: it shows how the product behaves, not the market. VPBank figures are not in it, so each carries a dated source or an "assumption" label.
- Every integration with a bank, provider, marketplace or carrier is simulated from the organisers' data package, the only data the product reads. Sign-in is simulated, and the product runs locally and is not deployed.
- Demo approvers are named by role and merchant code (`Owner MCH-018`, `Accountant MCH-011`), because the data package has no list of staff and the team invents no person. Each is a separate user; where two approvals are needed the second must come from another user, and the audit trail records who decided.
- The AI runs only from the command line; channel verdicts come from the rules alone. A comparison of models was not run.
- A sent claim closes on its bank credit when new bank lines are loaded and `mra proposals create` is run; the data package ends on 2 December 2026, so this is shown by a test, not on the screen.
- REVIA ties every customer credit in the package, so the Untied credits screen has none to show.
- Five situations absent from the data are not typed precisely; each goes to a person. The audit trail has no key: see [Verify the audit trail](docs/running.md#verify-the-audit-trail).

## What is here

- [`backend/`](backend/): the engine, the workflow store, the HTTP API and the command line, with tests.
- [`frontend/`](frontend/): the web app.
- [`docs/`](docs/): all documents. [`assignment/`](assignment/): the case; the data package goes here, uncommitted.

## Deliverables

| No. | Deliverable | Where |
|---|---|---|
| 1 | Project Overview (.pptx) | [REVIA-deck.pptx](docs/business/slides/REVIA-deck.pptx), [editable](docs/business/slides/REVIA-deck-editable.pptx), [PDF](docs/business/slides/REVIA-deck.pdf); 12 slides, the organisers' limit of 20 December 2026 |
| 2 | BRD (.docx) | [REVIA-BRD-v1.10.docx](docs/brd/REVIA-BRD-v1.10.docx), [PDF](docs/brd/REVIA-BRD-v1.10.pdf), [source](docs/brd/brd.md) |
| 3 | Business Flow Diagram, As-Is and To-Be | [As-Is](docs/diagrams/REVIA-BPMN-as-is.pdf), [To-Be](docs/diagrams/REVIA-BPMN-to-be.pdf) |
| 4 | Use Cases and User Stories | [`use-cases.md`](docs/requirements/use-cases.md) |
| 5 | Wireframe or UI Mockup | [`ui-mockup.md`](docs/design/ui-mockup.md) |
| 6 | Sequence Diagram | [`sequence-exception.png`](docs/diagrams/sequence-exception.png) |
| 7 | API Specification | [`docs/api/README.md`](docs/api/README.md) |
| 8 | Prompt Engineering Document | [`prompt-engineering.generated.md`](docs/generated/prompt-engineering.generated.md); results in [`agent-eval.md`](docs/generated/agent-eval.md) and [`agent-controls.md`](docs/generated/agent-controls.md); seven cases told one by one in [`agent-cases.md`](docs/generated/agent-cases.md) |
| 9 | Source code | This repository, tag `r2-submission` (hash in the submission form and the video) |
| 10 | README | This page |
| 11 | Video Demo (3 to 5 minutes) | [Release `r2-submission`](https://github.com/hoanghero125/hack4biz-r2-topic2-5braincells/releases/tag/r2-submission); script: [`demo-script.md`](docs/demo-script.md) |

## Team

| Name | Role | GitHub |
|---|---|---|
| Nguyễn Như An | Project manager | `nevertrustant` |
| Nguyễn Mỹ Dung | Business analyst | `mydung99` |
| Vũ Thùy Linh | Product and marketing | `linhvuuu79` |
| Nguyễn Tiến Đạt | AI and data engineer | `datptitudu2` |
| Đỗ Phạm Bảo Hoàng | Fullstack engineer, repository owner | `hoanghero125` |

## Sources and data notes

Market sources are dated in BRD Appendix H; research notes are in [`docs/research/`](docs/research/README.md). The data package holds buyers' names, phone numbers and addresses: it is not committed, the loader skips those columns and keeps no clear bank-line text, so none of it reaches an output, a log or a prompt.
