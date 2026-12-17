import type { bank as vi } from '../vi/bank'

export const bank: typeof vi = {
  title: 'Businesses',
  listLabel: 'List of businesses',
  summaryNote: 'A summary opens only for a business that has agreed to share.',
  empty: 'There are no businesses to show yet.',
  notShared: 'Has not agreed to share',
  summary: {
    title: 'Business summary',
    back: 'List of businesses',
    context: 'Data up to {date}',
    consent: 'The business agreed to share on {date}. The summary holds only the totals and the verdict for each channel.',
    cards: {
      earned: 'Due to the business under contract, for the orders assessed',
      received: 'Money the business recorded for these orders',
      owed: 'Money the business has not received under the contract',
      held: 'Customer money the business holds and must return',
      heldNone: 'The business holds no customer money',
    },
    cardTitles: { owed: 'Owed to the business' },
    needsActionNote: 'the amounts are under Owed to the business and Held for customers',
    verdicts: 'Verdict for each channel',
    noAdvice: 'There are no channel verdicts for this business yet.',
    error: 'The summary could not be loaded.',
  },
}
