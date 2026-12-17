import type { Investigation, InvestigationReference, RuleOutcome } from '../../api/types'
import { Badge } from '../../components/Badge'
import { TableScroll, Td } from '../../components/Table'
import { formatDateTime } from '../../format'
import { useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import type { CaseData } from './caseData'
import { RefText, useRefValue } from './RefText'
import { SectionTitle } from './SectionTitle'

/**
 * A reference that names a block the system worked out (`calc.…`, `link_conflict.…`, `receivable.…`, `finding.…`)
 * is a derived fact, not a record: it starts with a lower-case block word, or it has no record at all.
 */
const isDerived = (reference: InvestigationReference): boolean => reference.recordId === null || /^[a-z][a-z_]*\./.test(reference.reference)

/** The field name in words, for a derived fact the dictionary does not name. */
const fieldInWords = (field: string): string => {
  const words = field.replace(/_/g, ' ').trim()
  return words.charAt(0).toUpperCase() + words.slice(1)
}

/** What a derived fact is about: the identifiers after its block word, e.g. the order of `comparisons.<order>`. */
const subjectOf = (reference: InvestigationReference): string =>
  (reference.recordId ?? '').split('.').slice(1).join(' · ')

function Evidence({ title, keys, investigation }: { title: string; keys: string[]; investigation: Investigation }) {
  const { t } = useT()
  const value = useRefValue(investigation.references)
  if (keys.length === 0) return null
  const names = t.caseFile.investigation.derivedFields
  return (
    <div className="mt-1.5">
      <p className="m-0 text-xs font-semibold text-muted">{title}</p>
      <ul className="m-0 list-none space-y-0.5 p-0 text-[13px]">
        {keys.map((key) => {
          const ref = investigation.references.find((r) => r.reference === key)
          if (!ref) return <li key={key}>{t.common.emptyValue}</li>
          // A whole record or block, named without a field and a value, shows once, by the id the API gives.
          if (!ref.field && (ref.value === null || ref.value === undefined)) return <li key={key}>{ref.recordId ?? t.common.emptyValue}</li>
          const field = ref.field ?? ''
          if (!isDerived(ref)) return <li key={key}>{`${ref.recordId ?? t.common.emptyValue} · ${field}: ${value(key)}`}</li>
          const subject = subjectOf(ref)
          return (
            <li key={key}>
              {pick(names, field, fieldInWords(field))}
              {subject && <span className="text-muted"> ({subject})</span>}
              {`: ${value(key)}`}
            </li>
          )
        })}
      </ul>
    </div>
  )
}

/** What the AI found, in the language shown, and how the rules checked it. */
export function InvestigationTab({ data }: { data: CaseData }) {
  const { t, lang } = useT()
  const c = t.caseFile.investigation
  const dash = t.common.emptyValue
  const inv = data.investigation
  if (!inv) return <p className="m-0 text-muted">{c.none}</p>
  if (inv.status === 'RUNNING') return <p className="m-0 text-muted">{c.running}</p>
  if (inv.status === 'FAILED') return <p className="m-0 text-muted">{c.failed}</p>

  const result = inv.result
  const explanation = result ? (result.explanation?.[lang] ?? result.summary) : ''
  const outcomeOf = (passed: boolean, outcome: RuleOutcome | null | undefined): RuleOutcome => outcome ?? (passed ? 'PASSED' : 'FIRED')

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[13px]">
        <Badge tone="neutral">{c.sources[inv.source]}</Badge>
        <span>{t.caseFile.agreements[inv.agreement]}</span>
        {result && (
          <span>
            <span className="text-muted">{c.confidence}: </span>
            {t.caseFile.confidences[result.confidence]}
          </span>
        )}
        <span>
          <span className="text-muted">{c.model}: </span>
          {inv.modelServed ?? dash}
        </span>
        <span>
          <span className="text-muted">{c.completedAt}: </span>
          {inv.completedAt ? formatDateTime(inv.completedAt) : dash}
        </span>
      </div>

      {result && (
        <section>
          <SectionTitle>{c.explanation}</SectionTitle>
          <p className="mb-0 mt-2 whitespace-pre-line text-sm leading-6">
            <RefText text={explanation} references={inv.references} />
          </p>
        </section>
      )}

      {result && result.hypotheses.length > 0 && (
        <section>
          <SectionTitle>{c.hypothesesTitle}</SectionTitle>
          <div className="mt-2">
            <TableScroll label={c.hypothesesLabel} plain>
              <table aria-label={c.hypothesesLabel} className="w-full border-collapse text-[13px]">
                <tbody>
                  {/* One row per hypothesis: its result in a fixed first column, then the statement with its evidence under it. */}
                  {result.hypotheses.map((h, i) => (
                    <tr key={i} className="align-top">
                      <Td className="h-auto w-28 py-2.5 align-top text-muted sm:w-32">{pick(c.hypothesisStatus, h.status, h.status)}</Td>
                      <Td className="h-auto py-2.5 align-top">
                        <span className="font-medium">
                          <RefText text={h.statement[lang]} references={inv.references} />
                        </span>
                        <Evidence title={c.columns.for} keys={h.evidenceFor} investigation={inv} />
                        <Evidence title={c.columns.against} keys={h.evidenceAgainst} investigation={inv} />
                      </Td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableScroll>
          </div>
        </section>
      )}

      {result?.conclusionUnderAllHypotheses && (
        <section>
          <SectionTitle>{c.conclusionAll}</SectionTitle>
          <p className="mb-0 mt-2 text-sm leading-6">
            <RefText text={result.conclusionUnderAllHypotheses[lang]} references={inv.references} />
          </p>
        </section>
      )}

      {inv.checkReport.length > 0 && (
        <section>
          <SectionTitle>{c.checksTitle}</SectionTitle>
          <ul className="m-0 mt-2 list-none p-0">
            {inv.checkReport.map((check) => (
              <li key={check.rule} className="flex flex-wrap items-center justify-between gap-3 border-b border-rule py-1.5 text-[13px]">
                <span className="font-medium">{check.rule}</span>
                <span className="text-muted">{c.outcomes[outcomeOf(check.passed, check.outcome)]}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}
