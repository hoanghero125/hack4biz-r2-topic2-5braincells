import { useId } from 'react'
import type { VpbankBlock } from '../../api/types'
import { Badge } from '../../components/Badge'
import { counted, interpolate, useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { FigureTable } from './FigureTable'
import { Fold } from './Fold'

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
