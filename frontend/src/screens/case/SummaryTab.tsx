import type { ReactNode } from 'react'
import type { DifferenceType, Finding, OrderDetail } from '../../api/types'
import { Code } from '../../components/Code'
import { Money } from '../../components/Money'
import { formatDate, formatDateTime, localDay } from '../../format'
import { counted, interpolate, useT, type Dictionary } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { useSession } from '../../session'
import { StatementCheck, hasStatementCheck } from '../credits/StatementCheck'
import { causeLabel } from '../shared/causeLabel'
import { keepWordsWhole } from '../shared/keepWordsWhole'
import { linkedOrder } from '../shared/pair'
import type { CaseData } from './caseData'
import { checkOutcomes } from './checkOutcomes'
import { BooksTable, Head, Row, WorkingTable } from './FigureTables'
import { PairView } from './PairView'
import { SectionTitle } from './SectionTitle'
import { TabLink } from './TabLink'

type ConclusionKey = keyof Dictionary['caseFile']['summary']['conclusions']

/**
 * The sentence follows what the API says: a finding that waits for a person, the order a person linked the payment to,
 * then the kind, what arrived, and the window.
 */
function conclusionKey(order: OrderDetail, finding: Finding | null, kind: DifferenceType | null): ConclusionKey {
  if (finding?.state === 'AWAITING_DETERMINATION') return 'decide'
  if (linkedOrder(order.determination?.answer, finding?.linkConflict)) return 'linkDecided'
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

/**
 * The date steps in the order the contract counts them, with the data cut-off placed where its date falls, so that the dates
 * never read backwards; the first of the steps with no date says why, from the order's blank reason.
 */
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

  type Step = { title: string; day: string | null; date: string; note: string; missing: boolean; cutoff?: boolean }
  const contract: Step[] = [
    { title: s.start, day: localDay(order.clockStartedAt), date: formatDateTime(order.clockStartedAt), note: '', missing: !order.clockStartedAt },
    { title: s.baseDay, day: order.baseDay, date: formatDate(order.baseDay), note: baseReasons.join('; '), missing: !order.baseDay },
    {
      title: s.expected,
      day: order.expectedPayoutDate,
      date: formatDate(order.expectedPayoutDate),
      note: order.slaBusinessDays === null || !order.expectedPayoutDate ? '' : counted(order.slaBusinessDays, s.expectedDaysOne, s.expectedDays),
      missing: !order.expectedPayoutDate,
    },
    { title: s.grace, day: order.graceEnds, date: formatDate(order.graceEnds), note: '', missing: !order.graceEnds },
  ]
  const cutoff: Step = { title: s.cutoff, day: cutoffDate, date: formatDate(cutoffDate), note: window, missing: !cutoffDate, cutoff: true }
  // ISO days compare as strings; the cut-off goes before the first dated step that is later than it, else last.
  const later = cutoffDate === null ? -1 : contract.findIndex((step) => step.day !== null && step.day > cutoffDate)
  const steps = later < 0 ? [...contract, cutoff] : [...contract.slice(0, later), cutoff, ...contract.slice(later)]
  const saysWhy = blank === null ? -1 : steps.findIndex((step) => step.missing)

  return (
    // Where the date has no column of its own (a phone), it stands above the step it belongs to.
    <ol className="@container m-0 list-none p-0">
      {steps.map((step, i) => (
        <li key={step.title} className="grid grid-cols-[1.5rem_minmax(0,1fr)] items-center gap-x-3 @min-[26rem]:grid-cols-[1.5rem_9.5rem_minmax(0,1fr)] border-b border-rule py-2 text-[0.8125rem] last:border-b-0">
          <span
            aria-hidden="true"
            className={`row-span-2 flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold @min-[26rem]:row-span-1 ${
              step.cutoff ? 'border border-accent bg-accent-soft text-brand' : 'text-muted'
            }`}
          >
            <span className="cap-centre tnum">{i + 1}</span>
          </span>
          <span className="tnum font-semibold">{step.date}</span>
          <span className="min-w-0">
            {step.title}
            {step.note && `: ${step.note}`}
            {i === saysWhy && blank && <span className="block text-xs text-muted">{interpolate(s.blankDate, { reason: blank })}</span>}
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
  const { order, finding, investigation, proposal, related, causes } = data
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
  // The amount due taken apart, when it has more than its price. A pair shows both orders' figures side by side instead.
  const working = !related && position && order.dueLines.length > 1 ? { lines: order.dueLines, dueVnd: position.entitlementVnd } : null
  // Cancelled or refunded, an order is due less than its contract net: the net stands above it, so both can be checked.
  const reversed = position?.basis === 'ZERO_CANCELLED' || position?.basis === 'NET_AFTER_REFUND'
  const beforeReversal = reversed ? order.contractualNetVnd : null
  const books = related ? null : (order.booksGap ?? null)
  const owner = proposal?.ownerTeam ?? cause?.defaultOwner ?? null

  const conflict = finding?.linkConflict
  const conclusion = interpolate(c.summary.conclusions[conclusionKey(order, finding, kind)], {
    paymentId: conflict?.paymentId ?? dash,
    orderId: linkedOrder(order.determination?.answer, conflict) ?? dash,
  })

  // Money still within its payment term is no difference: it is named as not yet due, with the amount the API gives.
  const notDueVnd = finding?.waiting?.stillDueVnd ?? 0
  const difference = position
    ? position.exposureVnd > 0
      ? { label: c.summary.shortfall, vnd: position.exposureVnd }
      : position.exposureVnd < 0
        ? { label: c.summary.held, vnd: -position.exposureVnd }
        : notDueVnd > 0
          ? { label: t.common.kinds.DELAY, vnd: notDueVnd }
          : { label: c.summary.difference, vnd: 0 }
    : null

  // What the AI's run came to, in one line; a case answered by the rules alone says nothing about it.
  const hypotheses = investigation?.source === 'LIVE' ? (investigation.result?.hypotheses ?? []) : []
  const checks = investigation && checkOutcomes(investigation)

  // An excess refunded at more than what arrived (a duplicate capture refunds the customer's whole payment, fee included):
  // the gap is shown as the fee only when it equals one of the order's fees and the proposed entry debits exactly it.
  const excess = difference && position && position.exposureVnd < 0 ? difference.vnd : null
  const refundVnd = proposal?.components.includes('REFUND_CUSTOMER') ? proposal.actionAmountVnd : null
  const gap = excess !== null && refundVnd !== null ? refundVnd - excess : 0
  const feeLine = gap > 0 && feeLines.some((line) => line.vnd === gap) ? proposal?.journalLines.find((line) => line.debitVnd === gap) : undefined
  const refund = feeLine && excess !== null && refundVnd !== null ? { excess, fee: gap, account: feeLine.account, total: refundVnd } : null

  return (
    <div className="flex flex-col gap-5">
      <section>
        <SectionTitle>{c.summary.conclusion}</SectionTitle>
        <p className="mb-0 mt-2 text-sm font-medium leading-6">{keepWordsWhole(conclusion)}</p>
      </section>

      <dl className="m-0 grid gap-x-8 gap-y-1.5 sm:grid-cols-2">
        <Fact label={c.summary.facts.kind}>{kind ? t.common.kinds[kind] : dash}</Fact>
        <Fact label={c.summary.facts.priority}>{finding ? c.priorities[finding.priority] : dash}</Fact>
        <Fact label={c.summary.facts.cause}>
          {causeCode === null ? (
            dash
          ) : (
            // The merchant reads the cause's name; the code shows only when the cause has no name.
            (causeLabel(t, lang, causeCode, cause) ?? <Code value={causeCode} />)
          )}
        </Fact>
        {owner && <Fact label={c.proposal.owner}>{pick(c.proposal.ownerTeams, owner, c.proposal.unknownOwner)}</Fact>}
        {investigation?.status === 'COMPLETED' && <Fact label={c.summary.facts.agreement}>{c.agreements[investigation.agreement]}</Fact>}
        {reason && (
          <Fact label={c.summary.facts.blank}>
            {reason.label}
            <span className="block text-muted">
              {conflict?.paymentId && order.blankReason === 'NO_PAYMENT' ? interpolate(c.summary.paymentOfAnother, { paymentId: conflict.paymentId }) : reason.explanation}
            </span>
          </Fact>
        )}
      </dl>

      {checks && hypotheses.length > 0 && (
        <p className="m-0 text-[0.8125rem]">
          {interpolate(c.summary.ai, {
            n: hypotheses.length,
            rejected: hypotheses.filter((h) => h.status === 'REJECTED').length,
            passed: checks.passed,
            applicable: checks.applicable,
          })}{' '}
          <TabLink tab="investigation" className="whitespace-nowrap font-medium text-brand underline">
            {c.summary.aiLink}
          </TabLink>
        </p>
      )}

      {hasStatementCheck(order) && (
        <section>
          <SectionTitle>{t.credits.order.title}</SectionTitle>
          <div className="mt-2">
            <StatementCheck creditMatch={order.creditMatch} bookedWithoutCredit={order.bookedWithoutCredit} />
          </div>
        </section>
      )}

      {related && <PairView a={order} b={related} conflict={conflict} />}

      {(!related || hasDeductions) && (
        // The two tables sit side by side only where each has room for its labels on one line; narrower, they stack.
        <section className="@container">
          <SectionTitle>{related ? c.summary.deductionsTitle : c.summary.statementTitle}</SectionTitle>
          <div className={`mt-2 grid items-start gap-x-8 gap-y-4 ${related ? '' : '@2xl:grid-cols-2'}`}>
            {!related && (
              <div className="flex flex-col gap-4">
                <table className="w-full table-fixed border-collapse text-left">
                  <Head first={c.summary.statementColumns.line} />
                  <tbody>
                    {beforeReversal !== null && (
                      <Row label={c.summary.netBeforeReversal}>
                        <Money vnd={beforeReversal} labels={labels} />
                      </Row>
                    )}
                    <Row label={c.summary.entitlement}>{position ? <Money vnd={position.entitlementVnd} labels={labels} /> : dash}</Row>
                    <Row label={position && position.moneyReceivedVnd < 0 ? c.summary.receivedNet : c.summary.received}>
                      {position ? <Money vnd={position.moneyReceivedVnd} /> : dash}
                    </Row>
                    {refund ? (
                      <>
                        <Row label={c.summary.excessReceived}>
                          <Money vnd={refund.excess} labels={labels} />
                        </Row>
                        <Row label={interpolate(c.summary.refundFee, { account: refund.account })}>
                          <Money vnd={refund.fee} />
                        </Row>
                        <Row label={c.summary.refundOwed} total>
                          <Money vnd={refund.total} labels={labels} />
                        </Row>
                      </>
                    ) : (
                      <Row label={difference?.label ?? c.summary.difference} total>
                        {difference ? <Money vnd={difference.vnd} labels={labels} /> : dash}
                      </Row>
                    )}
                  </tbody>
                </table>
                {books && <BooksTable gap={books} />}
              </div>
            )}
            {working ? (
              <WorkingTable {...working} contractId={order.contractId} labels={labels} />
            ) : (
              hasDeductions && (
                <table className="w-full table-fixed border-collapse text-left">
                  <Head first={related ? c.summary.statementColumns.line : c.summary.deductionsTitle} />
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
              )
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
