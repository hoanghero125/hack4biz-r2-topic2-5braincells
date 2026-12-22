<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/revia-horizontal-on-dark.svg">
  <img src="docs/brand/revia-horizontal.svg" alt="REVIA" height="64">
</picture>

# AI Merchant Revenue Assurance Agent

**REVIA (Revenue Intelligence Assistant) shows a small merchant which sales were not paid as agreed, explains why, and prepares the next step for a named person to approve.**

- Hack4Biz Season 1, Round 2, Topic 2 · Team 5 braincells · case sponsor VPBank

[Demo video][video] · [Slides](docs/business/slides/REVIA-deck.pdf) · [BRD](docs/brd/REVIA-BRD-v1.10.pdf) · [Run it](#run-it) · [Test it](#testing) · [All deliverables](#deliverables)

![The case file of order ORD-00047: the progress of the case, the letter the AI drafted to the carrier, and the approval beside it](docs/images/case-ord-00047.png)

## What it does

A shop that sells on its website, on marketplaces and at the counter is paid by carriers, payment providers and marketplaces, on different days and after different fees. Its owner has bank alerts and a spreadsheet, and money that is late looks the same as money that is lost. For every order, REVIA:

- works out what should arrive, and on which day, from the contract and the calendar;
- compares that with the payments, the payouts, the bank statement and the books, and names each difference with its cause and amount;
- has an AI agent investigate each exception, explain it and draft the letter;
- puts the action in front of a named person, or two different people when it is above VND 1,000,000 or changes the books;
- says "wait" when the money is still on its way, and puts money that belongs to customers first;
- reviews each sales channel, with the closest VPBank service and its cost beside it.

REVIA never moves money, changes the books or sends anything by itself.

## Results on the organisers' data

| Measure | Result |
|---|---|
| Practice set | Net amount right on 50 of 50 orders, payout date right on 50 of 50 |
| All 2,400 orders | 1,813 matched, 220 not yet due, 367 exceptions |
| Money at stake | VND 62,569,719 owed to merchants; VND 17,436,254 held that belongs to customers, never netted |
| AI investigation | The first answer names the same cause as the rules on 335 of 360 cases (93.06%). This is agreement, not accuracy |
| AI on 320 orders that need no action | It proposed chasing money on none |

Sources: [`figures.md`](docs/generated/figures.md), [`agent-eval.md`](docs/generated/agent-eval.md) and [`agent-controls.md`](docs/generated/agent-controls.md), each written by a command of the product.

## How it works

| Who | Does | Never does |
|---|---|---|
| **Rules** (code) | Compute every amount, date, cause and action; decide how many approvals are needed; check every AI answer | Guess: conflicting evidence goes to a person |
| **AI agent** (Claude) | Reads the records of one merchant without being told the rules' answer, weighs the possible causes, explains the case and drafts the letter | Types a figure, approves, or writes to any system |
| **People** | Settle conflicting evidence, approve or return, send the letter, close the case | Approve twice on the same case |

![System overview: the web app, the API, the workflow store, the checker, the agent and the rule engine](docs/diagrams/system-overview-slide.png)

When the checker refuses the agent's answer, a stronger model is asked once. If that fails too, the case shows the rules' own text, labelled "Rules only". More in the [architecture](docs/proposal/architecture.md) and in [seven cases as the agent worked them](docs/generated/agent-cases.md).

## Run it

You need [uv](https://docs.astral.sh/uv/) and Node.js with npm (tested with uv 0.13.6 and Node 24). Unzip the organisers' data package into `assignment/dataset/`; it is not committed. Then, from the repository root:

```bash
npm run setup
export MRA_DATA_DIR="$PWD/assignment/dataset/ai-merchant-revenue-assurance"
uv run --project backend mra proposals create   # prepare the proposed actions, once
uv run --project backend mra agent rules-only   # the rules' explanation of each exception; no API key needed

npm run dev:api                                 # terminal 1
npm run dev:web                                 # terminal 2, then open http://localhost:5173
```

Choose a demo user to sign in; there is no password. The screens are in Vietnamese, and Settings changes them to English. Without the data package, the app runs on sample data.

To have the AI investigate the cases itself, set `ANTHROPIC_API_KEY` and see [Run the agent](docs/running.md#run-the-agent). Settings, commands and the audit check are in [`docs/running.md`](docs/running.md).

## Testing

| Check | Command | Expected |
|---|---|---|
| Practice set | `npm run check` | The first line reads `PRACTICE SET GATE: net 50 of 50, date 50 of 50` |
| Every test | `npm test` | Back end 9,678 passed, 10 skipped; front end 1,305 passed |
| The situations below, clicked through in a browser | The command under this table | 7 of 7 passed |

```bash
# stop the API and the web app first; needs `npx playwright install chromium` once, in frontend/
MRA_WALK_STORE_SOURCE="$PWD/var/mra.sqlite3" MRA_WALK_NO_MODEL=1 npm --prefix frontend run test:walk
```

### The four situations

| Sign in and open | The records | Finding, and why it is right | On screen |
|---|---|---|---|
| **Money at risk**<br>MCH-018, ORD-00047 | J&T Express collected VND 436,000 in cash on delivery; no payout and no bank credit | Loss of VND 418,460 (`COD_NOT_REMITTED`): the cash less the carrier's fee of VND 17,540, 79 days past its due date | One person approves the claim, then prints the letter |
| **Customer money**<br>MCH-011, ORD-00373 | Two successful VNPAY payments of VND 931,000 for one sale | The customer paid twice (`DUPLICATE_CAPTURE`): VND 931,000 goes back to the customer before anything else | Two different people approve the refund and the correction of the books |
| **No action, wait**<br>MCH-018, ORD-02186 | GHTK holds VND 134,000; the payout is due on 2 December 2026, with one day of grace | Not a loss (`IN_TRANSIT`): on 2 December, the last day of the data, the money is still inside its payout window | Receivables lists it with the day to look again; there is no action to take |
| **Books wrong, money right** (our choice)<br>MCH-030, ORD-02095 | MoMo took VND 25,170, the fee in the current contract; the books hold VND 18,458, the old rate | Nothing to claim (`STALE_FEE_SCHEDULE`): the books are off by VND 6,712 | The AI analysis tab shows a first answer refused by the checker and a second one accepted; two people approve the correction |

**Edge case: the evidence conflicts** (MCH-031, ORD-01482 and ORD-01483). One MoMo payment of VND 1,918,000 carries the reference of one order, and the shop's system links it to another. REVIA does not choose: a person decides which order was paid, and no customer is contacted before that.

The AI's part of ORD-02095 needs a run with an API key; without one, that tab shows the rules' text. We publish what the agent did in [`agent-cases.md`](docs/generated/agent-cases.md). Each situation is worked through record by record in [`docs/testing.md`](docs/testing.md).

### The two merchant views

| | MCH-018 | MCH-011 |
|---|---|---|
| Orders matched / not yet due / needing action | 45 / 6 / 8 | 46 / 5 / 8 |
| Fees taken, as a share of settled sales | 1.94% | 7.24% |
| Median days to be paid | 2.0 | 3.5 |
| Shortfall | VND 1,853,890 | VND 1,838,585 |
| Overpayments to give back | None | VND 1,720,047 |
| Channel advice | Website: change provider. Store: keep | Website: change provider. Shopee and TikTok Shop: keep |

For both websites, the advice is to offer cash-on-delivery buyers VietQR, which the shops already accept and which is free under their current contract. The closest VPBank service, MerchantQR, costs 0.30% before VAT, and the screen says when it would still be the better choice.

The bank sees nothing until the owner agrees. Sign in as `Owner MCH-018`, open Channel analysis, then "Sharing with the bank", and choose "Agree to share". Then sign in as `Bank staff`: that one business appears, with totals and no single order.

### Edge cases covered by tests

- Holidays, weekends and the cut-off hour, to the second
- A payout that is short but still inside its window, and the same one outside it
- A second approval attempted by the same person
- An audit trail that was cut or rewritten
- An AI answer that types a figure, cites a record it never read or claims money that is not yet due
- A user who asks for another merchant's order

## Assumptions and limitations

- The rules in the case's Appendix A and the contract file are taken as given. Where they are silent, our choices are listed with their reasons in the [BRD](docs/brd/brd.md), section 6.3.
- Four card orders do not say which card network fee applies. They use the domestic fee and carry an "assumed" label wherever they appear.
- The data is synthetic, and it is the only data REVIA reads: banks, providers, marketplaces and carriers are simulated from it. It shows how the product behaves, not how the market does.
- VPBank's fees come from public sources and carry their dates. VPBank publishes no settlement time, so we do not claim one.
- Sign-in is simulated, and demo users are named by role and merchant code. The product is meant to run on one computer.
- The AI investigates in a batch run from the command line. Channel advice comes from the rules alone.
- A sent claim closes by itself when a later bank statement shows the credit. The data ends on 2 December 2026, so a test shows this, not a screen.
- Two of the 54 user stories are built in part: [US-17 and US-44](docs/requirements/use-cases.md#story-summary-and-state-today).

The data package holds buyers' names, phone numbers and addresses. REVIA does not load those columns, so none of it reaches a screen, a log or the AI.

## Deliverables

| No. | Deliverable | File | Source |
|---|---|---|---|
| 1 | Project Overview | [PowerPoint](docs/business/slides/REVIA-deck.pptx), [PDF](docs/business/slides/REVIA-deck.pdf) | [`docs/business/slides/`](docs/business/slides/) |
| 2 | BRD | [Word](docs/brd/REVIA-BRD-v1.10.docx), [PDF](docs/brd/REVIA-BRD-v1.10.pdf) | [`brd.md`](docs/brd/brd.md) |
| 3 | Business Flow Diagram | [PDF](docs/submission/5%20braincells_Business%20Flow%20Diagram.pdf) | [`docs/diagrams/`](docs/diagrams/) |
| 4 | Use Cases and User Stories | [PDF](docs/submission/5%20braincells_Use%20Cases%20%26%20User%20Stories.pdf) | [`use-cases.md`](docs/requirements/use-cases.md) |
| 5 | Wireframe and UI Mockup | [PDF](docs/submission/5%20braincells_Wireframe%20UI%20Mockup.pdf) | [`ui-mockup.md`](docs/design/ui-mockup.md) |
| 6 | Sequence Diagram | [PDF](docs/submission/5%20braincells_Sequence%20Diagram.pdf) | [`docs/diagrams/`](docs/diagrams/) |
| 7 | API Specification | [PDF](docs/submission/5%20braincells_API%20Specification.pdf) | [`docs/api/README.md`](docs/api/README.md) |
| 8 | Prompt Engineering Documents | [PDF](docs/submission/5%20braincells_Prompt%20Engineering%20Documents.pdf) | [`prompt-engineering.generated.md`](docs/generated/prompt-engineering.generated.md) |
| 9 | Source code | This repository, tag `r2-submission` | |
| 10 | README | This page | |
| 11 | Demo video | [Watch][video] | [`demo-script.md`](docs/demo-script.md) |

## In this repository

| Folder | What it holds |
|---|---|
| [`backend/`](backend/) | The rule engine, the agent and its checker, the workflow store, the API and the command line, with their tests |
| [`frontend/`](frontend/) | The web app |
| [`docs/`](docs/) | Every document, with a guide to where to start |
| [`research/`](research/) | The scripts of the first study of the data |
| [`assignment/`](assignment/) | The case, and the place for the data package |

## Team

| Name | Role | GitHub |
|---|---|---|
| Nguyễn Như An | Project manager | `nevertrustant` |
| Nguyễn Mỹ Dung | Business analyst | `mydung99` |
| Vũ Thùy Linh | Product and marketing | `linhvuuu79` |
| Nguyễn Tiến Đạt | AI and data engineer | `datptitudu2` |
| Đỗ Phạm Bảo Hoàng | Fullstack engineer, repository owner | `hoanghero125` |

[video]: https://github.com/hoanghero125/hack4biz-r2-topic2-5braincells/releases/tag/r2-submission
