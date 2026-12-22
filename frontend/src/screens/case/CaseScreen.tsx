import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { ApiError } from '../../api/client'
import type { DeterminationResult, ErrorCode, Finding, Proposal } from '../../api/types'
import { linkButtonClass } from '../../components/Button'
import { EmptyState } from '../../components/EmptyState'
import { Tabs, panelId, tabId } from '../../components/Tabs'
import { formatDate, formatDateTime } from '../../format'
import { interpolate, useT } from '../../i18n'
import { InHeader } from '../../layout/HeaderSlots'
import { SwapProvider, useSwapScope } from '../../motion'
import { useSession } from '../../session'
import { Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'
import { DeterminationForm } from '../shared/DeterminationForm'
import { KindBadge } from '../shared/KindBadge'
import { FindingStateBadge, ProposalStateBadge } from '../shared/StateBadge'
import { ProposalDecision } from '../shared/ProposalDecision'
import type { CaseData } from './caseData'
import { EvidenceTab } from './EvidenceTab'
import { HistoryTab } from './HistoryTab'
import { InvestigationTab } from './InvestigationTab'
import { ProposalTab } from './ProposalTab'
import { RefText } from './RefText'
import { SectionTitle } from './SectionTitle'
import { SummaryTab } from './SummaryTab'
import { partyName } from '../shared/partyName'

const TABS = ['summary', 'evidence', 'investigation', 'proposal', 'history'] as const
type TabId = (typeof TABS)[number]
const PREFIX = 'case'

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
  error,
}: {
  data: CaseData
  merchantId: string
  onProposal: (next: Proposal) => void
  onRecorded: (result: DeterminationResult) => void
  error: ErrorCode | null
}) {
  const { t, lang } = useT()
  const r = t.caseFile.rail
  const { finding, proposal, order } = data
  const question = data.investigation?.result?.question
  const needsAnswer = finding !== null && needsAnswerOf(finding, proposal)

  let body
  if (needsAnswer) {
    body = (
      <>
        <SectionTitle>{r.determinationTitle}</SectionTitle>
        <DeterminationForm finding={finding} merchantId={merchantId} onRecorded={onRecorded} />
      </>
    )
  } else if (proposal) {
    body = (
      <>
        <SectionTitle>{r.title}</SectionTitle>
        <ProposalDecision
          proposal={proposal}
          orderId={order.orderId}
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
      {error && (
        <p role="alert" className="m-0 rounded-control bg-danger-bg px-3 py-2 text-[0.8125rem] text-danger">
          {t.common.errors[error]}
        </p>
      )}
    </aside>
  )
}

function CaseBody({ initial, merchantId }: { initial: CaseData; merchantId: string }) {
  const { t } = useT()
  const { client } = useSession()
  const [params, setParams] = useSearchParams()
  const [finding, setFinding] = useState<Finding | null>(initial.finding)
  const [proposal, setProposal] = useState<Proposal | null>(initial.proposal)
  const [railError, setRailError] = useState<ErrorCode | null>(null)
  const data: CaseData = { ...initial, finding, proposal }
  const { order } = data
  const c = t.caseFile
  // The card of tabs is one block: a tab change cross-fades its panel and eases the card to the panel's height.
  const [tabsRef, swapTabs] = useSwapScope()
  // So is the card on the right: an answer or a decision changes it in place (its state, who approved, the buttons).
  const [railRef, swapRail] = useSwapScope()

  const requested = params.get('tab')
  const tab: TabId = TABS.find((id) => id === requested) ?? 'summary'
  const kind = order.differenceType ?? finding?.differenceType ?? null
  // A proposal's state shows once, in the proposal card; while the card asks a question, or there is no proposal, the header
  // names the state. A waiting finding is named by its kind chip ("Tiền đang về").
  const stateChip = proposal ? (
    needsAnswerOf(finding, proposal) ? <ProposalStateBadge state={proposal.state} /> : null
  ) : finding && finding.state !== 'WATCHING' ? (
    <FindingStateBadge state={finding.state} />
  ) : null
  const time = formatDateTime(order.orderTime)

  async function recorded(result: DeterminationResult) {
    swapRail(() => {
      setRailError(null)
      setFinding((f) => (f ? { ...f, state: result.findingState, proposalId: result.proposal?.proposalId ?? f.proposalId } : f))
    })
    if (!result.proposal) return
    try {
      const next = await client.getProposal(merchantId, result.proposal.proposalId)
      swapRail(() => setProposal(next))
    } catch (e) {
      swapRail(() => setRailError(e instanceof ApiError ? e.code : 'INTERNAL'))
    }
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
      <div className="grid items-start gap-4 @min-[70rem]:grid-cols-[minmax(0,1fr)_18rem] @min-[80rem]:grid-cols-[minmax(0,1fr)_21rem]">
        <div ref={tabsRef} className="order-2 min-w-0 rounded-card border border-rule bg-sheet px-[1.125rem] pt-1 @min-[70rem]:order-1">
          <Tabs
            label={c.tabsLabel}
            prefix={PREFIX}
            value={tab}
            onChange={(id) => swapTabs(() => setParams({ tab: id }), 'rise')}
            items={TABS.map((id) => ({ id, label: c.tabs[id] }))}
          />
          <div role="tabpanel" id={panelId(PREFIX)} aria-labelledby={tabId(PREFIX, tab)} className="py-4">
            <SwapProvider run={swapTabs}>
              {tab === 'summary' && <SummaryTab data={data} />}
              {tab === 'evidence' && <EvidenceTab data={data} />}
              {tab === 'investigation' && <InvestigationTab data={data} />}
              {tab === 'proposal' && <ProposalTab data={data} merchantId={merchantId} onProposal={(next) => swapRail(() => setProposal(next))} />}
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
              onProposal={(next) => setProposal(next)}
              onRecorded={(result) => void recorded(result)}
              error={railError}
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
