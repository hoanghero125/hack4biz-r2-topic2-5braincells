import type { DifferenceType, MeasureGroupBy } from '../../api/types'

type Group = NonNullable<MeasureGroupBy>
/** What the Orders list's status filter takes: one kind of difference, or every order whose payment is due. */
export type OrdersStatus = DifferenceType | 'DUE'

/** The Orders list with the filters given, so a figure can open the orders it is counted on. */
export function ordersPath(merchantId: string, filters: { group?: Group; key?: string; status?: OrdersStatus; exceptions?: boolean } = {}): string {
  const params = new URLSearchParams()
  if (filters.group && filters.key !== undefined) params.set(filters.group === 'CHANNEL' ? 'channel' : 'provider', filters.key)
  if (filters.status) params.set('status', filters.status)
  if (filters.exceptions) params.set('isException', 'true')
  const query = params.toString()
  return `/merchants/${encodeURIComponent(merchantId)}/orders${query ? `?${query}` : ''}`
}
