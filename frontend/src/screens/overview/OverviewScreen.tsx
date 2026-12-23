import { useCallback } from 'react'
import type { ApiClient } from '../../api/client'
import { useParams } from 'react-router-dom'
import { useSession } from '../../session'
import { OrdersByState } from '../shared/OrdersByState'
import { useLoad } from '../shared/useLoad'
import { ChannelMatch } from './ChannelMatch'
import { OverviewCards } from './OverviewCards'
import { PayoutDays } from './PayoutDays'

export const overviewKey = (merchantId: string) => `overview:${merchantId}`
export const loadOverview = (client: ApiClient, merchantId: string) => client.getOverview(merchantId)

/** Routes keep one overview per merchant. */
export function OverviewScreen() {
  const { merchantId = '' } = useParams()
  return <OverviewView key={merchantId} merchantId={merchantId} />
}

function OverviewView({ merchantId }: { merchantId: string }) {
  const { client, meta } = useSession()
  const load = useCallback(() => loadOverview(client, merchantId), [client, merchantId])
  const { state, retry } = useLoad(load, overviewKey(merchantId))

  return (
    <>
      <OverviewCards overview={state} retry={retry} merchantId={merchantId} />
      {/* The orders by state and the payout calendar share one frame right under the figures, side by side where there
          is room, so both are on the first screen; the To do list has its own page. */}
      <div className="mb-4 grid min-w-0 gap-4 rounded-card border border-rule bg-sheet px-[1.125rem] py-3.5 @min-[70rem]:grid-cols-2 @min-[70rem]:gap-0">
        <div className="min-w-0 @min-[70rem]:pr-5">
          <OrdersByState overview={state} retry={retry} plain merchantId={merchantId} seeOnTheWay={`/merchants/${encodeURIComponent(merchantId)}/watching`} />
        </div>
        <div className="min-w-0 border-t border-rule pt-4 @min-[70rem]:border-l @min-[70rem]:border-t-0 @min-[70rem]:pl-5 @min-[70rem]:pt-0">
          <PayoutDays client={client} merchantId={merchantId} cutoffDate={meta?.cutoffDate} plain />
        </div>
      </div>
      <ChannelMatch client={client} merchantId={merchantId} />
    </>
  )
}
