import { useBelowXl, useNarrow } from '../focus'
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { ApiError } from '../api/client'
import type { DifferenceType, ErrorCode, OrderSortBy, OrderSummary, Pagination, SortOrder } from '../api/types'
import { EmptyState } from '../components/EmptyState'
import { Button } from '../components/Button'
import { ChevronIcon } from '../components/Icons'
import { LabelChip, Money } from '../components/Money'
import { NativeSelect, Select, TextField } from '../components/Select'
import { TableScroll, Td, Th, compactTable, tableClass } from '../components/Table'
import { formatDate, formatTimestampDate } from '../format'
import { interpolate, useT } from '../i18n'
import { pick } from '../i18n/lookup'
import { SwapProvider, swapWindow, useSwapScope } from '../motion'
import { useSession } from '../session'
import { Loading } from './shared/states'
import { OrderDetailPanel } from './OrderDetailPanel'
import { StatusBadge } from './orderParts'
import { partyName } from './shared/partyName'

type ExceptionFilter = '' | 'true' | 'false'
/** The statuses an order can be filtered by, in the order of the list: what needs work first, then what does not. */
const STATUSES = ['LOSS', 'EXCESS', 'BOOKKEEPING', 'DELAY', 'NONE'] as const satisfies readonly DifferenceType[]
/** `DUE` is every order whose payment is due, whatever came of it: the orders a match rate is counted over. */
type StatusFilter = '' | 'DUE' | (typeof STATUSES)[number]

interface Query {
  orderId: string
  channel: string
  provider: string
  isException: ExceptionFilter
  status: StatusFilter
  page: number
  pageSize: number
  sortBy: OrderSortBy
  sortOrder: SortOrder
}

const INITIAL: Query = {
  orderId: '',
  channel: '',
  provider: '',
  isException: '',
  status: '',
  page: 1,
  pageSize: 25,
  // Ordered by exposure, the largest amount owed first. The sort is on the signed value, so money held for a customer
  // (negative) and exceptions with an exposure of zero come after the amounts owed. The date sorts stay one click away.
  sortBy: 'exposureVnd',
  sortOrder: 'DESC',
}

const PAGE_SIZES = [25, 50, 100]
/** The columns the table headers sort by, which are also the choices of the phone's sort list. */
const SORT_COLUMNS = [
  { by: 'differenceType', name: 'status' },
  { by: 'exposureVnd', name: 'exposure' },
  { by: 'amountDueVnd', name: 'contractualNet' },
  { by: 'expectedPayoutDate', name: 'expectedPayoutDate' },
  { by: 'orderTime', name: 'orderTime' },
] as const
const FILTER_DELAY_MS = 300

/** The filters that travel in the address by name; each is left out when it is not set. */
const FILTERS = ['orderId', 'channel', 'provider', 'isException', 'status'] as const

/** The order the list opens in under a status filter: the due orders open with the ones that do not match first. */
function defaultSort(status: StatusFilter): Pick<Query, 'sortBy' | 'sortOrder'> {
  return status === 'DUE' ? { sortBy: 'differenceType', sortOrder: 'ASC' } : { sortBy: INITIAL.sortBy, sortOrder: INITIAL.sortOrder }
}

/**
 * The filters, the sort and the page an address gives (`?orderId=…&channel=…&status=…&page=…`), so a figure elsewhere
 * can open the orders it is made of and Back finds the list as it was left. A value the list does not offer is left out.
 */
