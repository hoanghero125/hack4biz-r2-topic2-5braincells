import { useBelowXl, useNarrow } from '../focus'
import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { ApiError } from '../api/client'
import type { DifferenceType, ErrorCode, OrderSortBy, OrderSummary, Pagination, SortOrder } from '../api/types'
import { EmptyState } from '../components/EmptyState'
import { Button } from '../components/Button'
import { ChevronIcon } from '../components/Icons'
import { LabelChip, Money } from '../components/Money'
import { NativeSelect, Select, TextField } from '../components/Select'
import { TableScroll, Td, Th, tableClass } from '../components/Table'
import { OneLine } from '../components/Tooltip'
import { formatDate, formatTimestampDate } from '../format'
import { interpolate, useT } from '../i18n'
import { pick } from '../i18n/lookup'
import { SwapProvider, swapWindow, useSwapScope } from '../motion'
import { useSession } from '../session'
import { Loading } from './shared/states'
import { OrderDetailPanel } from './OrderDetailPanel'
import { StatusBadge } from './orderParts'
import { partyCode, partyName } from './shared/partyName'

type ExceptionFilter = '' | 'true' | 'false'
/** The statuses an order can be filtered by, in the order of the list: what needs work first, then what does not. */
const STATUSES = ['LOSS', 'EXCESS', 'BOOKKEEPING', 'DELAY', 'NONE'] as const satisfies readonly DifferenceType[]
/** `DUE` is every order whose payment is due, whatever came of it: the orders a match rate is counted over. */
type StatusFilter = '' | 'DUE' | (typeof STATUSES)[number]

interface Query {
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
  { by: 'contractualNetVnd', name: 'contractualNet' },
  { by: 'expectedPayoutDate', name: 'expectedPayoutDate' },
  { by: 'orderTime', name: 'orderTime' },
] as const
const FILTER_DELAY_MS = 300

/**
 * The filters an address gives (`?channel=…&provider=…&isException=…&status=…`), so a figure elsewhere can open the
 * orders it is made of. A value the list does not offer is left out.
 */
function queryOf(search: string): Query {
  const params = new URLSearchParams(search)
  const isException = params.get('isException')
  const status = params.get('status')
  const due = status === 'DUE'
  return {
    ...INITIAL,
    // The due orders open with the ones that do not match first.
    ...(due && { sortBy: 'differenceType', sortOrder: 'ASC' }),
    channel: params.get('channel')?.trim() ?? '',
    provider: params.get('provider')?.trim() ?? '',
    isException: isException === 'true' || isException === 'false' ? isException : '',
    status: due ? 'DUE' : (STATUSES.find((s) => s === status) ?? ''),
  }
}

type Loaded =
  | { key: string; query: Query; rows: OrderSummary[]; pagination: Pagination }
  | { key: string; code: ErrorCode; status: number }

/** Routes keep one list per merchant: the key resets filters, paging and the open order. */
/** Hides a low-value column at the larger text sizes when the frame is too narrow for every column (the order panel shows what is hidden). */
const BIG_TEXT_NARROW_HIDDEN = 'big-text:@max-[74rem]:hidden'
/** The channel and provider take the width the figures leave, never less than 8 rem; what does not fit ends in an ellipsis. */
const CHANNEL_CELL = 'w-full min-w-32 max-w-0'

export function OrdersScreen() {
  const { merchantId = '' } = useParams()
  // A new address (another business, or a link with other filters) starts the list again from what it gives.
  const { search } = useLocation()
  return <OrdersView key={`${merchantId}${search}`} merchantId={merchantId} search={search} />
}

