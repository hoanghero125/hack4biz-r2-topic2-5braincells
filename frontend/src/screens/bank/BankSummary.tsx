import { usePageTitle } from '../../layout/usePageTitle'
import { useCallback } from 'react'
import { Link, useParams } from 'react-router-dom'
import type { BankMerchantSummary, MerchantOverview } from '../../api/types'
import { formatDate, formatTimestampDate } from '../../format'
import { interpolate, useT } from '../../i18n'
import { PageHeader } from '../../layout/PageHeader'
import { useSession } from '../../session'
import { Cards } from '../shared/Cards'
import { OrdersByState } from '../shared/OrdersByState'
import { Failed, Loading } from '../shared/states'
import { useLoad, type Loaded } from '../shared/useLoad'
import { VerdictList } from '../shared/VerdictList'

/** The totals of the summary in the shape the Overview's cards and ring read. */
function asOverview(summary: BankMerchantSummary): MerchantOverview {
  return { ...summary.totals, priorities: [] }
}

/** The summary of a merchant that agreed to share: the Overview's cards and ring, and the verdict for each channel. */
export function BankSummary() {
  const { t } = useT()
  const { client, merchants, meta } = useSession()
  const { merchantId = '' } = useParams()
  const b = t.bank.summary
  const load = useCallback(() => client.getBankSummary(merchantId), [client, merchantId])
  const { state, retry } = useLoad(load)

  const tradeName = merchants.find((m) => m.merchantId === merchantId)?.tradeName ?? t.common.emptyValue
  usePageTitle(tradeName)
  const overview: Loaded<MerchantOverview> =
    state.status === 'ready' ? { status: 'ready', data: asOverview(state.data) } : state

  let verdicts
  if (state.status === 'loading') verdicts = <Loading shape="verdicts" />
  else if (state.status === 'error') verdicts = null
  else {
    const rec = state.data.recommendation
    verdicts =
      rec && rec.verdicts.length > 0 ? <VerdictList verdicts={rec.verdicts} measuresTab={false} /> : <p className="m-0 py-3 text-muted">{b.noAdvice}</p>
  }

  return (
    <div className="mx-auto w-full max-w-[75rem]">
      <p className="mb-1 mt-0 text-xs font-semibold text-muted">{b.title}</p>
      <PageHeader
        title={tradeName}
        meta={meta}
        context={state.status === 'ready' ? interpolate(b.context, { date: formatDate(state.data.totals.cutoffDate) }) : undefined}
      />
      <p className="mb-3 mt-0 text-[0.8125rem]">
        <Link to="/bank" className="text-brand underline">
          {b.back}
        </Link>
      </p>
      {state.status === 'error' && state.code === 'CONSENT_REQUIRED' ? (
        <p role="alert" className="rounded-card border border-rule bg-sheet px-4 py-6 text-center text-muted">
          {t.common.errors.CONSENT_REQUIRED}
        </p>
      ) : state.status === 'error' ? (
        <Failed message={b.error} code={state.code} onRetry={retry} />
      ) : (
        <>
          {state.status === 'ready' && (
            <p className="mb-4 mt-0 text-[0.8125rem] text-muted">
              {interpolate(b.consent, { date: formatTimestampDate(state.data.consent.recordedAt) })}
            </p>
          )}
          <Cards overview={overview} retry={retry} lines={b.cards} titles={b.cardTitles} />
          <div className="grid gap-4 @min-[80rem]:grid-cols-[minmax(0,1fr)_26.25rem] @min-[80rem]:items-start">
            <section aria-labelledby="bank-verdicts" className="min-w-0">
              <h2 id="bank-verdicts" className="mb-2 mt-0 text-sm font-semibold leading-5">
                {b.verdicts}
              </h2>
              {verdicts}
            </section>
            {/* Beside the verdicts its top meets the first verdict card, below the heading (leading-5 plus mb-2). */}
            <div className="min-w-0 @min-[80rem]:mt-7">
              <OrdersByState overview={overview} retry={retry} needsActionNote={b.needsActionNote} />
            </div>
          </div>
        </>
      )}
    </div>
  )
}