function queryOf(params: URLSearchParams): Query {
  const isException = params.get('isException')
  const asked = params.get('status')
  const status: StatusFilter = asked === 'DUE' ? 'DUE' : (STATUSES.find((s) => s === asked) ?? '')
  const fallback = defaultSort(status)
  const page = Number(params.get('page'))
  const pageSize = Number(params.get('pageSize'))
  const order = params.get('sortOrder')
  return {
    orderId: params.get('orderId')?.trim() ?? '',
    channel: params.get('channel')?.trim() ?? '',
    provider: params.get('provider')?.trim() ?? '',
    isException: isException === 'true' || isException === 'false' ? isException : '',
    status,
    page: Number.isInteger(page) && page >= 1 ? page : 1,
    pageSize: PAGE_SIZES.includes(pageSize) ? pageSize : INITIAL.pageSize,
    sortBy: SORT_COLUMNS.find((c) => c.by === params.get('sortBy'))?.by ?? fallback.sortBy,
    sortOrder: order === 'ASC' || order === 'DESC' ? order : fallback.sortOrder,
  }
}

/** The address of a query: only what differs from how the list opens. */
function paramsOf(query: Query): URLSearchParams {
  const params = new URLSearchParams()
  for (const name of FILTERS) if (query[name]) params.set(name, query[name])
  const fallback = defaultSort(query.status)
  if (query.page > 1) params.set('page', String(query.page))
  if (query.pageSize !== INITIAL.pageSize) params.set('pageSize', String(query.pageSize))
  if (query.sortBy !== fallback.sortBy || query.sortOrder !== fallback.sortOrder) {
    params.set('sortBy', query.sortBy)
    params.set('sortOrder', query.sortOrder)
  }
  return params
}

type Loaded =
  | { key: string; query: Query; rows: OrderSummary[]; pagination: Pagination }
  | { key: string; code: ErrorCode; status: number }

/** Routes keep one list per merchant: the key resets filters, paging and the open order. */
/** Hides a low-value column at the larger text sizes when the frame is too narrow for every column (the order panel shows what is hidden). */
const BIG_TEXT_NARROW_HIDDEN = 'big-text:@max-[74rem]:hidden'
/** The channel over the provider; a long name takes another line rather than being cut, and a long code breaks where it must. */
const CHANNEL_CELL = 'min-w-36 wrap-anywhere'

/** The filters whose choices come with the data keep one width, so nothing beside them moves when the choices arrive. */
const CHOICE_WIDTH = 'w-44'

/** Parts of the measures' provider keys that are not a provider, so no order can be asked for by them. */
const NOT_A_PROVIDER = new Set(['NO_PAYMENT', 'SEVERAL_PROVIDERS'])

export function OrdersScreen() {
  const { merchantId = '' } = useParams()
  return <OrdersView key={merchantId} merchantId={merchantId} />
}

