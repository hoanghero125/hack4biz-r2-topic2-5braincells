import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { ApiError } from '../api/client'
import type { ErrorCode, OrderSortBy, OrderSummary, Pagination, SortOrder } from '../api/types'
import { Badge } from '../components/Badge'
import { Code } from '../components/Code'
import { Button } from '../components/Button'
import { ChevronIcon } from '../components/Icons'
import { Select, TextField } from '../components/Select'
import { TableScroll, Th } from '../components/Table'
import { formatDate, formatTimestampDate, formatVnd } from '../format'
import { interpolate, useT } from '../i18n'
import { pick } from '../i18n/lookup'
import { useSession } from '../session'
import { OrderDetailPanel } from './OrderDetailPanel'
import { StatusBadge } from './orderParts'

type ExceptionFilter = '' | 'true' | 'false'

interface Query {
  channel: string
  provider: string
  isException: ExceptionFilter
  page: number
  pageSize: number
  sortBy: OrderSortBy
  sortOrder: SortOrder
}

const INITIAL: Query = {
  channel: '',
  provider: '',
  isException: '',
  page: 1,
  pageSize: 25,
  sortBy: 'orderTime',
  sortOrder: 'ASC',
}

const PAGE_SIZES = [25, 50, 100]
const FILTER_DELAY_MS = 300

type Loaded =
  | { key: string; rows: OrderSummary[]; pagination: Pagination }
  | { key: string; code: ErrorCode; status: number }

/** Routes keep one list per merchant: the key resets filters, paging and the open order. */
export function OrdersScreen() {
  const { merchantId = '' } = useParams()
  return <OrdersView key={merchantId} merchantId={merchantId} />
}