function OrdersView({ merchantId, search }: { merchantId: string; search: string }) {
  const { t } = useT()
  const { client } = useSession()
  const [query, setQuery] = useState<Query>(() => queryOf(search))
  // The fields show the names the screens use; a code from the address shows as its name
  const [channelText, setChannelText] = useState(() => (query.channel ? partyName(t, query.channel) : ''))
  const [providerText, setProviderText] = useState(() => (query.provider ? partyName(t, query.provider) : ''))
  const [reload, setReload] = useState(0)
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  // The open order belongs to the filtered list it was opened on: when a filter changes it closes (paging and sorting keep it).
  const [picked, setPicked] = useState<{ orderId: string; list: string } | null>(null)
  const opener = useRef<HTMLElement | null>(null)
  const tableArea = useRef<HTMLDivElement>(null)
  // The rows, their states and the panel beside them are one block: what arrives cross-fades into it (see src/motion.tsx).
  const [resultsRef, swapResults] = useSwapScope()

  // The channels and providers this business has, offered as suggestions under the two text filters. Typing stays
  // free (a name or code the list does not hold simply finds nothing); when the list cannot be read the fields work as before.
  const [known, setKnown] = useState<{ channels: string[]; providers: string[] }>({ channels: [], providers: [] })
  useEffect(() => {
    let cancelled = false
    const keys = (groupBy: 'CHANNEL' | 'PROVIDER') =>
      client.getMeasures(merchantId, groupBy).then(
        (sheet) => sheet.rows.map((row) => row.key).filter((key) => key !== '').sort(),
        () => [] as string[],
      )
    void Promise.all([keys('CHANNEL'), keys('PROVIDER')]).then(([channels, providers]) => {
      if (!cancelled) setKnown({ channels, providers })
    })
    return () => {
      cancelled = true
    }
  }, [client, merchantId])

  // Typing in a text filter waits for a pause before asking the API, then returns to page 1.
  useEffect(() => {
    const handle = setTimeout(() => {
      const channel = partyCode('channel', channelText)
      setQuery((q) => (q.channel === channel ? q : { ...q, channel, page: 1 }))
    }, FILTER_DELAY_MS)
    return () => clearTimeout(handle)
  }, [channelText])
  useEffect(() => {
    const handle = setTimeout(() => {
      const provider = partyCode('provider', providerText)
      setQuery((q) => (q.provider === provider ? q : { ...q, provider, page: 1 }))
    }, FILTER_DELAY_MS)
    return () => clearTimeout(handle)
  }, [providerText])

  const key = `${JSON.stringify(query)}#${reload}`
  const list = `${query.channel}|${query.provider}|${query.isException}|${query.status}`
  // Dropped during render, so coming back to the same list later does not bring the panel back.
  if (picked !== null && picked.list !== list) setPicked(null)
  const selected = picked !== null && picked.list === list ? picked.orderId : null
  useEffect(() => {
    let cancelled = false
    client
      .getOrders(merchantId, {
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
      .then((r) => !cancelled && swapResults(() => setLoaded({ key, query, rows: r.data, pagination: r.pagination })))
      .catch((e: unknown) => !cancelled && swapResults(() => setLoaded(
          e instanceof ApiError
            ? { key, code: e.code, status: e.status }
            : { key, code: 'INTERNAL', status: 0 },
        )))
    return () => {
      cancelled = true
    }
  }, [client, merchantId, query, key, swapResults])

  const o = t.orders
  const filtersActive = query.channel !== '' || query.provider !== '' || query.isException !== '' || query.status !== ''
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
    setChannelText('')
    setProviderText('')
    setQuery((q) => ({ ...q, channel: '', provider: '', isException: '', status: '', page: 1 }))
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
            label={o.filters.channel}
            placeholder={o.filters.channelPlaceholder}
            value={channelText}
            onChange={(e) => setChannelText(e.target.value)}
            list="orders-channels"
            className="w-full @min-[40rem]:w-60"
          />
          <datalist id="orders-channels">
            {known.channels.map((key) => (
              <option key={key} value={partyName(t, key)} />
            ))}
          </datalist>
          <TextField
            label={o.filters.provider}
            placeholder={o.filters.providerPlaceholder}
            value={providerText}
            onChange={(e) => setProviderText(e.target.value)}
            list="orders-providers"
            className="w-full @min-[40rem]:w-60"
          />
          <datalist id="orders-providers">
            {known.providers.map((key) => (
              <option key={key} value={partyName(t, key)} />
            ))}
          </datalist>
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
                  <table aria-describedby={sortNote ? 'orders-sort-note' : undefined} className={`${tableClass} ${beside ? 'min-w-0' : ''} ${refreshing ? 'opacity-60' : ''}`}>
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
                        <Th tight={beside} className={fit('@min-[48rem]/table:w-[14%]')} align="right" sort={sortState('contractualNetVnd')} onSort={() => sortBy('contractualNetVnd')}>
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
      className={`cursor-pointer focus-target ${selected ? 'bg-accent-soft' : 'hover:bg-tint'}`}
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
            {row.contractualNetVnd === null && [...new Set(labels)].map((label) => <LabelChip key={label} label={label} />)}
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
        {row.contractualNetVnd === null ? (
          // A blank amount says why in its place, on one line (the whole reason in a tooltip); with no reason it is a dash.
          reason ? <OneLine text={reason.label} className="ml-auto max-w-[9.5rem] font-normal text-muted" /> : <Dash />
        ) : (
          <Money vnd={row.contractualNetVnd} labels={labels} />
        )}
      </Td>
      <Td tight={panelOpen} className={`tnum ${nowrap}`}>{row.expectedPayoutDate === null ? <Dash reason={reason} /> : formatDate(row.expectedPayoutDate)}</Td>
      <Td className={`tnum ${nowrap} ${lowCol}`}>{formatTimestampDate(row.orderTime)}</Td>
      {/* One line: the channel, then the provider in a quieter tone; a long code ends in an ellipsis, the whole pair in a tooltip. */}
      <Td className={`${CHANNEL_CELL} ${lowCol}`}>
        <OneLine text={row.provider ? `${partyName(t, row.channel)} · ${partyName(t, row.provider)}` : partyName(t, row.channel)}>
          {partyName(t, row.channel)}
          {row.provider && <span className="text-muted"> · {partyName(t, row.provider)}</span>}
        </OneLine>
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
