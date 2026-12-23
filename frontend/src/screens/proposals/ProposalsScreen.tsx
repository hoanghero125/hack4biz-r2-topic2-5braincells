import { useCallback, useEffect, useId, useRef, useState, type MouseEvent } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import type { ApiClient } from '../../api/client'
import type { Label, Proposal, ProposalState, SortOrder } from '../../api/types'
import { Button, IconButton } from '../../components/Button'
import { EmptyState } from '../../components/EmptyState'
import { Money } from '../../components/Money'
import { Panel } from '../../components/Panel'
import { Select } from '../../components/Select'
import { TableScroll, Td, Th, actionColumn, fillColumn, share, tableClass } from '../../components/Table'
import { Tabs, panelId, tabId } from '../../components/Tabs'
import { OneLine } from '../../components/Tooltip'
import { useBelowWide, useNarrow } from '../../focus'
import { formatDateTime } from '../../format'
import { interpolate, useT } from '../../i18n'
import { useNavCounts } from '../../layout/NavCounts'
import { Swap, SwapProvider, useSwapScope } from '../../motion'
import { useSession } from '../../session'
import { Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'
import { ProposalDecision, decisionBlock, type DecisionBlock } from '../shared/ProposalDecision'
import { CaseStageBadge, ProposalStateBadge } from '../shared/StateBadge'
import { actionSentence } from '../shared/actionSentence'
import { ACTION_ICON_CLASS, STEP_ICONS } from '../shared/actionIcon'
import { internalWords } from '../shared/internalWork'
import { ordersOfFinding } from '../shared/pair'

/** Waiting for me, every case not closed yet (oldest first by default), or every proposal by state. */
type View = 'mine' | 'open' | 'all'
const VIEWS: View[] = ['mine', 'open', 'all']

export const proposalsKey = (merchantId: string, view: View, state: ProposalState | null, order: SortOrder) =>
  `proposals:${merchantId}:${view}:${view === 'all' ? (state ?? '') : ''}:${view === 'open' ? order : ''}`

export async function loadProposals(client: ApiClient, merchantId: string, view: View, state: ProposalState | null, order: SortOrder): Promise<Loaded> {
  const query =
    view === 'all'
      ? { state: state ?? undefined, pageSize: 100 }
      : view === 'open'
        ? { open: true, sortBy: 'daysOpen' as const, sortOrder: order, pageSize: 100 }
        : { awaitingMe: true, pageSize: 100 }
  const [proposals, { orderOf, ordersOf, labelsOf }] = await Promise.all([
    client.getProposals(merchantId, query),
    readOrderCodes(client, merchantId),
  ])
  return { proposals: view === 'mine' ? byPriority(proposals.data, [...ordersOf.keys()]) : proposals.data, total: proposals.pagination.totalItems, orderOf, ordersOf, labelsOf }
}

interface Loaded {
  proposals: Proposal[]
  total: number
  /** Order code by finding id, to show which order a proposal is about. */
  orderOf: Map<string, string>
  /** Every order by finding id: two when one payment is linked to two orders. */
  ordersOf: Map<string, string[]>
  /** Labels by finding id: the amount of a proposal carries the labels of its findings. */
  labelsOf: Map<string, Label[]>
}

/**
 * The same three actions on every row, in the same places: open the case, approve, reject. An action the person
 * cannot take on this row stays in its place, dimmed, and says why. Approve and Reject open the proposal with its
 * confirmation already asking, so every decision still goes through the same check and dialog.
 */
function RowActions({
  proposal,
  orderId,
  block,
  asCard,
  onCase,
  onAsk,
}: {
  proposal: Proposal
  orderId: string | null
  block: DecisionBlock | null
  asCard: boolean
  onCase: (() => void) | null
  onAsk: (ask: 'approve' | 'reject') => void
}) {
  const { t } = useT()
  const p = t.proposals
  const a = p.rowActions
  const why = block === null ? undefined : p.unavailable[block]
  const name = (action: string) => interpolate(a.for, { action, orderId: orderId ?? t.common.emptyValue })
  const items = [
    { key: 'case', label: a.openCase, Icon: STEP_ICONS.openCase, primary: false, reason: onCase ? undefined : p.unavailable.decided, run: () => onCase?.() },
    { key: 'approve', label: a.approve, Icon: STEP_ICONS.approve, primary: block === null, reason: why, run: () => onAsk('approve') },
    { key: 'reject', label: a.reject, Icon: STEP_ICONS.reject, primary: false, reason: why, run: () => onAsk('reject') },
  ]
  return (
    <span className={`inline-flex items-center gap-1.5 ${asCard ? 'flex-wrap' : ''}`}>
      {items.map(({ key, label, Icon, primary, reason, run }) => {
        // The first button carries the proposal id, so focus comes back to its row when the panel closes.
        const mark = key === 'case' ? { 'data-proposal': proposal.proposalId } : {}
        return asCard ? (
          <Button key={key} variant={primary ? 'primary' : 'outline'} disabled={reason !== undefined} title={reason} aria-label={name(label)} onClick={run} {...mark}>
            <Icon className={ACTION_ICON_CLASS} />
            {label}
          </Button>
        ) : (
          <IconButton key={key} label={label} aria-label={name(label)} primary={primary} unavailable={reason} icon={<Icon className={ACTION_ICON_CLASS} />} onClick={run} {...mark} />
        )
      })}
    </span>
  )
}

/** The labels of every finding a proposal rests on, each once. */
function proposalLabels(proposal: Proposal, labelsOf: Map<string, Label[]>): Label[] {
  return [...new Set(proposal.findingIds.flatMap((id) => labelsOf.get(id) ?? []))]
}

/** In the order of the To do list, customer money first: the place of each proposal's first finding; ties keep the API's order. */
function byPriority(proposals: Proposal[], findingIds: string[]): Proposal[] {
  const place = new Map(findingIds.map((id, i) => [id, i]))
  const rank = (p: Proposal) => Math.min(...p.findingIds.map((id) => place.get(id) ?? place.size), place.size)
  return [...proposals].sort((a, b) => rank(a) - rank(b))
}

/** Every finding of the merchant, page after page, so a proposal can name its order. */
async function readOrderCodes(client: ApiClient, merchantId: string): Promise<Pick<Loaded, 'orderOf' | 'ordersOf' | 'labelsOf'>> {
  const map = new Map<string, string>()
  const orders = new Map<string, string[]>()
  const labels = new Map<string, Label[]>()
  for (let page = 1; page <= 50; page += 1) {
    const result = await client.getFindings(merchantId, { page, pageSize: 100 })
    for (const f of result.data) {
      if (f.orderId !== null) map.set(f.findingId, f.orderId)
      orders.set(f.findingId, ordersOfFinding(f))
      labels.set(f.findingId, f.labels)
    }
    if (page >= result.pagination.totalPages) break
  }
  return { orderOf: map, ordersOf: orders, labelsOf: labels }
}

/** The proposals waiting for this user, or all of them by state; a side panel decides one. */
export function ProposalsScreen() {
  const { t } = useT()
  const { client, user, meta } = useSession()
  const navigate = useNavigate()
  const { merchantId = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const counts = useNavCounts()
  const narrow = useNarrow()
  // Beside the list only where its columns fit next to the panel; below that the panel is a drawer over the whole list.
  const belowWide = useBelowWide()
  const prefix = useId()
  const p = t.proposals
  const [selected, setSelected] = useState<{ proposal: Proposal; orderId: string | null; labels: Label[]; ask?: 'approve' | 'reject' } | null>(null)
  // The proposal whose button opened the panel. When the panel closes, focus goes back to that row's button; the
  // list may have reloaded meanwhile (a decision), so the button is looked up again once the list is back.
  const returnTo = useRef<string | null>(null)
  const tabPanel = useRef<HTMLDivElement>(null)
  function openPanel(proposal: Proposal, orderId: string | null, labels: Label[], ask?: 'approve' | 'reject') {
    returnTo.current = proposal.proposalId
    // Beside the list the panel takes width from it, so the change cross-fades; over the screen it is a sheet of its own.
    besideRun(() => setSelected({ proposal, orderId, labels, ask }))
  }
  function closePanel() {
    besideRun(() => setSelected(null))
  }

  const view: View = VIEWS.find((v) => v === params.get('view')) ?? 'mine'
  const everyone = view === 'all'
  const openView = view === 'open'
  const asked = params.get('state')
  const state: ProposalState | null = everyone ? (Object.keys(t.caseFile.proposalStates).find((s) => s === asked) as ProposalState | undefined) ?? null : null
  // The open cases list the longest open first; a press on the column heading turns the order round.
  const order: SortOrder = params.get('order') === 'asc' ? 'ASC' : 'DESC'

  const load = useCallback(() => loadProposals(client, merchantId, view, state, order), [client, merchantId, view, state, order])
  // The list and its panel are one block: a view or a state filter keeps the rows on show until the next ones are there, then cross-fades.
  const [areaRef, swapArea] = useSwapScope()
  const besideRun = (update: () => void) => (belowWide ? update() : swapArea(update))
  const { state: loaded, retry, stale } = useLoad(load, proposalsKey(merchantId, view, state, order), { keepPrevious: true, swap: swapArea })

  // After the panel closed and the list is on screen: the row's button, or the tab panel when the row is gone
  // (a decided proposal leaves the "waiting for me" list).
  useEffect(() => {
    if (selected !== null || loaded.status === 'loading' || returnTo.current === null) return
    const id = returnTo.current
    returnTo.current = null
    const button = [...(tabPanel.current?.querySelectorAll<HTMLElement>('[data-proposal]') ?? [])].find((el) => el.dataset.proposal === id)
    ;(button ?? tabPanel.current)?.focus()
  }, [selected, loaded])

  const mineCount = view === 'mine' && loaded.status === 'ready' ? loaded.data.total : counts.proposals
  const items = [
    { id: 'mine', label: mineCount === null ? p.mine : `${p.mine} (${mineCount})` },
    { id: 'open', label: p.open },
    { id: 'all', label: p.all },
  ]

  function choose(id: string) {
    swapArea(() => setParams(id === 'mine' ? {} : { view: id }), 'rise')
  }
  function flipOrder() {
    swapArea(() => setParams(order === 'DESC' ? { view: 'open', order: 'asc' } : { view: 'open' }))
  }
  function chooseState(value: string) {
    swapArea(() => setParams(value === '' ? { view: 'all' } : { view: 'all', state: value }))
  }
  function decided(next: Proposal) {
    setSelected((s) => (s ? { ...s, proposal: next } : s))
    retry()
    counts.refresh()
  }

  const beside = selected !== null && !belowWide
  // The order id in the title never breaks inside; it moves whole to the next line.
  const [titleBefore = '', titleAfter = ''] = p.panel.title.split('{orderId}')
  const panelTitle = (
    <>
      {titleBefore}
      <span className="inline-block break-normal whitespace-nowrap" data-order-id>
        {selected?.orderId ?? t.common.emptyValue}
      </span>
      {titleAfter}
    </>
  )

  let body
  if (loaded.status === 'loading') body = <Loading shape="table" columns={6} rows={5} />
  else if (loaded.status === 'error') body = <Failed message={p.error} code={loaded.code} onRetry={retry} />
  else if (loaded.data.proposals.length === 0) body = (
      <EmptyState
        message={everyone ? p.emptyAll : openView ? p.emptyOpen : p.emptyMine}
        action={view === 'mine' ? <Button onClick={() => choose('all')}>{p.seeAll}</Button> : undefined}
      />
    )
  else {
    const { proposals, orderOf, labelsOf } = loaded.data
    const approved = (proposal: Proposal) => proposal.approvalsGiven.filter((a) => a.decision === 'APPROVE').length
    // The order id opens the case file, as it does in every other list; the button stays the row's one action.
    const orderLink = (orderId: string | null) =>
      orderId === null ? (
        t.common.emptyValue
      ) : (
        <Link
          to={`/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(orderId)}`}
          className="font-semibold text-brand underline-offset-2 hover:underline"
        >
          {orderId}
        </Link>
      )
    body = narrow ? (
      // Below 560 px each proposal is a stacked row: order and state on top, the task, then amount, approvals and the action.
      <ul aria-label={p.tableLabel} className="m-0 list-none p-0">
        {proposals.map((proposal) => {
          const orderId = orderOf.get(proposal.findingIds[0] ?? '') ?? null
          return (
            // A press on the card, not on a link or button in it, opens the proposal to read it.
            <li key={proposal.proposalId} onClick={(e: MouseEvent<HTMLElement>) => { if (!(e.target as HTMLElement).closest('a, button')) openPanel(proposal, orderId, proposalLabels(proposal, labelsOf)) }} className="flex cursor-pointer flex-col gap-1 border-b border-rule py-2.5 last:border-b-0">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold">{orderLink(orderId)}</span>
                {openView && proposal.lifecycle ? <CaseStageBadge stage={proposal.lifecycle} internal={internalWords(t, proposal)} /> : <ProposalStateBadge state={proposal.state} internal={internalWords(t, proposal)} />}
              </div>
              <span className="text-[0.8125rem]">{actionSentence(t, proposal)}</span>
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium">
                  <Money vnd={proposal.actionAmountVnd} labels={proposalLabels(proposal, labelsOf)} />
                  <span className="tnum ml-2 text-[0.8125rem] font-normal text-muted">
                    {openView
                      ? interpolate(p.daysOpen, { n: proposal.daysOpen })
                      : interpolate(p.approvalsOf, { given: approved(proposal), required: proposal.approvalsRequired })}
                  </span>
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5 pt-0.5"><RowActions proposal={proposal} orderId={orderId} block={decisionBlock(proposal, user, meta?.availability.writesStored !== false)} asCard={true} onCase={orderId === null ? null : () => navigate(`/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(orderId)}?tab=proposal`)} onAsk={(ask) => openPanel(proposal, orderId, proposalLabels(proposal, labelsOf), ask)} /></div>
            </li>
          )
        })}
      </ul>
    ) : (
      <TableScroll plain label={p.tableLabel}>
        <table className={tableClass}>
          <thead>
            <tr>
              {/* Each column has its share of the width, so the columns spread evenly across the table. */}
              <Th className={`${share.m} whitespace-nowrap`}>{p.columns.orderId}</Th>
              <Th className={fillColumn}>{p.columns.task}</Th>
              <Th align="right" className={`${share.m} whitespace-nowrap`}>{p.columns.amount}</Th>
              {/* In a narrow table box the state chip already says how far the approvals are; from 44 rem the count shows too. */}
              {openView ? (
                // In a narrow table box the days stand under the stage chip; from 44 rem they have their column.
                <Th align="right" className={`${share.m} hidden whitespace-nowrap @min-[44rem]/table:table-cell`} sort={order === 'ASC' ? 'asc' : 'desc'} onSort={flipOrder}>
                  {p.columns.daysOpen}
                </Th>
              ) : (
                <Th align="right" className={`${share.s} hidden whitespace-nowrap @min-[44rem]/table:table-cell`}>{p.columns.approvals}</Th>
              )}
              <Th className={`${share.m} whitespace-nowrap`}>{openView ? p.columns.stage : p.columns.state}</Th>
              <Th className={`hidden whitespace-nowrap ${beside ? '' : '@min-[80rem]:table-cell'}`}>{p.columns.created}</Th>
              <Th className={actionColumn}>{p.columns.action}</Th>
            </tr>
          </thead>
          <tbody>
            {proposals.map((proposal) => {
              const orderId = orderOf.get(proposal.findingIds[0] ?? '') ?? null
              const given = approved(proposal)
              const task = actionSentence(t, proposal)
              return (
                // A press on the row, not on a link or button in it, opens the proposal to read it.
                <tr key={proposal.proposalId} onClick={(e: MouseEvent<HTMLElement>) => { if (!(e.target as HTMLElement).closest('a, button')) openPanel(proposal, orderId, proposalLabels(proposal, labelsOf)) }} className="cursor-pointer hover:bg-tint">
                  <Td className="whitespace-nowrap">{orderLink(orderId)}</Td>
                  <Td className={fillColumn}>
                    <OneLine text={task} />
                  </Td>
                  <Td num className="font-medium">
                    <Money vnd={proposal.actionAmountVnd} labels={proposalLabels(proposal, labelsOf)} />
                  </Td>
                  {openView ? (
                    <Td num className="hidden @min-[44rem]/table:table-cell">{interpolate(p.daysOpen, { n: proposal.daysOpen })}</Td>
                  ) : (
                    <Td num className="hidden @min-[44rem]/table:table-cell">
                      {interpolate(p.approvalsOf, { given, required: proposal.approvalsRequired })}
                    </Td>
                  )}
                  <Td className="whitespace-nowrap">
                    {openView && proposal.lifecycle ? <CaseStageBadge stage={proposal.lifecycle} internal={internalWords(t, proposal)} /> : <ProposalStateBadge state={proposal.state} internal={internalWords(t, proposal)} />}
                    {openView && (
                      <span className="tnum block text-xs text-muted @min-[44rem]/table:hidden">{interpolate(p.daysOpen, { n: proposal.daysOpen })}</span>
                    )}
                  </Td>
                  <Td className={`tnum hidden whitespace-nowrap ${beside ? '' : '@min-[80rem]:table-cell'}`}>{formatDateTime(proposal.createdAt)}</Td>
                  <Td className={actionColumn}>
                    <RowActions proposal={proposal} orderId={orderId} block={decisionBlock(proposal, user, meta?.availability.writesStored !== false)} asCard={false} onCase={orderId === null ? null : () => navigate(`/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(orderId)}?tab=proposal`)} onAsk={(ask) => openPanel(proposal, orderId, proposalLabels(proposal, labelsOf), ask)} />
                  </Td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </TableScroll>
    )
  }

  return (
    <div ref={areaRef} className={`flex min-h-0 gap-4 ${beside ? 'items-start' : 'flex-col'}`}>
      <SwapProvider run={swapArea}>
      <section className="min-w-0 flex-1 rounded-card border border-rule bg-sheet px-[1.125rem] py-3.5">
        <div className="mb-2.5 flex flex-wrap items-end justify-between gap-3">
          <div className="min-w-0 flex-1">
            <Tabs items={items} value={view} onChange={choose} label={p.viewsLabel} prefix={prefix} />
          </div>
          {everyone && (
            <Select label={p.stateFilter} value={state ?? ''} onChange={(e) => chooseState(e.target.value)}>
              <option value="">{p.anyState}</option>
              {Object.entries(t.caseFile.proposalStates).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          )}
        </div>
        <div ref={tabPanel} tabIndex={-1} aria-busy={stale} className="focus-target busy-dim" role="tabpanel" id={panelId(prefix)} aria-labelledby={tabId(prefix, view)}>
          {body}
        </div>
      </section>
      {selected && (
        <Panel
          title={panelTitle}
          closeLabel={p.panel.close}
          onClose={closePanel}
          from="wide"
        >
          {/* A decision changes the panel in place; the panel may be a sheet over the screen, so it is a block of its own. */}
          <Swap>
            <ProposalDecision
              key={selected.proposal.proposalId}
              proposal={selected.proposal}
              orderId={selected.orderId}
              orderIds={loaded.status === 'ready' ? loaded.data.ordersOf.get(selected.proposal.findingIds[0] ?? '') : undefined}
              labels={selected.labels}
              merchantId={merchantId}
              onChanged={decided}
              ask={selected.ask}
              draftTo={selected.orderId ? `/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(selected.orderId)}?tab=proposal` : '?'}
            />
          </Swap>
          {selected.orderId && (
            <p className="mb-0 mt-3 text-[0.8125rem]">
              <Link
                to={`/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(selected.orderId)}`}
                className="text-brand underline"
              >
                {p.panel.openCase}{' '}
                <span className="inline-block break-normal whitespace-nowrap" data-order-id>
                  {selected.orderId}
                </span>
              </Link>
            </p>
          )}
        </Panel>
      )}
      </SwapProvider>
    </div>
  )
}
