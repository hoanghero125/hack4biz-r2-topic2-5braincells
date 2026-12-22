import type { Investigation, RuleOutcome } from '../../api/types'

/** Every check of an analysis with how it came out, and how many passed of those that apply: one that did not apply is neither passed nor failed. */
export function checkOutcomes(inv: Investigation) {
  const checks = inv.checkReport.map((check) => {
    const result: RuleOutcome = check.outcome ?? (check.passed ? 'PASSED' : 'FIRED')
    return { ...check, result }
  })
  const passed = checks.filter((check) => check.result === 'PASSED').length
  const notApplicable = checks.filter((check) => check.result === 'NOT_APPLICABLE').length
  return { checks, passed, notApplicable, applicable: checks.length - notApplicable }
}
