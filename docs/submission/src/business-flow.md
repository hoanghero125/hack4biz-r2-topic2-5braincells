## What changes

Today a small merchant finds out what happened to its money by comparing bank alerts, payout lists and an Excel file. With REVIA the rules compare every record, the AI investigates what does not fit, and people decide what to do about it. The first table says who does what in the To-Be flow; the second says what each activity gains.

| Step of the To-Be flow | Rules (code) | AI | People |
|---|---|---|---|
| Prepare the data | Load the records without personal fields, each merchant's kept apart | Not used | The accountant provides the data |
| Reconcile | Compute each order's net amount and payout date; match orders, payouts, bank credits and books both ways | Not used | Confirm the order of a credit that has no reference (this step is not drawn) |
| Wait | Keep money that is still inside its payout window apart, set the day to look again, and check it against new records after the grace period | Not used | Do nothing, and chase nobody |
| Investigate an exception | Name the cause and the amount at stake; a checker refuses unsafe answers | **Reads the records without knowing the rules' answer, weighs the possible causes and explains the case** | Verify the cause, and settle conflicting evidence |
| Propose and approve | Set the action, the amount, the owner and the number of approvals; customer money first | **Drafts the letter to the partner (carrier, provider or marketplace) or the customer, in the same answer as the investigation** | **One named approver, or two different ones above VND 1,000,000 or for any change to the books** |
| Follow to the end | Track the open days; close a claim when its bank credit arrives | Not used | Act outside REVIA, mark the case sent, record the reply, close it with a reason |
| Review the channels | Give each channel a verdict, with the closest VPBank service beside it | Not used | The owner chooses, and decides whether to share data with the bank |

| Activity | As-Is | To-Be | What improves |
|---|---|---|---|
| Match payments | By hand from bank alerts | Both ways by reference; a credit without one gets a short list of orders | No customer who has paid is chased |
| Track payouts | Checked when they arrive | An expected date per order, from the contract and the calendar | Late money is seen the day after its grace period |
| Verify fees | Accepted as deducted | Each fee compared with the contract in force that day | An overcharge is claimed; an old rate in the books is corrected |
| Investigate | Calls to the partner | Cause, amount and explanation before the first call | The right person is asked, with evidence |
| Refund customers | When they complain | Customer money comes first in the list | Paid back once, in full |
| Know the revenue | Rebuilt by hand | Rebuilt from the money received, other credits apart | Revenue traced to orders |

<div class="sheet">

## As-Is: how a merchant reconciles today

<div class="slot"></div>

<div class="columns">
<div>

These are the steps the work requires. Done by hand, several are skipped or fail: fees are accepted as deducted, money that is only on its way is taken for lost, and refunds wait for a complaint. The proposal, the evidence and the approval live in messages and spreadsheets.

</div>
<div>

A solid line is the next step. A dashed line is a message to or from the customer, a partner or the bank. A dotted line shows records written or read. The next four pages enlarge the drawing.

</div>
</div>

</div>

<div class="sheet">

## As-Is, part 1: record the sale

<div class="slot"></div>

<div class="beside">
<div class="slot"></div>
<div>

**Who acts.** The sales staff or the cashier records each order and checks its money in one of five ways: cash counted, bank credit, waybill, transaction ID or marketplace status. The order's payment status is then updated. The dotted line takes the sales and payment records to part 2.

**What goes wrong.** A personal transfer carries no order number. Money collected by a carrier, a provider or a marketplace reaches the shop later, as one net sum for many orders.

</div>
</div>

</div>

<div class="sheet">

## As-Is, part 2: reconcile and report

<div class="slot"></div>

<div class="columns">
<div>

**Who acts.** On the reconciliation date the accountant compiles orders and statements in Excel, classifies the bank credits, works out each expected payout and checks it against the contracts and the books. A pending item is checked again when the grace period ends, and becomes an exception if the money is still missing. The owner confirms the report.

</div>
<div>

**What goes wrong.** Fees change from contract to contract, and the amount deducted is accepted as it comes. Late money and money that is not yet due look alike, and the revenue of the period is rebuilt by hand.

</div>
</div>

</div>

<div class="sheet">

## As-Is, part 3: propose and approve

<div class="slot"></div>

<div class="columns">
<div>

**Who acts.** The accountant looks at customers' money first, then proposes a refund, a ledger adjustment, or an inquiry or collection request. The shop owner approves the proposal or rejects it with a reason. The accountant revises a rejected proposal and submits it again.

</div>
<div>

**What goes wrong.** An overcharged fee and an old rate in the books look alike. The approval is only a message, which cannot be checked later as a record can.

</div>
</div>

</div>

<div class="sheet">

## As-Is, part 4: carry out, follow and close

<div class="slot"></div>

<div class="columns">
<div>

**Who acts.** The accountant carries out the approved action, follows the replies and verifies the outcome. An open case is looked at again on its follow-up date. The dashed lines at the top go to and from the customer: a payment or verification request, the reply, and the confirmation of a refund.

</div>
<div>

**What goes wrong.** A case can be closed before the money is back. A refund touches four records (the refund, the fees, the books and the chargeback), kept in different systems.

</div>
</div>

</div>

<div class="sheet">

## To-Be: the same work with REVIA

<div class="slot"></div>

<div class="columns">
<div>

<span class="mark">Rules</span> The rule engine (code) computes this step. It also answers three questions drawn without a mark: "Reconciliation status?", "Payment fully received and matched?" and "Over VND 1 million or any ledger change?".

<span class="mark ai">AI</span> The agent works here. One answer gives both the cause, found without seeing the rules' answer, and the draft of the letter. If it does not pass the checker, or does not reach the rules' cause, the agent is asked once more.

