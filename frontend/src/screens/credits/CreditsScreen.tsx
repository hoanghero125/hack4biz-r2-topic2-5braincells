import { useCallback, useEffect, useId, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import type { CreditStatus, UnmatchedCreditSummary } from '../../api/types'
import { Button } from '../../components/Button'
import { EmptyState } from '../../components/EmptyState'
import { Tabs, panelId, tabId } from '../../components/Tabs'
import { counted, interpolate, useT } from '../../i18n'
import { useSwapScope } from '../../motion'
import { useNavCounts } from '../../layout/NavCounts'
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
  const { client } = useSession()
  const [cardRef, swapCard] = useSwapScope<HTMLElement>()
  // One response carries the four counts shown on the tabs; a decision reads them again.
  const [summary, setSummary] = useState<UnmatchedCreditSummary | null>(null)
  const { refresh } = useNavCounts()
  const readSummary = useCallback(
    () => client.getUnmatchedCredits(merchantId, { status: 'OPEN', pageSize: 1 }).then((p) => setSummary(p.summary), () => undefined),
    [client, merchantId],
  )
  const decided = useCallback(() => {
    refresh()
    return readSummary()
  }, [refresh, readSummary])
  useEffect(() => {
    void readSummary()
  }, [readSummary])
  const countOf: Record<Tab, number | undefined> = {
    OPEN: summary?.openCount,
    CONFIRMED: summary?.confirmedCount,
    NO_MATCH: summary?.noMatchCount,
    books: summary?.bookedWithoutCreditCount,
  }
  const items = TABS.map((id) => ({ id, label: countOf[id] === undefined ? t.credits.tabs[id] : `${t.credits.tabs[id]} (${countOf[id]})` }))

  return (
    <section ref={cardRef} className="min-w-0 rounded-card border border-rule bg-sheet px-[1.125rem] py-3.5">
      <Tabs items={items} value={tab} onChange={(id) => swapCard(() => setParams(id === 'OPEN' ? {} : { tab: id }), 'rise')} label={t.credits.tabsLabel} prefix={prefix} />
      <div role="tabpanel" id={panelId(prefix)} aria-labelledby={tabId(prefix, tab)} className="pt-3.5">
        {tab === 'books' ? <BooksPanel merchantId={merchantId} /> : <CreditsPanel key={tab} merchantId={merchantId} status={tab} swap={swapCard} summary={summary} onDecided={decided} />}
      </div>
    </section>
  )
}

function CreditsPanel({
  merchantId,
  status,
  swap,
  summary,
  onDecided,
}: {
  merchantId: string
  status: CreditStatus
  swap: ReturnType<typeof useSwapScope<HTMLElement>>[1]
  summary: UnmatchedCreditSummary | null
  onDecided: () => Promise<void>
}) {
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

  const changed = useCallback(
    (patch: Patch) => {
      setPatches((p) => ({ ...p, [patch.credit.statementLineId]: patch }))
      void onDecided()
    },
    [onDecided],
  )

  if (list.state.status === 'error') return <Failed message={c.error} code={list.state.code} onRetry={list.retry} />
  if (list.state.status === 'loading') return <Loading shape="table" columns={5} rows={5} label={c.loading} />

  const { data, pagination, summary: loaded } = list.state.data
  const shown = summary ?? loaded
  const none = data.length === 0
  const pages = Math.max(1, pagination.totalPages)
  const go = (next: number) => {
    const copy = new URLSearchParams(params)
    copy.set('page', String(next))
    swap(() => setParams(copy))
  }

  return (
    <div aria-busy={list.stale} className="busy-dim flex flex-col gap-3">
      <p className="m-0 max-w-3xl text-[0.8125rem] text-muted">{c.intro}</p>
      {shown.openCount > 0 && (
        <p className="m-0 text-sm font-medium" data-credits-summary>
          {interpolate(c.summary, { count: shown.openCount, amount: moneyText(shown.openAmountVnd) })}
        </p>
      )}
      {none ? (
        // A credit marked "no order fits" has found none, so the sentence about every credit is not said then.
        status !== 'OPEN' ? (
          <EmptyState message={c.empty[status]} />
        ) : (
          <EmptyState
            message={shown.noMatchCount > 0 ? c.noneOpen : c.empty.OPEN}
            action={
              <Link to={`/merchants/${merchantId}/work`} className="text-[0.8125rem] font-medium text-accent hover:underline">
                {c.toWork}
              </Link>
            }
          />
        )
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
