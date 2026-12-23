import { useId } from 'react'
import type { Figure, VpbankBlock } from '../../api/types'
import { Badge } from '../../components/Badge'
import { LabelChip, moneyText } from '../../components/Money'
import { formatDate } from '../../format'
import { counted, interpolate, useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { FigureTable } from './FigureTable'
import { Fold } from './Fold'
import { formatBps } from './formatRate'
import { keepWordsWhole } from './keepWordsWhole'
import { partyName } from './partyName'

function Block({ block }: { block: VpbankBlock }) {
  const { t, lang } = useT()
  const v = t.channels.vpbank
  const titleId = useId()
  const covered = block.covers ? pick(v.covered, block.covers, null) : null
  const reasons = block.notRankedReasons.map((reason) => pick(v.notRankedReasons, reason, reason)).join('; ')
  return (
    <section aria-labelledby={titleId} className="rounded-control border border-rule px-3 py-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        {/* The API names the VPBank service in English only; a name this language words itself is not marked as English. */}
        <h4 id={titleId} lang={pick(v.serviceNames, block.service, block.service) === block.service ? 'en' : undefined} className="m-0 text-sm font-semibold">
          {pick(v.serviceNames, block.service, block.service)}
        </h4>
        <span className="inline-flex flex-wrap items-center gap-1">
          <Badge tone="neutral">{v.fit[block.fit]}</Badge>
          {covered && <Badge tone="neutral">{interpolate(v.covers, { type: covered })}</Badge>}
        </span>
      </div>
      <p className="m-0 mt-1 text-sm font-medium">{v.ranking[block.ranking]}</p>
      {block.notRankedReasons.length > 0 && <p className="m-0 text-[0.8125rem] text-muted">{interpolate(v.notRanked, { reasons })}</p>}
      {block.comparison.length > 0 && <FigureTable figures={block.comparison} label={v.figuresLabel} />}
      {block.betterIfText && <p className="m-0 mt-1.5 text-[0.8125rem] text-muted">{block.betterIfText[lang]}</p>}
    </section>
  )
}

/**
 * The VPBank service for the kind of payment the verdict recommends, open on the card: its fee, what it costs on the same
 * orders beside the recommendation and today's contract, and when it would be the better choice. A sentence whose figures
 * the API does not give is left out.
 */
export function ClosestVpbank({ block, alternative }: { block: VpbankBlock; alternative: string }) {
  const { t, lang } = useT()
  const v = t.channels.vpbank
  const figure = (code: string): Figure | undefined => block.comparison.find((f) => f.code === code)
  const rate = figure('VPBANK_RATE')
  const costs = [figure('VPBANK_FEES'), figure('TOP_CHOICE_COST'), figure('CURRENT_CONTRACT_COST')]
  const [fees, best, now] = costs
  const days = figure('CONTRACT_SETTLEMENT_DAYS')?.valueBusinessDays
  const service = pick(v.serviceNames, block.service, block.service)
  const sentences = [
    rate?.valueBps != null && rate.effectiveDate
      ? interpolate(v.closest.fee, { rate: formatBps(rate.valueBps, lang), date: formatDate(rate.effectiveDate) })
      : null,
    // The three costs are of the same orders, which are those of the providers named.
    fees?.valueVnd != null && fees.valueCount != null && best?.valueVnd != null && now?.valueVnd != null && now.valueCount === fees.valueCount && now.pricedOn.length > 0
      ? interpolate(v.closest.cost, {
          orders: counted(fees.valueCount, v.closest.ordersOne, v.closest.orders),
          providers: now.pricedOn.map((code) => partyName(t, code)).join(', '),
          vpbank: moneyText(fees.valueVnd),
          to: partyName(t, alternative),
          best: moneyText(best.valueVnd),
          now: moneyText(now.valueVnd),
        })
      : null,
    block.ranking === 'VPBANK_COSTLIER' && days != null
      ? interpolate(v.closest.betterIf, { days: counted(days, t.channels.figure.businessDaysOne, t.channels.figure.businessDays) })
      : `${v.ranking[block.ranking]}.`,
  ].filter((sentence): sentence is string => sentence !== null)
  return (
    <div className="mt-2.5 rounded-control border border-rule bg-band px-3 py-2 text-[0.8125rem] leading-5">
      <p className="m-0 font-semibold">{interpolate(v.closest.title, { service })}</p>
      <p className="m-0">
        {keepWordsWhole(sentences.join(' '))} {[...new Set(costs.flatMap((f) => f?.labels ?? []))].map((label) => <LabelChip key={label} label={label} />)}
      </p>
    </div>
  )
}

/** The VPBank blocks of one verdict, each once, closed until opened; the note that they are not an offer comes first. */
export function VpbankSection({ blocks }: { blocks: VpbankBlock[] }) {
  const { t } = useT()
  const v = t.channels.vpbank
  if (blocks.length === 0) return null
  return (
    <Fold title={v.title} count={counted(blocks.length, v.servicesOne, v.services)}>
      <p className="m-0 mb-2 text-[0.8125rem] text-muted">{v.note}</p>
      <div className="flex flex-col gap-2.5">
        {blocks.map((block, index) => (
          <Block key={`${block.service}-${index}`} block={block} />
        ))}
      </div>
    </Fold>
  )
}
