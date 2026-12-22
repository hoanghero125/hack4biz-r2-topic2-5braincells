import type { LinkConflict, RecordedDetermination } from '../../api/types'
import { formatDateTime } from '../../format'
import { interpolate, useT } from '../../i18n'
import { keepWordsWhole } from '../shared/keepWordsWhole'
import { answerText } from '../shared/pair'

/** The answer a person recorded where the rules asked for one: what they chose, who, when, and why. */
export function RecordedDecision({ decision, conflict }: { decision: RecordedDetermination; conflict: LinkConflict | null | undefined }) {
  const { t } = useT()
  const d = t.caseFile.determination
  return (
    <div className="rounded-control bg-band px-3 py-2 text-[0.8125rem] leading-5">
      <p className="m-0 text-xs text-muted">{d.recorded}</p>
      <p className="m-0 font-semibold">{keepWordsWhole(answerText(t, decision.answer, conflict))}</p>
      <p className="m-0">
        <span className="font-medium">{decision.displayName}</span>
        {' · '}
        {t.common.roles[decision.role]}
        <span className="tnum block">{formatDateTime(decision.recordedAt)}</span>
      </p>
      <p className="m-0 break-words text-muted">{interpolate(d.recordedNote, { note: decision.note })}</p>
    </div>
  )
}
