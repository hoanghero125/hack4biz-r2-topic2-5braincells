<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/revia-horizontal-on-dark.svg">
  <img src="docs/brand/revia-horizontal.svg" alt="REVIA" height="64">
</picture>

# AI Merchant Revenue Assurance Agent

**REVIA (Revenue Intelligence Assistant) shows a small merchant which sales were not paid as agreed, explains why, and prepares the next step for a named person to approve.**

- Hack4Biz Season 1, Round 2, Topic 2 · Team 5 braincells · case sponsor VPBank

[Slides](docs/submission/5%20braincells_Project%20Overview.pdf) · [BRD](docs/brd/REVIA-BRD-v1.15.pdf) · [Run it](#run-it) · [Test it](#testing) · [All deliverables](#deliverables)

![The case file of order ORD-00047: the progress of the case, the letter the AI drafted to the carrier, and the approval beside it](docs/images/case-ord-00047.png)

## What it does

A shop that sells on its website, on marketplaces and at the counter is paid by carriers, payment providers and marketplaces, on different days and after different fees. Its owner has bank alerts and a spreadsheet, and money that is late looks the same as money that is lost. REVIA is made for household businesses and micro enterprises, which have no finance team. It:

- works out what each order should pay, and on which day, from the contract and the calendar;
- compares that with the payments, the payouts, the bank statement and the books, and names each difference with its cause and amount;
- has an AI agent investigate each exception, explain it and draft the letter;
- puts the action in front of a named person, or two different people when the amount is above VND 1,000,000 or the books change;
- says "wait" when the money is still on its way, and puts money that belongs to customers first;
- reviews each sales channel, with the closest VPBank service beside it, and its cost where it can be priced;
- lets VPBank see a merchant's totals and channel advice once the owner agrees, so the bank can offer a service that fits.

REVIA never moves money, changes the books or sends anything by itself.

## Results on the organisers' data

| Measure | Result |
|---|---|
| Practice set | Net amount right on 50 of 50 orders, payout date right on 50 of 50 |
| All 2,400 orders | 1,813 matched, 220 not yet due, 367 exceptions |
| Money at stake | VND 62,569,719 owed to merchants, of which VND 10,560,034 is projected and VND 7,419,000 rests on conflicting records. VND 17,436,254 received in excess, never netted against it |
| AI investigation | The first answer names the same cause as the rules on 335 of 367 exceptions (91.3%); on 7 it gave no usable answer. This measures agreement with the rules, since no answer key exists |
| AI on 320 orders that need no action | 314 usable answers; none proposed chasing money |

`npm run check` prints the first row. The product generates the reports behind the others: [`figures.md`](docs/generated/figures.md), [`agent-eval.md`](docs/generated/agent-eval.md) and [`agent-controls.md`](docs/generated/agent-controls.md).

## How it works

| Who | Does | Never does |
|---|---|---|
| **Rules** (code) | Compute every amount, date, cause and action; decide how many approvals are needed; check every AI answer | Guess: conflicting evidence goes to a person |
| **AI agent** (Claude) | Reads the records of one merchant without being told the rules' answer, weighs the possible causes, explains the case and drafts the letter | Sets an amount, approves, or writes to any system. An answer with a figure typed by the AI is refused |
| **People** | Settle conflicting evidence, approve or return, send the letter, close the case | Approve twice on the same case |

![System overview: the web app, the API, the workflow store, the checker, the agent and the rule engine](docs/diagrams/system-overview-slide.png)

**What the AI adds.** The rules return a cause and an amount. The agent reads the records, names the other causes that could fit, cites the record that rules each one out, writes the explanation and the letter, and asks the question a person has to settle. In 108 of the 333 answers approvers see, it says something the rules' text does not: a further step (58), the book entry beside the action (35) or which of two orders a payment belongs to (15). Because it is not told the rules' answer, a disagreement is a warning: it happened on 16 first answers, and each was investigated again. See [seven cases as the agent worked them](docs/generated/agent-cases.md).

Claude Haiku 5.5 takes every case first. When the checker refuses its answer, or the answer does not match the rules, Claude Opus 5.5 is asked once (140 of 367 cases). If no answer can be shown, the case carries the rules' own text, labelled "Rules only" (34 of 367). The design is in the [architecture](docs/proposal/architecture.md).

## Run it

You need [uv](https://docs.astral.sh/uv/) and Node.js with npm (tested with uv 0.13.6 and Node 24). Unzip the organisers' data package into `assignment/dataset/`; it is not committed. Then, from the repository root:

```bash
npm run setup
export MRA_DATA_DIR="$PWD/assignment/dataset/ai-merchant-revenue-assurance"
uv run --project backend mra proposals create   # prepare the proposed actions, once
uv run --project backend mra agent rules-only   # explain each exception from the rules; no API key

npm run dev:api                                 # terminal 1, the one where MRA_DATA_DIR is set
npm run dev:web                                 # terminal 2, then open http://localhost:5173
```

Choose a demo user to sign in; there is no password. The screens open in Vietnamese: for English, click the account at the bottom left and choose Settings.

Without the data package, run only `npm run setup`, `npm run dev:api` and `npm run dev:web`, and leave `MRA_DATA_DIR` unset. The app then shows sample data, and approvals are not stored.

To have the AI investigate the cases itself, set `ANTHROPIC_API_KEY` and see [Run the agent](docs/running.md#run-the-agent). Settings, commands and the audit check are in [`docs/running.md`](docs/running.md).

## Testing

Run these in the terminal where `MRA_DATA_DIR` is set; without it, the tests on the organisers' data are skipped.

| Check | Command | Expected |
|---|---|---|
| Practice set | `npm run check` | The first line reads `PRACTICE SET GATE: net 50 of 50, date 50 of 50` |
| Back-end and front-end tests | `npm test` | Back end 9,692 passed, 10 skipped; front end 1,305 passed |
| The four situations, the edge case and the two merchant views, clicked through in a browser | The command under this table | 7 of 7 passed |

```bash
# stop the API and the web app first; needs `npx playwright install chromium` once, in frontend/
MRA_WALK_STORE_SOURCE="$PWD/var/mra.sqlite3" MRA_WALK_NO_MODEL=1 npm --prefix frontend run test:walk
```

### The four situations

| Open, signed in as | The records | Finding, and why it is right | On screen |
|---|---|---|---|
| **Money at risk**<br>ORD-00047<br>`Accountant MCH-018` | J&T Express collected VND 436,000 in cash on delivery; no payout and no bank credit | Loss of VND 418,460 (`COD_NOT_REMITTED`): the cash less the carrier's fee of VND 17,540. After the 2 September holiday, seven business days end on 14 September 2026; by 2 December the money is 79 days late | One person approves the claim, then prints the letter |
| **Customer money**<br>ORD-00373<br>`Accountant MCH-011`, then `Owner MCH-011` | Two successful VNPAY payments of VND 931,000 for one sale, three minutes apart; both were paid out, and there is no refund | The customer paid twice (`DUPLICATE_CAPTURE`): VND 931,000 goes back to the customer first, the VND 922,807 the shop received plus the fee VNPAY kept | Two different people approve the refund and the correction of the books |
| **No action, wait**<br>ORD-02186<br>`Accountant MCH-018` | GHTK holds VND 134,000 in cash on delivery, as in the first case; the order dates from Saturday 21 November | Not a loss (`IN_TRANSIT`): seven business days end on 2 December 2026, the last day of the data, and one day of grace follows. Only the date separates it from the first case | Receivables lists it with the day to look again; there is no action to take |
| **Books wrong, money right** (our choice)<br>ORD-02095<br>`Owner MCH-030`, then `Second approver MCH-030` | MoMo took VND 25,170, the contract's current rate of 1.5%; the books hold VND 18,458, the old rate of 1.1% | Nothing to claim (`STALE_FEE_SCHEDULE`): the books are off by VND 6,712 | The AI analysis tab shows a first answer refused by the checker and a second one accepted; two people approve the correction |

**Edge case: the evidence conflicts** (ORD-01482 and ORD-01483, `Owner MCH-031`). One MoMo payment of VND 1,918,000 carries the reference of one order, and the shop's system links it to another. REVIA does not choose: a person decides which order was paid, and no customer is contacted before that.

Without an API key, the AI analysis tab of every exception, and every letter, carries the rules' own text and says so. What the agent wrote on these orders is in [`agent-cases.md`](docs/generated/agent-cases.md). Each situation is worked through record by record in [`docs/testing.md`](docs/testing.md).

### The two merchant views

| | MCH-018 | MCH-011 |
|---|---|---|
| Orders matched / not yet due / needing action | 45 / 6 / 8 | 46 / 5 / 8 |
| Fees taken, as a share of settled sales | 1.94% | 7.24% |
| Median days to be paid | 2.0 | 3.5 |
| Shortfall | VND 1,853,890 | VND 1,838,585 |
| Received in excess | None | VND 1,720,047 |
| Channel advice | Website: change provider. Store: keep. Open a separate business account | Website: change provider. Shopee and TikTok Shop: keep |

For both websites, the advice is to offer cash-on-delivery buyers VietQR, which the shops already accept and which is free under their current contract. The closest VPBank service, MerchantQR, costs 0.30% before VAT ([dated sources](docs/business/vpbank-terms.md)); it is the better choice only if it pays within one business day, a time VPBank does not publish, and saves more tracing work than its fee costs ([BRD F.3](docs/brd/brd.md#f3-vpbanks-services-beside-the-merchants-own)). For the store of MCH-018 the closest are MerchantQR, and POS or SoftPOS at 0.70% on domestic debit cards. No VPBank service replaces a marketplace's own payout.

The bank sees nothing until the owner agrees. Sign in as `Owner MCH-018`, open Channel analysis, then "Sharing with the bank", and choose "Agree to share". Then sign in as `Bank staff`: that one business appears, with totals and no single order.

### Edge cases covered by tests

- Holidays, weekends and the cut-off hour, to the second
- A payout that is short but still inside its window, and the same one outside it
- A second approval attempted by the same person
- An audit trail that was cut or rewritten
- An AI answer that types a figure, cites a record it never read or claims money that is not yet due
- A user who asks for another merchant's order

## Assumptions and limitations

- The rules in the case's Appendix A and the contract file are taken as given. Where they are silent, our rules and the reason for each are in the [BRD](docs/brd/brd.md), section 5, and our assumptions in section 6.3.
- Four card orders do not show whether the domestic or the international card fee applies. They use the domestic fee and carry an "Assumed" label on the orders list, on the Summary tab of the case file and beside the amount of the proposal.
- The data is synthetic, and it is the only data REVIA reads: banks, providers, marketplaces and carriers are simulated from it. It says nothing about how large the problem is in the market.
- VPBank's fees come from public sources and carry their dates. The VPBank pages we read state no settlement time, so we claim none.
- Sign-in is simulated, and demo users are named by role and merchant code. The product is meant to run on one computer.
- The AI investigates in a batch run from the command line. Channel advice comes from the rules alone.
- The checker proves that every figure comes from a record or from the rules. It does not prove that a sentence uses the right one: the AI's explanations of ORD-00047 and ORD-00373 each hold one loose sentence. In both, the amount, the letter and the number of approvals are right.
- The first model does not always repeat itself. Asked three times about 60 exceptions, it named the same cause every time on 43; on 15 at least one answer was unusable, and on 2 the cause changed.
- A sent claim closes by itself when a later bank statement shows the credit. The data ends on 2 December 2026, so only a test can show this.
- Two of the 54 user stories are built in part: [US-17 and US-44](docs/requirements/use-cases.md#story-summary-and-state-today). The side-by-side view of US-17 (the rules' conclusion beside the AI's, when they differ) was added after the BRD and the use cases were closed.

The data package holds buyers' names, masked phone numbers and cities. REVIA keeps none of these values, so none of it reaches a screen, a log or the AI.

## Deliverables

| No. | Deliverable | File | Source |
|---|---|---|---|
| 1 | Project Overview | [PDF](docs/submission/5%20braincells_Project%20Overview.pdf) of the slides handed in; [the earlier design](docs/business/slides/REVIA-deck.pdf) | [`docs/business/slides/`](docs/business/slides/) |
| 2 | BRD | [Word](docs/brd/REVIA-BRD-v1.15.docx), [PDF](docs/brd/REVIA-BRD-v1.15.pdf) | [`brd.md`](docs/brd/brd.md) |
| 3 | Business Flow Diagram | [PDF](docs/submission/5%20braincells_Business%20Flow%20Diagram.pdf) | [`docs/diagrams/`](docs/diagrams/) |
| 4 | Use Cases and User Stories | [PDF](docs/submission/5%20braincells_Use%20Cases%20%26%20User%20Stories.pdf) | [`use-cases.md`](docs/requirements/use-cases.md) |
| 5 | Wireframe and UI Mockup | [PDF](docs/submission/5%20braincells_Wireframe%20UI%20Mockup.pdf) | [`ui-mockup.md`](docs/design/ui-mockup.md) |
| 6 | Sequence Diagram | [PDF](docs/submission/5%20braincells_Sequence%20Diagram.pdf) | [`docs/diagrams/`](docs/diagrams/) |
| 7 | API Specification | [PDF](docs/submission/5%20braincells_API%20Specification.pdf) | [`docs/api/README.md`](docs/api/README.md) |
| 8 | Prompt Engineering Documents | [PDF](docs/submission/5%20braincells_Prompt%20Engineering%20Documents.pdf) | [`prompt-engineering.generated.md`](docs/generated/prompt-engineering.generated.md) |
| 9 | Source code | This repository, tag `r2-submission` | |
| 10 | README | This page | |
| 11 | Demo video | Handed in with the submission, outside this repository | [`demo-script.md`](docs/demo-script.md), in Vietnamese |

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
