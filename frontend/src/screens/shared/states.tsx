import type { ErrorCode } from '../../api/types'
import { Button } from '../../components/Button'
import { useT } from '../../i18n'

/** A block whose data is still on its way: a status line and no figure. */
export function Loading() {
  const { t } = useT()
  return (
    <p role="status" className="m-0 py-3 text-[13px] text-muted">
      {t.overview.loading}
    </p>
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
