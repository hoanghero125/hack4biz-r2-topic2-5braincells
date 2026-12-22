# REVIA: design notes

These notes hold the detail behind the [UI mockup](ui-mockup.md): what came from the designer's mockup, the colour values, the widths at which the layout changes, and how each screen behaves. Read them before changing a screen, or to check why one looks as it does.

- [From the designer's mockup](#from-the-designers-mockup)
- [Colours and text](#colours-and-text)
- [Layout](#layout)
- [Parts shared by every screen](#parts-shared-by-every-screen)
- [Notes by screen](#notes-by-screen)

## From the designer's mockup

The [mockup of the Overview](images/mockup-overview.png) gave the product these elements:

- A pale green page under white cards, each with a thin border and no shadow.
- A deep green for the logo, and a mid green for the main button, the links and the small bar before a section title.
- A pale lime for the active entry of the side bar, the chosen day and the initials of the account.
- A light side bar with the logo at the top, three quiet groups of entries, and the account at the foot.
- One large lead card for the money still owed, with the other figures in a row beside it.
- A ring for the orders by status.
- Pill-shaped chips, one colour for one meaning.

The mockup names the money still owed "Còn được nhận". The product calls it "Thiếu hụt" in Vietnamese and "Shortfall" in English.

Every other element was checked against what the API returns. It stays where a field backs it, gives way to the nearest real figure, or is left out:

| In the mockup | In the product | Why |
|---|---|---|
| Seven entries in the side bar | Eight, in three groups: Cash flow (Overview, Orders, Receivables, Period revenue), Actions (To do, Untied credits, Proposals), Analysis (Channel analysis) | There is no upload, matching is the status of an order, and the investigation is a tab of the case file |
| Week, month and year buttons, and a date range | Left out | The API serves one assessed run, with no period to choose. The line under the title gives the data date |
| Channel filter on the Overview | Left out there | The Overview route takes no filter. The Orders screen has one |
| "Export file" on the Overview | Left out there | What is exported is the case file of an approved proposal |
| Cards "Revenue" and "Orders sold", with the change on the previous period | "Due under contract" and "Received" | There is no previous period to compare with |
| Cards "Money arrived and matched" and "Money on its way" | "Shortfall" and "Excess received" | The two amounts are in the legend of the ring, so each figure appears once |
| Work list on the Overview | Its own page, To do | The list has its own tabs and its own actions |
| "Deadline" column of the work list | The cause | A finding carries a cause from the catalogue, not a deadline |
| "Cash flow summary" ring with percentages | "Orders by status", drawn by the number of orders | A percentage would be computed on the screen, and every figure comes from the rules |
| "Load and automatic matching status", with load times | "Automatic matching by sales channel" | There is no load time to show |
| Coloured status dots | Left out | They had no legend |
| "Payouts due soon", one week | "Expected receipts", one button per expected date | The dates come from the data, so no week is drawn around them |

## Colours and text

The colours are tokens in [`index.css`](../../frontend/src/index.css), and components use the tokens only. The test [`tokenCoverage.test.ts`](../../frontend/src/tokenCoverage.test.ts) fails when a component holds a raw colour. The logo and its rules are in the [brand guide](../brand/README.md).

| Token | Light | Dark | Used for |
|---|---|---|---|
| `--color-page` | `#EDF5E8` | `#0D1512` | Page background |
| `--color-sheet` | `#FFFFFF` | `#141F1A` | Cards, side bar, dialogs |
| `--color-band` / `--color-tint` | `#F5F8EF` / `#EEF4E6` | `#192520` / `#1F2D27` | Table header, row under the pointer |
| `--color-rule` / `--color-rule-strong` | `#D7DFD0` / `#758A7B` | `#2B3B34` / `#6D8A7A` | Dividers, borders of controls |
| `--color-text` / `--color-muted` | `#14201A` / `#5B6B61` | `#E7F0EA` / `#A1B4A8` | Text |
| `--color-brand` | `#024A3F` | `#7FD4AD` | Text in the logo's green |
| `--color-accent` | `#23784B` | `#4FB585` | Main button, links, focus ring |
| `--color-on-brand` | `#FFFFFF` | `#06201A` | Text on the two greens above |
| `--color-accent-soft` / `--color-accent-edge` | `#E2EAB7` / `#6F8A6D` | `#27402F` / `#5F9468` | Active side bar entry, initials |
| `--color-owed-bg` / `--color-owed-text` | `#FBF0DE` / `#82480E` | `#3B2A11` / `#F4C47C` | Shortfall chip, and steps that wait for a person |
| `--color-wait-bg` / `--color-wait-text` | `#E7EFE3` / `#2F5A3E` | `#1F2F27` / `#A9D6B9` | Note on a moved date |
| `--color-ok-bg` / `--color-ok-text` | `#DCEFE1` / `#1D5A38` | `#173B2A` / `#93DFAE` | Matched and approved chips |
| `--color-held-bg` / `--color-held-text` | `#E1E9F4` / `#234469` | `#1B2B42` / `#AECBF0` | Overpayment chip |
| `--color-flag-bg` | `#CFD8D3` | `#3D4D46` | Ledger mismatch chip |
| `--color-danger` / `--color-danger-bg` | `#B42318` / `#FDECEA` | `#FF9A90` / `#40201D` | Error messages, Returned chip |
| `--color-g-matched` / `--color-g-way` / `--color-g-action` | `#2F8757` / `#7D9A70` / `#C9812C` | `#4FB27D` / `#6F9462` / `#E0A04A` | Segments of the ring |
| `--color-amber` | `#F0A12E` | `#F0A12E` | Dot of the logo and of the counts |
| `--color-scrim` | 50% black | 66% black | Behind a dialog or a drawer |
| `--color-scroll-edge` | 16% dark green | 18% pale green | Edge of a box that scrolls sideways |

### Dark theme and text size

- Colour mode is Light, Dark or System. System follows the device while the page is open.
- The dark palette is drawn for dark: green-tinted neutrals for the surfaces, and a lifted green that reads on them. The logo changes to its light version.
- Text keeps a contrast of at least 4.5:1, and meaningful borders and ring segments at least 3:1, in both palettes. The same test computes them.
- Text size sets the root size of the page: Small 16 px, Default 18 px, Large 20 px, Extra large 22 px. All text is in `rem`, so everything follows.
- The widths below are in `rem` too, so larger text moves to the stacked layout sooner instead of squeezing a table.
- The browser keeps the choices under `revia.theme`, `revia.textSize` and `revia.language`. [`index.html`](../../frontend/index.html) applies the first two before the page is drawn, so a dark page never starts light.
- Page titles, section titles and large figures are in Lexend. All other text is in Inter, with figures of equal width. Both fonts are served with the app.

## Layout

The pixel values are for the Default text size.

| Part | Wide | Narrow |
|---|---|---|
| Side bar, 288 px wide | Fixed, from 1024 px | A drawer behind a menu button |
| Overview: ring and expected receipts | Side by side, from 1260 px | Stacked |
| Case file: decision panel | Beside the tabs, from 1260 px; it widens from 288 to 378 px as the window grows to 1440 px | Above the tabs |
| Orders: panel of one order | Beside the table, from 1440 px | A sheet over the table |
| Proposals: panel of one proposal | Beside the list, from 1620 px | A drawer over the list |
| Tables of orders and proposals | Rows, from 630 px | One card per row |

- On a window at least 640 px high, the decision panel stays in view while the case file scrolls, so the evidence and the decision are read together.
- A table wider than its box scrolls inside the box, with a soft edge on the side where more columns lie. The page does not scroll sideways.

## Parts shared by every screen

- A chip always carries its words, so its colour is never the only signal.
- An order's amount that rests on something uncertain has a note under it: Assumed, Provisional, Reporting convention, Conflicting records or Cause not found yet. Its explanation shows when the pointer rests on it.
- In a list, an action that does not apply stays in place, dimmed, and says why.
- An icon button has its words in a tip, and names its order for a screen reader.
- The foot of the side bar shows "AI assistant is off" when the figures and texts come from the rules alone, and "Sample data" when the actions are not stored.
- The account button opens a menu with Settings and Sign out. Signing out asks first.
- Each screen has its own loading outline, one sentence when it is empty, and a retry button when a read fails.

## Notes by screen

### Sign in

- The search box has the focus when the page opens. The arrow keys walk from it through the accounts.
- Businesses appear by their code. No trade name is shown before sign-in.
- The name of the person shows only when two accounts of one business share a role.
- The page opens in the language last chosen in the browser, Vietnamese at first.

### Overview

- An amount is not a link, because what it sums and what a list shows can differ. The name of a status is a link to its orders, and a matched count opens the orders that are due.
- The labelled parts of a figure are listed under it, for example "Provisional VND 178,020".
- An order with no expected date is counted in a sentence under "Expected receipts" and is not given a day.
- The line that ties the figures out says so when they do not tie.

### Orders

- The first order is by signed difference: money owed first, then differences of zero, then money held for customers.
- The filters, the sort and the page are in the address, so a figure on another screen opens the right list and Back finds it as it was.
- The list shows 25, 50 or 100 orders a page.
- A matched order leaves the difference blank. A zero stays on an exception.

### Case file

- The decision panel names the action, the recipient, the amount, the approval rule and the state. The Proposal tab gives the detail behind them, with the letter where there is one.
- Return and Approve appear only to a role that may decide, and only while the proposal waits for a decision. Both ask for a confirmation, and Return needs a reason.
- After the first of two approvals, the first approver reads "You have approved. A second approver is required."
- Where the rules send a finding to a person, the panel shows the question instead of the buttons. The owner or the accountant answers it with a note, or defers it.
- For a payment linked to the wrong order, the two orders stand side by side, and each answer names the record it follows.
- In the AI analysis, every figure of the explanation comes from a stored record. A failed check is named outright.
- When an order has no difference or is not yet due, the AI analysis tab says that none is needed, and why.
- The History tab covers the finding, every AI run and every proposal of the case, so a returned proposal keeps its reason beside the new one.

### Proposal and case progress

- The next step is one filled button, repeated as a link in the decision panel: Redraft the proposal, Confirm as sent, Record the partner's reply or Close the case.
- A claim closes when a new statement holds a credit of the same amount from the same payer, on or after the day it was sent. An approver can also close it with a reason.
- An approver closes a reversal once its four steps are done or not applicable: refund the customer exactly once, recover the fees, correct the books, answer the chargeback.
- Work inside the business goes to nobody, so its step reads "Carried out" in place of "Sent".
- An approved letter can be printed, saved as PDF or copied. The line saying that REVIA sends nothing is on the screen and not in the letter.
- Partners' replies are typed in by a person. REVIA receives none itself.

### To do

- A deferred decision or a returned proposal stays in the list, with a chip that says so.
- Records of the business that no single order explains are in a folded section below, with no action.

### Receivables

- The holder is the carrier, marketplace, e-wallet or gateway that has the money, a customer transfer, or the customer who has not paid in full. An order with no single holder reads "Holder not identified".
- The bands of the overdue amount are 0 to 30, 31 to 60, 61 to 90 and over 90 days.
- Age counts the days from the date the money became receivable, usually the expected receipt, to the data date.
- An order whose payout is only projected reads "No date yet" in place of its dates.
- The table has no claim deadline, because the contracts give none.

### Proposals

- When a business has nobody else who may approve, the first approver is told that a second approver must be named.
- "Open cases" can be turned round, so that the shortest open comes first.

### Channel analysis

- A shortfall or an overpayment opens the unresolved exceptions it is counted on. A match count opens the due orders it is taken over.
- Money still inside its payment term is in none of the measures of shortfall.
- In Advice, the figures, the providers and the VPBank comparison are folded, each with its count in the title.
- The VPBank comparison is for reference and is not an offer. A figure that rests on an assumption, or leaves out VAT, says so.
- The consent text has a version, and the version is stored with the answer.

### Period revenue

- The names of the lines stay at the left edge and "All channels" at the right, while the channels scroll between them.
- Each line has a one-sentence explanation behind its name.
- "Download for Excel" saves both sections and each order's share of every line.
- "Credits other than sales" goes from the total of the statement to the sales money received, one line for each difference between them.

### Credits not tied to an order

- A decided credit shows who decided and when, and can be undone.
- The case file of an order shows the credit tied to it, or a note that the books have no credit behind the receipt.
- The number of open credits stands beside "Untied credits" in the side bar.
