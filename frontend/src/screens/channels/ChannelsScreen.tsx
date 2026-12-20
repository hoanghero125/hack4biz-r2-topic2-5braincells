import { useId } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { Tabs, panelId, tabId } from '../../components/Tabs'
import { useT } from '../../i18n'
import { SwapProvider, useSwapScope } from '../../motion'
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
  // The card is one block: a tab, or what a tab reads, cross-fades in it and the card eases to its new height.
  const [cardRef, swapCard] = useSwapScope<HTMLElement>()

  return (
    <section ref={cardRef} className="min-w-0 rounded-card border border-rule bg-sheet px-[1.125rem] py-3.5">
      <Tabs items={items} value={tab} onChange={(id) => swapCard(() => setParams({ tab: id }), 'rise')} label={t.channels.tabsLabel} prefix={prefix} />
      <div role="tabpanel" id={panelId(prefix)} aria-labelledby={tabId(prefix, tab)} className="pt-3.5">
        <SwapProvider run={swapCard}>
          {tab === 'measures' && <MeasuresTab merchantId={merchantId} />}
          {tab === 'advice' && <AdviceTab merchantId={merchantId} />}
          {tab === 'sharing' && <SharingTab merchantId={merchantId} />}
        </SwapProvider>
      </div>
    </section>
  )
}
