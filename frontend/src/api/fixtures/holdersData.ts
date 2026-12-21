import type { Finding, HolderKind, ReceivableHolders, ReceivableItem, OrderSummary } from '../types'

/** The ageing buckets of the sample, as the API's parameter `ageing_bucket_upper_days`. */
const UPPERS = [30, 60, 90]

const DAY = 86_400_000
const daysBetween = (from: string, to: string) => Math.max(0, Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / DAY))
const bucketOf = (age: number) => {
  const i = UPPERS.findIndex((upper) => age <= upper)
  return i === -1 ? UPPERS.length : i
}

/**
 * The stand-in for the API's holder summary, built from the sample orders and findings the way the API builds it from
 * its own: the orders with a shortfall are overdue, aged from their expected payout day (else the order day), and the
 * findings still being watched are not yet due. `kindOf` names the sample provider's kind of holder.
 */
export function holdersOf(
  merchantId: string,
  cutoffDate: string,
  orders: OrderSummary[],
  findings: Finding[],
  kindOf: (provider: string | null) => HolderKind,
): ReceivableHolders {
  const byId = new Map(orders.map((o) => [o.orderId, o]))
  const items: ReceivableItem[] = []
  for (const o of orders) {
    if (o.differenceType !== 'LOSS') continue
    const anchor = o.expectedPayoutDate ?? o.orderTime.slice(0, 10)
    items.push({
      orderId: o.orderId,
      status: 'OVERDUE',
      holderKind: kindOf(o.provider),
      provider: o.provider,
      amountVnd: Math.abs(o.exposureVnd ?? 0),
      ageDays: daysBetween(anchor, cutoffDate),
    })
  }
  for (const f of findings) {
    const o = f.orderId === null ? undefined : byId.get(f.orderId)
    if (f.state !== 'WATCHING' || !o || !f.waiting) continue
    items.push({ orderId: o.orderId, status: 'IN_TERM', holderKind: kindOf(o.provider), provider: o.provider, amountVnd: f.waiting.stillDueVnd, ageDays: null })
  }
  const width = UPPERS.length + 1
  const cells = new Map<string, ReceivableHolders['holders'][number]>()
  for (const item of items) {
    const key = `${item.holderKind}|${item.provider ?? ''}`
    const cell = cells.get(key) ?? { kind: item.holderKind, provider: item.provider, notDueVnd: 0, notDueCount: 0, overdueVnd: 0, overdueCount: 0, overdueByAgeVnd: Array<number>(width).fill(0) }
    if (item.status === 'OVERDUE') {
      cell.overdueVnd += item.amountVnd
      cell.overdueCount += 1
      const band = bucketOf(item.ageDays ?? 0)
      cell.overdueByAgeVnd[band] = (cell.overdueByAgeVnd[band] as number) + item.amountVnd
    } else {
      cell.notDueVnd += item.amountVnd
      cell.notDueCount += 1
    }
    cells.set(key, cell)
  }
  const holders = [...cells.values()].sort(
    (a, b) => b.overdueVnd - a.overdueVnd || b.notDueVnd - a.notDueVnd || a.kind.localeCompare(b.kind) || (a.provider ?? '').localeCompare(b.provider ?? ''),
  )
  const sum = (pick: (h: (typeof holders)[number]) => number) => holders.reduce((total, h) => total + pick(h), 0)
  return {
    merchantId,
    cutoffDate,
    bands: [...UPPERS, null].map((upper, i) => ({ fromDays: i === 0 ? 0 : (UPPERS[i - 1] as number) + 1, toDays: upper })),
    holders,
    items,
    notDueVnd: sum((h) => h.notDueVnd),
    notDueCount: sum((h) => h.notDueCount),
    overdueVnd: sum((h) => h.overdueVnd),
    overdueCount: sum((h) => h.overdueCount),
    overdueByAgeVnd: Array.from({ length: width }, (_, i) => sum((h) => h.overdueByAgeVnd[i] as number)),
  }
}
