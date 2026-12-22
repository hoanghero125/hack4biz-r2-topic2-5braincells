# REVIA: wireframes and UI mockup

REVIA, the Revenue Intelligence Assistant, is a web app that tells a merchant who sells on several channels what is due, what arrived, what is missing and what to do about it. The business owner, the accountant and the second approver work in it; bank staff see a business only with its consent.

Each screen below has a grey wireframe, a screenshot of the running product, or both. The wireframes are layout sketches that have not followed every change; where they differ, the screenshot is the product, and a line under the screen says what changed. In the product, the side bar has three groups and two entries that the wireframes do not show: Period revenue and Untied credits. The screenshots use an invented data set with the AI off. Two more, in 2.6 and 2.7, use the organisers' data and show the AI at work.

Every screen keeps to five rules:

- The AI explains and drafts. It never approves, sends or books anything.
- A named person approves every action. Two people are needed above VND 1,000,000, or when the books change.
- Money still inside its contract payment term is shown as waiting, never as a loss.
- An order's amount that rests on an assumption carries its label in the list, the case summary and the proposal.
- No buyer's name, phone number or address is loaded, so no screen can show one.

## Part 1. Design direction

The product designer's mockup of the Overview set the look: white cards on a pale green page, with a light side bar. An element of the mockup with no data behind it was replaced or left out. The mockup is in Vietnamese, the product's default language.

- Amber marks money owed to the merchant, or a step that waits for a person. Blue marks money held for a customer.
- Green marks a match or an approval, and grey a mismatch in the books. Red marks errors and returned proposals, never an amount.
- Text is set in Inter, with figures of equal width so that amounts line up. Titles and large figures are set in Lexend.
- The side bar has three groups: Cash flow, Actions and Analysis. In a case file, the decision stays beside the evidence.
- The user chooses a light or a dark palette, and one of four text sizes from 16 to 22 px.

