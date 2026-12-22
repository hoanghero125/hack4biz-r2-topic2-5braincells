import { useId, useState } from 'react'
import { Link } from 'react-router-dom'
import type { Agreement, Investigation, InvestigationAttempt, RuleOutcome } from '../../api/types'
import { Badge, type Tone } from '../../components/Badge'
import { moneyText } from '../../components/Money'
import { TableScroll, Td, Th, tableClass } from '../../components/Table'
import { formatDateTime } from '../../format'
import { counted, interpolate, useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { Reveal } from '../../motion'
import type { CaseData } from './caseData'
import { Hypotheses } from './Hypotheses'
import { RefText } from './RefText'
import { SectionTitle } from './SectionTitle'

const AGREEMENT_TONE: Record<Agreement, Tone> = { AGREE: 'ok', PARTIAL: 'action', DISAGREE: 'action', NO_OPINION: 'neutral', NOT_COMPARED: 'neutral' }
const OUTCOME_TONE: Record<RuleOutcome, Tone> = { PASSED: 'ok', FIRED: 'action', NOT_APPLICABLE: 'neutral', NOT_RUN: 'neutral' }
/** Checks that need a look come before the ones that passed. */
const OUTCOME_ORDER: Record<RuleOutcome, number> = { FIRED: 0, NOT_RUN: 1, NOT_APPLICABLE: 2, PASSED: 3 }

/** How the rules' checks came out: one summary line, and the list (open when something needs a look, else one button away). */
function Checks({ inv }: { inv: Investigation }) {
  const { t } = useT()
  const c = t.caseFile.investigation
  const listId = useId()
  const [shown, setShown] = useState(false)
  const outcomeOf = (passed: boolean, outcome: RuleOutcome | null | undefined): RuleOutcome => outcome ?? (passed ? 'PASSED' : 'FIRED')
  const checks = inv.checkReport
    .map((check) => ({ ...check, result: outcomeOf(check.passed, check.outcome) }))
    .sort((a, b) => OUTCOME_ORDER[a.result] - OUTCOME_ORDER[b.result])
  const passed = checks.filter((check) => check.result === 'PASSED').length
  const notApplicable = checks.filter((check) => check.result === 'NOT_APPLICABLE').length
  // The total is the checks that apply here: one that did not apply is neither passed nor failed.
  const applicable = checks.length - notApplicable
  const nameOf = (rule: string) => (Object.hasOwn(c.checkNames, rule) ? c.checkNames[rule] : rule)
  const failed = checks.filter((check) => check.result === 'FIRED').map((check) => nameOf(check.rule))
  const notRun = checks.filter((check) => check.result === 'NOT_RUN').map((check) => nameOf(check.rule))
  // Only a check that raised a warning, or did not run, opens the list by itself; passed and not-applicable ones wait behind the button.
  const needsLook = checks.some((check) => check.result === 'FIRED' || check.result === 'NOT_RUN')
  const open = needsLook || shown
  // On a case shown from the rules, what was checked is the rules' own text, not the AI's answer.
  const title = inv.source === 'LIVE' ? c.checksTitle : c.checksTitleRules
  return (
    <section>
      <SectionTitle>{title}</SectionTitle>
      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1">
        <p className="m-0 text-[0.8125rem] font-medium">
          {interpolate(c.checksSummary, { passed, applicable })}
          {notApplicable > 0 && <span className="text-muted"> · {interpolate(c.checksNotApplicable, { n: notApplicable })}</span>}
        </p>
        {failed.length > 0 && <p className="m-0 rounded-control bg-flag-bg px-2 py-0.5 text-[0.8125rem] font-semibold text-text">{interpolate(c.checksFailed, { names: failed.join(', ') })}</p>}
        {notRun.length > 0 && <p className="m-0 rounded-control bg-flag-bg px-2 py-0.5 text-[0.8125rem] font-semibold text-text">{interpolate(c.checksNotRun, { names: notRun.join(', ') })}</p>}
        {!needsLook && (
          <button
            type="button"
            aria-expanded={shown}
            aria-controls={listId}
            onClick={() => setShown((v) => !v)}
            className="rounded-control px-1 py-1 text-[0.8125rem] font-medium text-accent hover:underline"
          >
            {shown ? c.checksHide : c.checksShow}
          </button>
        )}
      </div>
      <Reveal id={listId} open={open}>
      <ul aria-label={title} className="m-0 mt-1 list-none p-0">
          {checks.map((check) => (
            <li key={check.rule} className="flex items-start justify-between gap-3 border-t border-rule py-1.5 text-[0.8125rem]">
              <span className="min-w-0">
                {Object.hasOwn(c.checkNames, check.rule) ? c.checkNames[check.rule] : null}
                <span className="ml-2 text-xs text-muted">{check.rule}</span>
              </span>
              <Badge tone={OUTCOME_TONE[check.result]}>{c.outcomes[check.result]}</Badge>
            </li>
          ))}
      </ul>
      </Reveal>
    </section>
  )
}

/** Why the rules' conclusion stands where the AI's answer would, before anything else on the tab. */
function StandInNotice({ standIn }: { standIn: NonNullable<Investigation['standIn']> }) {
  const { t } = useT()
  const c = t.caseFile.investigation
  const names = standIn.rules.map((rule) => c.checkShortNames[rule] ?? rule).join(', ')
  return (
    <p className="m-0 rounded-card bg-flag-bg px-4 py-3 text-sm leading-6">
      <span className="font-semibold">{interpolate(c.standIn[standIn.reason], { names })}</span> {c.standInNext}
    </p>
  )
}

/** The refund the rules computed, beside an AI sentence that may name the net after the fee. */
function RefundLine({ refund }: { refund: NonNullable<Investigation['refund']> }) {
  const { t } = useT()
  const c = t.caseFile.investigation
  return (
    <p className="mb-0 mt-2 text-sm font-semibold">
      {interpolate(c.refund, { amount: moneyText(refund.amountVnd) })}
      {refund.deductedVnd > 0 && <span className="font-normal"> {interpolate(c.refundIncludes[refund.deductedOn], { fee: moneyText(refund.deductedVnd) })}</span>}
    </p>
  )
}

/** Every time the AI was asked about this order, in order: which model, what the checks made of it, and which one is shown. */
function Runs({ attempts }: { attempts: InvestigationAttempt[] }) {
  const { t } = useT()
  const c = t.caseFile.investigation
  return (
    <section>
      <SectionTitle>{c.runs.title}</SectionTitle>
      <div className="mt-2">
        <TableScroll label={c.runs.title} plain>
          <table className={tableClass}>
            <thead>
              <tr>
                <Th className="whitespace-nowrap">{c.runs.columns.run}</Th>
                <Th className="whitespace-nowrap">{c.runs.columns.model}</Th>
                <Th className="w-full">{c.runs.columns.check}</Th>
                {/* the full-width column beside it would squeeze this one to a word a line */}
                <Th className="min-w-30">{c.runs.columns.agreement}</Th>
                <Th className="whitespace-nowrap">{c.runs.columns.shown}</Th>
              </tr>
            </thead>
            <tbody>
              {attempts.map((a) => {
                const outcome = a.disposition === 'FAILED' ? 'noAnswer' : a.failedChecks.length > 0 && !a.shown ? 'failed' : 'passed'
                return (
                  <tr key={a.position}>
                    <Td className="tnum">{a.position}</Td>
                    <Td className="whitespace-nowrap">{a.modelServed ?? t.common.emptyValue}</Td>
                    <Td>
                      <Badge tone={outcome === 'passed' ? 'ok' : 'neutral'}>{c.runs.outcomes[outcome]}</Badge>
                      {outcome === 'failed' && (
                        <ul className="m-0 mt-1 list-none p-0 text-xs text-muted">
                          {a.failedChecks.map((check) => {
                            const words = Object.hasOwn(c.runs.issues, check.code) ? c.runs.issues[check.code] : null
                            return <li key={`${check.rule}-${check.code}`}>{words ? counted(check.count, words[0], words[1]) : `${c.checkShortNames[check.rule] ?? check.rule}: ${check.count}`}</li>
                          })}
                        </ul>
                      )}
                    </Td>
                    <Td>{outcome === 'noAnswer' ? t.common.emptyValue : c.runs.agreements[a.agreement]}</Td>
                    <Td className={`whitespace-nowrap ${a.shown ? 'font-semibold' : 'text-muted'}`}>{a.shown ? c.runs.shown : c.runs.notShown}</Td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </TableScroll>
      </div>
    </section>
  )
}

/** What the AI found, in the language shown, and how the rules checked it: the verdict first. */
export function InvestigationTab({ data }: { data: CaseData }) {
  const { t, lang } = useT()
  const c = t.caseFile.investigation
  const inv = data.investigation
  if (!inv)
    return (
      <div className="flex flex-col items-start gap-2">
        {/* An order that is no exception is never sent to the AI: say so, so the tab does not read as unfinished. */}
        <p className="m-0 text-muted">{(data.order.isException === false && pick(c.notNeeded, data.order.differenceType ?? '', '')) || c.none}</p>
        <Link to="?tab=summary" className="text-[0.8125rem] font-medium text-accent hover:underline">
          {c.noneNext}
        </Link>
      </div>
    )
  if (inv.status === 'RUNNING') return <p className="m-0 text-muted">{c.running}</p>
  if (inv.status === 'FAILED') return <p className="m-0 text-muted">{c.failed}</p>

  const result = inv.result
  const explanation = result ? (result.explanation?.[lang] ?? result.summary) : ''

  const live = inv.source === 'LIVE'

  return (
    <div className="flex flex-col gap-5">
      {inv.standIn && <StandInNotice standIn={inv.standIn} />}
      <section aria-label={c.verdict} className="rounded-card border border-rule bg-band px-4 py-3.5">
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
          <div className="flex flex-wrap items-center gap-2">
            {/* The rules' own conclusion has nothing to be compared with. */}
            {live && <Badge tone={AGREEMENT_TONE[inv.agreement]}>{t.caseFile.agreements[inv.agreement]}</Badge>}
            <Badge tone="neutral">{c.sources[inv.source]}</Badge>
          </div>
          {result && (
            <p className="m-0 text-[0.8125rem]">
              <span className="text-muted">{c.confidence}: </span>
              <span className="font-semibold">{t.caseFile.confidences[result.confidence]}</span>
            </p>
          )}
        </div>
        {result && (
          <p className="mb-0 mt-3 max-w-[70ch] whitespace-pre-line text-[0.9375rem] leading-6">
            <RefText text={explanation} references={inv.references} />
          </p>
        )}
        {inv.refund && <RefundLine refund={inv.refund} />}
        <p className="mb-0 mt-2.5 text-xs text-muted">
          {/* The rules' own text has no model behind it. */}
          {inv.modelServed && `${c.model} ${inv.modelServed} · `}
          {c.completedAt} {inv.completedAt ? formatDateTime(inv.completedAt) : t.common.emptyValue}
        </p>
      </section>

      {result?.actionSummary && (
        <section>
          <SectionTitle>{live ? c.actionSummary : c.actionSummaryRules}</SectionTitle>
          <p className="mb-0 mt-2 max-w-[70ch] text-sm leading-6">
            <RefText text={result.actionSummary[lang]} references={inv.references} />
          </p>
        </section>
      )}

      {result?.question && (
        <section>
          <SectionTitle>{c.question}</SectionTitle>
          <p className="mb-0 mt-2 max-w-[70ch] text-sm leading-6">
            <RefText text={result.question[lang]} references={inv.references} />
          </p>
        </section>
      )}

      {result && result.hypotheses.length > 0 && <Hypotheses hypotheses={result.hypotheses} investigation={inv} />}

      {result?.conclusionUnderAllHypotheses && (
        <section>
          <SectionTitle>{c.conclusionAll}</SectionTitle>
          <p className="mb-0 mt-2 max-w-[70ch] text-sm leading-6">
            <RefText text={result.conclusionUnderAllHypotheses[lang]} references={inv.references} />
          </p>
        </section>
      )}

      {inv.checkReport.length > 0 && <Checks inv={inv} />}

      {inv.attempts.length > 0 && <Runs attempts={inv.attempts} />}
    </div>
  )
}
