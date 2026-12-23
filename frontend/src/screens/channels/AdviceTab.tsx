import { useCallback } from 'react'
import { Badge } from '../../components/Badge'
import { EmptyState } from '../../components/EmptyState'
import { formatTimestampDate } from '../../format'
import { interpolate, useT } from '../../i18n'
import { useSession } from '../../session'
import { Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'
import { VerdictList } from '../shared/VerdictList'

/** The verdict for each channel with its rule, its reasons and the VPBank comparison. */
export function AdviceTab({ merchantId }: { merchantId: string }) {
  const { t } = useT()
  const { client } = useSession()
  const a = t.channels.advice
  const load = useCallback(() => client.getRecommendation(merchantId), [client, merchantId])
  const { state, retry } = useLoad(load, `advice:${merchantId}`)

  if (state.status === 'loading') return <Loading shape="verdicts" />
  if (state.status === 'error') return <Failed message={a.error} code={state.code} onRetry={retry} />
  const rec = state.data
  const empty = rec.verdicts.length === 0 && rec.merchantVerdicts.length === 0
  return (
    <div className="flex flex-col gap-3">
      <p className="m-0 flex flex-wrap items-center gap-2 text-[0.8125rem] text-muted">
        {rec.source === 'DETERMINISTIC' && (
          <Badge tone="neutral" title={a.rulesOnlyHint}>
            {a.rulesOnly}
          </Badge>
        )}
        <span>{interpolate(a.generated, { date: formatTimestampDate(rec.generatedAt) })}</span>
      </p>
      {empty ? <EmptyState message={a.empty} /> : <VerdictList verdicts={rec.verdicts} wholeBusiness={rec.merchantVerdicts} />}
    </div>
  )
}
