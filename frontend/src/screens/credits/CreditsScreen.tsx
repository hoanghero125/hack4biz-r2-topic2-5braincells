import { useCallback, useId, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import type { CreditStatus, UnmatchedCreditSummary } from '../../api/types'
import { Button } from '../../components/Button'
import { EmptyState } from '../../components/EmptyState'
import { Tabs, panelId, tabId } from '../../components/Tabs'
import { counted, interpolate, useT } from '../../i18n'
import { useSwapScope } from '../../motion'
import { useSession } from '../../session'
import { Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'
import { moneyText } from '../../components/Money'
import { BooksTable } from './BooksTable'
import { CreditsTable, type Patch } from './CreditsTable'

const STATUSES: CreditStatus[] = ['OPEN', 'CONFIRMED', 'NO_MATCH']
const TABS = [...STATUSES, 'books'] as const
type Tab = (typeof TABS)[number]
/** Rows on one page of the list. */
const PAGE_SIZE = 25

/**
 * The credits on the bank statement that no order is tied to, each with the orders that may fit it and the accountant's
 * decision; and, beside them, the orders the books recorded as received with no credit behind them.
 */
export function CreditsScreen() {
  const { merchantId = '' } = useParams()
  return <CreditsView key={merchantId} merchantId={merchantId} />
}

function CreditsView({ merchantId }: { merchantId: string }) {
  const { t } = useT()
  const [params, setParams] = useSearchParams()
  const prefix = useId()
  const asked = params.get('tab')
  const tab: Tab = TABS.find((candidate) => candidate === asked) ?? 'OPEN'
  const items = TABS.map((id) => ({ id, label: t.credits.tabs[id] }))
  const [cardRef, swapCard] = useSwapScope<HTMLElement>()

  return (
    <section ref={cardRef} className="min-w-0 rounded-card border border-rule bg-sheet px-[1.125rem] py-3.5">
      <Tabs items={items} value={tab} onChange={(id) => swapCard(() => setParams(id === 'OPEN' ? {} : { tab: id }), 'rise')} label={t.credits.tabsLabel} prefix={prefix} />
      <div role="tabpanel" id={panelId(prefix)} aria-labelledby={tabId(prefix, tab)} className="pt-3.5">
        {tab === 'books' ? <BooksPanel merchantId={merchantId} /> : <CreditsPanel key={tab} merchantId={merchantId} status={tab} swap={swapCard} />}
      </div>
    </section>
  )
}

function CreditsPanel({ merchantId, status, swap }: { merchantId: string; status: CreditStatus; swap: ReturnType<typeof useSwapScope<HTMLElement>>[1] }) {
  const { t } = useT()
  const { client } = useSession()
  const [params, setParams] = useSearchParams()
  const c = t.credits
  const asked = Number(params.get('page'))
  const page = Number.isInteger(asked) && asked >= 1 ? asked : 1
  const load = useCallback(() => client.getUnmatchedCredits(merchantId, { status, page, pageSize: PAGE_SIZE }), [client, merchantId, status, page])
  const list = useLoad(load, `credits:${merchantId}:${status}:${page}`, { keepPrevious: true, swap })
  // A decision changes the row on show at once; the row stays until the page is read again, so the list does not jump.
  const [patches, setPatches] = useState<Record<string, Patch>>({})
  const [summary, setSummary] = useState<UnmatchedCreditSummary | null>(null)

  const changed = useCallback(
    (patch: Patch) => {
      setPatches((p) => ({ ...p, [patch.credit.statementLineId]: patch }))
      client.getUnmatchedCredits(merchantId, { status: 'OPEN', pageSize: 1 }).then((p) => setSummary(p.summary), () => undefined)
    },
    [client, merchantId],
  )

  if (list.state.status === 'error') return <Failed message={c.error} code={list.state.code} onRetry={list.retry} />
  if (list.state.status === 'loading') return <Loading shape="table" columns={5} rows={5} label={c.loading} />

  const { data, pagination, summary: loaded } = list.state.data
  const shown = summary ?? loaded
  const pages = Math.max(1, pagination.totalPages)
  const go = (next: number) => {
    const copy = new URLSearchParams(params)
    copy.set('page', String(next))
    swap(() => setParams(copy))
  }

  return (
    <div aria-busy={list.stale} className="busy-dim flex flex-col gap-3">
      <p className="m-0 max-w-3xl text-[0.8125rem] text-muted">{c.intro}</p>
      <p className="m-0 text-sm font-medium" data-credits-summary>
        {shown.openCount > 0 ? interpolate(c.summary, { count: shown.openCount, amount: moneyText(shown.openAmountVnd) }) : c.summaryNone}
      </p>
      {data.length === 0 ? (
        <EmptyState message={c.empty[status]} />
      ) : (
        <>
          <CreditsTable merchantId={merchantId} rows={data} patches={patches} onChanged={changed} />
          <div role="group" aria-label={c.pagerLabel} className="flex flex-wrap items-center justify-between gap-3 pt-1 text-[0.8125rem]">
            <span className="text-muted">{counted(pagination.totalItems, c.countOne, c.count)}</span>
            <div className="flex items-center gap-2">
              <Button disabled={page <= 1} onClick={() => go(page - 1)}>
                {t.orders.paging.previous}
              </Button>
              <span className="tnum">{interpolate(t.orders.paging.pageOf, { page, totalPages: pages })}</span>
              <Button disabled={page >= pages} onClick={() => go(page + 1)}>
                {t.orders.paging.next}
              </Button>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

function BooksPanel({ merchantId }: { merchantId: string }) {
  const { client } = useSession()
  const load = useCallback(() => client.getBooksWithoutCredit(merchantId), [client, merchantId])
  const list = useLoad(load, `books-without-credit:${merchantId}`)
  return <BooksTable merchantId={merchantId} state={list.state} retry={list.retry} />
}