function OrdersView({ merchantId }: { merchantId: string }) {
  const { t } = useT()
  const { client } = useSession()
  // The filters, sort and page live in the address; a change replaces the entry, so Back leaves the list in one step.
  const [params, setParams] = useSearchParams()
  const query = queryOf(params)
  const search = paramsOf(query).toString()
  const latest = useRef(query)
  const written = useRef(query.orderId)
  useLayoutEffect(() => {
    latest.current = query
  })
  const setQuery = useCallback(
    (change: (q: Query) => Query) => {
      const next = change(latest.current)
      latest.current = next
      written.current = next.orderId
      setParams(paramsOf(next), { replace: true })
    },
    [setParams],
  )
  const [codeText, setCodeText] = useState(query.orderId)
  const [reload, setReload] = useState(0)
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  // The open order belongs to the filtered list it was opened on: when a filter changes it closes (paging and sorting keep it).
  const [picked, setPicked] = useState<{ orderId: string; list: string } | null>(null)
  const opener = useRef<HTMLElement | null>(null)
  const tableArea = useRef<HTMLDivElement>(null)
  // The rows, their states and the panel beside them are one block: what arrives cross-fades into it (see src/motion.tsx).
  const [resultsRef, swapResults] = useSwapScope()

  // The channels and providers this business has, the choices of those two filters.
  const [known, setKnown] = useState<{ channels: string[]; providers: string[] }>({ channels: [], providers: [] })
  useEffect(() => {
    let cancelled = false
    const keys = (groupBy: 'CHANNEL' | 'PROVIDER') =>
      client.getMeasures(merchantId, groupBy).then(
        (sheet) => sheet.rows.map((row) => row.key).filter((key) => key !== '' && !NOT_A_PROVIDER.has(key)).sort(),
        () => [] as string[],
      )
    void Promise.all([keys('CHANNEL'), keys('PROVIDER')]).then(([channels, providers]) => {
      if (!cancelled) setKnown({ channels, providers })
    })
    return () => {
      cancelled = true
    }
  }, [client, merchantId])
  /** The choices of a filter; a value from the address that the business's list does not hold stays visible. */
  const choices = (codes: string[], chosen: string) => (chosen && !codes.includes(chosen) ? [...codes, chosen] : codes)

  // A code that arrives with the address (a link to this list) shows in the field.
  useEffect(() => {
    if (query.orderId === written.current) return
    written.current = query.orderId
    setCodeText(query.orderId)
  }, [query.orderId])
  // Typing an order code waits for a pause before asking the API, then returns to page 1.
  useEffect(() => {
    const handle = setTimeout(() => {
      const orderId = codeText.trim()
      if (orderId !== latest.current.orderId) setQuery((q) => ({ ...q, orderId, page: 1 }))
    }, FILTER_DELAY_MS)
    return () => clearTimeout(handle)
  }, [codeText, setQuery])

  const key = `${search}#${reload}`
  const list = FILTERS.map((name) => query[name]).join('|')
  // Dropped during render, so coming back to the same list later does not bring the panel back.
  if (picked !== null && picked.list !== list) setPicked(null)
  const selected = picked !== null && picked.list === list ? picked.orderId : null
  useEffect(() => {
    let cancelled = false
    const query = queryOf(new URLSearchParams(search))
    client
      .getOrders(merchantId, {
        orderId: query.orderId || undefined,
        channel: query.channel || undefined,
        provider: query.provider || undefined,
        isException: query.isException === '' ? undefined : query.isException === 'true',
        differenceType: query.status === 'DUE' ? undefined : query.status || undefined,
        isDue: query.status === 'DUE' || undefined,
        page: query.page,
        pageSize: query.pageSize,
        sortBy: query.sortBy,
        sortOrder: query.sortOrder,
      })
      .then((r) => {
        if (cancelled) return
        // An address can name a page past the last one; the list then shows the last page there is.
        if (r.data.length === 0 && r.pagination.totalItems > 0) return setQuery((q) => ({ ...q, page: r.pagination.totalPages }))
        swapResults(() => setLoaded({ key, query, rows: r.data, pagination: r.pagination }))
      })
      .catch((e: unknown) => !cancelled && swapResults(() => setLoaded(
          e instanceof ApiError
            ? { key, code: e.code, status: e.status }
            : { key, code: 'INTERNAL', status: 0 },
        )))
    return () => {
      cancelled = true
    }
  }, [client, merchantId, search, key, swapResults, setQuery])

  const o = t.orders
  const filtersActive = FILTERS.some((name) => query[name] !== '')
  const refreshing = loaded !== null && loaded.key !== key
  const emptyList = loaded !== null && 'rows' in loaded && loaded.rows.length === 0
  // With the panel open on a wide screen: columns take the width they need, and the low-value ones go (the channel and
  // provider cell, and the order date, which the panel shows).
  // Beside the table only from `xl` up; below it the panel is a sheet over a table that keeps every column.
  const belowXl = useBelowXl()
  // Below 560 px each order is a card: the table's columns would leave the money and the status out of view.
  const narrow = useNarrow()
  const beside = selected !== null && !belowXl
  const fit = (width: string) => (beside ? '' : width)
  // The order-date and channel columns are the first to go, only at the Large and Extra large text sizes and when the frame is narrower than 74 rem; at Default and Small every column stays and the table scrolls inside its box.
  const channelCol = beside ? 'hidden' : BIG_TEXT_NARROW_HIDDEN
  const showError = loaded !== null && 'code' in loaded && !refreshing

  function sortBy(column: OrderSortBy) {
    setQuery((q) => ({
      ...q,
      sortBy: column,
      sortOrder: q.sortBy === column && q.sortOrder === 'ASC' ? 'DESC' : 'ASC',
      page: 1,
    }))
  }
  function sortTo(column: OrderSortBy, order: SortOrder) {
    setQuery((q) => ({ ...q, sortBy: column, sortOrder: order, page: 1 }))
  }
  // What the exposure order means in words; shown only while it is the order of the rows on show, so it changes with them.
  const shownQuery = loaded !== null && 'query' in loaded ? loaded.query : query
  const asc = shownQuery.sortOrder === 'ASC'
  const sortNote =
    shownQuery.sortBy === 'exposureVnd'
      ? asc ? o.sort.exposureAscending : o.sort.exposureDescending
      : shownQuery.sortBy === 'differenceType'
        ? asc ? o.sort.statusAscending : o.sort.statusDescending
        : null
  const sortState = (column: OrderSortBy) => (query.sortBy === column ? (query.sortOrder === 'ASC' ? 'asc' : 'desc') : null)

  function resetFilters() {
    setCodeText('')
    setQuery((q) => ({ ...q, orderId: '', channel: '', provider: '', isException: '', status: '', page: 1 }))
  }

  /** Beside the list (from `xl`) the panel takes width from the table, so the change cross-fades in the block; over the screen it is a sheet. */
  function showPanel(next: { orderId: string; list: string } | null) {
    if (!belowXl) swapResults(() => setPicked(next))
    else if (next === null) swapWindow(() => setPicked(null))
    else setPicked(next)
  }

  function close() {
    showPanel(null)
    const el = opener.current
    // The row that opened the panel may have left the page; then focus goes to the table.
    if (el?.isConnected) el.focus()
    else tableArea.current?.focus()
  }

  return (
    <div className="flex min-h-0 flex-1 gap-3">
      <div className="flex min-h-0 min-w-0 flex-1 flex-col gap-3">
        <fieldset className="m-0 flex min-w-0 flex-wrap items-end gap-x-3 gap-y-2 border-0 p-0">
          <legend className="sr-only">{o.filters.legend}</legend>
          <TextField
            label={o.filters.orderId}
            placeholder={o.filters.orderIdPlaceholder}
            value={codeText}
            onChange={(e) => setCodeText(e.target.value)}
            className="w-full @min-[40rem]:w-48"
          />
          <Select label={o.filters.channel} className={CHOICE_WIDTH} value={query.channel} onChange={(e) => setQuery((q) => ({ ...q, channel: e.target.value, page: 1 }))}>
            <option value="">{o.filters.all}</option>
            {choices(known.channels, query.channel).map((code) => (
              <option key={code} value={code}>
                {partyName(t, code)}
              </option>
            ))}
          </Select>
          <Select label={o.filters.provider} className={CHOICE_WIDTH} value={query.provider} onChange={(e) => setQuery((q) => ({ ...q, provider: e.target.value, page: 1 }))}>
            <option value="">{o.filters.all}</option>
            {choices(known.providers, query.provider).map((code) => (
              <option key={code} value={code}>
                {partyName(t, code)}
              </option>
            ))}
          </Select>
          <Select
            label={o.filters.exceptions}
            value={query.isException}
            onChange={(e) => setQuery((q) => ({ ...q, isException: e.target.value as ExceptionFilter, page: 1 }))}
          >
            <option value="">{o.filters.all}</option>
            <option value="true">{o.filters.exceptionsOnly}</option>
            <option value="false">{o.filters.withoutExceptions}</option>
          </Select>
          <Select
            label={o.filters.status}
            value={query.status}
            onChange={(e) => setQuery((q) => ({ ...q, status: e.target.value as StatusFilter, page: 1 }))}
          >
            <option value="">{o.filters.all}</option>
            <option value="DUE">{o.filters.due}</option>
            {STATUSES.map((status) => (
              <option key={status} value={status}>
                {t.common.kinds[status]}
              </option>
            ))}
          </Select>
          {filtersActive && !emptyList && <Button onClick={resetFilters}>{o.filters.reset}</Button>}
        </fieldset>

        {narrow && loaded && 'rows' in loaded && loaded.rows.length > 0 && (
          <Select
            label={o.sort.label}
            value={`${query.sortBy}:${query.sortOrder}`}
            onChange={(e) => {
              const [column, order] = e.target.value.split(':')
              sortTo(column as OrderSortBy, order as SortOrder)
            }}
          >
            {SORT_COLUMNS.flatMap((column) =>
              (['DESC', 'ASC'] as const).map((order) => (
                <option key={`${column.by}:${order}`} value={`${column.by}:${order}`}>
                  {o.table.columns[column.name]} ({order === 'ASC' ? o.sort.ascending : o.sort.descending})
                </option>
              )),
            )}
          </Select>
        )}

        <div ref={resultsRef} className="flex min-w-0 flex-col gap-3">
        {(loaded === null || (refreshing && 'code' in loaded)) && (
          <div className="rounded-card border border-rule bg-sheet p-1">
            <Loading shape="table" columns={7} rows={8} label={o.states.loading} />
          </div>
        )}
        {showError && (
          <div role="alert" className="flex flex-wrap items-center gap-3 rounded-control bg-danger-bg px-3 py-2 text-danger">
            <div>
              <p className="font-semibold">{o.states.error}</p>
              <p>{t.common.errors[loaded.code]}</p>
            </div>
            {(loaded.status === 0 || loaded.status >= 500) && (
              <Button onClick={() => setReload((n) => n + 1)}>{t.common.retry}</Button>
            )}
          </div>
        )}

        {emptyList && (
          <EmptyState
            message={filtersActive ? o.states.empty : o.states.emptyNoFilter}
            action={filtersActive ? <Button onClick={resetFilters}>{o.filters.reset}</Button> : undefined}
          />
        )}

        {loaded && 'rows' in loaded && loaded.rows.length > 0 && (
          <>
            {/* The frame is as tall as its rows. With the panel open on a wide screen the table gives it room by dropping the columns of least value. */}
            {sortNote && (
              <p id="orders-sort-note" className="m-0 text-xs text-muted">
                {sortNote}
              </p>
            )}
            <div className={`busy-dim flex min-w-0 gap-4 ${beside ? 'items-start' : 'flex-col'}`} aria-busy={refreshing}>
              {narrow ? (
                <div ref={tableArea} tabIndex={-1} className="focus-target min-w-0 flex-1">
                  <ul aria-label={o.table.caption} className={`m-0 list-none rounded-card border border-rule bg-sheet p-0 ${refreshing ? 'opacity-60' : ''}`}>
                    {loaded.rows.map((row) => (
                      <OrderCard
                        key={row.orderId}
                        row={row}
                        merchantId={merchantId}
                        selected={row.orderId === selected}
                        onOpen={(el) => {
                          opener.current = el
                          showPanel({ orderId: row.orderId, list })
                        }}
                      />
                    ))}
                  </ul>
                </div>
              ) : (
                <TableScroll label={o.table.caption} ref={tableArea}>
                  <table aria-describedby={sortNote ? 'orders-sort-note' : undefined} className={`${tableClass} ${compactTable} ${beside ? 'min-w-0' : ''} ${refreshing ? 'opacity-60' : ''}`}>
                    <caption className="sr-only">{o.table.caption}</caption>
                    <thead>
                      <tr>
                        <Th tight={beside} className={fit('@min-[48rem]/table:w-[12%]')}>{o.table.columns.orderId}</Th>
                        <Th tight={beside} className={fit('@min-[48rem]/table:w-[12%]')} sort={sortState('differenceType')} onSort={() => sortBy('differenceType')}>
                          {o.table.columns.status}
                        </Th>
                        <Th tight={beside} className={fit('@min-[48rem]/table:w-[14%]')} align="right" sort={sortState('exposureVnd')} onSort={() => sortBy('exposureVnd')}>
                          {o.table.columns.exposure}
                        </Th>
                        <Th tight={beside} className={fit('@min-[48rem]/table:w-[14%]')} align="right" sort={sortState('amountDueVnd')} onSort={() => sortBy('amountDueVnd')}>
                          {o.table.columns.contractualNet}
                        </Th>
                        <Th tight={beside} className={fit('@min-[48rem]/table:w-[13%]')} sort={sortState('expectedPayoutDate')} onSort={() => sortBy('expectedPayoutDate')}>
                          {o.table.columns.expectedPayoutDate}
                        </Th>
                        <Th className={`${fit('@min-[48rem]/table:w-[11%]')} ${channelCol}`} sort={sortState('orderTime')} onSort={() => sortBy('orderTime')}>
                          {o.table.columns.orderTime}
                        </Th>
                        <Th className={`${CHANNEL_CELL} ${channelCol}`}>{o.table.columns.channelProvider}</Th>
                      </tr>
                    </thead>
                    <tbody>
                      {loaded.rows.map((row) => (
                        <OrderRow
                          key={row.orderId}
                          row={row}
                          merchantId={merchantId}
                          selected={row.orderId === selected}
                          panelOpen={beside}
                          onOpen={(el) => {
                            opener.current = el
                            showPanel({ orderId: row.orderId, list })
                          }}
                        />
                      ))}
                    </tbody>
                  </table>
                </TableScroll>
              )}
              {selected && (
                // What arrives in the panel cross-fades with the block beside the table (over the screen it changes at once, see src/motion.tsx).
                <SwapProvider run={swapResults}>
                  <OrderDetailPanel client={client} merchantId={merchantId} orderId={selected} onClose={close} />
                </SwapProvider>
              )}
            </div>

            <div role="group" aria-label={o.paging.label} className="flex flex-wrap items-center gap-x-4 gap-y-2 text-[0.8125rem]">
              <span className="tnum text-muted">
                {interpolate(o.paging.showing, {
                  from: (loaded.pagination.page - 1) * loaded.pagination.pageSize + 1,
                  to: Math.min(loaded.pagination.page * loaded.pagination.pageSize, loaded.pagination.totalItems),
                  total: loaded.pagination.totalItems,
                })}
              </span>
              <span className="flex items-center gap-1.5">
                <Button
                  disabled={loaded.pagination.page <= 1}
                  onClick={() => setQuery((q) => ({ ...q, page: q.page - 1 }))}
                >
                  <ChevronIcon direction="left" />
                  {o.paging.previous}
                </Button>
                <span className="tnum px-1 font-medium">
                  {interpolate(o.paging.pageOf, { page: loaded.pagination.page, totalPages: loaded.pagination.totalPages })}
                </span>
                <Button
                  disabled={loaded.pagination.page >= loaded.pagination.totalPages}
                  onClick={() => setQuery((q) => ({ ...q, page: q.page + 1 }))}
                >
                  {o.paging.next}
                  <ChevronIcon direction="right" />
                </Button>
              </span>
              <span className="ml-auto flex items-center gap-2">
                <label htmlFor="orders-page-size" className="text-muted">
                  {o.paging.pageSize}
                </label>
                <NativeSelect
                  id="orders-page-size"
                  value={query.pageSize}
                  onChange={(e) => setQuery((q) => ({ ...q, pageSize: Number(e.target.value), page: 1 }))}
                >
                  {PAGE_SIZES.map((n) => (
                    <option key={n} value={n}>
                      {n}
                    </option>
                  ))}
                </NativeSelect>
              </span>
            </div>
          </>
        )}
        </div>
      </div>
    </div>
  )
}

