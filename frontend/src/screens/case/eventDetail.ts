import type { Agreement, AuditEvent, DeterminationAnswer } from '../../api/types'
import { moneyText } from '../../components/Money'
import { interpolate, type Dictionary } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { answerText } from '../shared/pair'
import type { CaseData } from './caseData'

const words = (value: unknown): string | null => (typeof value === 'string' && value.trim() !== '' ? value.trim() : null)
const count = (value: unknown): number | null => (typeof value === 'number' ? value : null)

/**
 * What a step was, from the payload the audit trail stored with it: the approval's place and amount, the part of a
 * reversal, the note a person gave, the records a proposal stands on. Null when the payload says nothing for a reader.
 * `before` are the events up to and including this one.
 */
export function eventDetail(t: Dictionary, event: AuditEvent, before: AuditEvent[], data: CaseData): string | null {
  const l = t.caseFile.lifecycle
  const p = event.payload
  const note = words(p.note)
  const vnd = count(p.action_amount_vnd)
  const amount = vnd === null ? null : moneyText(vnd)
  const runs = t.caseFile.investigation.runs
  // A case can hold more than one AI run: its events say which one they are about.
  const position = count(p.position)
  const run = position === null ? null : `${runs.columns.run} ${position}`

  function parts(): (string | null)[] {
    switch (event.eventType) {
      case 'INVESTIGATION_COMPLETED': {
        const model = words(p.model_served)
        return [model && `${t.caseFile.investigation.model} ${model}`]
      }
      case 'CHECK_REPORTED': {
        const outcome = p.disposition === 'REJECT' ? 'failed' : p.disposition === 'FAILED' ? 'noAnswer' : 'passed'
        return [run, words(p.disposition) && runs.outcomes[outcome]]
      }
      case 'AGREEMENT_COMPUTED':
        return [run, words(pick(runs.agreements, words(p.agreement) as Agreement, ''))]
      case 'DETERMINATION_RECORDED': {
        const answer = words(p.answer)
        const known = answer !== null && Object.hasOwn(t.caseFile.determination.answers, answer)
        // An answer recorded before its note was put in the trail: the note is with the answer that stands.
        const standing = data.order.determination
        return [known ? answerText(t, answer as DeterminationAnswer, data.finding?.linkConflict) : null, note ?? (standing?.answer === answer ? standing.note : null)]
      }
      case 'PROPOSAL_CREATED': {
        const snapshot = p.finding_snapshot as { evidence?: { record_id: string }[] } | undefined
        return [amount, words(snapshot?.evidence?.map((record) => record.record_id).join(', '))]
      }
      case 'APPROVAL_GRANTED': {
        const needed = count(p.approvals_required)
        const given = before.filter((e) => e.eventType === event.eventType && e.subjectId === event.subjectId).length
        return [needed === null ? null : interpolate(t.caseFile.history.approvals, { given, needed }), amount]
      }
      case 'LEG_RECORDED': {
        const leg = pick(l.legs, words(p.leg) ?? '', '')
        const status = pick(l.legStatus, words(p.status) ?? '', '')
        return [leg && status ? `${leg}: ${status}` : null, note]
      }
      case 'PARTNER_REPLY_RECORDED':
        return [words(pick(l.outcomes, words(p.outcome) ?? '', '')), note]
      case 'PROPOSAL_CLOSED': {
        const how = pick(l.closeBasis, words(p.basis) ?? '', '')
        return [words(interpolate(how, { credit: words(p.statement_line_id) ?? t.common.emptyValue, reason: words(p.reason) ?? t.common.emptyValue }))]
      }
      case 'APPROVAL_REJECTED':
      case 'PROPOSAL_SENT':
      case 'PROPOSAL_RESUBMITTED':
        return [note]
      default:
        return []
    }
  }
  return words(parts().filter(Boolean).join(' · '))
}
