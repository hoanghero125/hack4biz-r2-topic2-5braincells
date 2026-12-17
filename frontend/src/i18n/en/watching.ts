import type { watching as vi } from '../vi/watching'

export const watching: typeof vi = {
  title: 'On the way',
  note: 'The money of these orders is still inside its contract window: it is not lost and needs no chasing.',
  tableLabel: 'Orders waiting for their money',
  columns: {
    orderId: 'Order',
    channel: 'Channel',
    provider: 'Payment provider',
    stillDue: 'Still due',
    expected: 'Expected',
    grace: 'Deadline',
    recheck: 'Look again on',
  },
  noDate: 'No date yet',
  empty: 'No order is waiting for its money.',
  error: 'The orders on the way could not be loaded.',
}
