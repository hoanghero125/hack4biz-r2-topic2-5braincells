import { useCallback } from 'react'
import { Link, useParams } from 'react-router-dom'
import type { DifferenceType, NonSalesCredit, PeriodRevenue, RevenueBridge, RevenueBridgeLine } from '../../api/types'
import { Badge } from '../../components/Badge'
import { SectionCard } from '../../components/Card'
import { InfoIcon } from '../../components/Icons'
import { Money } from '../../components/Money'
import { TableScroll, Td, Th, tableClass } from '../../components/Table'
import { OneLine, Tooltip } from '../../components/Tooltip'
import { formatDate } from '../../format'
import { counted, interpolate, useT } from '../../i18n'
import { useSession } from '../../session'
import { EmptyToOrders, Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'
import { partyName } from '../shared/partyName'

export const periodKey = (merchantId: string) => `period-revenue:${merchantId}`

/** The lines of the reconciliation in the order they are read, under the heading of their group. */
const GROUPS: { key: 'start' | 'addBack' | 'outside' | 'adjust'; lines: RevenueBridgeLine[] }[] = [
  { key: 'start', lines: ['SALES_RECEIVED'] },
  { key: 'addBack', lines: ['PAYMENT_FEE', 'COMMISSION', 'CONTRACT_DEDUCTION', 'SELLER_SHIPPING', 'LATE_DELIVERY_PENALTY'] },
  { key: 'outside', lines: ['PLATFORM_SUBSIDY', 'BUYER_SHIPPING'] },
  { key: 'adjust', lines: ['RETURNS_AND_CANCELLATIONS', 'ON_THE_WAY', 'OPEN_OWED', 'OPEN_HELD', 'CASH_DAY_CONVENTION', 'NOT_ASSESSED'] },
]

/** Lines that only some businesses have: shown when a column holds an amount, left out when every column is zero. */
const WHEN_PRESENT = new Set<RevenueBridgeLine>(['LATE_DELIVERY_PENALTY', 'CASH_DAY_CONVENTION', 'NOT_ASSESSED'])

/** The lines made of whole orders of one status, which the Orders list can show; the other lines are parts of orders. */
const LINE_STATUS: Partial<Record<RevenueBridgeLine, DifferenceType>> = {
  ON_THE_WAY: 'DELAY',
  OPEN_OWED: 'LOSS',
  OPEN_HELD: 'EXCESS',
}

const amountOf = (bridge: RevenueBridge, line: RevenueBridgeLine) => bridge.lines.find((l) => l.line === line)

/** The Orders list of a channel (or of every channel), with a status when one is given. */
function ordersPath(merchantId: string, channel: string | null, status?: DifferenceType): string {
  const params = new URLSearchParams()
  if (channel !== null) params.set('channel', channel)
  if (status) params.set('status', status)
  const query = params.toString()
  return `/merchants/${encodeURIComponent(merchantId)}/orders${query ? `?${query}` : ''}`
}

/** A name with its explanation: in a tip for the pointer, as the name's description for a screen reader. */
function Explained({ name, hint }: { name: string; hint: string }) {
  return (
    <Tooltip label={hint} heading={name}>
      <span aria-description={hint} className="cursor-help underline decoration-rule-strong/60 decoration-dotted underline-offset-4">
        {name}
      </span>
    </Tooltip>
  )
}

/**
 * The period revenue: for each channel and for all of them, from the sales money received to the sales revenue of the
 * period, each step a line; then the bank credits that are not sales. Read-only, for review before a declaration.
 */
export function PeriodRevenueScreen() {
  const { merchantId = '' } = useParams()
  const { t } = useT()
  const { client } = useSession()
  const load = useCallback(() => client.getPeriodRevenue(merchantId), [client, merchantId])
  const { state, retry } = useLoad(load, periodKey(merchantId))
  const p = t.period

  const period =
    state.status === 'ready' && state.data.periodFrom !== null
      ? interpolate(p.context, { from: formatDate(state.data.periodFrom), to: formatDate(state.data.periodTo) })
      : undefined

  let bridge
  let credits
  if (state.status === 'loading') {
    bridge = <Loading shape="table" columns={5} rows={10} />
    credits = <Loading shape="table" columns={5} rows={3} />
  } else if (state.status === 'error') {
    bridge = <Failed message={p.bridge.error} code={state.code} onRetry={retry} />
    credits = null
  } else if (state.data.total.orders === 0) {
    bridge = <EmptyToOrders message={p.bridge.empty} merchantId={merchantId} />
    credits = <Credits data={state.data} />
  } else {
    bridge = <BridgeTable data={state.data} merchantId={merchantId} />
    credits = <Credits data={state.data} />
  }

  return (
    <div className="flex flex-col gap-4">
      <SectionCard title={p.bridge.title} meta={period}>
        {/* The mark is centred on the capitals of the first line: the words are trimmed to their letters, the paragraph
            gets the trimmed leading back as padding, and the mark rises to half the capital height. Without text-box it
            is centred on the first line box. */}
        <p className="m-0 mb-3 flex items-start gap-1.5 text-[0.8125rem] leading-5 text-muted supports-[text-box:trim-both_cap_alphabetic]:py-[calc((1lh-1cap)/2)]">
          <InfoIcon className="mt-[0.1875rem] size-3.5 flex-none supports-[text-box:trim-both_cap_alphabetic]:mt-[calc(0.5cap-0.4375rem)]" />
          <span className="cap-centre">{p.reviewNote}</span>
        </p>
        {bridge}
      </SectionCard>
      {credits !== null && <SectionCard title={p.credits.title}>{credits}</SectionCard>}
    </div>
  )
}

function BridgeTable({ data, merchantId }: { data: PeriodRevenue; merchantId: string }) {
  const { t } = useT()
  const b = t.period.bridge
  const columns: { bridge: RevenueBridge; channel: string | null; name: string }[] = [
    ...data.channels.map((c) => ({ bridge: c, channel: c.key, name: partyName(t, c.key) })),
    { bridge: data.total, channel: null, name: b.total },
  ]
  const shown = (line: RevenueBridgeLine) => !WHEN_PRESENT.has(line) || columns.some((c) => (amountOf(c.bridge, line)?.amountVnd ?? 0) !== 0)
  const sticky = 'sticky left-0 z-[1] bg-sheet'
  // The column of all channels stands apart from the channels it adds up, and stays in view while they scroll.
  const pinned = 'sticky right-0 shadow-[inset_1px_0_0_var(--color-rule)]'
  const totalCell = `${pinned} z-[1] bg-sheet font-semibold group-hover:bg-tint`

  return (
    <TableScroll plain shadow label={b.tableLabel}>
      <table className={`${tableClass} [&_th]:align-middle`}>
        <thead>
          <tr>
            <Th className="left-0 z-20 min-w-56">{b.item}</Th>
            {columns.map((c) => (
              <Th key={c.name} align="right" className={c.channel === null ? `${pinned} z-20` : ''}>
                <span className="flex flex-col items-end gap-0.5 py-1">
                  {c.channel === null ? (
                    <span className="text-text">{c.name}</span>
                  ) : (
                    <Link to={ordersPath(merchantId, c.channel)} className="max-w-40 min-w-0 text-brand underline-offset-2 hover:underline">
                      <OneLine text={c.name} />
                    </Link>
                  )}
                  <span className="font-normal">{counted(c.bridge.orders, b.ordersOne, b.orders)}</span>
                </span>
              </Th>
            ))}
          </tr>
        </thead>
        {GROUPS.map((group) => {
          const lines = group.lines.filter(shown)
          return (
            <tbody key={group.key}>
              {group.key !== 'start' && (
                // The heading stays at the left edge, and the column of all channels in view, while the channels scroll.
                <tr>
                  <th scope="rowgroup" className={`${sticky} h-9 border-b border-rule pt-3 pr-3 pl-4 text-left text-xs font-semibold text-muted`}>
                    {b.groups[group.key]}
                  </th>
                  <td colSpan={data.channels.length} className="border-b border-rule" />
                  <td className={`${pinned} z-[1] border-b border-rule bg-sheet`} />
                </tr>
              )}
              {lines.map((line) => {
                const words = b.lines[line]
                return (
                  <tr key={line} className="group hover:bg-tint">
                    <th scope="row" className={`${sticky} h-11 border-b border-rule py-1.5 pr-3 text-left font-normal group-hover:bg-tint ${group.key === 'start' ? 'pl-4 font-semibold' : 'pl-7'}`}>
                      <Explained name={words.label} hint={words.hint} />
                    </th>
                    {columns.map((c) => {
                      const amount = amountOf(c.bridge, line)
                      const vnd = amount?.amountVnd ?? 0
                      const status = LINE_STATUS[line]
                      const money = <Money vnd={vnd} labels={amount?.labels ?? []} />
                      return (
                        <Td key={c.name} num className={`h-11! py-1.5! ${c.channel === null ? totalCell : ''} ${vnd === 0 ? 'text-muted' : ''}`}>
                          {status && vnd !== 0 ? (
                            // The amount is the link's name; what it opens is said after it for a screen reader.
                            <Link to={ordersPath(merchantId, c.channel, status)} className="text-brand underline-offset-2 hover:underline">
                              {money}
                              <span className="sr-only">{` ${interpolate(b.seeLineOrders, { line: words.label, column: c.name })}`}</span>
                            </Link>
                          ) : (
                            money
                          )}
                        </Td>
                      )
                    })}
                  </tr>
                )
              })}
            </tbody>
          )
        })}
        <tfoot>
          {/* The total of an accounting schedule: a rule above it, a double rule under it. */}
          <tr>
            <th scope="row" className={`${sticky} h-14 border-t border-b-[3px] border-t-rule-strong border-b-rule-strong border-double px-3 pl-4 text-left text-sm font-semibold`}>
              <Explained name={b.gross} hint={b.grossHint} />
            </th>
            {columns.map((c) => (
              <td
                key={c.name}
                className={`tnum h-14 whitespace-nowrap border-t border-b-[3px] border-t-rule-strong border-b-rule-strong border-double px-3 text-right font-display text-[0.9375rem] font-semibold last:pr-4 ${c.channel === null ? `${pinned} z-[1] bg-sheet` : ''}`}
              >
                <Money vnd={c.bridge.grossRevenueVnd} />
              </td>
            ))}
          </tr>
        </tfoot>
      </table>
    </TableScroll>
  )
}

/**
 * The statement's credits, from their total to the sales credits, then on to the sales money received order by order
 * (the first line of the reconciliation above), each step a line; a step of zero is left out. Then each credit that is
 * not a sale.
 */
function Credits({ data }: { data: PeriodRevenue }) {
  const { t } = useT()
  const c = t.period.credits
  const bank = data.bankCredits
  const row = 'flex items-baseline justify-between gap-4 py-1.5'
  const steps = bank.reconciling.filter((step) => step.amountVnd !== 0)
  const unreconciled = steps.some((step) => step.line === 'NOT_RECONCILED_BY_LINE')
  return (
    <div className="flex flex-col gap-3">
      <p className="m-0 text-[0.8125rem] leading-5 text-muted">{c.note}</p>
      <ul aria-label={c.summaryLabel} className="m-0 max-w-[32rem] list-none p-0 text-[0.8125rem]">
        <li className={row}>
          <span>{c.total}</span>
          <span className="font-medium">
            <Money vnd={bank.totalCreditsVnd} />
          </span>
        </li>
        <li className={`${row} border-b border-rule-strong`}>
          <span>{c.nonSales}</span>
          <span className="font-medium">
            <Money vnd={-bank.nonSalesCreditsVnd} />
          </span>
        </li>
        <li className={row}>
          <span className="font-semibold">
            {c.sales} <span className="font-normal text-muted">({interpolate(c.salesLines, { n: bank.salesCreditLines })})</span>
          </span>
          <span className="font-semibold">
            <Money vnd={bank.salesCreditsVnd} />
          </span>
        </li>
        {steps.map((step, index) => (
          <li key={step.line} className={`${row} ${index === steps.length - 1 ? 'border-b border-rule-strong' : ''}`}>
            <span className={step.line === 'NOT_RECONCILED_BY_LINE' ? 'font-medium text-owed-text' : ''}>{c.reconciling[step.line]}</span>
            <span className="font-medium">
              <Money vnd={step.amountVnd} />
            </span>
          </li>
        ))}
        <li className={row}>
          <span className="font-semibold">{c.received}</span>
          <span className="font-semibold">
            <Money vnd={bank.salesReceivedVnd} />
          </span>
        </li>
      </ul>
      <p className="m-0 max-w-[40rem] text-xs leading-5 text-muted">
        {c.reconcilingNote}
        {unreconciled && ` ${c.notReconciledNote}`}
      </p>
      {bank.items.length === 0 ? (
        <p className="m-0 text-[0.8125rem] text-muted">{c.empty}</p>
      ) : (
        <TableScroll plain label={c.tableLabel}>
          <table className={tableClass}>
            <thead>
              <tr>
                <Th className="whitespace-nowrap @min-[48rem]/table:w-[14%]">{c.columns.date}</Th>
                <Th className="@min-[48rem]/table:w-[22%]">{c.columns.line}</Th>
                <Th>{c.columns.kind}</Th>
                <Th className="@min-[48rem]/table:w-[16%]">{c.columns.status}</Th>
                <Th align="right" className="@min-[48rem]/table:w-[16%]">{c.columns.amount}</Th>
              </tr>
            </thead>
            <tbody>
              {bank.items.map((item) => (
                <CreditRow key={item.statementLineId} item={item} />
              ))}
            </tbody>
          </table>
        </TableScroll>
      )}
    </div>
  )
}

function CreditRow({ item }: { item: NonSalesCredit }) {
  const { t } = useT()
  const c = t.period.credits
  return (
    <tr className="hover:bg-tint">
      <Td className="tnum whitespace-nowrap">{formatDate(item.bookingDate)}</Td>
      <Td className="whitespace-nowrap">{item.statementLineId}</Td>
      <Td>
        <Explained name={c.kinds[item.kind]} hint={c.kindHints[item.kind]} />
        {item.candidateOrderIds.length > 0 && (
          <span className="block text-xs text-muted">{interpolate(c.candidates, { orders: item.candidateOrderIds.join(', ') })}</span>
        )}
      </Td>
      <Td className="whitespace-nowrap">
        {/* A credit to verify is the only live state here: it leads with a dot, the classified ones stay quiet. */}
        {item.needsVerification ? (
          <Badge tone="action" dot>
            {c.toCheck}
          </Badge>
        ) : (
          <Badge tone="neutral">{c.classified}</Badge>
        )}
      </Td>
      <Td num className="font-medium">
        <Money vnd={item.amountVnd} />
      </Td>
    </tr>
  )
}