function Dash({ reason }: { reason?: { label: string; explanation: string } }) {
  const { t } = useT()
  if (!reason) return <span className="text-muted">{t.common.emptyValue}</span>
  return (
    <span title={reason.explanation} className="text-muted">
      {t.common.emptyValue}
      <span className="sr-only">{interpolate(t.orders.table.emptyValueReason, { reason: reason.label })}</span>
    </span>
  )
}

function OrderRow({
  row,
  merchantId,
  selected,
  panelOpen,
  onOpen,
}: {
  row: OrderSummary
  merchantId: string
  selected: boolean
  /** Some row's panel is open: the cells of least value are dropped on a wide screen. */
  panelOpen: boolean
  onOpen: (el: HTMLElement) => void
}) {
  const { t } = useT()
  // A matched order owes nothing: its exposure stays blank, where a zero on an exception row is a fact.
  const noExposure = row.differenceType === 'NONE' && row.exposureVnd === 0
  const reason = row.blankReason ? pick(t.orders.blankReasons, row.blankReason, t.orders.unknownBlankReason) : undefined
  const labels = row.labels
  const nowrap = 'whitespace-nowrap'
  const lowCol = panelOpen ? 'hidden' : BIG_TEXT_NARROW_HIDDEN
  return (
    <tr
      tabIndex={-1}
      aria-current={selected ? 'true' : undefined}
      onClick={(e) => {
        // The order id is a link to the case file, and the keyboard control opens the panel itself.
        if ((e.target as HTMLElement).closest('a, button')) return
        onOpen(e.currentTarget)
      }}
      className={`cursor-pointer focus-target ${selected ? 'bg-accent-soft [&_.text-muted]:text-text' : 'hover:bg-tint'}`}
    >
      <Td tight={panelOpen} className={nowrap}>
        <Link
          to={`/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(row.orderId)}`}
          className="min-h-6 rounded-sm font-semibold text-brand underline-offset-2 hover:underline"
        >
          {row.orderId}
        </Link>
        {/* Clicking the row opens the panel with the mouse; this control is the same step for the keyboard and for a screen reader. */}
        <button
          type="button"
          aria-label={interpolate(t.orders.table.openDetail, { orderId: row.orderId })}
          onClick={(e) => onOpen(e.currentTarget)}
          className="sr-only focus:not-sr-only focus:ml-2 focus:rounded-control focus:border focus:border-accent focus:bg-sheet focus:px-2 focus:text-xs focus:text-accent"
        >
          {t.orders.table.detailShort}
        </button>
      </Td>
      {/* The status is one chip in a column of its own (see KindBadge for the rule). */}
      <Td tight={panelOpen} className={nowrap}>
        <StatusBadge order={row} compact />
      </Td>
      {/* Label tags sit before the amount they qualify (see Money). With no figure in the row they keep the same
          place, before the blank, so a tag is always in the amount column and never beside the status. */}
      <Td num tight={panelOpen}>
        {row.exposureVnd === null || noExposure ? (
          <span className="inline-flex items-center justify-end gap-x-1.5">
            {row.amountDueVnd === null && [...new Set(labels)].map((label) => <LabelChip key={label} label={label} />)}
            {row.exposureVnd === null && <Dash reason={{ label: t.orders.status.notAssessed, explanation: t.orders.status.notAssessedHint }} />}
          </span>
        ) : (
          <span className="inline-flex items-center justify-end gap-2">
            {row.exposureVnd < 0 && <span className="text-xs text-muted">{t.orders.table.heldForCustomer}</span>}
            <Money vnd={Math.abs(row.exposureVnd)} labels={labels} />
          </span>
        )}
      </Td>
      <Td num tight={panelOpen} className="font-medium">
        {/* The amount due of the case file; blank only where the case has none either. */}
        {row.amountDueVnd === null ? <Dash reason={reason} /> : <Money vnd={row.amountDueVnd} labels={labels} />}
      </Td>
      <Td tight={panelOpen} className="tnum">
        {row.expectedPayoutDate !== null ? (
          formatDate(row.expectedPayoutDate)
        ) : reason ? (
          // A blank date says why in its place, on two lines where needed.
          <span title={reason.explanation} className="block min-w-28 text-xs leading-4 text-muted">
            {reason.label}
          </span>
        ) : (
          <Dash />
        )}
      </Td>
      <Td className={`tnum ${nowrap} ${lowCol}`}>{formatTimestampDate(row.orderTime)}</Td>
      {/* The channel, then the provider under it in a quieter tone, as on Receivables. */}
      <Td className={`${CHANNEL_CELL} ${lowCol}`}>
        {partyName(t, row.channel)}
        {row.provider && (
          <>
            <span className="sr-only"> · </span>
            <span className="block text-xs leading-4 text-muted">{partyName(t, row.provider)}</span>
          </>
        )}
      </Td>
    </tr>
  )
}