![The product designer's mockup of the Overview screen](images/mockup-overview.png)

The colour values, the page widths and the behaviour of each screen are in the [design notes](design-notes.md).

## Part 2. Key screens of the working journey

In the wireframes, a dashed box appears only on an action or in a given state. In the API lines, `…` stands for `/api/merchants/{merchantId}`. The requirement numbers are rows of the [traceability matrix](../requirements/rtm.md).

### 2.1 Sign in

![Wireframe: Sign in](images/wf-sign-in.svg)
![Screenshot: Sign in](images/shot-sign-in-en.png)

The user picks a demo account and enters REVIA in that role.

- Each organisation has one line, the bank first, with a button for each account.
- "Find an account" searches by business, account name or role.
- The sign-in is simulated, with no password, and the page says so.

**AI and people.** No AI acts here. Every later decision is recorded under the account chosen on this page.

**API** `GET /api/demo-users`, `POST /api/session`, `GET /api/meta` · **Requirements** RTM-01, RTM-61

### 2.2 Overview

![Screenshot: Overview](images/shot-overview-en.png)

![Wireframe: Overview](images/wf-overview.svg)
![Screenshot: Overview in Vietnamese](images/shot-overview-vi.png)

The user sees how much money is missing and where to start.

- The Shortfall card leads, with a link to the items to resolve. Due under contract, Received and Excess received stand beside it.
- The line under the cards ties them out: due less received equals shortfall plus not yet due less overpayment.
- "Orders by status" counts orders reconciled, not yet due and needing action. Each name opens its orders.
- "Expected receipts" lists the money to come by day (filled in Journey 3, step 1), and the table below compares the channels.

**AI and people.** No AI acts here: the rules compute every figure. A person acts from the To do list.

**Since the wireframe.** The To do panel was removed, because the To do page already lists the same cases. Shortfall now leads, because the money still owed matters most. The card "Overpayments to refund" is now "Excess received".

**API** `GET …/overview`, `GET …/orders?differenceType=DELAY`, `GET …/measures?groupBy=CHANNEL`, `GET /api/meta`; for the counts in the side bar, `GET …/findings`, `GET …/proposals`, `GET …/unmatched-credits` · **Requirements** RTM-03, RTM-06, RTM-07, RTM-11, RTM-18, RTM-37

### 2.3 Orders

![Wireframe: Orders](images/wf-orders.svg)
![Screenshot: Orders](images/shot-orders-en.png)

The user finds an order and checks what it should pay, when, and whether it did.

- The largest amount owed comes first. The user can sort by status, difference, amount due or either date.
- Filters cover the order code, the channel, the provider, the exceptions and the status.
- A missing date is replaced by its reason, for example "No capture recorded".
- A row opens a side panel with the figures and dates. The order code opens the case file.

**AI and people.** No AI acts here: the rules forecast every order. Nothing is approved on this screen.

**Since the wireframe.** Order code and status filters help to find one order. A row opens the side panel itself, so the Details button was removed.

**API** `GET …/orders`, `GET …/orders/{orderId}`, `GET …/measures` · **Requirements** RTM-09, RTM-11

### 2.4 Case file: Summary

![Screenshot: Case file, Summary tab](images/shot-case-summary-en.png)

![Wireframe: Case file, Summary tab](images/wf-case-summary.svg)
![Screenshot: Case file, Summary tab, in Vietnamese](images/shot-case-summary-vi.png)

The user reads what happened to one order and decides on the proposal beside it.

- The conclusion comes first, then the kind of difference, the cause, the priority and the owning team.
- "Amount reconciliation" compares the amount due with the amount received. The next table lists each fee with its rate.
- "Timeline" gives five dates, among them the payment due date.
- The panel beside them holds the action, the amount, and Return and Approve.

**AI and people.** The rules reach the conclusion, and a named person approves the proposal or returns it with a reason. Where the rules cannot conclude, a person decides first.

**Since the wireframe.** The owning team was added, and the fee table moved under the amounts.

**API** `GET …/orders/{orderId}`, `GET …/proposals/{proposalId}`, `POST …/proposals/{proposalId}/approvals`, `POST …/proposals/{proposalId}/export`, `POST …/findings/{findingId}/determinations` · **Requirements** RTM-09, RTM-12, RTM-15, RTM-16, RTM-33 to RTM-36, RTM-39

![Screenshot: Case file, Summary tab, the Timeline](images/shot-case-timeline-en.png)

### 2.5 Case file: Evidence

![Wireframe: Case file, Evidence tab](images/wf-case-evidence.svg)
![Screenshot: Case file, Evidence tab](images/shot-case-evidence-en.png)

The user checks the conclusion against the records behind it.

- Records follow the money: order, payments, shipment, payout lines, bank lines and refund, then the books and the contract.
- Each row has the record ID, the partner's reference, the state, the time and the amount.
- In the picture, two payments on one order, each with its payout lines, show the double charge.
- A bank credit that never arrived has its own row, marked "Missing".

**AI and people.** No AI acts here. A person can look up any record ID in the source data.

**Since the wireframe.** The table gained each record's state and the partner's reference, so a record can be checked at its source.

**API** `GET …/orders/{orderId}` · **Requirements** RTM-10, RTM-13, RTM-17, RTM-31

### 2.6 Case file: AI analysis

![Wireframe: Case file, AI analysis tab](images/wf-case-investigation.svg)
![Screenshot: Case file, AI analysis tab](images/shot-case-investigation-en.png)

The user reads whether the AI agrees with the rules, and on what evidence.

- The first block gives the verdict, its source, the confidence and the explanation.
- Each hypothesis lists the evidence for and against it, by record, field and value. Rejected ones are folded.
- The first screenshot shows the text the rules supply when there is no AI answer to show.
- The AI screenshot is ORD-02095 with the AI on: run 1 failed the checks and is not shown, and run 2 passed.

**AI and people.** The AI investigates and explains, and a checker tests each answer before anyone sees it. The AI approves nothing.

**Since the wireframe.** The tab adds what is suggested and lists the live runs. The checks are summed in one line, which opens to show each check.

**API** `GET …/investigations/{investigationId}` · **Requirements** RTM-12, RTM-38, RTM-C4

![Screenshot: the AI analysis of ORD-02095](../images/case-ord-02095-ai.png)

### 2.7 Case file: Proposal

![Screenshot: Case file, Proposal tab](images/shot-case-proposal-en.png)

![Wireframe: Case file, Proposal tab](images/wf-case-proposal.svg)
![Screenshot: Case file, History tab](images/shot-case-history-en.png)

The user reads what will be sent or booked, then follows the case until it closes.

- "Case progress" goes from Draft to Closed in five steps.
- The letter gives the order and the amount, with the calculation where there is one; a claim for late money adds the expected receipt and the contract.
- The History tab lists each event, its time and its author. With the AI off, its analysis entry records the rules-only analysis.
- The last picture is ORD-00047: the AI wrote this letter, which asks J&T Express for VND 418,460.

**AI and people.** The rules set the action, the amount and the recipient; the AI words the letter, or the rules do when its text fails the checks. A person approves and sends it: REVIA sends nothing.

**Since the wireframe.** Case progress was added so that a case is followed until it closes, and the draft became the letter itself.

**API** `GET …/proposals/{proposalId}`, `POST …/proposals/{proposalId}/sent`, `/replies`, `/legs`, `/close`, `/resubmit`, `GET …/audit-events` · **Requirements** RTM-14 to RTM-17, RTM-26 to RTM-29, RTM-64

![Screenshot: the case file of ORD-00047](../images/case-ord-00047.png)

### 2.8 To do

![Wireframe: To do](images/wf-work.svg)
![Screenshot: To do](images/shot-work-en.png)

The user works through the cases that need a person.

- Cases awaiting a decision come first, then those that have a proposal, until they are closed. Within each group, money owed to a customer comes first.
- The tabs are All, Overpayment, Shortfall and Ledger mismatch.
- Each row has the difference type, the cause, the progress and the amount to resolve.
- Three icon buttons open the case, the decision or the proposal. One that does not apply is dimmed and says why.

**AI and people.** The rules set the order of the list. The decision itself is taken in the case file, by a named person.

**Since the wireframe.** A Progress column shows which cases wait for a decision and which for an approval.

**API** `GET …/findings?state=AWAITING_DETERMINATION`, `?state=PROPOSED`, `?state=OPEN`, `GET …/proposals`, `GET /api/reference/root-causes` · **Requirements** RTM-11, RTM-14, RTM-18

### 2.9 Receivables

![Screenshot: Receivables](images/shot-watching-en.png)

![Wireframe: Receivables](images/wf-watching.svg)

The user sees who holds the money not yet received, and how much of it is overdue.

- Three totals: all receivables, those not yet due and those overdue.
- "Who is holding your money" has a row for each holder, with the overdue amount in four age bands.
- Selecting a holder filters the table below.
- The table gives each order's status, amount, expected receipt, payment due date and age.

**AI and people.** No AI acts here, and there is nothing to approve. The checker refuses any proposal to chase money that is not yet due.

**Since the wireframe.** The screen grew from money not yet due to all money not received, with the overdue amounts by holder and age.

**API** `GET …/receivables/holders`, `GET …/findings?state=WATCHING`, `GET …/orders?differenceType=DELAY`, `?differenceType=LOSS` · **Requirements** RTM-35, RTM-44, RTM-C1

### 2.10 Proposals

![Wireframe: Proposals](images/wf-proposals.svg)
![Screenshot: Proposals](images/shot-proposals-en.png)

An approver finds the proposals waiting for them and decides.

- "Waiting for me" puts customer money first. "Open cases" puts the longest open first. "All" filters by state.
- Each row has the task, the amount, and the approvals given out of those required, for example 0/2.
- Approve and Return open a side panel, where the decision is confirmed.

**AI and people.** A named person approves. Where two are needed they must be different people: the API refuses a second approval from the same person.

**Since the wireframe.** Three icon buttons replaced the single review button, so a proposal can be approved or returned from its row. "Open cases" was added, and the order code is now a link.

**API** `GET …/proposals?awaitingMe=true`, `?open=true`, `?state=`, `GET …/findings`, `POST …/proposals/{proposalId}/approvals` · **Requirements** RTM-16, RTM-27, RTM-28, RTM-64

### 2.11 Channel analysis: Measures

![Wireframe: Channel analysis, Measures tab](images/wf-channels-measures.svg)
![Screenshot: Channel analysis, Measures tab](images/shot-channels-measures-en.png)

The user compares sales channels, or payment providers, on what they cost and how well they pay.

- Each row has the shortfall, the overpayment, the match counts, the fee taken, the payout times and the contract fee.
- "Low data" marks a row with too few orders for its rates to be reliable.
- Names, amounts and match counts open the orders behind them.
- Two smaller tables give the age of the unresolved differences, and the unresolved exceptions by kind.

**AI and people.** No AI acts here: the rules compute every rate. There is nothing to approve.

**Since the wireframe.** Two tables were added, so that old and unresolved differences can be seen.

**API** `GET …/measures?groupBy=CHANNEL`, `?groupBy=PROVIDER` · **Requirements** RTM-03 to RTM-07

### 2.12 Channel analysis: Advice

![Wireframe: Channel analysis, Advice tab](images/wf-channels-advice.svg)
![Screenshot: Channel analysis, Advice tab](images/shot-channels-advice-en.png)

The user reads, for each channel, whether to keep it as it is or change it.

- Each card has a verdict: Keep, Change provider, Add a collection method, Discontinue or Not enough data.
- The card states the rule and the reason. "Figures behind it" opens the numbers, each with its source.
- "Reference comparison with VPBank" sets the bank's published fees beside the current ones, for reference only.

**AI and people.** The verdicts come from the rules alone, and the page says so. No button applies for a service: the choice stays with the merchant.

**API** `GET …/recommendation` · **Requirements** RTM-19 to RTM-25, RTM-37

### 2.13 Channel analysis: Sharing with the bank

![Wireframe: Channel analysis, Sharing with the bank tab](images/wf-channels-sharing.svg)
![Screenshot: Channel analysis, Sharing with the bank tab](images/shot-channels-sharing-en.png)

The owner decides whether the bank may see the business, and for what purpose.

- Each purpose has its status, what the bank may see, and who last changed it.
- "Agree to share" opens the consent text. "Withdraw" takes the consent back at any time.
- For the financing pre-check, REVIA only records the agreement, and the bank sees no data.

**AI and people.** No AI acts here. Only the business owner can agree or withdraw, and the bank sees nothing before that.

**Since the wireframe.** Each purpose is now a block of text, because what the bank may see needs more room than a table cell.

**API** `GET …/consents`, `POST …/consents` · **Requirements** RTM-30

### 2.14 Businesses and Business summary (bank staff)

![Screenshot: Business summary](images/shot-bank-en.png)

![Wireframe: Business summary (bank staff)](images/wf-bank.svg)
![Screenshot: Businesses (list)](images/shot-businesses-en.png)

Bank staff read a summary of each business that agreed to share.

- "Businesses" lists only the businesses that agreed.
- The summary has four totals, a verdict for each channel and the orders by status.
- It has no single order, no buyer detail and no advice about the business as a whole.
- Once the owner withdraws, the summary no longer opens.

**AI and people.** The verdicts are the rules'. Bank staff can only read: they decide and approve nothing for a business.

**Since the wireframe.** The cards "Overdue receivables" and "Overpayments to refund" are now "Shortfall" and "Excess received", the names the merchant's own Overview uses.

**API** `GET /api/merchants`, `GET /api/bank/merchants/{merchantId}/summary` · **Requirements** RTM-30

### 2.15 Settings

![Screenshot: Settings, over the Overview](images/shot-settings-en.png)

The user sets how REVIA looks, in a dialog over the current screen.

- Colour mode: Light, Dark or System.
- Text size: Small, Default, Large or Extra large, with a preview.
- Interface language: Vietnamese or English.
- A change applies at once and is kept in the browser. There is no Save button.

**AI and people.** No AI acts here, and nothing needs approval.

**API** none · **Requirements** none

### 2.16 Period revenue

![Screenshot: Period revenue](images/shot-period-revenue-en.png)

![Screenshot: Period revenue, the orders behind an amount](images/shot-period-revenue-orders-en.png)

The accountant or the owner rebuilds the period's revenue from the money received.

- Each channel has a column, from "Sales money received" down to "Sales revenue for the period".
- The lines between add back the deductions, take out what is not part of the selling price, and adjust for returns and open amounts.
- An amount opens the orders it is made of. In the second picture, 23 orders add up to VND 4,345,000.
- "Credits other than sales" sets apart owner top-ups, bank interest and money of unknown origin.

**AI and people.** No AI acts here. The accountant reviews the table before filing; it does not replace the tax return.

**API** `GET …/period-revenue` · **Requirements** RTM-63

![Screenshot: Period revenue, the credits other than sales](images/shot-period-revenue-credits-en.png)

### 2.17 Credits not tied to an order

![Screenshot: Credits not tied to an order](images/shot-credits-en.png)

The accountant finds the order behind a bank credit that names none.

- Each credit has its date, its statement line, its amount and the orders that may fit.
- A suggestion shows how far its amount and date are from the credit.
- Icons confirm a suggestion, reject it, or mark that no order fits. Confirming an order, or marking that none fits, can be undone.
- "Booked, no bank credit" lists orders the books call paid with no credit on the statement.

**AI and people.** The rules rank the suggestions, and a named person decides. The decision is kept as a record and changes no figure.

**API** `GET …/unmatched-credits`, `POST` and `DELETE …/unmatched-credits/{statementLineId}/decision`, `GET …/books-without-credit` · **Requirements** RTM-10, RTM-19, RTM-39 (pain PP03 of the BRD)

## Part 3. The journey through the four situations

Each situation of the case, and its edge case, is walked on one invented order of the same shape. The amounts differ from the organisers' order; the path through the screens is the same. The AI is off here; sections 2.6 and 2.7 show it at work on the organisers' ORD-02095 and ORD-00047.

| Situation | Order shown here | Organisers' order | Signed in as |
|---|---|---|---|
| 1. Money at risk: a carrier collected cash on delivery and never remitted it | ORD-0043 | ORD-00047 | Accountant |
| 2. The customer's money: one payment captured twice, both paid out | ORD-0008 | ORD-00373 | Business owner, then second approver |
| 3. No loss, nothing to chase: still inside the contract payment term | ORD-0028 | ORD-02186 | Business owner |
| 4. Books wrong, money right: the books kept an old fee | ORD-0009 | ORD-02095 | Business owner, then second approver |
| Edge case: two records name different orders for one payment | ORD-0036 and ORD-0037 | ORD-01482 and ORD-01483 | Business owner, then accountant |

### Journey 1. Money at risk: ORD-0043

The carrier collected VND 400,000 and never paid it on. Less its fee of VND 17,000, the merchant is owed VND 383,000. One approver is enough: the amount is below VND 1,000,000 and the books do not change.

1. To do: the accountant finds the order, a shortfall with the cause "COD collected but not remitted". ![Journey 1, step 1](images/journey-1-overview.png)
2. Summary: no payment has arrived, and the payment due date has passed. ![Journey 1, step 2](images/journey-1-summary.png)
3. Proposal: the letter that claims the money from J&T Express, ready to approve. ![Journey 1, step 3](images/journey-1-proposal.png)
4. Approved: the letter can now be copied, printed or saved as PDF, and the case file exported. ![Journey 1, step 4](images/journey-1-approved.png)
5. Exported: the panel says that nothing was sent, and offers the file. ![Journey 1, step 5](images/journey-1-exported.png)
6. The letter to the carrier, with the references, the calculation, the amount and the expected receipt date. ![Journey 1, step 6](images/journey-1-letter.png)
7. Sent: the accountant sent the letter and confirms it. The case now waits for the carrier's reply or the bank credit. ![Journey 1, step 7](images/journey-1-sent.png)

### Journey 2. The customer's money: ORD-0008

The customer was charged twice, and both payments were paid out. The merchant holds VND 297,360 that is not its own, and with the fee the refund is VND 300,000. The books change, so two people approve.

1. Summary: the order is an overpayment, and the money is to be returned to the customer. ![Journey 2, step 1](images/journey-2-summary.png)
2. Proposal: the case progress, the four steps of the reversal and the letter. ![Journey 2, step 2](images/journey-2-proposal.png)
3. The owner approves, and reads that a second approver is required. ![Journey 2, step 3](images/journey-2-first-approval.png)
4. The second approver signs in and finds the proposal under "Waiting for me", with one approval of two. ![Journey 2, step 4](images/journey-2-second-approver.png)
5. The second approver approves: 2 of 2, and the case file can be exported. ![Journey 2, step 5](images/journey-2-approved.png)

### Journey 3. No loss, nothing to chase: ORD-0028

VND 158,592 is still inside its contract payment term. REVIA shows it as waiting and offers nothing to do.

1. Overview: "Expected receipts" lists the order under its day, with its payment due date. ![Journey 3, step 1](images/journey-3-overview.png)
2. Receivables: the order is "Not yet due" and has no button. ![Journey 3, step 2](images/journey-3-watching.png)
3. Case file: "No action required", with the date to look again. ![Journey 3, step 3](images/journey-3-case.png)

### Journey 4. Books wrong, money right: ORD-0009

The provider took the right fee, VND 6,000, but the books carry VND 4,400 from an old rate. The money is right, so REVIA corrects the books by VND 1,600 and claims nothing. Two people approve.

1. Summary: a ledger mismatch, with the money received in full and no difference. ![Journey 4, step 1](images/journey-4-summary.png)
2. Proposal: the correction of the books, as work inside the business. ![Journey 4, step 2](images/journey-4-proposal.png)
3. Proposals: after the second approver, the correction is listed as approved, 2 of 2. ![Journey 4, step 3](images/journey-4-approved.png)

### Edge case: ORD-0036 and ORD-0037

The payment gateway and the sales system name different orders for one payment of VND 150,000. The evidence conflicts, so a person decides before anything can be approved.

1. Summary: the two orders stand side by side, and the panel asks which record to follow. ![Edge case, step 1](images/journey-edge-pair.png)
2. The owner follows the payment gateway, and the rules' plan appears, ready to approve. ![Edge case, step 2](images/journey-edge-decided.png)
3. The owner and the accountant approve, and the case file is exported. The proposal corrects the link and the books, and contacts nobody. ![Edge case, step 3](images/journey-edge-exported.png)

## Retaking the screenshots

The command and what it needs are in the [README of this folder](README.md#retaking-the-screenshots).
