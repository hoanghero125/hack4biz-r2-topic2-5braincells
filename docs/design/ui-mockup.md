# REVIA: wireframes and UI mockup

Deliverable 5 of the case: the wireframe or UI mockup of the key screens of the working journey.

REVIA, the Revenue Intelligence Assistant, is a web app for the accountant of a Vietnamese merchant who sells through several channels. This document shows its screens in three parts: the design direction (part 1), the screens with their wireframes and screenshots (part 2), and the four demonstration situations and the edge case walked screen by screen (part 3).

**What the pictures are.** The History tab of the case file, the list of Businesses, Period revenue and Credits not tied to an order (sections 2.16 and 2.17) have a screenshot but no wireframe of their own. The wireframes are drawn by hand in plain boxes and labels, in grey only, with no real figure. They show the layout before the mentor review of 21 December 2026. Since then the work list is on its own page, To do, and no longer on the Overview; Period revenue and Untied credits joined the side bar; Receivables also shows overdue money and who holds it; and the Proposals rows have icon buttons. Where a wireframe and a screenshot differ, the screenshot is the current product. The screenshots are taken from the running product, in engine mode, on a small invented data set that mirrors the organisers' situations (`backend/tests/fixtures/mini`: three invented businesses, MCH-A, MCH-B and MCH-C). Two pictures, in 2.6 and 2.7, come from the organisers' data with the AI on; they show no buyer's data. The screenshots are English; two screens also appear in Vietnamese, the product's default language. The command that retakes the screenshots of the invented data is at the end, in [Retaking the screenshots](#retaking-the-screenshots).

**What every screen keeps to.**

- The AI only proposes; a named person approves. The side bar, above the account, carries at most two small status chips (at the right of the title where there is no side bar): "Sample data" ("Dữ liệu mẫu") when the screens show the sample data, whose actions are not stored, and "AI assistant is off" ("Trợ lý AI đang tắt") when the figures follow the reconciliation rules alone. Each chip shows its first phrase; the rest is read out and shown on hover. No chip shows when the data is the engine's and the assistant is on.
- What people approve is the rules' proposal, with a letter whose text is the AI's when the checker accepted it and the rules' otherwise. A proposal is created by `mra proposals create`, or after a person's determination.
- The agent writes an explanation with its investigation: a summary, the explanation and the hypotheses it weighed. It is information on the screen and is never put to approval.
- A person's determination is asked only where the rules' plan sends the finding to a person. It is not asked because the agent disagrees: the agent's agreement or disagreement is information on the screen.
- Every case starts on the routine tier of the agent, with at most one run on the upper tier. When no live answer can be shown, a labelled rules-only stand-in is shown in its place.
- No personal or free-text field is loaded, so no screen shows one.
- Money that is still inside its contract window is waiting money, never a loss. A figure that rests on an assumed card rail carries the note "assumed" right under the number.

## Part 1. Design direction

The product designer's mockup of the Overview screen fixed the look. It is kept as it was drawn, with its resolution reduced; two order ids and one amount in the picture were replaced by sample values.

![The product designer's mockup of the Overview screen](images/mockup-overview.png)

The mockup names the money still owed to the merchant "Còn được nhận"; the built screens use "Thiếu hụt" in Vietnamese for the same amount ("Shortfall" in English), and "Thu thừa đã về tài khoản" ("Excess received") for the excess the merchant is holding. The refund due is stated on each proposal, because it includes the fees and so differs from the amount held.

**What was taken from the mockup.**

- *Tokens.* A pale green page (`#EDF5E8`) under white cards with a 1 px border and no shadow; a deep green for the logo and the selected segment (`#024A3F`); a mid green for the primary button, links and the small bar before the title of a page-level section (`#23784B`); a light lime (`#E2EAB7`) for the active side bar item, the chosen payout day in the calendar, the selected row, the last step of the date trail and the circle behind the initials at the foot of the side bar (tabs are underlined, not filled); amber for money that is still owed to the merchant (the shortfall), never for overpayments to refund, and the amber of the logo's dot (`#F0A12E`) for the dot before the counts in the side bar and the segment of the ring that needs action. No figure is ever red: red is for error messages. A ledger mismatch ("Sai lệch sổ sách") is a filled grey chip with dark text (`#CFD8D3`), not red and not green. The text typeface is Inter, with tabular figures so that amounts line up; page titles, section and card titles and the large figures are set in Lexend. Both are self-hosted.
- *Layout.* A light side bar of 256 px (a departure from the mockup's 248 px, accepted by the owner) with the REVIA logo (the ring with its amber dot and the wordmark), three quiet groups of entries with one line icon each (Cash flow: Overview, Orders, Receivables, Period revenue; Actions: To do, Untied credits, Proposals; Analysis: Channel analysis), and at the bottom the status chips and one account button with the initials, the merchant's name, the signed-in role and a chevron, which opens a small menu with Settings and Sign out (Sign out first asks "Sign out of REVIA?" and takes the focus on "Cancel"); a header with the screen title and the context line, and on a page that has a way back, that link first on the line under the title; on the Overview, the money still owed as a large lead card with the other three figures in a row of equal cards; under the figures, one frame holding the ring and the payout calendar side by side from a window width of 1260 px (stacked under it), then the matching table; the work list has its own page. The case file keeps a decision rail beside its tabs, 324 px wide from a window width of 1260 px and 378 px from 1440 px; on a window at least 640 px high it stays in view while the page scrolls, so the evidence and the decision are read together.
- *Components.* Cards with a titled bar (the green bar marks page-level sections only), one line-tab style for every set of tabs, chips in pill shape with one colour for one meaning (every status is a chip, "Matched" included), label notes read as footnotes under their figure (a small info mark and a word with a dotted underline; resting the pointer on one shows the term and its explanation in a tip), tables with a 2.25 rem header and rows of at least 3.5 rem, with room above and below the content (a row grows when a note or a two-line ratio sits under its figure), no button at the end of a row in the Orders list (the row opens its panel; the Proposals rows end with three icon buttons, each with its action and order as its accessible name), and a donut for the orders by status. The mockup's week strip for the payouts was replaced (see the table below).

**What was replaced or left out, and why.** Every element was checked against what the API returns. An element stays where a field backs it, is replaced by the nearest real figure, or is left out.

| Mockup element | Decision | Reason |
|---|---|---|
| Seven navigation entries | Replaced by eight, in three groups: Cash flow (Overview, Orders, Receivables, Period revenue), Actions (To do, Untied credits, Proposals), Analysis (Channel analysis). In Vietnamese: Dòng tiền (Tổng quan, Đơn hàng, Các khoản phải thu, Doanh thu theo kỳ), Xử lý (Việc cần làm, Ghi có chưa gắn đơn, Đề xuất và phê duyệt), Phân tích (Phân tích kênh) | "Load data", "Reconciliation" and "Investigate the cause" have no screen of their own: there is no upload, matching is the status of an order, and the investigation is a tab of the case file |
| Week, month and year buttons, the date range | Left out | The API serves one assessed run with no period parameter. The context line says "Data as of" the cut-off date once |
| Channel filter "All platforms and shops" | Left out of the Overview | The overview route takes no filter. The Orders screen keeps its channel filter |
| "Export file" | Left out of the Overview | The only export is the case file of an approved proposal, from the case or the proposals list |
| Cards "Revenue" and "Orders sold" with a change against the previous period | Replaced by "Due under contract" and "Received" | There is no previous period, so no comparison |
| Cards "Money arrived and matched" and "Money on its way" | Replaced by "Shortfall" ("Thiếu hụt") and "Excess received" ("Thu thừa đã về tài khoản") | The two piles' amounts move to the legend of the ring, so each figure appears once. Labelled parts ("provisional", "assumed", "conflicting evidence", "reporting convention") are listed under the figure with a dashed label |
| Work list columns, with "Deadline" | Cause replaces Deadline | A finding carries a cause from the catalogue, not a deadline. The kind chips are kept, and every row carries the same three actions (open the case, decide, view the proposal) |
| "Cash flow summary" donut with percentages | Replaced by "Orders by status" | The ring is drawn by the number of orders in each pile and shows no percentage, because that would be computed on the screen |
| "Load and automatic matching status", with load times | Replaced by "Automatic matching by sales channel" | No load status or time exists. The table comes from the measures by channel |
| Status dots | Left out | A coding with no legend |
| "Payouts due soon" week strip | Replaced by "Expected receipts", one button per expected payout date | The dates come only from the API: no week is generated |

### Dark theme and text size

The same tokens carry a second palette, chosen in Settings (Light, Dark, or System, which follows the device while the page is open). The dark palette is drawn for dark, not inverted: green-tinted neutrals for the surfaces, the brand green lifted so that it reads on them, amber kept for attention. Components use the tokens only, so nothing is restyled screen by screen; a test fails if a component file holds a raw colour.

| Token | Light | Dark | Used for |
|---|---|---|---|
| `--color-page` | `#EDF5E8` | `#0D1512` | Page background |
| `--color-sheet` | `#FFFFFF` | `#141F1A` | Cards, side bar, dialogs |
| `--color-band` / `--color-tint` | `#F5F8EF` / `#EEF4E6` | `#192520` / `#1F2D27` | Table header band, hover |
| `--color-rule` / `--color-rule-strong` | `#D7DFD0` / `#758A7B` | `#2B3B34` / `#6D8A7A` | Dividers; borders of controls |
| `--color-text` / `--color-muted` | `#14201A` / `#5B6B61` | `#E7F0EA` / `#A1B4A8` | Text |
| `--color-brand` | `#024A3F` | `#7FD4AD` | Logo-green text, selected segment |
| `--color-accent` | `#23784B` | `#4FB585` | Primary button, links, focus ring |
| `--color-on-brand` | `#FFFFFF` | `#06201A` | Text on the two greens above |
| `--color-accent-soft` / `--color-accent-edge` | `#E2EAB7` / `#6F8A6D` | `#27402F` / `#5F9468` | Active side bar item, initials |
| `--color-owed-bg` / `--color-owed-text` | `#FBF0DE` / `#82480E` | `#3B2A11` / `#F4C47C` | Owed chip |
| `--color-wait-bg` / `--color-wait-text` | `#E7EFE3` / `#2F5A3E` | `#1F2F27` / `#A9D6B9` | Waiting chip |
| `--color-ok-bg` / `--color-ok-text` | `#DCEFE1` / `#1D5A38` | `#173B2A` / `#93DFAE` | Matched chip |
| `--color-held-bg` / `--color-held-text` | `#E1E9F4` / `#234469` | `#1B2B42` / `#AECBF0` | Overpayment chip |
| `--color-flag-bg` | `#CFD8D3` | `#3D4D46` | Ledger-mismatch chip (text stays `--color-text`) |
| `--color-danger` / `--color-danger-bg` | `#B42318` / `#FDECEA` | `#FF9A90` / `#40201D` | Error messages |
| `--color-g-matched` / `--color-g-way` / `--color-g-action` | `#2F8757` / `#7D9A70` / `#C9812C` | `#4FB27D` / `#6F9462` / `#E0A04A` | Segments of the ring |
| `--color-amber` | `#F0A12E` | `#F0A12E` | Dot of the logo and of the counts |
| `--color-scrim` | 50 % black | 66 % black | Behind a dialog or a drawer |
| `--color-scroll-edge` | 16 % dark green | 18 % pale green | The shadow at the edge of a box that scrolls sideways (a pale edge reads on dark; black would not) |

Text pairs keep at least 4.5:1 and meaningful borders and ring segments 3:1 in both themes; the test `tokenCoverage.test.ts` computes them from `index.css`. In dark the logo is the light-on-dark lockup from the brand folder. A figure that carries a dashed "assumed" or "reporting convention" label keeps it in every theme and size.

The choice is stored in the browser (`revia.theme`, `revia.textSize`, beside `revia.language`) and applied by a few lines in `index.html` before the first paint, which set `data-theme` and `data-text-size` on the page, so a dark page never starts light. The browser bar colour and `color-scheme` follow. Text size scales the root size (Small 14 px, Default 16 px, Large 18 px, Extra large 20 px); text is set in `rem`, so everything follows, and at Extra large a table scrolls inside its own box rather than the page sideways. The column breakpoints of the screens are container queries in `rem` on the app frame, not window widths in px, so a larger text size reaches them at a wider window: with larger text the two-column Overview and the case file with its decision rail stack earlier instead of squeezing a table, and the panel beside a table becomes a drawer. The same holds for the script's `useBelow…` hooks, which read the root size.

## Part 2. Key screens of the working journey

One section per screen. Each shows the wireframe and the screenshot, then what the screen shows, the API route it reads, the requirement it serves (the screen number of the architecture, section 8.3, and the RTM rows), and where the AI acts and where a person approves. In the wireframes, a dashed box appears only on an action or in a given state. "Table · n rows" and "Figure" stand for what the screenshot shows.

The names below are the English names in the product's navigation and headings.

### 2.1 Sign in

![Wireframe: Sign in](images/wf-sign-in.svg)
![Screenshot: Sign in](images/shot-sign-in-en.png)

- **Shows.** The chooser of demo users in one sheet, a line per organisation: the bank first, then each business, its code on the left under the column head "Organisation" (the heading reads "Business" and the code in full) and a button per account on the right. Each row is one button whose text is the role in the language shown; its accessible name is "Sign in:", the role and the business code ("Sign in: Business owner, MCH-A"); when two accounts of one business share a role, the person's name is a second line on the row and ends the accessible name. A search box with a visible label, which has the focus on load, finds an account by business, role (accents ignored) or the account's name; the arrow keys walk from the box through the rows. On a screen of 1280 px or more a brand panel with the tagline fills the left of the page, and the page itself does not scroll: the panel, the heading and the search stay put, and only the list scrolls inside its sheet, with its column heads held at the top. On a narrower screen the page scrolls as usual and each line stacks the code over its buttons. The status chips and the line under the heading, which says the sign-in is simulated, complete the page. The page has no language switch. No business name or personal name is shown before sign-in.
- **API.** `GET /api/demo-users`, `POST /api/session`, `GET /api/meta` (for the pills).
- **Serves.** Architecture 8.3 screen 1; RTM-01, RTM-61.
- **AI and people.** No AI acts. The pill states the principle from the first screen.

### 2.2 Overview

![Wireframe: Overview](images/wf-overview.svg)
![Screenshot: Overview](images/shot-overview-en.png)
![Screenshot: Overview in Vietnamese](images/shot-overview-vi.png)

- **Shows.** "Reconciliation overview": the money still owed as a large lead card, with what it is made of beside it (shown only when some part carries a label, such as provisional or assumed) and a plain link "See items to resolve" to the To do list; three equal cards beside it (due under contract, received, overpayments to refund). No amount is a link: what an amount sums and what a list shows differ in scope, so the way on is a link worded as navigation. A count of orders is one: it opens exactly the orders it counts. Under the cards, one line puts amount due, received, shortfall, not yet due and overpayment side by side to show they tie out, or says they do not, on the API's word (`tiesOut`). Then one frame with two blocks side by side, so both are on the first screen: the orders by status as a ring with its legend (Reconciled, Not yet due, Needs action; each name opens the orders of its pile) and a link "See receivables" to the Receivables list; and the expected receipts, compact, one button per expected date, with the orders of the day pressed one line each (past three lines the list scrolls in its box). Then the automatic matching by sales channel, each rate opening the due orders of its channel. The work list is not on the Overview: it has its own page, and the lead card links to it (mentor review, 21 Dec 2026). In the screenshot the business's only waiting order has no expected date, so no day button shows; Journey 3, step 1, shows the buttons.
- **API.** `GET …/overview`; `GET …/findings?state=AWAITING_DETERMINATION` and `?state=PROPOSED`; `GET …/proposals`; `GET …/measures?groupBy=CHANNEL`; `GET …/orders?differenceType=DELAY`; `GET /api/reference/root-causes`; `GET /api/meta`.
- **Serves.** Architecture 8.3 screen 2 (Overview, with the matching table from screen 9); RTM-03, RTM-06, RTM-07, RTM-11, RTM-18, RTM-37.
- **AI and people.** The rules compute every figure. Every row of the To do list offers the same three actions: Open case, Decide and View proposal; an action that does not apply is dimmed and says why ("nothing to decide", "no proposal yet"). Decide and View proposal open the case, where a person decides or approves. Overpayments come first in the list.

### 2.3 Orders

![Wireframe: Orders](images/wf-orders.svg)
![Screenshot: Orders](images/shot-orders-en.png)

- **Shows.** Every order of the business with its status, its difference, what it should pay under the contract (the amount due its case file shows), its expected payout date, its order date and, in one cell, the channel with the provider beneath it. The list opens ordered by the difference, the largest amount owed first: the sort is on the signed value, so money held for a customer and exceptions with a difference of zero follow the amounts owed, and a line under the filters says so in words. The date sorts are one click away. A matched order leaves the difference blank, and a zero on an exception row stays. A label is a note right under the figure it qualifies; when no figure shows in the row, it stays in the difference column before the blank. The reason a date is blank stands in the date's place (a bank transfer not yet confirmed for the order, or a payment made in part, is named as such); an amount is blank, with a dash, only where the case has none either. A search field "Order code" ("Mã đơn") finds an order by its code or a part of it. Filters by channel, provider, exceptions and status (the kind of difference: Shortfall, Overpayment, Ledger mismatch, Not yet due, Matched; or Due, the orders a match rate is taken over); sorting; paging. Channel and provider are lists of the business's own channels and providers. The address carries the search, the filters, the sort and the page (`?orderId=`, `?channel=`, `?provider=`, `?isException=`, `?status=`, `?page=`, `?pageSize=`, `?sortBy=`, `?sortOrder=`), so a figure on another screen opens the orders it is made of and Back finds the list as it was left; a value the list does not offer is left out. The order code is a link to the case file; clicking a row opens a side panel with the figures and dates (for the keyboard, a control in the row appears when it has focus). While the panel is open on a wide screen it sits beside the table, which drops its channel and provider cell and its order date column (the panel shows both) so that nothing is cut and the table does not scroll sideways at 1280 px in either language. Below 560 px each order is a card with its code and status, its difference with its labels, its expected date, its order date and a Detail button that opens the same panel; a "Sort by" list above the cards offers the four sorts of the table headers, each ascending or descending. The panel's Summary shows the order date too.
- **API.** `GET …/orders`, `GET …/orders/{orderId}`.
- **Serves.** Architecture 8.3 screen 3; RTM-09, RTM-11.
- **AI and people.** The rules forecast every order, so no order is skipped. Nothing is proposed or approved here.

### 2.4 Case file: Summary

![Wireframe: Case file, Summary tab](images/wf-case-summary.svg)
![Screenshot: Case file, Summary tab](images/shot-case-summary-en.png)
![Screenshot: Case file, Summary tab, in Vietnamese](images/shot-case-summary-vi.png)

- **Shows.** The header, in this order: the heading "Case file for order …", under it the link back to Orders and the business name with the data date, and a row with the kind chip (and a state chip only while the finding awaits an answer or there is no proposal yet), the channel, the payment provider and the order time. Below it, one conclusion sentence with no figure in it; once a person has decided which order a payment is linked to, it names that payment and that order and says that the figures below are from before the correction, while a deferred decision keeps the sentence that an authorised person must decide. Then the kind of difference, cause, priority, the team that answers for the finding and the agreement of the AI; on a case the AI investigated, one line with the hypotheses it considered, how many it rejected and the checks passed, and a link to the AI analysis tab; "Amount reconciliation" (due under the contract, received, and the shortfall or the overpayment to refund; for an order still within its payment term, the amount not yet due); "How the amount due is worked out", each part with its sign and each fee with its rate and the amount it is taken on; "Books check" where the books are short: what the payout took, what the books carry and what is missing; and the five date steps from the clock start to the data cut-off, a reason shared by several steps written once, on the first of them. For a mis-linked payment, the two orders side by side, what one of them leaves unpaid whichever link is right, and, once a person has decided, that decision. The decision rail is on the right from a window width of 1260 px and stays in view while the summary scrolls; below that width it stands above the tabs.
- **API.** `GET …/orders/{orderId}`; the rail uses `GET …/proposals/{proposalId}` and `POST …/proposals/{proposalId}/approvals` and `…/export`, and `POST …/findings/{findingId}/determinations`.
- **Serves.** Architecture 8.3 screen 4; RTM-09, RTM-12, RTM-15, RTM-16, RTM-33 to RTM-36, RTM-39.
- **AI and people.** The conclusion and the amounts are the rules'. The rail holds the decision: **Approve** and **Return** appear only to the roles that may decide and only in a state that accepts them; a return needs a reason; a proposal that needs two people shows "You have approved. A second approver is required." Where the rules send the finding to a person, the rail shows the answer form instead and no Approve button, until a determination is recorded; each way to link the payment names the order that source links. Once recorded, the rail shows the answer, who gave it, when and their note in place of the question; after a deferral the form stays below it, so the decision can still be taken. If someone else has recorded an answer in the meantime, the rail shows that answer and says that this one was not recorded. The dialogs of Approve and Return name the order (both orders of a linked pair), the action, the recipient and the amount. A waiting order shows that there is nothing to do and the date to look again, with no button.

### 2.5 Case file: Evidence

![Wireframe: Case file, Evidence tab](images/wf-case-evidence.svg)
![Screenshot: Case file, Evidence tab](images/shot-case-evidence-en.png)

- **Shows.** One row for each record behind the finding, and the payout and bank lines of the order's own money, in the order the money moves: the order, the payment, the shipment, the payout and bank lines, the refund, then the books row and the contract row the amount due is priced on. An order with no finding shows its own records in the same order: the order, its payments, the shipment, its payout lines, the bank lines of its money and its refunds, then the books and contract rows. A bank credit of a payout says it is the credit of the whole payout. When a credit is missing and the order has no expected date, the date on that row is called provisional. Where the books used an old fee, the old and the current contract rows stand together. Each has its kind and its record id. Each row shows the time the record happened, its amount, the partner's reference and its status. Where the tab is narrower than 640 px the columns stand closer together, and narrower than 540 px each record is an entry of a list, with its status, amount and date in view without scrolling sideways. No personal or free-text field is shown.
- **API.** `GET …/orders/{orderId}` (the `evidence` list).
- **Serves.** Architecture 8.3 screen 4; RTM-10, RTM-13, RTM-17, RTM-31.
- **AI and people.** No AI acts on this tab: it is the records. The accountant can check each record id against the source.

### 2.6 Case file: AI analysis

![Wireframe: Case file, AI analysis tab](images/wf-case-investigation.svg)
![Screenshot: Case file, AI analysis tab](images/shot-case-investigation-en.png)

With the AI on, on the organisers' data (ORD-02095): the AI explains the case and cites its records. Its first run did not pass the checks and is not shown; the second passed.

![Screenshot: the AI analysis of ORD-02095](../images/case-ord-02095-ai.png)

- **Shows.** The investigation stored for the case. The verdict leads, in one block: the agreement with the rules and the source chip ("AI analysis" or "Rules only"), the confidence as a labelled value, the explanation with every figure resolved from a stored record, and one quiet line "Model … · Finished at …" in words, not a tooltip. Then the hypotheses as cards: the supported one first with its badge, the rejected ones collapsed behind a button that counts them; under each statement the evidence for and against it as a table of three columns (record, field, value), with a group shown only when it holds something (on a phone the value stands under its field, so an amount or a date is never broken over two lines); the overall conclusion, when there is one; and the checks by the rules. The checks open with one line, "n/m applicable checks passed · k not applicable" (a check that does not apply is neither passed nor failed), naming outright any check that failed; the list of checks is open by default when one failed and otherwise one button away. With no investigation stored, the tab says that the current conclusion is determined by the reconciliation rules; an order with no difference, or one not yet due, says instead that it needs no AI analysis, and why. The first screenshot shows the rules-only stand-in of ORD-0008, with its "Rules only" chip and "Not compared with the rules": the retake stores the stand-in without asking any model (see [Retaking the screenshots](#retaking-the-screenshots)). Evidence is a table of three columns, record, field and value, with the column names read out by a screen reader but not drawn. An investigation made by the model cites a field of a record with its value: the row then shows the record id, the field in words and the value, or, for a fact the system worked out, the field in words with its subject in brackets and the value. The stand-in cites whole records by their id rather than a value in them: such a record shows once, as its id, in a row of its own across the three columns. A reference that names a whole record or block shows the id the API gives for it. The figure in the stand-in's explanation is resolved.
- **Runs and question.** The tab lists every run of the case with its model and result, a refused answer included (its text is never shown), and the question to confirm before the action is sent. A case with no run of the model, as in the first screenshot, has neither block.
- **API.** `GET …/investigations/{investigationId}`.
- **Serves.** Architecture 8.3 screen 4; RTM-12, RTM-38, RTM-C4.
- **AI and people.** This is where the AI acts. Every case starts on the routine tier of the agent, with at most one run on the upper tier, and the answer passes the checker before it can be shown. When no live answer can be shown, the labelled rules-only stand-in appears, as in the first screenshot. The agent's explanation is information: its agreement or disagreement with the rules does not send the finding to a person and puts nothing to approval.

### 2.7 Case file: Proposal

![Wireframe: Case file, Proposal tab](images/wf-case-proposal.svg)
![Screenshot: Case file, Proposal tab](images/shot-case-proposal-en.png)
![Screenshot: Case file, History tab](images/shot-case-history-en.png)

With the AI on (ORD-00047): the letter to the carrier, written by the AI and passed by the checker.

![Screenshot: the case file of ORD-00047](../images/case-ord-00047.png)

- **Shows.** What the decision rail does not show. The rail holds the action in one line, the recipient, the proposed amount, the approval rule and the approval state, and the tab does not repeat them. The tab lists every part of the action, in order, by its action word, so a refund that also corrects the books shows both parts; the recipient and the amount belong to the whole proposal and stay in the rail. Then come the owning team, the planned journal lines (account, debit, credit, order) when the books change, the reference dates with the basis of each, and the rules' summary of the proposal in the language of the screen, folded when there is a letter. The History tab, with a screenshot but no wireframe of its own, lists the audit events of the finding, of every AI run of the case, the refused one included, and of every proposal of the case in order, so a returned proposal keeps its reason beside the one redrafted from it: time, who, role and event. On a phone each event is an entry of a list, the event and its detail first, then who and when. The check of an answer and its comparison with the rules are credited to "REVIA rule set" ("Bộ quy tắc REVIA"); the same step several times in a row is one row with its number and its last time.
- **Letter.** When the action is addressed to someone outside the business, the tab shows the letter the approver reads: who wrote its text (the AI or the rules), the text, and a reference block with the order, the waybill or transaction, the calculation, the amount, the due date and the contract. It greets the partner by name when the name is known. Once approved it can be printed, saved as PDF or copied, and it stays as it was approved. REVIA sends nothing: that sentence stands beside the letter on the screen and is not part of the printed or copied text, nor is the audit code.
- **Case progress (F20).** The tab opens with "Case progress" ("Tiến trình hồ sơ"): a five-step stepper, Draft, Awaiting approval, Approved, Sent, Closed ("Nháp, Chờ duyệt, Đã duyệt, Đã gửi, Đã đóng"), each reached step with its date, the current one ringed; beside the title the days the case has been open ("Đã mở 12 ngày") and its stage chip. Under the stepper, who sent and who closed it, and one sentence on how this kind of case closes: a claim on a bank credit of the same amount from the same payer after the day it was sent, or by an approver with a reason; a reversal only when its four steps are done or not applicable; any other action by an approver with a reason. Then the case actions as buttons with their words and an icon, only those of the stage the case is at, the main next step first and filled, the others quieter; the rail names the same next step with a link to this tab: Redraft the proposal for a returned one, Confirm as sent for an approved one, Record the partner's reply and Close the case for a sent one (once a reply is recorded, closing comes first, and another reply stays as the quieter button; a claim the partner accepted waits for the bank credit, so neither is filled and the rail says "Wait for the bank credit"); before approval and once closed there are none (approving and returning are in the decision rail). An action of the stage that the signed-in person cannot take stays in place, dimmed, and says why ("your role does not take this step", "some reversal steps are not done", "sample data does not store actions"). A reversal lists its four steps (refund the customer exactly once, recover fees and deductions, correct the books, answer the chargeback), each with its chip (Not done, Done, Not applicable) and who marked it and when; once the case is sent each step has its own buttons, and the first open one is the filled one; "Not applicable" asks for a note. Work inside the business (a correction of the books or of a link) goes to no one: its fourth step reads "Carried out" ("Đã thực hiện"), its button "Confirm as carried out", and it has no partner's reply. Where that work is a reversal the step only starts it ("Work", "Thực hiện"; chip "In progress", "Đang thực hiện"; button "Start the work", "Bắt đầu thực hiện"), and its four steps say what is done. The partner's replies follow, with the line that a person recorded them and REVIA receives nothing from partners. Each step opens a dialog; when it is confirmed the stepper's rule fills and the chips cross-fade in place, with no layout shift, and the focus moves to the line that says where the case now stands.
- **API.** `GET …/proposals/{proposalId}`; `GET …/audit-events` for the History tab; `POST …/proposals/{proposalId}/sent`, `/replies`, `/legs`, `/close`, `/resubmit`.
- **Serves.** Architecture 8.3 screen 4; RTM-14 to RTM-17, RTM-26 to RTM-29; feature list F20 and F11.
- **AI and people.** The action, the amount and the recipient are the rules'; the text of the letter is the AI's when the checker accepted it, otherwise the rules'. A person approves both. The product sends nothing: after approval the accountant exports the case file, sends it on their own and confirms it as sent. The Approve button asks for a confirmation in a dialog; the Return button ("Trả lại") asks for a reason and sends the proposal back to drafting, where its preparer redrafts it for a new approval.

### 2.8 To do

![Wireframe: To do](images/wf-work.svg)
![Screenshot: To do](images/shot-work-en.png)

- **Shows.** The findings that need a person, with the tabs All, Overpayment, Shortfall and Ledger mismatch ("Tất cả", "Thu thừa", "Thiếu hụt", "Sai lệch sổ sách"): awaiting a decision first, then proposed, each with its difference type chip (column "Loại chênh lệch") on the All tab only, since on a kind tab the column would repeat the tab, the cause (on a second line when long), the step its proposal has reached (column "Tiến độ": awaiting approval, approved, sent), the amount to resolve (with the refund under it where the proposal refunds more than the overpayment) and, in the Action column ("Thao tác"), three icon actions on every row: Open case, Decide and View proposal. One that does not apply is dimmed and says why ("no decision required", "no proposal yet"). The business-level records ("Khoản ghi nhận cấp doanh nghiệp"), which no single order explains, sit in a closed section below, with no action.
- **API.** `GET …/findings?state=AWAITING_DETERMINATION` and `?state=PROPOSED`, `?state=OPEN`; `GET /api/reference/root-causes`.
- **Serves.** Architecture 8.3 screen 5 (the queue); RTM-11, RTM-14, RTM-18.
- **AI and people.** The queue is in the rules' order, overpayments first. A row is a call for a person: Decide and View proposal open the case, where the determination or the approval is made. A case whose decision was deferred, or whose proposal was returned, stays in the list with a chip that says so ("Deferred", "Đã hoãn"; "Returned", "Đã trả lại").

### 2.9 Receivables

![Wireframe: Receivables](images/wf-watching.svg)
![Screenshot: Receivables](images/shot-watching-en.png)

- **Shows.** Under the heading "Receivables" ("Các khoản phải thu"), three totals on top: total receivable, receivable not yet due ("Phải thu chưa đến hạn") and receivable overdue ("Phải thu quá hạn"), each with its order count. Then one table of every receivable: the orders whose money is still within its payment term (status chip "Not yet due", "Chưa đến hạn") and the shortfalls past it (status chip "Overdue", "Quá hạn", amount = the shortfall), overdue first by default, with the channel and provider, the amount receivable, the expected receipt, the payment due date ("Hạn thanh toán") and, for money not yet due, the review date. The status, amount and both dates sort by their header. An order whose payout is only projected has no expected date and no last day yet; those two cells read "No date yet" rather than a dash, and the order carries the "provisional" chip on its amount. One sentence above the table says what each status means. No row has a button.

  Above the table, a block "Who is holding your money" ("Ai đang giữ tiền của bạn") answers where the money sold and not yet received sits. One row per holder: the provider and, under it, the kind of holder (carrier, marketplace, e-wallet, payment gateway, "customer transfer" for an order the customer paid by bank transfer and has not paid in full, which no intermediary holds, or "holder not identified" where an order has no payment or its payments come from more than one group), then the amount not yet due, the overdue amount, and the overdue amount in four ageing bands (0 to 30, 31 to 60, 61 to 90, over 90 days; the bands are the parameter `ageing_bucket_upper_days`). The footer row is the total and equals the three cards above. The holders come from `GET /api/merchants/{merchantId}/receivables/holders`, computed in `mra.core.holders`; the browser only shows them. A row is a button: it filters the table below to that holder, a chip above the table names the filter with a clear button, and the line "Showing n of m receivables" is always there, so a filter set or cleared moves nothing. The table gains an "Age" column ("Tuổi nợ", sortable, cells read "34 ngày", largest first on the first press): days from the date the receivable arose (by cause, parameter `ageing_anchors`, mostly the expected receipt date) to the data cut-off; a receivable not yet due shows a dash. Providers appear under the display names in `common.providerNames` (J&T Express, ZaloPay, MoMo, VNPAY, OnePay, VietQR, Chuyển khoản), never as raw codes; the channel and provider cell shows the channel with the provider name under it, so no value is cut at 1280 and up. The table has seven columns: the former "Ngày rà soát lại" column is gone, because a date to look again exists only for a receivable not yet due; that date is now a quieter second line "Rà soát dd/mm/yyyy" under "Hạn thanh toán" (or "Rà soát Chưa có ngày" with the reason in a tooltip). Every cell is one line except those second lines, and the table fits a 872 px box (1280 px window with a scroll bar) in a production build on the real data.

  *Claim or response deadline: not shown, gap recorded.* The feature list asks for it only "where a source confirms it". The sources are the contract rows and the parameters. A contract row has no claim window. The only binding source, Circular 15/2024/TT-NHNN Article 6 (parameters `complaint_window_days`, `complaint_resolution_working_days`), applies to a payment provider only, counts the 60 days from the completion of a transaction in which a complaint may be lodged and the 30 working days from the day a complaint is lodged, and the design applies it to a claim a person is about to file, not to a receivable still being watched. No carrier or marketplace has a source at all. So no column and no per-row date is shown, and none is invented; a deadline can appear on a case's decision rail, where the claim is proposed. If a carrier or marketplace claim window is confirmed by the organisers or the contracts, it is added as a parameter with its source and shown on these rows.
- **API.** `GET …/findings?state=WATCHING`, joined to `GET …/orders?differenceType=DELAY`; `GET …/orders?differenceType=LOSS` for the overdue rows.
- **Serves.** Architecture 8.3 screen 6; RTM-35, RTM-44, RTM-C1 (waiting money is never a loss).
- **AI and people.** The rules decide that the money is waiting; the checker forbids a proposal to chase it. No one has anything to approve.

### 2.10 Proposals

![Wireframe: Proposals](images/wf-proposals.svg)
![Screenshot: Proposals](images/shot-proposals-en.png)

- **Shows.** The proposals of the business, under the page title "Proposals and approvals". "Waiting for me" is the first tab, with its count, customer money first, in the order of the To do list; "Open cases" ("Hồ sơ đang mở") lists every case not closed yet, longest open first, with a "Days open" column whose heading turns the order round and the stage chip in place of the state; "All" adds a filter by state. Each row has the order code (a link to the case file), the task, the amount with the labels of its finding, the approvals given of those required, the state (and, on a wide screen, the creation date), and three icon buttons: Open case, Approve and Return. Open case goes to the case file; Approve and Return open a side panel on the right, where the decision is confirmed.
- **API.** `GET …/proposals?awaitingMe=true`, `GET …/proposals?open=true&sortBy=daysOpen&sortOrder=DESC`, `GET …/proposals?state=`; `GET …/findings` (to map a finding to its order); `POST …/proposals/{proposalId}/approvals`.
- **Serves.** Architecture 8.3 screen 5; RTM-16, RTM-27, RTM-28.
- **AI and people.** A person approves. When a proposal needs two people, the first approver then reads "You have approved. A second approver is required." and no longer sees the Approve and Return buttons on it, and the proposal leaves their "Waiting for me" list. When nobody else in the business may approve, the first approver reads "The business has no second approver: one must be named before the proposal can be completed." The API also refuses a second approval by the same person (`SECOND_APPROVER_MUST_DIFFER`), so the rule holds whatever screen is used. After a decision the list and the count in the sidebar refresh.

### 2.11 Channel analysis: Measures

![Wireframe: Channel analysis, Measures tab](images/wf-channels-measures.svg)
![Screenshot: Channel analysis, Measures tab](images/shot-channels-measures-en.png)

- **Shows.** The measures per sales channel or per payment provider, by a toggle: Shortfall and Overpaid (the first two columns after the name, so they are never out of view), Right amount and Fully matched as a count of the due orders, Fee taken, On time, Median days, Contract fee, Total deductions, and Orders with the number of them that are due beneath. The header is one 36 px band like the other tables, its labels centred and right-aligned over the numbers; a label breaks at most once, into two even lines, so it fits the band, and the columns are packed tightly enough that the table needs no sideways scroll at 1280 px in either language. The name stays in place while the table scrolls sideways, and a soft edge shows on the side where more columns lie hidden. A chip marks a row with little data; below 640 px it sits under the name, so the name column stays narrow (63 to 109 px on a 390 px phone, measured on the real data in both languages and both groups) and the owed and held figures are whole and in view, with the other columns reached by scrolling the table sideways. The business row comes from the total. Each figure leads to its orders: the channel or provider name opens Orders filtered to it (except the "no payment" and "several providers" rows, which no filter can show), and a shortfall or an overpayment that is not zero opens that row's unresolved exceptions of that kind (`status=LOSS` or `EXCESS` with `isException=true`, the exact set the figure is counted on); the two match rates open the due orders they are taken over (`status=DUE`). Under the table, two smaller ones of equal width: the open shortfall and overpayment by age (0–30, 31–60, 61–90 and 91 days or more, with a total row and the oldest of each), for the whole business or for the channel or provider picked in the list beside its title; and the unresolved exceptions of each channel or provider by kind, with the business row last, each count a link to those orders. On a phone both show every column. Money still inside its payment term is in none of these.
- **API.** `GET …/measures?groupBy=CHANNEL` and `?groupBy=PROVIDER`.
- **Serves.** Architecture 8.3 screen 9; RTM-03 to RTM-07.
- **AI and people.** The rules compute every rate and show it with its count. A contract fee that rests on an assumed card rail carries the chip "assumed". No approval is asked here.

### 2.12 Channel analysis: Advice

![Wireframe: Channel analysis, Advice tab](images/wf-channels-advice.svg)
![Screenshot: Channel analysis, Advice tab](images/shot-channels-advice-en.png)

- **Shows.** One card for each channel verdict and for each verdict about the business as a whole. A card shows the verdict chip (Keep, Change provider, Add a collection method, Discontinue, Not enough data), the rule line, the reason and, where there is one, the switch line ("Move … to …", or "Proposed additional collection method: …"). Where a VPBank service covers the payment the card recommends, a line on the card names it as the closest VPBank service, with its published fee, its cost on the same orders, the cost of the recommended provider and of the current contract, and when VPBank would be better. Under it, three sections are closed, each with its count in its title, so that one business's advice reads in a screen or two. The figures behind the verdict: a caption, a value and a muted "Source" column (the contract and the business's own records, or a published source with its date). Where a card is narrower than its figures need, each figure stacks into a block: the caption, the value with its chips, the source. The providers on the channel, with their settled orders, exceptions and the money owed that the provider itself caused (the column and a line above it say so; the total owed on the channel is in Measures). The reference comparison with VPBank: one block per service, the block for the recommended provider first, with its fit, the payment type it covers, the ranking and rows of figures, and a note that it is for reference only and is not an offer. Only two marks are chips: "Assumption" on a figure that rests on an assumption, and "excl. VAT" on a figure that leaves VAT out. No button applies for or buys a VPBank service.
- **API.** `GET …/recommendation`.
- **Serves.** Architecture 8.3 screen 10; RTM-19 to RTM-25, RTM-37.
- **AI and people.** The verdicts come from the rules only: a verdict by a fixed precedence from stated thresholds, and the VPBank block priced from the dated fee schedule. A VPBank service that ranks first needs the same evidence as any other. The agent's own ordering and narrative do not exist in this version. The accountant reads; nothing is approved here.

### 2.13 Channel analysis: Sharing with the bank

![Wireframe: Channel analysis, Sharing with the bank tab](images/wf-channels-sharing.svg)
![Screenshot: Channel analysis, Sharing with the bank tab](images/shot-channels-sharing-en.png)

- **Shows.** A list with one card per purpose of sharing (payment channel advice, financing pre-check): the status as a chip, what the bank may see, and, once a decision exists, who updated it and when ("Updated by"). Who updated it is shown as the API records it: the user's id, or the signed-in user's own name when it was them; no name or role is added. The business owner, and only the owner, has one button per card, "Agree to share" or "Withdraw"; the others read that only the owner decides. "Agree to share" opens a dialog whose text lists what the bank will see, and the version of that text is sent with the answer. The screenshot is taken after the owner agreed to share the channel advice.
- **API.** `GET …/consents`, `POST …/consents`.
- **Serves.** Architecture 8.3 screen 11; RTM-30.
- **AI and people.** No AI acts. A named person, the owner, grants or withdraws the consent, and nothing about the business reaches the bank before it is granted.

### 2.14 Businesses and Business summary (bank staff)

![Wireframe: Businesses, the summary of one business for bank staff](images/wf-bank.svg)
![Screenshot: Businesses, the list for bank staff](images/shot-businesses-en.png)
![Screenshot: Business summary, the summary of one business for bank staff](images/shot-bank-en.png)

- **Shows.** For bank staff, the landing page "Businesses" lists only the businesses that agreed to share, each as a link. The summary of one business is labelled "Business summary" above its name, which is the heading; the data date, a link back to the list and the date of the agreement. Below them are its four figure cards, whose lines speak about the business rather than to it. Then come two columns: on the left, the verdict for each channel, with the same closed sections as the Advice tab; on the right, the ring of its orders by status. The advice about the business as a whole is not shared. After a withdrawal the bank user gets the message that the business has not agreed to share, and no figure.
- **API.** `GET /api/merchants` (for bank staff, only the consenting businesses), `GET /api/bank/merchants/{merchantId}/summary`.
- **Serves.** Architecture 8.3 screen 12; RTM-30.
- **AI and people.** The verdicts are the rules'. Bank staff cannot decide or approve anything for a business.

### 2.15 Settings

No wireframe or screenshot: Settings is a dialog over the screen the person is on.

- **Shows.** Settings, in the account menu of the side bar foot and of the bank staff bar, opens a large centred modal dialog (about 55 × 37.5 rem, capped to the window) over the current screen. The screen behind keeps its place and its data, the address does not change, and the backdrop is dimmed. Escape, the close button at the top and a click on the backdrop close it, and the focus goes back to the account button. Under 640 px it is a full-height sheet. Inside, a column of sections on the left, as vertical tabs marked like the selected side bar entry: Appearance and Language. Each setting on the right is a row with its name, one line of help and the control; the right side scrolls inside the dialog. Colour mode is three small previews of the app (Light, Dark, and System split half and half); text size is four choices with a live sample line and a money figure; "Reset to defaults" puts colour mode and text size back and leaves the language. Language lists Tiếng Việt and English, each in its own language. There is no Save button: a change applies at once, visibly behind the dialog, a polite message names it for screen readers, and the settings stay in the browser, through sign-out.
- **Language.** Settings is the only place to change the language; the screens have no language switch in their header, and the sign-in page has none either. The sign-in page opens in the language last chosen in this browser, Vietnamese by default.
- **API.** None. The settings are not sent anywhere.
- **Serves.** Reading comfort and accessibility; no requirement row.
- **AI and people.** No AI acts.

### 2.16 Period revenue

![Screenshot: Period revenue](images/shot-period-revenue-en.png)
![Screenshot: Period revenue, the orders behind an amount](images/shot-period-revenue-orders-en.png)

- **Shows.** Under the title "Period revenue" ("Doanh thu theo kỳ"), entered from the Cash flow group of the side bar, two sections. The first, "From money received to revenue", is a reconciliation schedule with one column per channel and a last column "All channels", which stays in view while the channels scroll sideways; the item names stay at the left edge. It starts from the sales money received, adds back what was deducted (payment fee, commission, the contract deduction, shipping paid by the seller, and a late delivery penalty where there is one), takes out what is not part of the selling price (the platform subsidy, shipping paid by the buyer), adjusts for cancellations, returns and refunds, money on the way that is not yet due, the unresolved shortfall and overpayment, and two lines shown only when a column has an amount (the cash-day reporting convention, orders not yet assessed), and ends at the sales revenue of the period under a single rule above and a double rule below. Each item name carries a one-line explanation in a tip. The platform's 150 bps item is named "Contract deduction" ("Khấu trừ theo hợp đồng") and its tip says it is not a tax. A figure that rests on the assumed card rail keeps its note. A note under the title says what the figure counts (the selling price, VAT included, without the shipping paid by customers and the platform subsidy), that invoices and account 511 may include those two, and that the schedule does not replace the tax return. A "Download for Excel" button beside the title saves both sections, and between them every order with its share of each line, as a file that Excel opens in columns; amounts are whole numbers, and one that rests on an assumption keeps its label in the last column. A channel name opens Orders filtered to that channel. An amount that is not zero, the revenue at the foot included, opens a dialog with the orders it is made of (order, order date, channel, amount) and their total, which equals the amount; on a phone the date and the channel stand under the order. For money on the way, the shortfall and the overpayment the dialog also leads to the Orders list of that status (on the organisers' data each of those lines is exactly the orders of its status, which a data test holds). The second section, "Credits other than sales", reconciles the statement: total credits, less the credits that are not sales, equals the sales credits; then the sales credits go on to the sales money received order by order, the first line of the schedule above, through the lines that separate them (cash taken at the counter, refunds in payout batches debited to the account, card chargebacks, costs and adjustments netted in payouts, payouts that differ from their lines, and a last "Not reconciled line by line" for what those leave), each shown only when it is not zero, with one sentence on why the two totals differ. On the organisers' data nothing is left unreconciled for any merchant, which a data test holds. It then lists each credit that is not a sale with its date, statement line, kind (from the owner's account, bank interest, unknown origin, a payout not traced to one batch) and a status chip: "To verify" (amber, with a dot) for a credit of unknown origin, a quiet "Classified" otherwise. Nothing is removed from the statement and nothing is called a violation.
- **API.** `GET …/period-revenue`.
- **Serves.** Screen 8; pain PP01 of the BRD (period close); F13 (non-sales credits) and F14 (period revenue bridge).
- **AI and people.** No AI acts; the rules compute every line from the same figures as the Overview and the measures, and every column ties to them. Nothing is approved here.

### 2.17 Credits not tied to an order

![Screenshot: Credits not tied to an order](images/shot-credits-en.png)

- **Shows.** Under the heading "Credits not tied to an order" ("Khoản ghi có chưa gắn đơn"), four tabs: Open ("Chưa xử lý"), Tied to an order, No matching order, and Booked, no bank credit, each with its count, all four read from one response. The first three list the customer credits of the bank statement that no order is tied to: the credit date and its statement line, the amount, the suggested orders (rank, order, channel, amount difference, days between the order and the credit) with an icon to confirm and an icon to reject each, the status as a chip, and one icon to mark that no order fits. A decided row keeps its place, shows who decided and when, and offers an icon to undo. Each icon has its words in a tooltip and the credit and order in its accessible name. One line above the table gives the number and the amount of the open credits. The fourth tab lists the orders the books recorded as received through the bank with no credit behind them, each linking to its order. The order panel and the Summary tab of the case file show the credit tied to the order (who and when) and, for such an order, a note that the books have no credit behind the receipt. The entry ("Untied credits", "Ghi có chưa gắn đơn", shortened from the title so it fits beside its number) is in the Actions group of the side bar with the number of open credits beside it, as the To do list has. Loading is a skeleton, an empty list is one sentence, and a failed read has its own message and a retry.
- **API.** `GET …/unmatched-credits`, `POST` and `DELETE …/unmatched-credits/{statementLineId}/decision`, `GET …/books-without-credit`; the order carries `creditMatch` and `bookedWithoutCredit`.
- **Serves.** Screen 7; pain PP03 of the BRD (matching a transfer that carries no order id), features F06 and F15. The channel advice adds a per-order QR option when a merchant has many such credits (see the Advice tab).
- **AI and people.** The rules rank the suggestions; a named person confirms, rejects or marks that none fits. The decision is a record only and changes no figure. On the organisers' package every credit is tied, so this screen shows its empty state there.

## Part 3. The journey through the four situations

The four situations of the case and its edge case are walked screen by screen. The data is the small invented set, so that anyone can retake the pictures without the data package: each situation is mirrored by one invented order that has the same shape. The amounts differ from the organisers'; the path through the screens is the same. Each picture is a step; the first line of each journey says who is signed in.

| Situation | Invented order that mirrors it | Signed in as |
|---|---|---|
| 1. Money at risk: a carrier collected cash on delivery and never remitted it | ORD-0043 (MCH-C) | Accountant MCH-C |
| 2. The customer's money: two captures of one payment, both paid out | ORD-0008 (MCH-A) | Owner MCH-A, then Second approver MCH-A |
| 3. No loss, nothing to chase: still inside the contract window | ORD-0028 (MCH-B) | Owner MCH-B |
| 4. Books wrong, money right: the books kept a superseded fee | ORD-0009 (MCH-A) | Owner MCH-A, then Second approver MCH-A |
| Edge case: two identifiers disagree | ORD-0036 and ORD-0037 (MCH-B) | Owner MCH-B, then Accountant MCH-B |

### Journey 1. Money at risk: ORD-0043

The accountant finds the order in the To do list, reads that the money has not arrived and that the contract deadline has passed, sees the claim to the carrier, approves it (one approver is enough, because the books do not change) and exports the case file. The export sends nothing.

1. To do: the order is in the list, a shortfall, with the cause COD_NOT_REMITTED. ![Journey 1, step 1](images/journey-1-overview.png)
2. Case file, Summary: the conclusion, the shortfall and the date steps. ![Journey 1, step 2](images/journey-1-summary.png)
3. Case file, Proposal: the case progress and the letter to the carrier; the rail beside it says that one approver is enough. ![Journey 1, step 3](images/journey-1-proposal.png)
4. After "Approve": the letter can be copied, printed or saved as PDF, and the rail offers "Export case file". ![Journey 1, step 4](images/journey-1-approved.png)
5. After "Export case file": the notice that nothing was sent, and the `.json` download. ![Journey 1, step 5](images/journey-1-exported.png)
6. The letter as the carrier receives it: the request, then the references, the calculation, the amount and the due date. ![Journey 1, step 6](images/journey-1-letter.png)
7. After "Confirm as sent": the accountant sent the letter on their own and says so; the case waits for the credit or the carrier's reply. ![Journey 1, step 7](images/journey-1-sent.png)

### Journey 2. The customer's money: ORD-0008

The customer paid twice and both payments were paid out. The merchant holds money that is not its own. The refund and the book entry need two different people, because the books change.

1. Case file, Summary: the kind "Overpayment", the overpayment to refund, never netted against what is owed. ![Journey 2, step 1](images/journey-2-summary.png)
2. Case file, Proposal: both parts of the action, the refund and the book correction, then the journal lines and the reference date of the payment complaint. ![Journey 2, step 2](images/journey-2-proposal.png)
3. After the owner approves: "You have approved. A second approver is required." The owner no longer sees the Approve and Return buttons. ![Journey 2, step 3](images/journey-2-first-approval.png)
4. The second approver signs in and finds the proposal waiting in "Proposals". The same person cannot approve twice: the API refuses it. ![Journey 2, step 4](images/journey-2-second-approver.png)

### Journey 3. No loss, nothing to chase: ORD-0028

The order is still inside its contract window. The product shows waiting money as waiting, and offers nothing to do.

1. Overview: under "Expected receipts", the button of the data cut-off day is pressed and lists the order with its expected day and its last day. ![Journey 3, step 1](images/journey-3-overview.png)
2. Receivables: the order in the list with the status "Not yet due", with no button. It is not in the To do list. ![Journey 3, step 2](images/journey-3-watching.png)
3. Case file: "No action required", the payment due date and the review date; no button anywhere. ![Journey 3, step 3](images/journey-3-case.png)

### Journey 4. Books wrong, money right: ORD-0009

The provider charged the fee of the contract row in force, and the books used the superseded one. The correct action is to correct the books, not to claim from the provider. It changes the books, so two people approve.

1. Case file, Summary: the kind "Ledger mismatch", the money received in full with no difference, and the book correction in the rail. ![Journey 4, step 1](images/journey-4-summary.png)
2. Case file, Proposal: the internal book correction and its journal lines. ![Journey 4, step 2](images/journey-4-proposal.png)
3. After the second approver approves from "Proposals": the proposal is listed as approved with both approvals. ![Journey 4, step 3](images/journey-4-approved.png)

### Edge case: ORD-0036 and ORD-0037

A payment's two identifiers name different orders. The evidence conflicts, so the rules send the finding to a person before anything can be approved; nobody is contacted.

1. Case file, Summary of the pair: the two orders side by side (one block per order where the two columns do not fit), and the answer form in the rail with no Approve button. ![Edge case, step 1](images/journey-edge-pair.png)
2. After the owner records the answer (the gateway reference holds): the rules' plan appears in the rail, a link correction, ready to approve. ![Edge case, step 2](images/journey-edge-decided.png)
3. After the owner and the accountant have approved and the case file is exported: the notice that nothing was sent; the Proposal tab lists both parts of the action, the link correction and the book correction. ![Edge case, step 3](images/journey-edge-exported.png)

## Retaking the screenshots

Every `shot-` and `journey-` picture is taken by one command from the repository root:

```
npm --prefix frontend run shots:docs
```

It starts the API on port 8000 in engine mode over `backend/tests/fixtures/mini`, with a new store in a private temporary folder, and creates the proposals on it with `mra proposals create`. It then stores, for every exception order, the rules-only stand-in investigation: it calls the backend's own case runner with no model client, so no model is asked, and the model key is not passed to that step. It starts the web app on port 5173, signs in through the chooser as the invented users only, and writes the pictures into `docs/design/images/` at 1440 × 900, scale 1. The approvals and exports of the journeys are made on that new store, so a retake gives the same pictures. The folder is removed at the end. The ports must be free, and Chromium must be installed for Playwright (`npx playwright install chromium` in `frontend/`). The wireframes are SVG files drawn by hand, and the two pictures of the organisers' orders in 2.6 and 2.7 are in `docs/images/`; neither is produced by the command. More in [`README.md`](README.md).