/** One order on a phone: the id with its status, the exposure with its labels, the expected date, and the way to open the detail. */
function OrderCard({
  row,
  merchantId,
  selected,
  onOpen,
}: {
  row: OrderSummary
  merchantId: string
  selected: boolean
  onOpen: (el: HTMLElement) => void
}) {
  const { t } = useT()
  const c = t.orders.table.columns
  const noExposure = row.differenceType === 'NONE' && row.exposureVnd === 0
  const labels = row.labels
  // The open card sits on the tinted selection, where the muted grey is too pale to read.
  const quiet = selected ? 'text-text' : 'text-muted'
  const reason = row.blankReason ? pick(t.orders.blankReasons, row.blankReason, t.orders.unknownBlankReason) : undefined
  return (
    <li
      aria-current={selected ? 'true' : undefined}
      className={`flex flex-col gap-1.5 border-b border-rule px-3 py-2.5 last:border-b-0 ${selected ? 'bg-accent-soft' : ''}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
        <Link
          to={`/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(row.orderId)}`}
          className="min-h-6 rounded-sm text-[0.8125rem] font-semibold text-brand underline-offset-2 hover:underline"
        >
          {row.orderId}
        </Link>
        <span className="flex flex-wrap items-center justify-end gap-1">
          <StatusBadge order={row} />
          {labels.length > 0 && (row.exposureVnd === null || noExposure) && labels.map((label, i) => <LabelChip key={`${label}-${i}`} label={label} />)}
        </span>
      </div>
      {row.exposureVnd !== null && !noExposure && (
        <div className="flex flex-wrap items-baseline justify-between gap-x-2 text-[0.8125rem]">
          <span className={quiet}>
            {c.exposure}
            {row.exposureVnd < 0 && <span className="ml-1 text-xs">({t.orders.table.heldForCustomer})</span>}
          </span>
          <span className="ml-auto">
            <Money vnd={Math.abs(row.exposureVnd)} labels={labels} />
          </span>
        </div>
      )}
      <div className="flex items-baseline justify-between gap-2 text-[0.8125rem]">
        <span className={quiet}>{c.expectedPayoutDate}</span>
        <span className="tnum">
          {row.expectedPayoutDate === null ? (
            // As in the table: the reason stands in the date's place; a dash only when there is none.
            reason ? <span className={`text-xs ${quiet}`}>{reason.label}</span> : t.common.emptyValue
          ) : (
            formatDate(row.expectedPayoutDate)
          )}
        </span>
      </div>
      <div className="flex items-baseline justify-between gap-2 text-[0.8125rem]">
        <span className={quiet}>{c.orderTime}</span>
        <span className="tnum">{formatTimestampDate(row.orderTime)}</span>
      </div>
      <div className="flex justify-end">
        <Button
          variant="outline"
          aria-label={interpolate(t.orders.table.openDetail, { orderId: row.orderId })}
          onClick={(e) => onOpen(e.currentTarget)}
        >
          {t.orders.table.detailShort}
        </Button>
      </div>
    </li>
  )
}
