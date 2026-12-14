import type { shell as vi } from '../vi/shell'

export const shell: typeof vi = {
  skipToContent: 'Skip to main content',
  navigationLabel: 'Main navigation',
  openMenu: 'Open navigation menu',
  closeMenu: 'Close navigation menu',
  nav: {
    dataIntake: 'Data intake',
    forecastAndOrders: 'Forecast and orders',
    matching: 'Matching',
    causeInvestigation: 'Cause investigation',
    proposalsAndApprovals: 'Proposals and approvals',
    channelAnalysis: 'Channel analysis',
  },
  navItems: {
    orders: 'Orders',
  },
  topBar: {
    merchant: 'Business',
    merchantSwitch: 'Choose business',
    signOut: 'Sign out',
    signOutFailed: 'Could not sign out.',
  },
  aiBanner: {
    available: 'The AI assistant is available.',
    unavailable: 'The AI assistant is not available. Figures shown are still computed by the rules, not by AI.',
    sample: 'Showing sample data.',
    dataCutoff: 'Data as of',
  },
  loadingSession: 'Checking your session…',
}
