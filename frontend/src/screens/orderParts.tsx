import type { OrderSummary } from '../api/types'
import { Badge } from '../components/Badge'
import { formatDate } from '../format'
import { interpolate, useT } from '../i18n'
import { KindBadge } from './shared/KindBadge'

/**
 * Where an order stands, as one chip from the kind of difference. A matched order reads as quiet text,
 * a delay says by when it should arrive, and an order not assessed yet says so.
 */
export function StatusBadge({ order }: { order: OrderSummary }) {
  const { t } = useT()
  const s = t.orders.status
  const kind = order.differenceType
  if (kind === 'NONE') return <span className="text-[13px] text-muted">{s.matched}</span>
  if (kind === 'DELAY') {
    return <Badge tone="neutral">{interpolate(s.onTheWayUntil, { date: formatDate(order.graceEnds).slice(0, 5) })}</Badge>
  }
  if (kind === 'LOSS' || kind === 'EXCESS' || kind === 'BOOKKEEPING') return <KindBadge kind={kind} />
  return (
    <Badge tone="neutral" title={s.notAssessedHint}>
      {s.notAssessed}
    </Badge>
  )
}
