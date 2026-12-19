import { useId } from 'react'
import type { ChannelVerdict, ProviderFacts } from '../../api/types'
import { Badge } from '../../components/Badge'
import { Money } from '../../components/Money'
import { TableScroll, Td, Th } from '../../components/Table'
import { interpolate, useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { FigureTable } from './FigureTable'
import { Fold } from './Fold'
import { VpbankSection } from './VpbankSection'

function Providers({ providers }: { providers: ProviderFacts[] }) {
  const { t } = useT()
  const p = t.channels.advice.providers
  return (
    <>
      <p className="m-0 mb-1.5 text-[13px] text-muted">{p.owedNote}</p>
      <TableScroll plain label={p.title}>
        <table className="w-full min-w-[420px] border-collapse text-sm">
          <thead>
            <tr>
              <Th>{p.columns.provider}</Th>
              <Th align="right">{p.columns.settled}</Th>
              <Th align="right">{p.columns.exceptions}</Th>
              <Th align="right">{p.columns.owed}</Th>
            </tr>
          </thead>
          <tbody>
            {providers.map((provider) => (
              <tr key={provider.provider}>
                <Td className="whitespace-nowrap">
                  <span className="font-semibold">{provider.provider}</span>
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
                <Td num>{provider.providerSettledOrders}</Td>
                <Td num>{provider.attributableExceptions}</Td>
                <Td num className="whitespace-nowrap">
                  <Money vnd={provider.attributableOwedVnd} />
                </Td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableScroll>
    </>
  )
}

/**
 * The verdict for one channel (or for the whole business): the chip, the rule, the reason and the switch line stay
 * open; the figures behind it, the providers and the VPBank comparison are closed until the reader opens them.
 */
export function VerdictCard({ verdict, wholeBusiness = false }: { verdict: ChannelVerdict; wholeBusiness?: boolean }) {
  const { t, lang } = useT()
  const a = t.channels.advice
  const titleId = useId()
  const blocks = verdict.vpbankBlocks.length > 0 ? verdict.vpbankBlocks : verdict.vpbank ? [verdict.vpbank] : []
  const reason = verdict.reason ? verdict.reason[lang] : verdict.summary
  const lines: string[] = []
  if (verdict.alternativeProvider) {
    lines.push(
      verdict.movedProviders.length > 0
        ? interpolate(a.switchFromTo, { from: verdict.movedProviders.join(', '), to: verdict.alternativeProvider })
        : interpolate(a.switchTo, { to: verdict.alternativeProvider }),
    )
  }
  if (verdict.addMethod) lines.push(interpolate(a.addMethodLine, { method: pick(a.addMethods, verdict.addMethod, verdict.addMethod) }))

  return (
    <article aria-labelledby={titleId} className="min-w-0 rounded-card border border-rule bg-sheet px-[18px] py-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id={titleId} className="m-0 flex flex-wrap items-baseline gap-x-2 text-sm font-semibold leading-5">
          {wholeBusiness ? a.wholeBusiness : verdict.channel}
          {(wholeBusiness || verdict.provider) && <span className="text-[13px] font-normal text-muted">{wholeBusiness ? verdict.channel : verdict.provider}</span>}
        </h2>
        <Badge tone="neutral">{pick(a.verdicts, verdict.verdict, verdict.verdict)}</Badge>
      </div>
      <p className="m-0 mt-1 text-[13px] text-muted">
        {interpolate(a.rule, { rule: pick(a.rules, verdict.rule, a.unknownRule) })}
      </p>
      <p className="m-0 mt-2 text-sm leading-[22px]">{reason}</p>
      {lines.map((line) => (
        <p key={line} className="m-0 mt-1 text-sm font-medium">
          {line}
        </p>
      ))}
      {verdict.evidence.length > 0 && (
        <Fold title={a.evidence} count={verdict.evidence.length}>
          <FigureTable figures={verdict.evidence} label={a.evidence} />
        </Fold>
      )}
      {verdict.providers.length > 0 && (
        <Fold title={a.providers.title} count={verdict.providers.length}>
          <Providers providers={verdict.providers} />
        </Fold>
      )}
      <VpbankSection blocks={blocks} />
    </article>
  )
}
