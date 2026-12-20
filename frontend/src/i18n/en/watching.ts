import type { watching as vi } from '../vi/watching'

export const watching: typeof vi = {
  title: 'Receivables not yet due',
  note: 'These receivables are not yet due under the contract, so no action is needed.',
  tableLabel: 'Receivables not yet due',
  columns: {
    orderId: 'Order',
    channel: 'Channel',
    provider: 'Provider',
    stillDue: 'Amount receivable',
    expected: 'Expected receipt',
    grace: 'Payment due',
    recheck: 'Review date',
  },
  noDate: 'No date yet',
  empty: 'No receivables within their payment term.',
  error: 'Could not load the receivables not yet due.',
}