function OrdersView({ merchantId }: { merchantId: string }) {
  const { t } = useT()
  const { client } = useSession()
  const [query, setQuery] = useState<Query>(INITIAL)
  const [channelText, setChannelText] = useState('')
  const [providerText, setProviderText] = useState('')
  const [reload, setReload] = useState(0)
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const opener = useRef<HTMLElement | null>(null)
  const tableArea = useRef<HTMLDivElement>(null)

  // Typing in a text filter waits for a pause before asking the API, then returns to page 1.
  useEffect(() => {
    const handle = setTimeout(() => {
      const channel = channelText.trim()
      setQuery((q) => (q.channel === channel ? q : { ...q, channel, page: 1 }))
    }, FILTER_DELAY_MS)
    return () => clearTimeout(handle)
  }, [channelText])
  useEffect(() => {
    const handle = setTimeout(() => {
      const provider = providerText.trim()
      setQuery((q) => (q.provider === provider ? q : { ...q, provider, page: 1 }))
    }, FILTER_DELAY_MS)
    return () => clearTimeout(handle)
  }, [providerText])

  const key = `${JSON.stringify(query)}#${reload}`
  useEffect(() => {
    let cancelled = false
    client
      .getOrders(merchantId, {
        channel: query.channel || undefined,
        provider: query.provider || undefined,
        isException: query.isException === '' ? undefined : query.isException === 'true',
        page: query.page,
        pageSize: query.pageSize,
        sortBy: query.sortBy,
        sortOrder: query.sortOrder,
      })
      .then((r) => !cancelled && setLoaded({ key, rows: r.data, pagination: r.pagination }))
      .catch((e: unknown) => !cancelled && setLoaded(
          e instanceof ApiError
            ? { key, code: e.code, status: e.status }
            : { key, code: 'INTERNAL', status: 0 },
        ))
    return () => {
      cancelled = true
    }
  }, [client, merchantId, query, key])

  const o = t.orders
  const filtersActive = query.channel !== '' || query.provider !== '' || query.isException !== ''
  const refreshing = loaded !== null && loaded.key !== key
  const showError = loaded !== null && 'code' in loaded && !refreshing

  function sortBy(column: OrderSortBy) {
    setQuery((q) => ({
      ...q,
      sortBy: column,
      sortOrder: q.sortBy === column && q.sortOrder === 'ASC' ? 'DESC' : 'ASC',
      page: 1,
    }))
  }
  const sortState = (column: OrderSortBy) => (query.sortBy === column ? (query.sortOrder === 'ASC' ? 'asc' : 'desc') : null)

  function resetFilters() {
    setChannelText('')
    setProviderText('')
    setQuery((q) => ({ ...q, channel: '', provider: '', isException: '', page: 1 }))
  }

  function close() {
    setSelected(null)
    const el = opener.current
    // The row that opened the panel may have left the page; then focus goes to the table.
    if (el?.isConnected) el.focus()
    else tableArea.current?.focus()
  }

  return (
    <div className="flex min-h-0 flex-1 gap-3">
      <div className="flex min-h-0 min-w-0 flex-1 flex-col gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">{o.title}</h1>
          <p className="text-[13px] text-muted">{o.subtitle}</p>
        </div>

        <fieldset className="m-0 flex min-w-0 flex-wrap items-end gap-x-3 gap-y-2 border-0 p-0">
          <legend className="sr-only">{o.filters.legend}</legend>
          <TextField
            label={o.filters.channel}
            placeholder={o.filters.channelPlaceholder}
            value={channelText}
            onChange={(e) => setChannelText(e.target.value)}
            className="w-full sm:w-60"
          />
          <TextField
            label={o.filters.provider}
            placeholder={o.filters.providerPlaceholder}
            value={providerText}
            onChange={(e) => setProviderText(e.target.value)}
            className="w-full sm:w-60"
          />
          <Select
            label={o.filters.exceptions}
            value={query.isException}
            onChange={(e) => setQuery((q) => ({ ...q, isException: e.target.value as ExceptionFilter, page: 1 }))}
          >
            <option value="">{o.filters.all}</option>
            <option value="true">{o.filters.exceptionsOnly}</option>
            <option value="false">{o.filters.withoutExceptions}</option>
          </Select>
          {filtersActive && <Button onClick={resetFilters}>{o.filters.reset}</Button>}
        </fieldset>

        {loaded === null && (
          <p role="status" className="text-muted">
            {o.states.loading}
          </p>
        )}
        {refreshing && loaded && 'code' in loaded && (
          <p role="status" className="text-muted">
            {o.states.loading}
          </p>
        )}
        {showError && (
          <div role="alert" className="flex flex-wrap items-center gap-3 rounded bg-alert-bg px-3 py-2 text-alert-text">
            <div>
              <p className="font-semibold">{o.states.error}</p>
              <p>{t.common.errors[loaded.code]}</p>
            </div>
            {(loaded.status === 0 || loaded.status >= 500) && (
              <Button onClick={() => setReload((n) => n + 1)}>{t.common.retry}</Button>
            )}
          </div>
        )}

        {loaded && 'rows' in loaded && loaded.rows.length === 0 && (
          <p className="rounded border border-rule bg-sheet px-4 py-6 text-center text-muted">
            {filtersActive ? o.states.empty : o.states.emptyNoFilter}
          </p>
        )}

        {loaded && 'rows' in loaded && loaded.rows.length > 0 && (
          <>
            <div className="flex min-h-96 min-w-0 flex-1 flex-col" aria-busy={refreshing}>
              <TableScroll label={o.table.caption} ref={tableArea}>
                <table className={`w-max min-w-full border-collapse text-[13px] ${refreshing ? 'opacity-60' : ''}`}>
                  <caption className="sr-only">{o.table.caption}</caption>
                  <thead>
                    <tr>
                      <Th className="w-32">{o.table.columns.orderId}</Th>
                      <Th className="w-32" sort={sortState('orderTime')} onSort={() => sortBy('orderTime')}>
                        {o.table.columns.orderTime}
                      </Th>
                      <Th className="w-40" align="right" sort={sortState('contractualNetVnd')} onSort={() => sortBy('contractualNetVnd')}>
                        {o.table.columns.contractualNet}
                      </Th>
                      <Th className="w-32" sort={sortState('expectedPayoutDate')} onSort={() => sortBy('expectedPayoutDate')}>
                        {o.table.columns.expectedPayoutDate}
                      </Th>
                      <Th className="w-40" align="right" sort={sortState('exposureVnd')} onSort={() => sortBy('exposureVnd')}>
                        {o.table.columns.exposure}
                      </Th>
                      <Th className="min-w-[15rem]">{o.table.columns.status}</Th>
                      <Th className="w-64">{o.table.columns.channel}</Th>
                      <Th className="w-64">{o.table.columns.provider}</Th>
                      <Th className="w-56">{o.table.columns.blankReason}</Th>
                      <Th>{o.table.columns.labels}</Th>
                    </tr>
                  </thead>
                  <tbody>
                    {loaded.rows.map((row) => (
                      <OrderRow
                        key={row.orderId}
                        row={row}
                        selected={row.orderId === selected}
                        onOpen={(el) => {
                          opener.current = el
                          setSelected(row.orderId)
                        }}
                      />
                    ))}
                  </tbody>
                </table>
              </TableScroll>
            </div>

            <div role="group" aria-label={o.paging.label} className="flex flex-wrap items-center gap-x-4 gap-y-2 text-[13px]">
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
                <select
                  id="orders-page-size"
                  value={query.pageSize}
                  onChange={(e) => setQuery((q) => ({ ...q, pageSize: Number(e.target.value), page: 1 }))}
                  className="min-h-8 rounded border border-rule-strong bg-sheet px-2"
                >
                  {PAGE_SIZES.map((n) => (
                    <option key={n} value={n}>
                      {n}
                    </option>
                  ))}
                </select>
              </span>
            </div>
          </>
        )}
      </div>

      {selected && <OrderDetailPanel client={client} merchantId={merchantId} orderId={selected} onClose={close} />}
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
  selected,
  onOpen,
}: {
  row: OrderSummary
  selected: boolean
  onOpen: (el: HTMLElement) => void
}) {
  const { t } = useT()
  const reason = row.blankReason ? pick(t.orders.blankReasons, row.blankReason, t.orders.unknownBlankReason) : undefined
  const labelBadges = row.labels.map((label, i) => {
    const entry = pick(t.orders.labels, label, t.orders.unknownLabel)
    return (
      <Badge key={`${label}-${i}`} tone="assume" title={entry.explanation}>
        {entry.label}
      </Badge>
    )
  })
  const cell = 'border-b border-rule px-3 py-1 align-middle'
  return (
    <tr className={selected ? 'bg-accent-soft' : 'even:bg-band hover:bg-[#edf3f8]'}>
      <td className={`${cell} whitespace-nowrap`}>
        <button
          type="button"
          aria-label={interpolate(t.orders.table.openDetail, { orderId: row.orderId })}
          aria-current={selected ? 'true' : undefined}
          onClick={(e) => onOpen(e.currentTarget)}
          className="tnum min-h-6 rounded-sm font-semibold text-accent-strong underline-offset-2 hover:underline"
        >
          {row.orderId}
        </button>
      </td>
      <td className={`${cell} tnum whitespace-nowrap`}>{formatTimestampDate(row.orderTime)}</td>
      <td className={`${cell} tnum whitespace-nowrap text-right font-medium`}>
        {row.contractualNetVnd === null ? <Dash reason={reason} /> : formatVnd(row.contractualNetVnd)}
        {/* The label travels with the amount, so it is seen even when the Labels column is scrolled away. */}
        {row.contractualNetVnd !== null && labelBadges.length > 0 && (
          <span className="mt-0.5 flex flex-wrap justify-end gap-1">{labelBadges}</span>
        )}
      </td>
      <td className={`${cell} tnum whitespace-nowrap`}>
        {row.expectedPayoutDate === null ? <Dash reason={reason} /> : formatDate(row.expectedPayoutDate)}
      </td>
      <td className={`${cell} tnum whitespace-nowrap text-right`}>
        {row.exposureVnd === null ? (
          <Dash reason={{ label: t.orders.status.notAssessed, explanation: t.orders.status.notAssessedHint }} />
        ) : (
          formatVnd(row.exposureVnd)
        )}
        {row.exposureVnd !== null && row.exposureVnd < 0 && (
          <span className="mt-0.5 block text-xs font-normal text-muted">{t.orders.table.heldForCustomer}</span>
        )}
        {/* The label follows the figure into the exposure, so it is seen when the other columns are scrolled away. */}
        {row.exposureVnd !== null && labelBadges.length > 0 && (
          <span className="mt-0.5 flex flex-wrap justify-end gap-1">{labelBadges}</span>
        )}
      </td>
      <td className={cell}>
        <span className="flex gap-1">
          <StatusBadge order={row} />
        </span>
      </td>
      <td className={`${cell} w-64 max-w-64`}>
        <Code value={row.channel} />
      </td>
      <td className={`${cell} w-64 max-w-64`}>{row.provider ? <Code value={row.provider} /> : <Dash />}</td>
      <td className={`${cell} w-56`}>{reason ? reason.label : <Dash />}</td>
      <td className={cell}>
        {labelBadges.length === 0 ? <Dash /> : <span className="flex flex-wrap gap-1">{labelBadges}</span>}
      </td>
    </tr>
  )
}
