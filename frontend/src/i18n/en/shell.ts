import type { shell as vi } from '../vi/shell'

export const shell: typeof vi = {
  noAccess: { title: 'No access', home: 'Go to your overview' },
  skipToContent: 'Skip to main content',
  navigationLabel: 'Main navigation',
  openMenu: 'Open navigation menu',
  closeMenu: 'Close navigation menu',
  nav: {
    overview: 'Overview',
    orders: 'Orders',
    work: 'To do',
    watching: 'Receivables',
    credits: 'Untied credits',
    proposals: 'Proposals',
    period: 'Period revenue',
    channels: 'Channel analysis',
  },
  navGroups: {
    money: 'Cash flow',
    act: 'Actions',
    analyse: 'Analysis',
  },
  refreshFailed: {
    message: 'Could not refresh the data. Showing the previously loaded data.',
    retry: 'Try again',
  },
  accountMenu: 'Account',
  signOutAsk: {
    title: 'Sign out of REVIA?',
    confirm: 'Sign out',
    stay: 'Cancel',
  },
  topBar: {
    signOut: 'Sign out',
    signOutFailed: 'Could not sign out.',
  },
  aiNote: {
    off: 'AI assistant is off · figures follow the reconciliation rules',
    sample: 'Sample data · actions are not stored',
  },
  context: '{tradeName} · Data as of {date}',
  loadingSession: 'Checking your session…',
}
