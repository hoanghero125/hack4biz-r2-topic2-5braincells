import { useCallback } from 'react'
import type { ApiClient } from '../../api/client'
import { useParams } from 'react-router-dom'
import { useSession } from '../../session'
import { OrdersByState } from '../shared/OrdersByState'
import { useLoad } from '../shared/useLoad'
import { ChannelMatch } from './ChannelMatch'
import { OverviewCards } from './OverviewCards'
import { PayoutDays } from './PayoutDays'
import { WorkHead } from './WorkHead'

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
      <div className="grid gap-4 @min-[86.25rem]:grid-cols-[minmax(0,1fr)_26.25rem] @min-[86.25rem]:items-start">
        <div className="flex min-w-0 flex-col gap-4">
          <WorkHead client={client} merchantId={merchantId} />
          <ChannelMatch client={client} merchantId={merchantId} />
        </div>
        <div className="flex min-w-0 flex-col gap-4">
          <OrdersByState
            overview={state}
            retry={retry}
            seeOnTheWay={`/merchants/${encodeURIComponent(merchantId)}/watching`}
          />
          <PayoutDays client={client} merchantId={merchantId} cutoffDate={meta?.cutoffDate} />
        </div>
      </div>
    </>
  )
}
