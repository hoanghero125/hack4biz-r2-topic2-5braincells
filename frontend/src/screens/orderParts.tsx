import type { OrderSummary } from '../api/types'
import { Badge } from '../components/Badge'
import { useT } from '../i18n'

/** Where an order stands against its settlement window. Inside the window is waiting, never a loss. */
export function StatusBadge({ order }: { order: OrderSummary }) {
  const { t } = useT()
  const s = t.orders.status
  return (
    <>
      {order.insideWindow === true && (
        <Badge tone="wait" title={s.insideWindowHint}>
          {s.insideWindow}
        </Badge>
      )}
      {order.insideWindow === false && (
        <Badge tone="past" title={s.pastWindowHint}>
          {s.pastWindow}
        </Badge>
      )}
      {order.insideWindow === null && (
        <Badge tone="unknown" title={s.unknownHint}>
          {s.unknown}
        </Badge>
      )}
      {order.isException === true && <Badge tone="alert">{s.exception}</Badge>}
      {order.isException === null && (
        <Badge tone="unknown" title={s.notAssessedHint}>
          {s.notAssessed}
        </Badge>
      )}
    </>
  )
}
