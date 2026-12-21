import type { ReactNode } from 'react'
import type { DifferenceType, Finding, OrderDetail } from '../../api/types'
import { Code } from '../../components/Code'
import { Money } from '../../components/Money'
import { Td, Th } from '../../components/Table'
import { formatDate, formatDateTime } from '../../format'
import { counted, interpolate, useT, type Dictionary } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { useSession } from '../../session'
import { StatementCheck, hasStatementCheck } from '../credits/StatementCheck'
import { causeLabel } from '../shared/causeLabel'
import type { CaseData } from './caseData'
import { PairView } from './PairView'
import { SectionTitle } from './SectionTitle'

type ConclusionKey = keyof Dictionary['caseFile']['summary']['conclusions']

/** The sentence follows what the API says: a finding that waits for a person, the kind, what arrived, and the window. */
function conclusionKey(order: OrderDetail, finding: Finding | null, kind: DifferenceType | null): ConclusionKey {
  if (finding?.state === 'AWAITING_DETERMINATION') return 'decide'
  switch (kind) {
    case 'LOSS': {
      const received = order.moneyPosition?.moneyReceivedVnd ?? 0
      // Below zero, money came in and more was taken back (a chargeback after the payout): neither "not received" nor "partly paid".
      if (received < 0) return 'lossReversed'
      if (received > 0) return 'lossPartial'
      if (order.insideWindow === true) return 'waiting'
      return order.graceEnds ? 'lossPast' : 'lossNoDeadline'
    }
    case 'DELAY':
      return 'waiting'
    case 'EXCESS':
      return 'excess'
    case 'BOOKKEEPING':
      return 'books'
    case 'NONE':
      return 'matched'
    default:
      return 'notAssessed'
  }
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0 text-[0.8125rem] leading-5">
      <dt className="inline text-muted">{label}: </dt>
      <dd className="m-0 inline break-words">{children}</dd>
    </div>
  )
}

/** A statement line; `code` marks a value that is a code, not a figure, so it keeps its own letter spacing. */
function Row({ label, children, total = false, code = false }: { label: string; children: ReactNode; total?: boolean; code?: boolean }) {
  return (
    <tr className={total ? 'bg-band font-semibold' : ''}>
      <Td className="first:rounded-l-control">{label}</Td>
      {code ? (
        <Td className="text-right last:rounded-r-control">{children}</Td>
      ) : (
        <Td num className="last:rounded-r-control">
          {children}
        </Td>
      )}
    </tr>
  )
}

function Head({ first }: { first: string }) {
  const { t } = useT()
  return (
    <thead>
      <tr>
        <Th className="w-[60%]">{first}</Th>
        <Th align="right">{t.caseFile.summary.statementColumns.amount}</Th>
      </tr>
    </thead>
  )
}

