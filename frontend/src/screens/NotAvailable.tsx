import { Link, useParams } from 'react-router-dom'
import { useT } from '../i18n'

export function NotAvailable() {
  const { t } = useT()
  const { merchantId } = useParams()
  return (
    <div className="max-w-xl rounded-card border border-rule bg-sheet p-6">
      <p className="m-0 text-sm text-muted">{t.notAvailable.body}</p>
      {merchantId && (
        <Link
          to={`/merchants/${encodeURIComponent(merchantId)}/orders`}
          className="mt-4 inline-flex h-8 items-center rounded-control border border-accent bg-accent px-3 text-[13px] font-semibold text-white transition-colors duration-150 hover:border-brand hover:bg-brand"
        >
          {t.notAvailable.backToOrders}
        </Link>
      )}
    </div>
  )
}
