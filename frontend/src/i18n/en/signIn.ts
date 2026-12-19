import type { signIn as vi } from '../vi/signIn'

export const signIn: typeof vi = {
  title: 'Sign in',
  tagline: 'Multi-channel revenue reconciliation: find shortfalls, their causes and the action to take.',
  points: [
    'Matches every order against the contract, the payment gateway and the bank statement.',
    'Finds each shortfall and overpayment, and its cause.',
    'Proposes the action to take and keeps every decision with its approver.',
  ],
  subtitle: 'Choose a demo user to see REVIA from each role.',
  demoNotice: 'This is a simulated sign-in: no password, only to show the roles.',
  usersLabel: 'Demo users',
  signInAs: 'Sign in: {role}, {business}',
  signInAsBank: 'Sign in: {role}',
  signInAsNamed: 'Sign in: {role}, {business}, {name}',
  signInAsBankNamed: 'Sign in: {role}, {name}',
  signingIn: 'Signing in…',
  noUsers: 'There are no demo users yet.',
  loadingUsers: 'Loading demo users…',
  searchLabel: 'Find an account',
  searchPlaceholder: 'Business, account name or role',
  business: 'Business {id}',
  bankGroup: 'Bank staff',
  noMatch: 'No account matches "{query}".',
  matches: '{n} accounts',
  matchesOne: '{n} account',
  noMerchant: 'This user has no business assigned.',
}
