import { useId } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { Tabs, panelId, tabId } from '../../components/Tabs'
import { useT } from '../../i18n'
import { AdviceTab } from './AdviceTab'
import { MeasuresTab } from './MeasuresTab'
import { SharingTab } from './SharingTab'

const TABS = ['measures', 'advice', 'sharing'] as const
type Tab = (typeof TABS)[number]

/** Routes keep one analysis per merchant. */
export function ChannelsScreen() {
  const { merchantId = '' } = useParams()
  return <ChannelsView key={merchantId} merchantId={merchantId} />
}

function ChannelsView({ merchantId }: { merchantId: string }) {
  const { t } = useT()
  const [params, setParams] = useSearchParams()
  const prefix = useId()
  const asked = params.get('tab')
  const tab: Tab = TABS.find((candidate) => candidate === asked) ?? 'measures'
  const items = TABS.map((id) => ({ id, label: t.channels.tabs[id] }))

  return (
    <section className="min-w-0 rounded-card border border-rule bg-sheet px-[18px] py-3.5">
      <Tabs variant="line" items={items} value={tab} onChange={(id) => setParams({ tab: id })} label={t.channels.tabsLabel} prefix={prefix} />
      <div role="tabpanel" id={panelId(prefix)} aria-labelledby={tabId(prefix, tab)} className="pt-3.5">
        {tab === 'measures' && <MeasuresTab merchantId={merchantId} />}
        {tab === 'advice' && <AdviceTab merchantId={merchantId} />}
        {tab === 'sharing' && <SharingTab merchantId={merchantId} />}
      </div>
    </section>
  )
}