/** The date steps in the order the contract counts them; a step with no date says why, from the order's blank reason. */
function Steps({ order, cutoffDate, blank }: { order: OrderDetail; cutoffDate: string | null; blank: string | null }) {
  const { t } = useT()
  const s = t.caseFile.summary.steps
  const dash = t.common.emptyValue

  const baseReasons: string[] = []
  if (order.baseDay) {
    if (order.baseDayMovedByNonBusinessDay === true) baseReasons.push(s.baseDayNonBusiness)
    if (order.baseDayMovedByCutoff === true)
      baseReasons.push(interpolate(s.baseDayCutoff, { hour: order.cutoffHour === null ? dash : `${order.cutoffHour}:00` }))
    if (baseReasons.length === 0 && order.baseDayMovedByCutoff === false && order.baseDayMovedByNonBusinessDay === false)
      baseReasons.push(s.baseDaySame)
  }
  const window =
    order.insideWindow === true ? s.inWindow : order.insideWindow === false ? s.pastWindow : ''

  const steps: { title: string; date: string; note: string; missing: boolean }[] = [
    { title: s.start, date: formatDateTime(order.clockStartedAt), note: '', missing: !order.clockStartedAt },
    { title: s.baseDay, date: formatDate(order.baseDay), note: baseReasons.join('; '), missing: !order.baseDay },
    {
      title: s.expected,
      date: formatDate(order.expectedPayoutDate),
      note: order.slaBusinessDays === null || !order.expectedPayoutDate ? '' : counted(order.slaBusinessDays, s.expectedDaysOne, s.expectedDays),
      missing: !order.expectedPayoutDate,
    },
    { title: s.grace, date: formatDate(order.graceEnds), note: '', missing: !order.graceEnds },
    { title: s.cutoff, date: formatDate(cutoffDate), note: window, missing: !cutoffDate },
  ]

  return (
    <ol className="m-0 list-none p-0">
      {steps.map((step, i) => (
        <li key={step.title} className="grid grid-cols-[1.5rem_9.5rem_minmax(0,1fr)] items-center gap-x-3 border-b border-rule py-2 text-[0.8125rem] last:border-b-0">
          <span
            aria-hidden="true"
            className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold ${
              i === steps.length - 1 ? 'border border-accent bg-accent-soft text-brand' : 'text-muted'
            }`}
          >
            {i + 1}
          </span>
          <span className="tnum font-semibold">{step.date}</span>
          <span className="min-w-0">
            {step.title}
            {step.note && `: ${step.note}`}
            {step.missing && blank && <span className="block text-xs text-muted">{interpolate(s.blankDate, { reason: blank })}</span>}
          </span>
        </li>
      ))}
    </ol>
  )
}

/** The conclusion, the facts behind it, what is owed, and when. */
export function SummaryTab({ data }: { data: CaseData }) {
  const { t, lang } = useT()
  const { meta } = useSession()
  const { order, finding, investigation, related, causes } = data
  const c = t.caseFile
  const dash = t.common.emptyValue
  const kind = order.differenceType ?? finding?.differenceType ?? null
  const causeCode = finding?.rootCause ?? order.rootCause
  const cause = causeCode === null ? undefined : causes?.find((x) => x.code === causeCode)
  const reason = order.blankReason ? pick(t.orders.blankReasons, order.blankReason, t.orders.unknownBlankReason) : null
  const position = order.moneyPosition
  const labels = position?.labels ?? order.labels
  const fees = order.fees
  const feeLines = fees
    ? [
        { label: c.summary.fees.processing, vnd: fees.processingFeeVnd },
        { label: c.summary.fees.commission, vnd: fees.commissionVnd },
        { label: c.summary.fees.payoutDeduction, vnd: fees.payoutDeductionVnd },
      ].filter((line) => line.vnd !== 0)
    : []
  const hasDeductions = feeLines.length > 0 || Boolean(order.contractId)

  const difference = position
    ? position.exposureVnd > 0
      ? { label: c.summary.shortfall, vnd: position.exposureVnd }
      : position.exposureVnd < 0
        ? { label: c.summary.held, vnd: -position.exposureVnd }
        : { label: c.summary.difference, vnd: 0 }
    : null

  return (
    <div className="flex flex-col gap-5">
      <section>
        <SectionTitle>{c.summary.conclusion}</SectionTitle>
        <p className="mb-0 mt-2 text-sm font-medium leading-6">{c.summary.conclusions[conclusionKey(order, finding, kind)]}</p>
      </section>

      <dl className="m-0 grid gap-x-8 gap-y-1.5 sm:grid-cols-2">
        <Fact label={c.summary.facts.kind}>{kind ? t.common.kinds[kind] : dash}</Fact>
        <Fact label={c.summary.facts.priority}>{finding ? c.priorities[finding.priority] : dash}</Fact>
        <Fact label={c.summary.facts.cause}>
          {causeCode === null ? (
            dash
          ) : (
            <>
              {causeLabel(t, lang, causeCode, cause) ?? <Code value={causeCode} />}
              {causeLabel(t, lang, causeCode, cause) !== null && (
                <>
                  {' '}
                  {/* The code and its brackets move as one: they stay on the line, or go whole to the next. Plain text: a <wbr> would let it break. */}
                  <span data-cause-code className="inline-block break-normal whitespace-nowrap text-muted">
                    ({causeCode})
                  </span>
                </>
              )}
            </>
          )}
        </Fact>
        {investigation?.status === 'COMPLETED' && <Fact label={c.summary.facts.agreement}>{c.agreements[investigation.agreement]}</Fact>}
        {reason && (
          <Fact label={c.summary.facts.blank}>
            {reason.label}
            <span className="block text-muted">{reason.explanation}</span>
          </Fact>
        )}
      </dl>

      {hasStatementCheck(order) && (
        <section>
          <SectionTitle>{t.credits.order.title}</SectionTitle>
          <div className="mt-2">
            <StatementCheck creditMatch={order.creditMatch} bookedWithoutCredit={order.bookedWithoutCredit} />
          </div>
        </section>
      )}

      {related && <PairView a={order} b={related} />}

      {(!related || hasDeductions) && (
        // The two tables sit side by side only where each has room for its labels on one line; narrower, they stack.
        <section className="@container">
          <SectionTitle>{related ? c.summary.deductionsTitle : c.summary.statementTitle}</SectionTitle>
          <div className={`mt-2 grid items-start gap-x-8 gap-y-4 ${related ? '' : '@2xl:grid-cols-2'}`}>
            {!related && (
              <table className="w-full table-fixed border-collapse text-left">
                <Head first={c.summary.statementColumns.line} />
                <tbody>
                  <Row label={c.summary.entitlement}>{position ? <Money vnd={position.entitlementVnd} labels={labels} /> : dash}</Row>
                  <Row label={position && position.moneyReceivedVnd < 0 ? c.summary.receivedNet : c.summary.received}>
                    {position ? <Money vnd={position.moneyReceivedVnd} /> : dash}
                  </Row>
                  <Row label={difference?.label ?? c.summary.difference} total>
                    {difference ? <Money vnd={difference.vnd} labels={labels} /> : dash}
                  </Row>
                </tbody>
              </table>
            )}
            {hasDeductions && (
              <table className="w-full table-fixed border-collapse text-left">
                <Head first={c.summary.deductionsTitle} />
                <tbody>
                  {feeLines.map((line) => (
                    <Row key={line.label} label={line.label}>
                      <Money vnd={line.vnd} />
                    </Row>
                  ))}
                  <Row label={c.summary.contract} code>
                    {order.contractId ?? dash}
                  </Row>
                </tbody>
              </table>
            )}
          </div>
        </section>
      )}

      <section>
        <SectionTitle>{c.summary.datesTitle}</SectionTitle>
        <div className="mt-2">
          <Steps order={order} cutoffDate={meta?.cutoffDate ?? null} blank={reason?.label ?? null} />
        </div>
      </section>
    </div>
  )
}