</div>
<div>

<span class="mark person"><svg viewBox="0 0 18 14"><circle cx="9" cy="4" r="4"/><path d="M1,14 C1,6.5 17,6.5 17,14 Z"/></svg> Person</span> A named person approves or decides here. The AI can do neither.

**No mark:** in the REVIA lane the application (code) checks, records or shows; in the other lanes a person acts. REVIA never pays, refunds, books or sends anything.

The next six pages enlarge the drawing and say what the MVP does differently.

</div>
</div>

</div>

<div class="sheet">

## To-Be, part 1: record the sale and load the records

<div class="slot"></div>

<div class="beside">
<div class="slot"></div>
<div>

**Who acts.** The sales staff record the order, how it is paid and the reference of the payment. When a reconciliation is due, the accountant provides the records (the dotted line between the two drawings). The application checks the files, leaves out personal data and keeps each merchant's records apart. No AI works here.

**What the MVP does differently.** There is no upload screen. The data package is loaded once and checked against its list of files, and a person starts the run; no schedule does. Access rights are checked again at every request.

</div>
</div>

</div>

<div class="sheet">

## To-Be, part 2: reconcile, and wait when the money is not due

<div class="slot"></div>

<div class="beside">
<div class="slot"></div>
<div class="beside">
<div class="slot"></div>
<div>

**Where the results go.** These two drawings continue the one above. REVIA saves each matched or pending order for the period, and each match found after the grace period. The report of part 6 reads these results.

</div>
</div>
</div>

<div class="columns">
<div>

**Who acts.** The rules compute each order's net amount and payout date, then match orders, payouts, bank credits and books both ways. An exception goes on to part 3. A pending order waits: the rules set the day to look again, and no claim is filed. When the grace period ends it is checked against new records. If the money has arrived the match is recorded; if it has not, the order becomes an exception. No AI works here.

</div>
<div>

**What the MVP does differently.** The data is loaded once, so nothing checks a pending order again when its day comes. REVIA shows the day, and the check needs a newer data package. The results are computed from the data package; no list of them is saved for a period.

**What the drawing leaves out.** When a bank credit has no order reference, the rules suggest up to five orders and a person confirms the right one.

</div>
</div>

</div>

<div class="sheet">

## To-Be, part 3: investigate the exception

<div class="slot"></div>

<div class="columns">
<div>

**Who acts.** The rules set the cause and the amount of each exception, then put customers' money first in the list. The AI investigates without seeing the rules' answer, and a checker (code) accepts or refuses what it wrote. The accountant verifies the cause. If the evidence is not enough, the case waits for it until the period cut-off. It is then carried over, and opens again when the evidence arrives.

</div>
<div>

**What the MVP does differently.** The drawing puts customers' money first before the cause is known. The rules find the cause first, because the cause shows whose money it is. REVIA requests no evidence, sets no deadline for it and escalates nothing, and it has no period cut-off. A decision is required only where the rules find the evidence conflicting or unclear; every other proposal goes straight to the approvers. The owner or the accountant can defer that decision, and the case stays on the To do list until one of them decides.

</div>
</div>

</div>

<div class="sheet">

## To-Be, part 4: propose and approve

<div class="slot"></div>

<div class="columns">
<div>

**Who acts.** The rules set the action, the amount, the owner and the number of approvals. The letter uses the draft the AI wrote with its investigation if the checker accepted it, otherwise the rules' text. The approvers are the owner, the accountant and the designated second approver. Up to VND 1,000,000 one of them is enough; above that, or for any change to the books, two different people approve.

</div>
<div>

**What the drawing simplifies.** "No" after "All approvals obtained?" means that an approver returned the proposal with a reason. A proposal with one of its two approvals waits for the second. The owner or the accountant resubmits a returned proposal: the rules build it again, the AI is not asked again, and no approval carries over.

</div>
</div>

</div>

<div class="sheet">

## To-Be, part 5: carry out, follow and close

<div class="beside">
<div class="slot"></div>
<div>

**Who acts.** A person carries out the approved action outside REVIA, marks the case as sent and records the reply. REVIA counts the days open.

The rules close a claim when new bank data shows one credit of the exact amount from that partner. Every other case is closed by an approver: with a written reason or, for a refund, a cancellation or a chargeback, once its four steps (refund, fees, books, chargeback) are done or do not apply.

A case that cannot be closed is carried into the next period by its status: awaiting evidence (the line from part 3) or awaiting an action result. When that result arrives, the outcome is verified again. REVIA saves every case, open or closed, and the report of part 6 reads them.

**What the MVP does differently.** The bank data is loaded once, so a claim closes on its credit only with a newer data package. On the submitted data an approver closes it with a reason.

No period closes, and no list of cases is saved for one. An open case stays on the list with its days open, and a person records the reply on the same case.

</div>
</div>

</div>

<div class="sheet">

## To-Be, part 6: report and review the channels

<div class="beside">
<div class="slot"></div>
<div>

**Who acts.** At the reporting cut-off, once per period, the rules read the results saved in parts 2 and 5. They report receipts, fees and exposure by channel and give each channel a verdict, with the closest VPBank service beside it. The shop owner reviews them and chooses. No AI works here.

**What the MVP does differently.** No cut-off starts the report. The figures and the verdicts are computed once, from the whole data package, and the owner can open them at any time.

</div>
</div>

<div class="slot"></div>

<div class="columns">
<div>

**Who acts.** "New use of data requested?" is about showing this merchant's results to the bank. Only the owner can agree, and can withdraw later. REVIA records the decision, and bank staff see the merchant's summary only after this consent.

</div>
<div>

**What the MVP does differently.** The bank sends no request: the owner opens the consent page and decides there.

</div>
</div>

</div>
