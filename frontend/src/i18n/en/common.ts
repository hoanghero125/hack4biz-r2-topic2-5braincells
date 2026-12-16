import type { common as vi } from '../vi/common'

export const common: typeof vi = {
  appName: 'Tiền Về',
  retry: 'Try again',
  emptyValue: '–',
  language: {
    label: 'Language',
    vi: 'Tiếng Việt',
    en: 'English',
    switchToVi: 'Chuyển sang tiếng Việt',
    switchToEn: 'Switch to English',
  },
  currencyUnit: 'VND',
  unknownRole: 'Other role',
  roles: {
    MERCHANT_OWNER: 'Business owner',
    MERCHANT_ACCOUNTANT: 'Accountant',
    SECOND_APPROVER: 'Second approver',
    BANK_STAFF: 'Bank staff',
  },
  errors: {
    NOT_SIGNED_IN: 'You are not signed in. Choose a user to continue.',
    FORBIDDEN_MERCHANT: 'You do not have access to this business.',
    CONSENT_REQUIRED: 'The business has not agreed to share this data.',
    ROLE_NOT_ALLOWED: 'Your role does not allow this action. Please ask the business owner.',
    NOT_FOUND: 'The requested data was not found.',
    METHOD_NOT_ALLOWED: 'This action is not supported.',
    INVALID_STATE: 'This action no longer fits the current state.',
    SECOND_APPROVER_MUST_DIFFER: 'The second approver must be a different person from the first.',
    ALREADY_DECIDED: 'This proposal has already been decided.',
    STALE_FINDING: 'The result has changed. Please reload.',
    DETERMINATION_REQUIRED: 'A determination must be recorded before continuing.',
    VALIDATION_ERROR: 'The request is not valid. Please check your selections.',
    INTERNAL: 'Something went wrong on our side. Please try again later.',
    NOT_AVAILABLE_YET: 'This part is not available in this version yet. The other parts work as usual.',
  },
}
