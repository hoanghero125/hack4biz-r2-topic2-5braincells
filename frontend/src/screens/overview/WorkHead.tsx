import { useCallback, useId, useState } from 'react'
import { Link } from 'react-router-dom'
import type { ApiClient } from '../../api/client'
import type { DifferenceType } from '../../api/types'
import { SectionCard } from '../../components/Card'
import { Tabs, panelId, tabId } from '../../components/Tabs'
import { counted, useT } from '../../i18n'
import { WorkTable, useWorkReferences } from '../shared/WorkTable'
import { EmptyToOrders, Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'
import { useSwapScope } from '../../motion'

type Tab = 'ALL' | Extract<DifferenceType, 'EXCESS' | 'LOSS' | 'BOOKKEEPING'>
/** The head of the list shows this many rows; the work screen shows the rest. */
const ROWS = 5

/** The first rows of the work waiting for a person: findings that await a decision, then proposed ones. */
export function WorkHead({ client, merchantId }: { client: ApiClient; merchantId: string }) {
  const { t, lang } = useT()
  const w = t.overview.work
  const prefix = useId()
  const [tab, setTab] = useState<Tab>('ALL')

  const loadFindings = useCallback(() => {
    const differenceType = tab === 'ALL' ? undefined : tab
    return Promise.all([
      client.getFindings(merchantId, { state: 'AWAITING_DETERMINATION', differenceType, pageSize: ROWS }),
      client.getFindings(merchantId, { state: 'PROPOSED', differenceType, pageSize: ROWS }),
    ])
  }, [client, merchantId, tab])
  // A tab keeps the rows on show until the next ones are there, then the card cross-fades to them and eases to its new height.
  const [cardRef, swapCard] = useSwapScope()
  const findings = useLoad(loadFindings, `work-head:${merchantId}:${tab}`, { keepPrevious: true, swap: swapCard })
  const references = useWorkReferences(client, merchantId)

  const items = [
    { id: 'ALL', label: w.tabAll },
    { id: 'EXCESS', label: t.common.kinds.EXCESS },
    { id: 'LOSS', label: t.common.kinds.LOSS },
    { id: 'BOOKKEEPING', label: t.common.kinds.BOOKKEEPING },
  ]

  function retry() {
    findings.retry()
    references.retry()
  }

  let count: string | undefined
  let body
  if (findings.state.status === 'error' || references.state.status === 'error') {
    const failed = findings.state.status === 'error' ? findings.state : references.state.status === 'error' ? references.state : null
    body = <Failed message={w.error} code={failed?.code} onRetry={retry} />
  } else if (findings.state.status === 'loading' || references.state.status === 'loading') {
    body = <Loading shape="table" columns={5} rows={4} />
  } else {
    const [awaiting, proposed] = findings.state.data
    const total = awaiting.pagination.totalItems + proposed.pagination.totalItems
    count = counted(total, w.countOne, w.count)
    const rows = [...awaiting.data, ...proposed.data].slice(0, ROWS)
    body =
      rows.length === 0 ? (
        <EmptyToOrders message={w.empty} merchantId={merchantId} />
      ) : (
        <WorkTable merchantId={merchantId} rows={rows} proposals={references.state.data.proposals} causes={references.state.data.causes} lang={lang} compact />
      )
  }

  return (
    <div ref={cardRef} className="min-w-0">
    <SectionCard
      title={w.title}
      meta={count}
      footer={
        <Link to={`/merchants/${encodeURIComponent(merchantId)}/work`} className="text-[0.8125rem] font-medium text-accent hover:underline">
          {w.seeAll}
        </Link>
      }
    >
      <div className="mb-2.5">
        <Tabs items={items} value={tab} onChange={(id) => swapCard(() => setTab(id as Tab), 'rise')} label={w.tabsLabel} prefix={prefix} />
      </div>
      <div role="tabpanel" id={panelId(prefix)} aria-labelledby={tabId(prefix, tab)} aria-busy={findings.stale} className="busy-dim">
        {body}
      </div>
    </SectionCard>
    </div>
  )
}
