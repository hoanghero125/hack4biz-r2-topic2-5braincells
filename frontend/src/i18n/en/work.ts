import type { work as vi } from '../vi/work'

export const work: typeof vi = {
  title: 'To do',
  tabsLabel: 'Filter by difference type',
  count: '{n} items',
  countOne: '{n} item',
  pagerLabel: 'Move between pages of the work list',
  empty: 'No items require action.',
  error: 'The work list could not be loaded.',
  open: {
    title: 'Business-level records',
    count: '{n} records',
    countOne: '{n} record',
    note: 'These records are not linked to a specific order, so they create no action items.',
    explained: 'Cause identified',
    error: 'The business-level records could not be loaded.',
  },
}
