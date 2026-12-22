## What changes

Today a small merchant finds out what happened to its money by comparing bank alerts, payout lists and an Excel file. With REVIA the rules compare every record, the AI investigates what does not fit, and people decide what to do about it. The first table says who does what in the To-Be flow; the second says what each activity gains.

| Step of the To-Be flow | Rules (code) | AI | People |
|---|---|---|---|
| Prepare the data | Load the records without personal fields, one merchant at a time | Not used | The accountant provides the data |
| Reconcile | Compute each order's net amount and payout date; match orders, payouts, bank credits and books both ways | Not used | Confirm the order of a credit that has no reference (this step is not drawn) |
| Wait | Keep money that is still inside its payout window apart, and show the day to look again | Not used | Do nothing, and chase nobody |
| Investigate an exception | Name the cause and the amount at stake; a checker refuses unsafe answers | **Reads the records without knowing the rules' answer, weighs the possible causes and explains the case** | Settle conflicting evidence |
| Propose and approve | Set the action, the amount, the owner and the number of approvals; customer money first | **Drafts the letter to the partner (carrier, provider or marketplace) or the customer, in the same answer as the investigation** | **One named approver, or two different ones above VND 1,000,000 or for any change to the books** |
| Follow to the end | Track the open days; close a claim when its bank credit arrives | Not used | Act outside REVIA, mark the case sent, record the reply, close it with a reason |
| Review the channels | Give each channel a verdict, with the closest VPBank service beside it | Not used | The owner chooses, and agrees or refuses to share data with the bank |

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

<div class="slot" style="height: 194mm"></div>

<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 14mm">
<div>

These are the steps the work requires. Done by hand, several are skipped or fail: fees are accepted as deducted, money that is only on its way is taken for lost, and refunds wait for a complaint.

</div>
<div>

The proposal, the evidence and the approval live in messages and spreadsheets. The next three pages enlarge the drawing.

</div>
</div>

</div>

<div class="sheet">

## As-Is, part 1: record the sale

<div class="slot" style="height: 117mm"></div>

<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 14mm">
<div>

**Who acts.** The sales staff or the cashier records each order and checks its money in one of five ways: cash counted, bank credit, waybill, transaction ID or marketplace status.

</div>
<div>

**What goes wrong.** A personal transfer carries no order number. Money collected by a carrier, a provider or a marketplace reaches the shop later, as one net sum for many orders.

</div>
</div>

</div>

<div class="sheet">

## As-Is, part 2: reconcile and propose

<div class="slot" style="height: 143mm"></div>

<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 14mm">
<div>

**Who acts.** On the reconciliation date the accountant compiles orders and statements in Excel and compares them with the contracts and the books. The accountant looks at customers' money first, asks the partner about the rest, and proposes a refund, a book entry or a claim.

</div>
<div>

**What goes wrong.** Fees change from contract to contract, and the amount deducted is accepted as it comes. The drawing leaves out one return: money still missing when the grace period ends becomes an exception.

</div>
</div>

</div>

<div class="sheet">

## As-Is, part 3: approve and close the period

<div class="slot" style="height: 165mm"></div>

<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 14mm">
<div>

**Who acts.** The shop owner approves or rejects the proposal. The accountant applies an approved one, verifies the outcome and reports the results, and the owner confirms the report.

</div>
<div>

**What goes wrong.** The approval is only a message, which cannot be checked later as a record can, and a case can be closed before the money is back. The drawing leaves out one return: a rejected proposal goes back to the accountant, who reworks it and submits it again.

</div>
</div>

</div>

<div class="sheet">

## To-Be: the same work with REVIA

<div class="slot" style="height: 180mm"></div>

<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 14mm">
<div>

<span style="display: inline-block; font: 600 .72rem Arial, sans-serif; border: .09rem solid #111; border-radius: 1rem; padding: .05rem .5rem;">Rules</span> The rule engine (code) computes this step. It also answers two questions drawn without the mark: "Reconciliation status?" and "Over VND 1 million or any ledger change?".

