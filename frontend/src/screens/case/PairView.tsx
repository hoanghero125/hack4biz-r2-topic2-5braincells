import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router-dom'
import type { OrderDetail } from '../../api/types'
import { Money } from '../../components/Money'
import { Td, Th } from '../../components/Table'
import { useT } from '../../i18n'
import { SectionTitle } from './SectionTitle'

/**
 * Two orders that one payment is linked to, side by side, one column per order. This table is the
 * statement of the pair: entitlement, received and difference, each figure with the label it rests on.
 */
export function PairView({ a, b }: { a: OrderDetail; b: OrderDetail }) {
  const { t } = useT()
  const { merchantId = '' } = useParams()
  const c = t.caseFile.summary
  const dash = t.common.emptyValue
  const orders = [a, b]

  const row = (label: string, cell: (o: OrderDetail) => ReactNode) => (
    <tr key={label}>
      <Td className="whitespace-nowrap text-muted first:rounded-l-control">{label}</Td>
      {orders.map((o) => (
        <Td key={o.orderId}>{cell(o)}</Td>
      ))}
    </tr>
  )

  return (
    <section>
      <SectionTitle>{c.pair.title}</SectionTitle>
      <p className="mb-2 mt-1 text-[0.8125rem] text-muted">{c.pair.note}</p>
      <div className="overflow-x-auto">
        <table aria-label={c.pair.title} className="w-full border-collapse text-left text-[0.8125rem]">
          <thead>
            <tr>
              <Th>{c.statementColumns.line}</Th>
              {orders.map((o) => (
                <Th key={o.orderId}>
                  <Link
                    to={`/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(o.orderId)}`}
                    className="text-[0.8125rem] font-semibold text-brand underline"
                  >
                    {o.orderId}
                  </Link>
                </Th>
              ))}
            </tr>
          </thead>
          <tbody>
            {row(c.pair.channel, (o) => o.channel)}
            {row(c.pair.provider, (o) => o.provider ?? dash)}
            {row(c.entitlement, (o) =>
              o.moneyPosition ? <Money vnd={o.moneyPosition.entitlementVnd} labels={o.moneyPosition.labels} wrap /> : dash,
            )}
            {row(c.received, (o) => (o.moneyPosition ? <Money vnd={o.moneyPosition.moneyReceivedVnd} /> : dash))}
            {row(c.difference, (o) =>
              o.moneyPosition ? <Money vnd={Math.abs(o.moneyPosition.exposureVnd)} labels={o.moneyPosition.labels} wrap /> : dash,
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}
