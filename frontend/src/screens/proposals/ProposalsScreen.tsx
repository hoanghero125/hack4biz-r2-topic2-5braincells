import { useCallback, useEffect, useId, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import type { ApiClient } from '../../api/client'
import type { Label, Proposal, ProposalState } from '../../api/types'
import { Button, IconButton } from '../../components/Button'
import { EmptyState } from '../../components/EmptyState'
import { Money } from '../../components/Money'
import { Panel } from '../../components/Panel'
import { Select } from '../../components/Select'
import { TableScroll, Td, Th, actionColumn, fillColumn, tableClass } from '../../components/Table'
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
import { ProposalDecision } from '../shared/ProposalDecision'
import { ProposalStateBadge } from '../shared/StateBadge'
import { actionSentence } from '../shared/actionSentence'
import { ACTION_ICON_CLASS, STEP_ICONS } from '../shared/actionIcon'

export const proposalsKey = (merchantId: string, everyone: boolean, state: ProposalState | null) => `proposals:${merchantId}:${everyone ? 'all' : 'mine'}:${state ?? ''}`

export async function loadProposals(client: ApiClient, merchantId: string, everyone: boolean, state: ProposalState | null): Promise<Loaded> {
  const [proposals, { orderOf, labelsOf }] = await Promise.all([
    client.getProposals(merchantId, everyone ? { state: state ?? undefined, pageSize: 100 } : { awaitingMe: true, pageSize: 100 }),
    readOrderCodes(client, merchantId),
  ])
  return { proposals: proposals.data, total: proposals.pagination.totalItems, orderOf, labelsOf }
}

interface Loaded {
  proposals: Proposal[]
  total: number
  /** Order code by finding id, to show which order a proposal is about. */
  orderOf: Map<string, string>
  /** Labels by finding id: the amount of a proposal carries the labels of its findings. */
  labelsOf: Map<string, Label[]>
}

/** A proposal that still waits for an approval: its review is the step at hand, shown as the filled button. */
function waitsForApproval(proposal: Proposal): boolean {
  return proposal.state === 'PROPOSED' || proposal.state === 'AWAITING_SECOND'
}

/** The labels of every finding a proposal rests on, each once. */
function proposalLabels(proposal: Proposal, labelsOf: Map<string, Label[]>): Label[] {
  return [...new Set(proposal.findingIds.flatMap((id) => labelsOf.get(id) ?? []))]
}

/** Every finding of the merchant, page after page, so a proposal can name its order. */
async function readOrderCodes(client: ApiClient, merchantId: string): Promise<{ orderOf: Map<string, string>; labelsOf: Map<string, Label[]> }> {
  const map = new Map<string, string>()
  const labels = new Map<string, Label[]>()
  for (let page = 1; page <= 50; page += 1) {
    const result = await client.getFindings(merchantId, { page, pageSize: 100 })
    for (const f of result.data) {
      if (f.orderId !== null) map.set(f.findingId, f.orderId)
      labels.set(f.findingId, f.labels)
    }
    if (page >= result.pagination.totalPages) break
  }
  return { orderOf: map, labelsOf: labels }
}

/** The proposals waiting for this user, or all of them by state; a side panel decides one. */
export function ProposalsScreen() {
  const { t } = useT()
  const { client } = useSession()
  const { merchantId = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const counts = useNavCounts()
  const narrow = useNarrow()
  // Beside the list only where its columns fit next to the panel; below that the panel is a drawer over the whole list.
  const belowWide = useBelowWide()
  const prefix = useId()
  const p = t.proposals
  const [selected, setSelected] = useState<{ proposal: Proposal; orderId: string | null; labels: Label[] } | null>(null)
  // The proposal whose button opened the panel. When the panel closes, focus goes back to that row's button; the
  // list may have reloaded meanwhile (a decision), so the button is looked up again once the list is back.
  const returnTo = useRef<string | null>(null)
  const tabPanel = useRef<HTMLDivElement>(null)
  function openPanel(proposal: Proposal, orderId: string | null, labels: Label[]) {
    returnTo.current = proposal.proposalId
    // Beside the list the panel takes width from it, so the change cross-fades; over the screen it is a sheet of its own.
    besideRun(() => setSelected({ proposal, orderId, labels }))
  }
  function closePanel() {
    besideRun(() => setSelected(null))
  }

  const everyone = params.get('view') === 'all'
  const asked = params.get('state')
  const state: ProposalState | null = everyone ? (Object.keys(t.caseFile.proposalStates).find((s) => s === asked) as ProposalState | undefined) ?? null : null

  const load = useCallback(() => loadProposals(client, merchantId, everyone, state), [client, merchantId, everyone, state])
  // The list and its panel are one block: a view or a state filter keeps the rows on show until the next ones are there, then cross-fades.
  const [areaRef, swapArea] = useSwapScope()
  const besideRun = (update: () => void) => (belowWide ? update() : swapArea(update))
  const { state: loaded, retry, stale } = useLoad(load, proposalsKey(merchantId, everyone, state), { keepPrevious: true, swap: swapArea })

  // After the panel closed and the list is on screen: the row's button, or the tab panel when the row is gone
  // (a decided proposal leaves the "waiting for me" list).
  useEffect(() => {
    if (selected !== null || loaded.status === 'loading' || returnTo.current === null) return
    const id = returnTo.current
    returnTo.current = null
    const button = [...(tabPanel.current?.querySelectorAll<HTMLElement>('[data-proposal]') ?? [])].find((el) => el.dataset.proposal === id)
    ;(button ?? tabPanel.current)?.focus()
  }, [selected, loaded])

  const mineCount = !everyone && loaded.status === 'ready' ? loaded.data.total : counts.proposals
  const items = [
    { id: 'mine', label: mineCount === null ? p.mine : `${p.mine} (${mineCount})` },
    { id: 'all', label: p.all },
  ]

  function choose(id: string) {
    swapArea(() => setParams(id === 'all' ? { view: 'all' } : {}), 'rise')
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
        message={everyone ? p.emptyAll : p.emptyMine}
        action={everyone ? undefined : <Button onClick={() => choose('all')}>{p.seeAll}</Button>}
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
            <li key={proposal.proposalId} className="flex flex-col gap-1 border-b border-rule py-2.5 last:border-b-0">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold">{orderLink(orderId)}</span>
                <ProposalStateBadge state={proposal.state} />
              </div>
              <span className="text-[0.8125rem]">{actionSentence(t, proposal)}</span>
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium">
                  <Money vnd={proposal.actionAmountVnd} labels={proposalLabels(proposal, labelsOf)} />
                  <span className="tnum ml-2 text-[0.8125rem] font-normal text-muted">
                    {interpolate(p.approvalsOf, { given: approved(proposal), required: proposal.approvalsRequired })}
                  </span>
                </span>
                <Button
                  variant={waitsForApproval(proposal) ? 'primary' : 'outline'}
                  aria-label={interpolate(p.viewFor, { orderId: orderId ?? t.common.emptyValue })}
                  data-proposal={proposal.proposalId}
                  onClick={() => openPanel(proposal, orderId, proposalLabels(proposal, labelsOf))}
                >
                  <STEP_ICONS.review className={ACTION_ICON_CLASS} />
                  {p.view}
                </Button>
              </div>
            </li>
          )
        })}
      </ul>
    ) : (
      <TableScroll plain label={p.tableLabel}>
        <table className={tableClass}>
          <thead>
            <tr>
              <Th className="w-px whitespace-nowrap">{p.columns.orderId}</Th>
              <Th className={fillColumn}>{p.columns.task}</Th>
              <Th align="right" className="whitespace-nowrap">{p.columns.amount}</Th>
              <Th align="right" className="hidden whitespace-nowrap @min-[80rem]:table-cell">{p.columns.approvals}</Th>
              <Th className="whitespace-nowrap">{p.columns.state}</Th>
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
                <tr key={proposal.proposalId} className="hover:bg-tint">
                  <Td className="whitespace-nowrap">{orderLink(orderId)}</Td>
                  <Td className={fillColumn}>
                    <OneLine text={task} />
                  </Td>
                  <Td num className="font-medium">
                    <Money vnd={proposal.actionAmountVnd} labels={proposalLabels(proposal, labelsOf)} />
                  </Td>
                  <Td num className="hidden @min-[80rem]:table-cell">
                    {interpolate(p.approvalsOf, { given, required: proposal.approvalsRequired })}
                  </Td>
                  <Td className="whitespace-nowrap"><ProposalStateBadge state={proposal.state} /></Td>
                  <Td className={`tnum hidden whitespace-nowrap ${beside ? '' : '@min-[80rem]:table-cell'}`}>{formatDateTime(proposal.createdAt)}</Td>
                  <Td className={actionColumn}>
                    <IconButton
                      label={p.view}
                      aria-label={interpolate(p.viewFor, { orderId: orderId ?? t.common.emptyValue })}
                      primary={waitsForApproval(proposal)}
                      icon={<STEP_ICONS.review className={ACTION_ICON_CLASS} />}
                      data-proposal={proposal.proposalId}
                      onClick={() => openPanel(proposal, orderId, proposalLabels(proposal, labelsOf))}
                    />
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
            <Tabs items={items} value={everyone ? 'all' : 'mine'} onChange={choose} label={p.viewsLabel} prefix={prefix} />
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
        <div ref={tabPanel} tabIndex={-1} aria-busy={stale} className="focus-target busy-dim" role="tabpanel" id={panelId(prefix)} aria-labelledby={tabId(prefix, everyone ? 'all' : 'mine')}>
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
              labels={selected.labels}
              merchantId={merchantId}
              onChanged={decided}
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
