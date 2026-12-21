import type { watching as vi } from '../vi/watching'

export const watching: typeof vi = {
  title: 'Receivables',
  note: 'Not yet due: within the contract payment term, no action needed. Overdue: past the payment term and not received in full (the Shortfall orders).',
  tableLabel: 'Receivables',
  summary: {
    total: 'Total receivable',
    inTerm: 'Receivable, not yet due',
    overdue: 'Receivable, overdue',
    count: '{n} orders',
    countOne: '{n} order',
  },
  status: {
    inTerm: 'Not yet due',
    overdue: 'Overdue',
  },
  columns: {
    orderId: 'Order',
    status: 'Status',
    channel: 'Channel',
    provider: 'Provider',
    stillDue: 'Amount receivable',
    expected: 'Expected receipt',
    grace: 'Payment due',
    recheck: 'Review date',
  },
  noDate: 'No date yet',
  empty: 'No receivables.',
  error: 'Could not load the receivables.',
}
