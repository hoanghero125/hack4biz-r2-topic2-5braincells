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
    task: 'Task',
    amount: 'Amount',
    approvals: 'Approvals',
    state: 'Status',
    created: 'Created',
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
    decided: 'the proposal no longer awaits approval',
    mine: 'you approved it; a different person gives the second approval',
    role: 'your role does not approve proposals',
    noWrites: 'sample data: actions are not stored',
  },
  emptyMine: 'No proposal is waiting for your approval.',
  seeAll: 'See all proposals',
  emptyAll: 'There is no proposal.',
  error: 'The list of proposals could not be loaded.',
  panel: {
    title: 'Proposal of order {orderId}',
    close: 'Close the proposal panel',
    openCase: 'Open the case file of order',
  },
}
