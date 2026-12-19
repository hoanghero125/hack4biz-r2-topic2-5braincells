import type { OrderSummary } from '../api/types'
import { Badge } from '../components/Badge'
import { formatDate } from '../format'
import { interpolate, useT } from '../i18n'
import { KindBadge } from './shared/KindBadge'

/**
 * Where an order stands, as one chip from the kind of difference. A matched order reads as quiet text,
 * a delay says by when it should arrive, and an order not assessed yet says so.
 */
/** `compact` shows the short chip where width is scarce; the deadline stays in the chip's tooltip and for screen readers. */
export function StatusBadge({ order, compact = false }: { order: OrderSummary; compact?: boolean }) {
  const { t } = useT()
  const s = t.orders.status
  const kind = order.differenceType
  if (kind === 'NONE') return <span className="text-[0.8125rem] text-muted">{s.matched}</span>
  if (kind === 'DELAY') {
    const full = interpolate(s.onTheWayUntil, { date: formatDate(order.graceEnds).slice(0, 5) })
    if (compact) {
      return (
        <Badge tone="neutral" title={full}>
          {s.onTheWay}
          <span className="sr-only">{full.slice(s.onTheWay.length)}</span>
        </Badge>
      )
    }
    return <Badge tone="neutral">{full}</Badge>
  }
  if (kind === 'LOSS' || kind === 'EXCESS' || kind === 'BOOKKEEPING') return <KindBadge kind={kind} />
  return (
    <Badge tone="neutral" title={s.notAssessedHint}>
      {s.notAssessed}
    </Badge>
  )
}
