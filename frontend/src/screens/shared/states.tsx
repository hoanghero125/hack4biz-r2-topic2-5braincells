import type { ErrorCode } from '../../api/types'
import { Link } from 'react-router-dom'
import { Button, linkButtonClass } from '../../components/Button'
import { EmptyState } from '../../components/EmptyState'
import { AccountsShape, CaseShape, ConsentsShape, DetailShape, DonutShape, LinesShape, PageShape, TableShape, TilesShape, VerdictsShape } from '../../components/Skeleton'
import { useT } from '../../i18n'

type Shape = 'lines' | 'table' | 'tiles' | 'donut' | 'case' | 'accounts' | 'detail' | 'verdicts' | 'consents' | 'page'

/**
 * A block whose data is still on its way: a skeleton shaped like what will come, and a status that screen
 * readers announce. No figure is shown, and no text that sighted readers would have to read.
 */
export function Loading({ shape = 'lines', columns, rows, label }: { shape?: Shape; columns?: number; rows?: number; label?: string }) {
  const { t } = useT()
  return (
    <div role="status">
      <span className="sr-only">{label ?? t.overview.loading}</span>
      {shape === 'table' && <TableShape columns={columns} rows={rows} />}
      {shape === 'lines' && <LinesShape lines={rows} />}
      {shape === 'tiles' && <TilesShape rows={rows} />}
      {shape === 'donut' && <DonutShape />}
      {shape === 'case' && <CaseShape />}
      {shape === 'accounts' && <AccountsShape />}
      {shape === 'detail' && <DetailShape />}
      {shape === 'verdicts' && <VerdictsShape />}
      {shape === 'consents' && <ConsentsShape />}
      {shape === 'page' && <PageShape />}
    </div>
  )
}

/** A block whose call failed: its own message and a retry, so the rest of the page stays usable. */
export function Failed({ message, code, onRetry }: { message: string; code?: ErrorCode; onRetry: () => void }) {
  const { t } = useT()
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3 py-2">
      <div className="text-danger">
        <p className="m-0">{message}</p>
        {code && <p className="m-0">{t.common.errors[code]}</p>}
      </div>
      <Button onClick={onRetry}>{t.common.retry}</Button>
    </div>
  )
}

/** An empty block whose next step is the list of orders. */
export function EmptyToOrders({ message, merchantId }: { message: string; merchantId: string }) {
  const { t } = useT()
  return (
    <EmptyState
      message={message}
      action={
        <Link to={`/merchants/${encodeURIComponent(merchantId)}/orders`} className={linkButtonClass}>
          <span className="cap-centre">{t.common.seeOrders}</span>
        </Link>
      }
    />
  )
}
