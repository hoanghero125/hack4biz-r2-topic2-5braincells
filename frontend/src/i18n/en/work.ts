import type { work as vi } from '../vi/work'

export const work: typeof vi = {
  title: 'To do',
  tabsLabel: 'Filter the work by kind',
  count: '{n} items',
  countOne: '{n} item',
  pagerLabel: 'Move between pages of the work list',
  empty: 'There is nothing to do.',
  error: 'The work list could not be loaded.',
  open: {
    title: 'Records of the whole business',
    count: '{n} records',
    countOne: '{n} record',
    note: 'These records belong to no single order, so there is nothing to do here.',
    explained: 'Explained',
    error: 'The records of the whole business could not be loaded.',
  },
}
