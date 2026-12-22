import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { ApiError } from '../../api/client'
import type { DeterminationResult, ErrorCode, Finding, OrderDetail, Proposal } from '../../api/types'
import { linkButtonClass } from '../../components/Button'
import { EmptyState } from '../../components/EmptyState'
import { Tabs, panelId, tabId } from '../../components/Tabs'
import { formatDate, formatDateTime } from '../../format'
import { interpolate, useT } from '../../i18n'
import { InHeader } from '../../layout/HeaderSlots'
import { useNavCounts } from '../../layout/NavCounts'
import { SwapProvider, useSwapScope } from '../../motion'
import { useSession } from '../../session'
import { Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'
import { DeterminationForm } from '../shared/DeterminationForm'
import { KindBadge } from '../shared/KindBadge'
import { ordersOfFinding } from '../shared/pair'
import { FindingStateBadge, ProposalStateBadge } from '../shared/StateBadge'
import { ProposalDecision } from '../shared/ProposalDecision'
import { CASE_TABS, TABS, type CaseData, type TabId } from './caseData'
import { EvidenceTab } from './EvidenceTab'
import { HistoryTab } from './HistoryTab'
import { InvestigationTab } from './InvestigationTab'
import { ProposalTab } from './ProposalTab'
import { RecordedDecision } from './RecordedDecision'
import { RefText } from './RefText'
import { SectionTitle } from './SectionTitle'
import { SummaryTab } from './SummaryTab'
import { partyName } from '../shared/partyName'

/** What the last action on the card ran into: an error of the API, or an answer someone else recorded first. */
type RailNotice = ErrorCode | 'DECIDED_ELSEWHERE'

/** The title of the page, put here (not in the shell) so it appears together with the case it names. */
function CaseTitle({ orderId }: { orderId: string }) {
  const { t } = useT()
  const heading = useRef<HTMLHeadingElement>(null)
  // The title comes once the order is read; a page opened by a link or by Back puts the focus there, as the other pages do.
  useEffect(() => {
    heading.current?.focus({ preventScroll: true })
  }, [])
  return (
    <InHeader slot="title">
      <h1
        ref={heading}
        tabIndex={-1}
        // It sits in the page header, outside the block the case cross-fades in, so it comes in on its own.
        className="title-in focus-target m-0 text-xl font-semibold leading-7 sm:text-2xl sm:leading-8"
      >
        {interpolate(t.caseFile.title, { orderId })}
      </h1>
    </InHeader>
  )
}

function ordersPath(merchantId: string): string {
  return `/merchants/${encodeURIComponent(merchantId)}/orders`
}

/** The way back to the orders. It is there while the case loads too, so the line beside it does not jump when the case comes in. */
function CaseCrumb({ merchantId, orderId }: { merchantId: string; orderId: string }) {
  const { t } = useT()
  return (
    <InHeader slot="crumb">
      <nav aria-label={t.caseFile.back} className="text-[0.8125rem] leading-[1.125rem] text-muted">
        <Link to={ordersPath(merchantId)} className="text-brand underline">
          {t.caseFile.back}
        </Link>{' '}
        / <span>{orderId}</span>
      </nav>
    </InHeader>
  )
}

/** A decision is asked of the person: the finding waits for an answer, or the proposal needs one. */
function needsAnswerOf(finding: Finding | null, proposal: Proposal | null): boolean {
  return finding !== null && (finding.state === 'AWAITING_DETERMINATION' || proposal?.state === 'NEEDS_DETERMINATION')
}

/** The right-hand block: the decision on the proposal, the question to answer, or the note that nothing is due. */
function Rail({
  data,
  merchantId,
  onProposal,
  onRecorded,
  onRefused,
  decided,
  notice,
}: {
  data: CaseData
  merchantId: string
  onProposal: (next: Proposal) => void
  onRecorded: (result: DeterminationResult) => Promise<void>
  onRefused: () => Promise<boolean>
  /** How many times an answer came in while the page was open: each one takes the focus to the decision, as its form is gone. */
  decided: number
  notice: RailNotice | null
}) {
  const { t, lang } = useT()
  const r = t.caseFile.rail
  const { finding, proposal, order } = data
  const decision = order.determination
  const deferred = decision?.answer === 'DEFER'
  const question = decision && !deferred ? null : data.investigation?.result?.question
  const decisionRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (decided > 0) decisionRef.current?.focus()
  }, [decided])
  const noticeLine = notice && (
    <p role="alert" className="m-0 rounded-control bg-danger-bg px-3 py-2 text-[0.8125rem] text-danger">
      {notice === 'DECIDED_ELSEWHERE' ? t.caseFile.determination.decidedElsewhere : t.common.errors[notice]}
    </p>
  )
  const recorded = decision && (
    <>
      {/* Over the decision it speaks of, so it is in view with it. */}
      {notice === 'DECIDED_ELSEWHERE' && noticeLine}
      <div ref={decisionRef} tabIndex={-1} role="status" className="focus-target">
        <RecordedDecision decision={decision} conflict={finding?.linkConflict} />
      </div>
    </>
  )

  let body
  if (finding !== null && (deferred || needsAnswerOf(finding, proposal))) {
    body = (
      <>
        <SectionTitle>{r.determinationTitle}</SectionTitle>
        {recorded}
        <DeterminationForm key={String(deferred)} finding={finding} merchantId={merchantId} onRecorded={onRecorded} onRefused={onRefused} deferred={deferred} />
      </>
    )
  } else if (proposal) {
    body = (
      <>
        <SectionTitle>{r.title}</SectionTitle>
        {recorded}
        <ProposalDecision
          proposal={proposal}
          orderId={order.orderId}
          orderIds={finding ? ordersOfFinding(finding) : undefined}
          labels={finding?.labels}
          merchantId={merchantId}
          onChanged={onProposal}
          question={question && <RefText text={question[lang]} references={data.investigation?.references ?? []} />}
        />
      </>
    )
  } else {
    const waiting = finding?.waiting
    const graceEnds = order.graceEnds
    body = (
      <>
        <SectionTitle>{r.title}</SectionTitle>
        {recorded}
        <p className="m-0 text-sm font-semibold">{r.nothingToDo}</p>
        {finding?.state === 'WATCHING' && waiting && graceEnds && (
          <p className="m-0 text-[0.8125rem] text-muted">
            {waiting.recheckDate
              ? interpolate(r.watching, { graceEnds: formatDate(graceEnds), recheckDate: formatDate(waiting.recheckDate) })
              : interpolate(r.watchingNoDate, {
                  graceEnds: formatDate(graceEnds),
                  reason: waiting.noRecheckReason ? r.noRecheck[waiting.noRecheckReason] : '',
                })}
          </p>
        )}
        <Link to={`/merchants/${encodeURIComponent(merchantId)}/work`} className="text-[0.8125rem] font-medium text-accent hover:underline">
          {r.nothingNext}
        </Link>
      </>
    )
  }

  return (
    <aside aria-label={r.title} className="flex flex-col gap-3 rounded-card border border-rule bg-sheet px-[1.125rem] py-3.5">
      {body}
      {notice !== 'DECIDED_ELSEWHERE' && noticeLine}
    </aside>
  )
}

