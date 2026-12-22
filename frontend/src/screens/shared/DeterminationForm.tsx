import { useId, useState } from 'react'
import { ApiError } from '../../api/client'
import type { DeterminationAnswer, DeterminationResult, ErrorCode, Finding } from '../../api/types'
import { Button } from '../../components/Button'
import { keepWordsWhole } from './keepWordsWhole'
import { answerText, isPair } from './pair'
import { useT } from '../../i18n'
import { useSession } from '../../session'

const ORDINARY: DeterminationAnswer[] = ['ACCEPT_RULES', 'DEFER']
const PAIR: DeterminationAnswer[] = ['ACCEPT_GATEWAY_LINK', 'ACCEPT_OMS_LINK', 'DEFER']

/**
 * The question a person has to answer before a proposal exists: which conclusion stands, or which of two
 * conflicting links is right. The owner or an accountant answers; everyone else is told who does.
 */
export function DeterminationForm({
  finding,
  merchantId,
  onRecorded,
  onRefused,
  deferred = false,
}: {
  finding: Finding
  merchantId: string
  onRecorded: (result: DeterminationResult) => void | Promise<void>
  /** The finding no longer takes this answer: true when someone else had answered first and the page now shows it. */
  onRefused: () => Promise<boolean>
  /** The decision was put off before: it can be taken now, not put off again. */
  deferred?: boolean
}) {
  const { t } = useT()
  const { client, user, meta } = useSession()
  const d = t.caseFile.determination
  const groupId = useId()
  const noteId = useId()
  const [answer, setAnswer] = useState<DeterminationAnswer | null>(null)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ErrorCode | null>(null)

  // Following the AI is never offered: the API refuses that answer whoever sends it.
  const answers = (isPair(finding) ? PAIR : ORDINARY).filter((a) => !(deferred && a === 'DEFER'))
  const mayRecord = user?.role === 'MERCHANT_OWNER' || user?.role === 'MERCHANT_ACCOUNTANT'
  const writes = meta?.availability.writesStored !== false

  if (user?.role === 'BANK_STAFF') return null
  if (!mayRecord) return <p className="m-0 text-[0.8125rem] text-muted">{d.onlyOwner}</p>

  async function submit() {
    if (answer === null || note.trim() === '') return
    setBusy(true)
    setError(null)
    try {
      await onRecorded(await client.postDetermination(merchantId, finding.findingId, { answer, note: note.trim() }))
    } catch (e) {
      if (e instanceof ApiError && e.status === 409 && (await onRefused())) return
      setError(e instanceof ApiError ? e.code : 'INTERNAL')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault()
        void submit()
      }}
    >
      <p className="m-0 text-[0.8125rem] text-muted">{deferred ? d.introDeferred : d.intro}</p>
      <fieldset aria-labelledby={groupId} className="m-0 flex flex-col gap-1.5 border-0 p-0">
        <legend id={groupId} className="mb-1 p-0 text-[0.8125rem] font-semibold">
          {d.legend}
        </legend>
        {answers.map((a) => (
          <label key={a} className="flex items-start gap-2 text-[0.8125rem] leading-5">
            <input type="radio" name={groupId} value={a} checked={answer === a} onChange={() => setAnswer(a)} className="mt-[3px]" />
            <span>{keepWordsWhole(answerText(t, a, finding.linkConflict))}</span>
          </label>
        ))}
      </fieldset>
      <div className="flex flex-col gap-1">
        <label htmlFor={noteId} className="text-[0.8125rem] font-semibold">
          {d.note}
        </label>
        <textarea
          id={noteId}
          rows={3}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          className="w-full rounded-control border border-rule-strong bg-sheet p-2 text-[0.8125rem]"
        />
      </div>
      {error && (
        <p role="alert" className="m-0 rounded-control bg-danger-bg px-3 py-2 text-[0.8125rem] text-danger">
          {t.common.errors[error]}
        </p>
      )}
      <Button variant="primary" type="submit" disabled={busy || !writes || answer === null || note.trim() === ''}>
        {d.submit}
      </Button>
      {!writes && <p className="m-0 text-[0.8125rem] text-muted">{t.caseFile.rail.sample}</p>}
    </form>
  )
}