<span style="display: inline-block; font: 600 .72rem Arial, sans-serif; border: .09rem solid #111; border-radius: 1rem; padding: .05rem .5rem; background: #111; color: #fff;">AI</span> The agent works here. Before anyone opens the case, one answer gives both the cause, found without seeing the rules' answer, and the draft of the letter. If that answer does not pass, the agent is asked once more.

</div>
<div>

**No mark, in the REVIA lane:** the application (code) checks, records or shows. No AI.

**The lanes above and below REVIA:** a person acts, the approvals included. REVIA never pays, refunds, books or sends anything.

The next five pages enlarge the drawing and say where the product differs from it.

</div>
</div>

</div>

<div class="sheet">

## To-Be, part 1: record and reconcile

<div class="slot" style="height: 192mm"></div>

<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 14mm">
<div>

**Who acts.** The sales staff record the order and its payment, and the accountant provides the records. The rules compute each order's net amount and payout date, then match orders, payouts, bank credits and books both ways. No AI works here.

</div>
<div>

**What the drawing leaves out.** When a bank credit has no order reference, the rules suggest up to five orders and a person confirms the right one. In the MVP the data package is loaded once and a person starts the run; no schedule does.

</div>
</div>

</div>

<div class="sheet">

## To-Be, part 2: wait, or investigate the exception

<div class="slot" style="height: 176mm"></div>

<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 14mm">
<div>

**Who acts.** The rules set the cause and the amount of each exception, then put customers' money first in the list. The AI investigates without seeing the rules' answer, and a checker (code) accepts or refuses what it wrote. For a pending order REVIA shows the date to look again, and no claim is filed.

</div>
<div>

**What the drawing simplifies.** The accountant may check any case. A decision is required only where the rules find the evidence conflicting or unclear; every other proposal goes straight to the approvers. "Request more evidence" is the accountant's choice to defer: REVIA asks nobody, and the case stays on the To do list until a person decides.

</div>
</div>

</div>

<div class="sheet">

## To-Be, part 3: propose and approve

<div class="slot" style="height: 176mm"></div>

<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 14mm">
<div>

**Who acts.** The rules set the action, the amount, the owner and the number of approvals. The letter uses the draft the AI wrote with its investigation if the checker accepted it, otherwise the rules' text. The approvers are the owner, the accountant and the designated second approver. Up to VND 1,000,000 one of them is enough, and it may be the accountant who prepared the case. Above that, or for any change to the books, two different people approve.

</div>
<div>

**What the drawing simplifies.** "No" after "All approvals obtained?" means that an approver returned the proposal with a reason. A proposal with one of its two approvals waits for the second. The owner or the accountant resubmits a returned proposal: the rules build it again, the AI is not asked again, and no approval carries over.

</div>
</div>

</div>

<div class="sheet">

## To-Be, part 4: carry out, follow and close

<div class="slot" style="height: 184mm"></div>

<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 14mm">
<div>

**Who acts.** A person carries out the approved action outside REVIA, marks the case as sent and records the reply. REVIA counts the days open. The rules close a claim when newly loaded bank data shows one credit of the exact amount from that partner. In the MVP this needs a newer data package; on the submitted data an approver closes a claim with a reason.

</div>
<div>

**What the drawing simplifies.** Every other case is closed by an approver: with a written reason or, for a refund, a cancellation or a chargeback, once its four steps (refund, fees, books, chargeback) are done or do not apply. A case that is not closed stays open, with no new entry for the next period.

</div>
</div>

</div>

<div class="sheet">

## To-Be, part 5: report and review the channels

<div class="slot" style="height: 128mm"></div>

<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 14mm">
<div>

**Who acts.** The rules report receipts, fees and exposure by channel and give each channel a verdict, with the closest VPBank service beside it. The shop owner reviews them and chooses. No AI works here. The two lines that enter at the top left come from "Reconciliation status?": pending and matched orders go straight to the report. The line at the top right belongs to part 2.

</div>
<div>

**What the drawing simplifies.** "New use of data requested?" is about one use: showing this merchant's results to the bank. When it is asked for, only the owner agrees or refuses, and can withdraw later. Bank staff see the merchant's summary only after this consent. In the MVP the verdicts are computed once, and nothing re-checks a pending order when its date comes.

</div>
</div>

</div>
