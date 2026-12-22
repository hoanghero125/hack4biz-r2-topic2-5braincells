## What changes

Today a small merchant finds out what happened to its money by comparing bank alerts, payout lists and an Excel file. With REVIA the rules compare every record, the AI investigates what does not fit, and people decide what to do about it. The first table says who does what in the To-Be flow; the second says what each activity gains.

| Step of the To-Be flow | Rules (code) | AI | People |
|---|---|---|---|
| Prepare the data | Load the records without personal fields, one merchant at a time | Not used | The accountant provides the data |
| Reconcile | Compute each order's net amount and payout date; match orders, payouts, bank credits and books both ways | Not used | Confirm the order of a credit that has no reference |
| Wait | Keep money that is still inside its payout window apart, with the day to look again | Not used | Do nothing, and chase nobody |
| Investigate an exception | Name the cause and the amount at stake; a checker refuses unsafe answers | **Reads the records without knowing the rules' answer, weighs the possible causes and explains the case** | Settle conflicting evidence |
| Propose and approve | Set the action, the amount, the owner and the number of approvals; customer money first | **Drafts the letter to the carrier, provider or marketplace** | **One named approver, or two different ones above VND 1,000,000 or for any change to the books** |
| Follow to the end | Track the open days; close a claim when its bank credit arrives | Not used | Send the letter outside REVIA, record the reply, close with a reason |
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

<div class="slot" style="height: 218mm"></div>

Every difference is found by a person reading two lists. Money that is only on its way looks the same as money that is lost, and the proposal, the evidence and the approval live in messages and spreadsheets.

</div>

<div class="sheet">

## To-Be: the same work with REVIA

<div class="slot" style="height: 215mm"></div>

**Rules** marks a step computed by code. **AI** marks the two steps where the agent works: investigating an exception, apart from the rules, and drafting the letter. Every step in the lanes above and below REVIA is a person's, the approvals included. REVIA never pays, refunds, books or sends anything.

</div>
