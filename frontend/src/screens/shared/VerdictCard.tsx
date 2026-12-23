import { useId } from 'react'
import type { ChannelVerdict, ProviderFacts } from '../../api/types'
import { Badge } from '../../components/Badge'
import { Money } from '../../components/Money'
import { TableScroll, Td, Th } from '../../components/Table'
import { interpolate, useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { FigureTable } from './FigureTable'
import { Fold } from './Fold'
import { ClosestVpbank, VpbankSection } from './VpbankSection'
import { keepWordsWhole } from './keepWordsWhole'
import { partyName } from './partyName'

function Providers({ providers, measuresTab }: { providers: ProviderFacts[]; measuresTab: boolean }) {
  const { t } = useT()
  const p = t.channels.advice.providers
  // Below the width the four columns need, each provider stacks into a block: the name, then each figure with its
  // own label. The explicit roles keep the table for assistive technology when the rows stop being table rows.
  const block = '@max-[38rem]:block @max-[38rem]:h-auto @max-[38rem]:border-b-0 @max-[38rem]:px-0 @max-[38rem]:py-0.5'
  // Stacked, the label before a figure may wrap; the figure itself stays on one line.
  const figure = `${block} @max-[38rem]:flex @max-[38rem]:justify-between @max-[38rem]:gap-3 @max-[38rem]:whitespace-normal @max-[38rem]:before:text-[0.8125rem] @max-[38rem]:before:font-normal @max-[38rem]:before:text-muted @max-[38rem]:before:content-[attr(data-label)_/_'']`
  return (
    <>
      <p className="m-0 mb-1.5 text-[0.8125rem] text-muted">
        {p.owedNote}
        {measuresTab && <span> {p.owedTabNote}</span>}
      </p>
      <div className="@container">
        <TableScroll plain label={p.title}>
          <table role="table" className="w-full border-collapse text-sm @max-[38rem]:block">
            <thead role="rowgroup" className="@max-[38rem]:sr-only">
              <tr role="row">
                <Th className="@min-[48rem]/table:w-[34%]">{p.columns.provider}</Th>
                <Th align="right" className="@min-[48rem]/table:w-[22%]">{p.columns.settled}</Th>
                <Th align="right" className="@min-[48rem]/table:w-[22%]">{p.columns.exceptions}</Th>
                <Th align="right" className="@min-[48rem]/table:w-[22%]">{p.columns.owed}</Th>
              </tr>
            </thead>
            <tbody role="rowgroup" className="@max-[38rem]:block">
              {providers.map((provider) => (
                <tr key={provider.provider} role="row" className="@max-[38rem]:block @max-[38rem]:border-b @max-[38rem]:border-rule @max-[38rem]:py-2 @max-[38rem]:last:border-b-0">
                  <Td role="cell" className={`whitespace-nowrap ${block} @max-[38rem]:first:pl-0 @max-[38rem]:whitespace-normal`}>
                    <span className="font-semibold">{partyName(t, provider.provider)}</span>
                    {provider.providerLowVolume && (
                      <span className="ml-2">
                        <Badge tone="neutral" title={t.channels.measures.lowVolumeHint}>
                          {t.channels.measures.lowVolume}
                        </Badge>
                      </span>
                    )}
                    {provider.counterpartyRisk && (
                      <span className="ml-2">
                        <Badge tone="neutral" title={p.counterpartyRiskHint}>
                          {p.counterpartyRisk}
                        </Badge>
                      </span>
                    )}
                  </Td>
                  <Td role="cell" num data-label={p.columns.settled} className={figure}>
                    {provider.providerSettledOrders}
                  </Td>
                  <Td role="cell" num data-label={p.columns.exceptions} className={figure}>
                    {provider.attributableExceptions}
                  </Td>
                  <Td role="cell" num data-label={p.columns.owed} className={`whitespace-nowrap ${figure} @max-[38rem]:last:pr-0`}>
                    <Money vnd={provider.attributableOwedVnd} />
                  </Td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableScroll>
      </div>
    </>
  )
}

/**
 * The verdict for one channel (or for the whole business): the chip, the rule, the reason and the switch line stay
 * open; the figures behind it, the providers and the VPBank comparison are closed until the reader opens them.
 */
export function VerdictCard({ verdict, wholeBusiness = false, measuresTab = true }: { verdict: ChannelVerdict; wholeBusiness?: boolean; measuresTab?: boolean }) {
  const { t, lang } = useT()
  const a = t.channels.advice
  const titleId = useId()
  const served = verdict.vpbankBlocks.length > 0 ? verdict.vpbankBlocks : verdict.vpbank ? [verdict.vpbank] : []
  // The VPBank service for the recommended kind of payment stands open on the card and comes first among the comparisons.
  const closest = verdict.alternativeProvider ? served.find((block) => block.covers === verdict.alternativeProvider) : undefined
  const blocks = closest ? [closest, ...served.filter((block) => block !== closest)] : served
  const reason = verdict.reason ? verdict.reason[lang] : verdict.summary
  const lines: string[] = []
  if (verdict.alternativeProvider) {
    lines.push(
      verdict.movedProviders.length > 0
        ? interpolate(a.switchFromTo, { from: verdict.movedProviders.map((code) => partyName(t, code)).join(', '), to: partyName(t, verdict.alternativeProvider) })
        : interpolate(a.switchTo, { to: partyName(t, verdict.alternativeProvider) }),
    )
  }
  const separateAccount = verdict.addMethod === 'SEPARATE_BUSINESS_ACCOUNT'
  if (verdict.addMethod && !separateAccount) lines.push(interpolate(a.addMethodLine, { method: pick(a.addMethods, verdict.addMethod, verdict.addMethod) }))

  return (
    <article aria-labelledby={titleId} className="min-w-0 rounded-card border border-rule bg-sheet px-[1.125rem] py-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id={titleId} className="m-0 flex flex-wrap items-baseline gap-x-2 text-sm font-semibold leading-5">
          {wholeBusiness ? a.wholeBusiness : partyName(t, verdict.channel)}
          {!wholeBusiness && verdict.provider && <span className="text-[0.8125rem] font-normal text-muted">{partyName(t, verdict.provider)}</span>}
        </h2>
        <Badge tone="neutral">{separateAccount ? a.separateAccount : pick(a.verdicts, verdict.verdict, verdict.verdict)}</Badge>
      </div>
      <p className="m-0 mt-1 text-[0.8125rem] text-muted">
        {interpolate(a.rule, { rule: pick(a.rules, verdict.rule, a.unknownRule) })}
      </p>
      <p className="m-0 mt-2 text-sm leading-[1.375rem]">{keepWordsWhole(reason)}</p>
      {lines.map((line) => (
        <p key={line} className="m-0 mt-1 text-sm font-medium">
          {line}
        </p>
      ))}
      {closest && verdict.alternativeProvider && <ClosestVpbank block={closest} alternative={verdict.alternativeProvider} />}
      {verdict.evidence.length > 0 && (
        <Fold title={a.evidence} count={verdict.evidence.length}>
          <FigureTable figures={verdict.evidence} label={a.evidence} />
        </Fold>
      )}
      {verdict.providers.length > 0 && (
        <Fold title={a.providers.title} count={verdict.providers.length}>
          <Providers providers={verdict.providers} measuresTab={measuresTab} />
        </Fold>
      )}
      <VpbankSection blocks={blocks} />
    </article>
  )
}