function CaseBody({ initial, merchantId }: { initial: CaseData; merchantId: string }) {
  const { t } = useT()
  const { client } = useSession()
  const [params, setParams] = useSearchParams()
  const counts = useNavCounts()
  const [order, setOrder] = useState<OrderDetail>(initial.order)
  const [finding, setFinding] = useState<Finding | null>(initial.finding)
  const [proposal, setProposal] = useState<Proposal | null>(initial.proposal)
  const [railNotice, setRailNotice] = useState<RailNotice | null>(null)
  const [decided, setDecided] = useState(0)
  const data: CaseData = { ...initial, order, finding, proposal }
  const c = t.caseFile
  // The card of tabs is one block: a tab change cross-fades its panel and eases the card to the panel's height.
  const [tabsRef, swapTabs] = useSwapScope()
  // So is the card on the right: an answer or a decision changes it in place (its state, who approved, the buttons).
  const [railRef, swapRail] = useSwapScope()

  const requested = params.get('tab')
  const tab: TabId = TABS.find((id) => id === requested) ?? 'summary'
  const kind = order.differenceType ?? finding?.differenceType ?? null
  // A proposal's state shows once, in the proposal card; while the card asks a question, or there is no proposal, the header
  // names the state. A waiting finding is named by its kind chip ("Tiền đang về"), and one put off by a person as deferred.
  const stateChip = order.determination?.answer === 'DEFER' ? (
    <ProposalStateBadge state="DEFERRED" />
  ) : proposal ? (
    needsAnswerOf(finding, proposal) ? <ProposalStateBadge state={proposal.state} /> : null
  ) : finding && finding.state !== 'WATCHING' ? (
    <FindingStateBadge state={finding.state} />
  ) : null
  const time = formatDateTime(order.orderTime)

  // What a person did moves the counts beside the menu's entries, which are read again.
  function changed(next: Proposal) {
    setProposal(next)
    // A redrafted proposal is a new one: the case keeps the ids of both, for its history.
    setOrder((o) => ({ ...o, proposalIds: [...new Set([...(o.proposalIds ?? []), next.proposalId])] }))
    setRailNotice(null)
    counts.refresh()
  }

  /**
   * The order is read again with its proposal, so the answer shows as it was stored, and everything changes once.
   * `result` is the answer recorded here; null when the API refused it, which changes the page only if someone else's
   * answer is the reason. Says whether the page changed.
   */
  async function readAgain(result: DeterminationResult | null): Promise<boolean> {
    let failed: ErrorCode | null = null
    const unread = (e: unknown) => {
      failed = e instanceof ApiError ? e.code : 'INTERNAL'
      return null
    }
    const next = await client.getOrder(merchantId, order.orderId).catch(unread)
    if (!result && (next?.determination?.recordedAt ?? null) === (order.determination?.recordedAt ?? null)) return false
    const now = result?.proposal ?? next?.proposal
    const read = now ? await client.getProposal(merchantId, now.proposalId).catch(unread) : null
    swapTabs(() =>
      swapRail(() => {
        setRailNotice(failed ?? (result ? null : 'DECIDED_ELSEWHERE'))
        if (next) setOrder(next)
        setFinding((f) => next?.findings[0] ?? (f && result && { ...f, state: result.findingState, proposalId: result.proposal?.proposalId ?? f.proposalId }))
        if (read) setProposal(read)
        setDecided((n) => n + 1)
      }),
    )
    counts.refresh()
    return true
  }

  return (
    <div className="flex flex-col gap-3">
      <CaseCrumb merchantId={merchantId} orderId={order.orderId} />
      <CaseTitle orderId={order.orderId} />
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        {kind && <KindBadge kind={kind} />}
        {stateChip}
        <span className="text-[0.8125rem] text-muted">
          {order.provider
            ? interpolate(c.contextWithProvider, { channel: partyName(t, order.channel), provider: partyName(t, order.provider), time })
            : interpolate(c.context, { channel: partyName(t, order.channel), time })}
        </span>
      </div>
      <div className="grid items-start gap-4 @min-[70rem]:grid-cols-[minmax(0,1fr)_16rem] @min-[75rem]:grid-cols-[minmax(0,1fr)_18rem] @min-[80rem]:grid-cols-[minmax(0,1fr)_21rem]">
        <div ref={tabsRef} className="order-2 min-w-0 rounded-card border border-rule bg-sheet px-[1.125rem] pt-1 @min-[70rem]:order-1">
          <Tabs
            label={c.tabsLabel}
            prefix={CASE_TABS}
            value={tab}
            onChange={(id) => swapTabs(() => setParams({ tab: id }), 'rise')}
            items={TABS.map((id) => ({ id, label: c.tabs[id] }))}
          />
          <div role="tabpanel" id={panelId(CASE_TABS)} aria-labelledby={tabId(CASE_TABS, tab)} className="py-4">
            <SwapProvider run={swapTabs}>
              {tab === 'summary' && <SummaryTab data={data} />}
              {tab === 'evidence' && <EvidenceTab data={data} />}
              {tab === 'investigation' && <InvestigationTab data={data} />}
              {tab === 'proposal' && <ProposalTab data={data} merchantId={merchantId} onProposal={(next) => swapRail(() => changed(next))} />}
              {tab === 'history' && <HistoryTab data={data} />}
            </SwapProvider>
          </div>
        </div>
        {/* Beside the tabs the card stays in view while the evidence scrolls, on a window tall enough to hold it whole. */}
        <div ref={railRef} className="order-1 min-w-0 @min-[70rem]:order-2 @min-[70rem]:[@media(min-height:40rem)]:sticky @min-[70rem]:top-0">
          <SwapProvider run={swapRail}>
            <Rail
              data={data}
              merchantId={merchantId}
              onProposal={changed}
              onRecorded={async (result) => void (await readAgain(result))}
              onRefused={() => readAgain(null)}
              decided={decided}
              notice={railNotice}
            />
          </SwapProvider>
        </div>
      </div>
    </div>
  )
}

