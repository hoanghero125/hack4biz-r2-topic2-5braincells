import { useCallback, useId } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import type { ApiClient } from '../../api/client'
import type { DifferenceType, Finding, FindingState } from '../../api/types'
import { Button } from '../../components/Button'
import { Money } from '../../components/Money'
import { Tabs, panelId, tabId } from '../../components/Tabs'
import { counted, interpolate, useT } from '../../i18n'
import { useSwapScope } from '../../motion'
import { useSession } from '../../session'
import { EmptyToOrders, Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'
import { WorkTable, causeName, useWorkReferences } from '../shared/WorkTable'

type Kind = Extract<DifferenceType, 'EXCESS' | 'LOSS' | 'BOOKKEEPING'>
const KINDS: Kind[] = ['EXCESS', 'LOSS', 'BOOKKEEPING']
/** Rows on one page of the list. */
const PAGE_SIZE = 25

interface Loaded {
  rows: Finding[]
  total: number
}

/**
 * One page of the list that runs through the findings awaiting a decision and then the proposed ones.
 * The API pages each state by itself, so a page of the joined list may need parts of two API pages.
 */
export const workKey = (merchantId: string, kind: Kind | null, page: number) => `work:${merchantId}:${kind ?? 'ALL'}:${page}`

export async function loadPage(client: ApiClient, merchantId: string, kind: Kind | null, page: number): Promise<Loaded> {
  const differenceType = kind ?? undefined
  const cache = new Map<string, ReturnType<ApiClient['getFindings']>>()
  const read = (state: FindingState, n: number) => {
    const key = `${state}-${n}`
    const hit = cache.get(key)
    if (hit) return hit
    const call = client.getFindings(merchantId, { state, differenceType, page: n, pageSize: PAGE_SIZE })
    cache.set(key, call)
    return call
  }
  const slice = async (state: FindingState, lo: number, hi: number): Promise<Finding[]> => {
    if (hi <= lo) return []
    const first = Math.floor(lo / PAGE_SIZE) + 1
    const last = Math.floor((hi - 1) / PAGE_SIZE) + 1
    const pages: Finding[] = []
    for (let n = first; n <= last; n += 1) pages.push(...(await read(state, n)).data)
    const offset = lo - (first - 1) * PAGE_SIZE
    return pages.slice(offset, offset + (hi - lo))
  }

  const [awaiting, proposed] = await Promise.all([read('AWAITING_DETERMINATION', 1), read('PROPOSED', 1)])
  const a = awaiting.pagination.totalItems
  const p = proposed.pagination.totalItems
  const from = (page - 1) * PAGE_SIZE
  const to = page * PAGE_SIZE
  const [first, second] = await Promise.all([
    slice('AWAITING_DETERMINATION', from, Math.min(to, a)),
    slice('PROPOSED', Math.max(from - a, 0), Math.max(to - a, 0)),
  ])
  return { rows: [...first, ...second], total: a + p }
}

/** Everything that waits for a person: awaiting a decision first, then proposed; the records of the whole business below. */
export function WorkScreen() {
  const { t, lang } = useT()
  const { client } = useSession()
  const { merchantId = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const prefix = useId()
  const w = t.work

  const requested = params.get('kind')
  const kind: Kind | null = KINDS.find((k) => k === requested) ?? null
  const asked = Number(params.get('page'))
  const page = Number.isInteger(asked) && asked >= 1 ? asked : 1

  // The card of the list is one block: a tab or a page keeps the rows on show until the next ones are there, then cross-fades to them.
  const [cardRef, swapCard] = useSwapScope<HTMLElement>()
  const load = useCallback(() => loadPage(client, merchantId, kind, page), [client, merchantId, kind, page])
  const list = useLoad(load, workKey(merchantId, kind, page), { keepPrevious: true, swap: swapCard })
  const references = useWorkReferences(client, merchantId)
  const loadOpen = useCallback(() => client.getFindings(merchantId, { state: 'OPEN', pageSize: 100 }), [client, merchantId])
  const open = useLoad(loadOpen, `work-open:${merchantId}`)

  const items = [
    { id: 'ALL', label: t.overview.work.tabAll },
    ...KINDS.map((k) => ({ id: k, label: t.common.kinds[k] })),
  ]
  const tab = kind ?? 'ALL'

  function choose(id: string) {
    swapCard(() => setParams(id === 'ALL' ? {} : { kind: id }), 'rise')
  }
  function go(next: number) {
    const copy = new URLSearchParams(params)
    copy.set('page', String(next))
    swapCard(() => setParams(copy))
  }

  let body
  if (list.state.status === 'error' || references.state.status === 'error') {
    const failed = list.state.status === 'error' ? list.state : references.state.status === 'error' ? references.state : null
    body = (
      <Failed
        message={w.error}
        code={failed?.code}
        onRetry={() => {
          list.retry()
          references.retry()
        }}
      />
    )
  } else if (list.state.status === 'loading' || references.state.status === 'loading') {
    body = <Loading shape="table" columns={5} rows={6} />
  } else {
    const { rows, total } = list.state.data
    const pages = Math.max(1, Math.ceil(total / PAGE_SIZE))
    body =
      rows.length === 0 ? (
        <EmptyToOrders message={w.empty} merchantId={merchantId} />
      ) : (
        <>
          <WorkTable merchantId={merchantId} rows={rows} proposals={references.state.data.proposals} causes={references.state.data.causes} lang={lang} showKind={kind === null} />
          <div role="group" aria-label={w.pagerLabel} className="flex flex-wrap items-center justify-between gap-3 pt-3 text-[0.8125rem]">
            <span className="text-muted">{counted(total, w.countOne, w.count)}</span>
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
      )
  }

  const causes = references.state.status === 'ready' ? references.state.data.causes : []
  // The records under the list wait for it, so they never stand where its rows are about to come.
  const listed = list.state.status !== 'loading' && references.state.status !== 'loading'
  const openRows = listed && open.state.status === 'ready' ? open.state.data.data : []

  return (
    <div className="flex flex-col gap-4">
      <section ref={cardRef} className="rounded-card border border-rule bg-sheet px-[1.125rem] py-3.5">
        <div className="mb-2.5">
          <Tabs items={items} value={tab} onChange={choose} label={t.work.tabsLabel} prefix={prefix} />
        </div>
        <div role="tabpanel" id={panelId(prefix)} aria-labelledby={tabId(prefix, tab)} aria-busy={list.stale} className="busy-dim">
          {body}
        </div>
      </section>

      {open.state.status === 'error' && <Failed message={w.open.error} code={open.state.code} onRetry={open.retry} />}
      {openRows.length > 0 && (
        <details className="rounded-card border border-rule bg-sheet px-[1.125rem] py-3">
          <summary className="cursor-pointer text-sm font-semibold">
            {w.open.title} · {counted(openRows.length, w.open.countOne, w.open.count)}
          </summary>
          <p className="mb-2 mt-2 text-[0.8125rem] text-muted">{w.open.note}</p>
          <ul className="m-0 list-none p-0">
            {openRows.map((f) => (
              <li key={f.findingId} className="flex flex-wrap items-center justify-between gap-3 border-b border-rule py-2 text-sm last:border-b-0">
                <span>{causeName(t, lang, f.rootCause, causes.find((c) => c.code === f.rootCause), t.overview.work.unknownCause)}</span>
                <span className="text-[0.8125rem]">
                  <span className="text-muted">{w.open.explained}: </span>
                  {f.explainedAmountVnd === null ? t.common.emptyValue : <Money vnd={f.explainedAmountVnd} labels={f.labels} />}
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  )
}
