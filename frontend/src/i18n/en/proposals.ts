import type { proposals as vi } from '../vi/proposals'

export const proposals: typeof vi = {
  title: 'Proposals and approvals',
  viewsLabel: 'Choose a list of proposals',
  mine: 'Waiting for me',
  all: 'All',
  stateFilter: 'Filter by state',
  anyState: 'Any state',
  tableLabel: 'Proposals',
  columns: {
    orderId: 'Order',
    task: 'Description',
    amount: 'Amount',
    approvals: 'Approvals',
    state: 'Status',
    created: 'Date created',
    action: 'Action',
  },
  approvalsOf: '{given}/{required}',
  view: 'Review and approve',
  viewFor: 'Review and approve the proposal of order {orderId}',
  rowActions: {
    openCase: 'Open case',
    approve: 'Approve',
    reject: 'Reject',
    for: '{action} the proposal of order {orderId}',
  },
  unavailable: {
    decided: 'the proposal has been processed',
    mine: 'you have approved; a second approver is required',
    role: 'your role cannot approve proposals',
    noWrites: 'sample data mode does not store actions',
  },
  emptyMine: 'No proposal is waiting for your approval.',
  seeAll: 'See all proposals',
  emptyAll: 'There are no proposals.',
  error: 'The list of proposals could not be loaded.',
  panel: {
    title: 'Proposal of order {orderId}',
    close: 'Close the proposal panel',
    openCase: 'Open the order case file',
  },
}
