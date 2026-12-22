import { useId, useState } from 'react'
import type { Investigation, InvestigationHypothesis } from '../../api/types'
import { Badge, type Tone } from '../../components/Badge'
import { counted, useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { Reveal } from '../../motion'
import { RefText, useRefValue } from './RefText'
import { SectionTitle } from './SectionTitle'

/** The field name in words, for a derived fact the dictionary does not name. */
const fieldInWords = (field: string): string => {
  const words = field.replace(/_/g, ' ').trim()
  return words.charAt(0).toUpperCase() + words.slice(1)
}

/** How many subjects of a derived fact are named before the rest is counted. */
const SUBJECTS_SHOWN = 3

/** What a derived fact is about: the first few records it was worked out from, then how many more. */
const subjectsOf = (ids: string[]): string =>
  ids.slice(0, SUBJECTS_SHOWN).join(' · ') + (ids.length > SUBJECTS_SHOWN ? ` +${ids.length - SUBJECTS_SHOWN}` : '')

const TONE: Record<InvestigationHypothesis['status'], Tone> = { SUPPORTED: 'ok', REJECTED: 'neutral', UNRESOLVED: 'neutral' }

/** One group of references under its heading: a row each, with the record, the field in words and the value in aligned columns. */
function EvidenceGroup({ title, keys, investigation }: { title: string; keys: string[]; investigation: Investigation }) {
  const { t } = useT()
  const value = useRefValue(investigation.references)
  if (keys.length === 0) return null
  const c = t.caseFile.investigation
  return (
    <div className="mt-3">
      <h4 className="m-0 text-xs font-semibold text-muted">{title}</h4>
      <table className="mt-1 w-full table-fixed border-collapse text-[0.8125rem]">
        <colgroup>
          <col className="w-[7.5rem] sm:w-36" />
          <col className="w-[38%]" />
          <col />
        </colgroup>
        <thead className="sr-only">
          <tr>
            <th scope="col">{c.evidenceColumns.record}</th>
            <th scope="col">{c.evidenceColumns.field}</th>
            <th scope="col">{c.evidenceColumns.value}</th>
          </tr>
        </thead>
        <tbody>
          {keys.map((key) => {
            const cell = 'break-words border-t border-rule py-1.5 pr-3 align-top'
            const ref = investigation.references.find((r) => r.reference === key)
            if (!ref) {
              return (
                <tr key={key}>
                  <td colSpan={3} className={cell}>
                    {t.common.emptyValue}
                  </td>
                </tr>
              )
            }
            // A whole record or block, named without a field and a value, shows once, by the id the API gives.
            if (!ref.field && (ref.value === null || ref.value === undefined)) {
              return (
                <tr key={key}>
                  <td colSpan={3} className={`${cell} font-medium`}>
                    {ref.recordId ?? t.common.emptyValue}
                  </td>
                </tr>
              )
            }
            const field = ref.field ?? ''
            const named = ref.isNamedByField
            return (
              <tr key={key}>
                <td className={`${cell} font-medium`}>{named ? subjectsOf(ref.subjectIds) || t.common.emptyValue : (ref.recordId ?? t.common.emptyValue)}</td>
                <td className={`${cell} text-muted`}>{pick(c.derivedFields, ref.table === 'settlements' && field === 'net_vnd' ? 'payout_net_vnd' : field, fieldInWords(field))}</td>
                <td className={`${cell} tnum pr-0`}>{value(key)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function HypothesisCard({ hypothesis, investigation }: { hypothesis: InvestigationHypothesis; investigation: Investigation }) {
  const { t, lang } = useT()
  const c = t.caseFile.investigation
  const id = useId()
  const leading = hypothesis.status === 'SUPPORTED'
  return (
    <article
      aria-labelledby={id}
      className={`rounded-card border px-4 py-3 ${leading ? 'border-accent-edge bg-sheet' : 'border-rule bg-band'}`}
    >
      <div className="flex items-start justify-between gap-3">
        <p id={id} className={`m-0 min-w-0 leading-6 ${leading ? 'text-[0.9375rem] font-semibold' : 'text-sm font-medium'}`}>
          <RefText text={hypothesis.statement[lang]} references={investigation.references} />
        </p>
        <Badge tone={TONE[hypothesis.status]}>{pick(c.hypothesisStatus, hypothesis.status, hypothesis.status)}</Badge>
      </div>
      <EvidenceGroup title={c.columns.for} keys={hypothesis.evidenceFor} investigation={investigation} />
      <EvidenceGroup title={c.columns.against} keys={hypothesis.evidenceAgainst} investigation={investigation} />
    </article>
  )
}

/** The hypotheses: the supported one leads, the rejected ones are one button away, each still readable when opened. */
export function Hypotheses({ hypotheses, investigation }: { hypotheses: InvestigationHypothesis[]; investigation: Investigation }) {
  const { t } = useT()
  const c = t.caseFile.investigation
  const [showRejected, setShowRejected] = useState(false)
  const listId = useId()
  const rejected = hypotheses.filter((h) => h.status === 'REJECTED')
  const open = hypotheses.filter((h) => h.status !== 'REJECTED').sort((a, b) => Number(b.status === 'SUPPORTED') - Number(a.status === 'SUPPORTED'))
  return (
    <section>
      <SectionTitle>{c.hypothesesTitle}</SectionTitle>
      <div className="mt-2 flex flex-col gap-3">
        {open.map((h, i) => (
          <HypothesisCard key={i} hypothesis={h} investigation={investigation} />
        ))}
        {rejected.length > 0 && (
          <>
            <button
              type="button"
              aria-expanded={showRejected}
              aria-controls={listId}
              onClick={() => setShowRejected((v) => !v)}
              className="-mx-1 self-start rounded-control px-1 py-1 text-[0.8125rem] font-medium text-accent hover:underline"
            >
              {showRejected ? c.rejectedHide : counted(rejected.length, c.rejectedShowOne, c.rejectedShow)}
            </button>
            <Reveal id={listId} open={showRejected}>
              <div className="flex flex-col gap-3">
                {rejected.map((h, i) => <HypothesisCard key={i} hypothesis={h} investigation={investigation} />)}
              </div>
            </Reveal>
          </>
        )}
      </div>
    </section>
  )
}
