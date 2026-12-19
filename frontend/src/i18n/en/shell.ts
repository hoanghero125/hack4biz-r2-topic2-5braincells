import type { shell as vi } from '../vi/shell'

export const shell: typeof vi = {
  skipToContent: 'Skip to main content',
  navigationLabel: 'Main navigation',
  openMenu: 'Open navigation menu',
  closeMenu: 'Close navigation menu',
  nav: {
    overview: 'Overview',
    orders: 'Orders',
    work: 'To do',
    watching: 'Not yet due',
    proposals: 'Proposals and approvals',
    channels: 'Channel analysis',
  },
  navGroups: {
    money: 'Money',
    act: 'Act',
    analyse: 'Analysis',
  },
  refreshFailed: {
    message: 'Could not refresh. Showing the data loaded before.',
    retry: 'Try again',
  },
  accountMenu: 'Account',
  signOutAsk: {
    title: 'Sign out of REVIA?',
    confirm: 'Sign out',
    stay: 'Stay',
  },
  topBar: {
    signOut: 'Sign out',
    signOutFailed: 'Could not sign out.',
  },
  aiNote: {
    principle: 'AI only proposes · only a named approver acts',
    off: 'AI assistant is off · figures come from the rules',
    sample: 'Sample data · actions are not stored',
  },
  context: '{tradeName} · Data as of {date}',
  loadingSession: 'Checking your session…',
}
