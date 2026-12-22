import { useId, useRef, type ReactNode } from 'react'
import { Link, useParams } from 'react-router-dom'
import type { LinkConflict, OrderDetail } from '../../api/types'
import { Money, moneyText } from '../../components/Money'
import { Td, Th, tableClass } from '../../components/Table'
import { formatDateTime } from '../../format'
import { interpolate, useT } from '../../i18n'
import { keepWordsWhole } from '../shared/keepWordsWhole'
import { answerText } from '../shared/pair'
import { SectionTitle } from './SectionTitle'
import { partyName } from '../shared/partyName'
import { useNarrowerThan } from './useNarrowerThan'

/** The width the two order columns need beside the labels (measured: the table's narrowest width is 531 px). */
const TWO_COLUMNS_FROM = 540

/**
 * Two orders that one payment is linked to, side by side, one column per order. This table is the
 * statement of the pair: entitlement, received and difference, each figure with the label it rests on.
 */
export function PairView({ a, b, conflict }: { a: OrderDetail; b: OrderDetail; conflict: LinkConflict | null | undefined }) {
  const { t } = useT()
  const { merchantId = '' } = useParams()
  const c = t.caseFile.summary
  const dash = t.common.emptyValue
  const orders = [a, b]
  const decision = a.determination

  const ref = useRef<HTMLDivElement>(null)
  const narrow = useNarrowerThan(ref, TWO_COLUMNS_FROM)
  const headingPrefix = useId()
  const linkTo = (o: OrderDetail) => `/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(o.orderId)}`

  // `wrap` lets a long tag go above its amount in the narrow stacked blocks; the two-column table has the room for one line.
  const lines: { label: string; cell: (o: OrderDetail) => ReactNode }[] = [
    { label: c.pair.channel, cell: (o) => partyName(t, o.channel) },
    { label: c.pair.provider, cell: (o) => (o.provider ? partyName(t, o.provider) : dash) },
    {
      label: c.entitlement,
      cell: (o) => (o.moneyPosition ? <Money vnd={o.moneyPosition.entitlementVnd} labels={o.moneyPosition.labels} /> : dash),
    },
    { label: c.received, cell: (o) => (o.moneyPosition ? <Money vnd={o.moneyPosition.moneyReceivedVnd} /> : dash) },
    {
      label: c.difference,
      cell: (o) => (o.moneyPosition ? <Money vnd={Math.abs(o.moneyPosition.exposureVnd)} labels={o.moneyPosition.labels} /> : dash),
    },
  ]

  return (
    <section>
      <SectionTitle>{c.pair.title}</SectionTitle>
      <p className="mb-2 mt-1 text-[0.8125rem] text-muted">
        {c.pair.note}
        {(!decision || decision.answer === 'DEFER') && ` ${c.pair.open}`}
        {decision && (
          <span className="block text-text">
            {keepWordsWhole(interpolate(c.pair.decided, { answer: answerText(t, decision.answer, conflict), name: decision.displayName, time: formatDateTime(decision.recordedAt) }))}
          </span>
        )}
      </p>
      {a.unpaidEitherWayVnd != null && <p className="mb-3 text-[0.8125rem] font-semibold">{interpolate(c.pair.eitherWay, { amount: moneyText(a.unpaidEitherWayVnd) })}</p>}
      <div ref={ref}>
        {narrow ? (
          // Where two columns do not fit, each order is a block of its own with the same five lines, and nothing scrolls.
          <div className="flex flex-col gap-3">
            {orders.map((o) => (
              <div key={o.orderId} role="group" aria-labelledby={`${headingPrefix}-${o.orderId}`} className="rounded-control border border-rule px-3 py-2 text-[0.8125rem]">
                <p id={`${headingPrefix}-${o.orderId}`} className="m-0 mb-1">
                  <Link to={linkTo(o)} className="min-h-6 rounded-sm text-[0.8125rem] font-semibold text-brand underline-offset-2 hover:underline">
                    {o.orderId}
                  </Link>
                </p>
                <dl className="m-0">
                  {lines.map((line) => (
                    <div key={line.label} className="flex items-baseline justify-between gap-3 border-t border-rule py-1.5 first:border-t-0">
                      <dt className="text-muted">{line.label}</dt>
                      <dd className="tnum m-0 break-words text-right">{line.cell(o)}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            ))}
          </div>
        ) : (
          <table aria-label={c.pair.title} className={`${tableClass} text-left`}>
            <thead>
              <tr>
                <Th className="static! w-[34%]">{c.statementColumns.line}</Th>
                {orders.map((o) => (
                  <Th key={o.orderId} align="right" className="static!">
                    <Link to={linkTo(o)} className="min-h-6 rounded-sm text-[0.8125rem] font-semibold text-brand underline-offset-2 hover:underline">
                      {o.orderId}
                    </Link>
                  </Th>
                ))}
              </tr>
            </thead>
            <tbody>
              {lines.map((line) => (
                <tr key={line.label}>
                  <th scope="row" className="h-10 whitespace-nowrap border-b border-rule px-3 text-left align-middle font-normal text-muted first:rounded-l-control first:pl-4">
                    {line.label}
                  </th>
                  {orders.map((o) => (
                    <Td key={o.orderId} num>
                      {line.cell(o)}
                    </Td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  )
}
