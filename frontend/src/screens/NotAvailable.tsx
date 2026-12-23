import { Link, useParams } from 'react-router-dom'
import { linkButtonClass } from '../components/Button'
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
          className={`mt-4 ${linkButtonClass}`}
        >
          <span className="cap-centre">{t.notAvailable.backToOrders}</span>
        </Link>
      )}
    </div>
  )
}
