import { useCallback } from 'react'
import { useParams } from 'react-router-dom'
import { useSession } from '../../session'
import { Cards } from '../shared/Cards'
import { OrdersByState } from '../shared/OrdersByState'
import { useLoad } from '../shared/useLoad'
import { ChannelMatch } from './ChannelMatch'
import { PayoutDays } from './PayoutDays'
import { WorkHead } from './WorkHead'

/** Routes keep one overview per merchant. */
export function OverviewScreen() {
  const { merchantId = '' } = useParams()
  return <OverviewView key={merchantId} merchantId={merchantId} />
}

function OverviewView({ merchantId }: { merchantId: string }) {
  const { client, meta } = useSession()
  const load = useCallback(() => client.getOverview(merchantId), [client, merchantId])
  const { state, retry } = useLoad(load)

  return (
    <>
      <Cards overview={state} retry={retry} />
      <div className="grid gap-4 min-[1380px]:grid-cols-[minmax(0,1fr)_420px] min-[1380px]:items-start">
        <div className="flex min-w-0 flex-col gap-4">
          <WorkHead client={client} merchantId={merchantId} />
          <ChannelMatch client={client} merchantId={merchantId} />
        </div>
        <div className="flex min-w-0 flex-col gap-4">
          <OrdersByState overview={state} retry={retry} />
          <PayoutDays client={client} merchantId={merchantId} cutoffDate={meta?.cutoffDate} />
        </div>
      </div>
    </>
  )
}