/** One order as a case file: the conclusion, the evidence behind it, the AI's investigation, the proposal and its history. */
export function CaseScreen() {
  const { t } = useT()
  const { client } = useSession()
  const { merchantId = '', orderId = '' } = useParams()

  const load = useCallback(async (): Promise<CaseData> => {
    const order = await client.getOrder(merchantId, orderId)
    const [investigation, proposal, related, causes] = await Promise.all([
      order.latestInvestigation ? client.getInvestigation(merchantId, order.latestInvestigation.investigationId) : null,
      order.proposal ? client.getProposal(merchantId, order.proposal.proposalId) : null,
      order.relatedOrderIds[0] ? client.getOrder(merchantId, order.relatedOrderIds[0]).catch(() => null) : null,
      client
        .getRootCauses()
        .then((list) => list.data)
        .catch(() => null),
    ])
    return { order, finding: order.findings[0] ?? null, investigation, proposal, related, causes }
  }, [client, merchantId, orderId])
  const { state, retry } = useLoad(load, `case:${merchantId}:${orderId}`)

  if (state.status === 'loading')
    return (
      <>
        <CaseCrumb merchantId={merchantId} orderId={orderId} />
        <Loading shape="case" />
      </>
    )
  if (state.status === 'error') {
    if (state.code === 'NOT_FOUND')
      return (
        <>
          <CaseTitle orderId={orderId} />
          <EmptyState
            alert
            message={t.caseFile.notFound}
            action={
              <Link to={ordersPath(merchantId)} className={linkButtonClass}>
                <span className="cap-centre">{t.caseFile.backToOrders}</span>
              </Link>
            }
          />
        </>
      )
    return (
      <>
        <CaseTitle orderId={orderId} />
        <Failed message={t.caseFile.error} code={state.code} onRetry={retry} />
      </>
    )
  }
  return <CaseBody key={orderId} initial={state.data} merchantId={merchantId} />
}
