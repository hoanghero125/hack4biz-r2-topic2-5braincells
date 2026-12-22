import type { Figure } from '../../api/types'
import { Badge, Tag } from '../../components/Badge'
import { LabelChip, moneyText } from '../../components/Money'
import { TableScroll, Td, Th } from '../../components/Table'
import { formatDate } from '../../format'
import { counted, interpolate, useT, type Dictionary, type Language } from '../../i18n'
import { formatBps, formatDecimal } from './formatRate'

/** The source the API gives a figure computed from the business's own records. */
const OWN_DATA = 'Merchant data'
/** Terms the reference file records as not published by VPBank; without a value they say so. */
const UNPUBLISHED = new Set(['VPBANK_SETTLEMENT_TIME', 'VPBANK_RECONCILIATION_DATA'])

const isWebAddress = (url: string) => /^https?:\/\//i.test(url)

/** The value of a figure by the kind the API filled in, or null when it carries none. */
function valueText(figure: Figure, lang: Language, f: Dictionary['channels']['figure']): string | null {
  if (figure.valueVnd != null) {
    const high = figure.valueVndHigh
    return high != null && high !== figure.valueVnd ? `${moneyText(figure.valueVnd)} – ${moneyText(high)}` : moneyText(figure.valueVnd)
  }
  if (figure.valueBps != null) {
    const high = figure.valueBpsHigh
    return high != null && high !== figure.valueBps
      ? `${formatBps(figure.valueBps, lang)} – ${formatBps(high, lang)}`
      : formatBps(figure.valueBps, lang)
  }
  if (figure.valueBusinessDays != null) return counted(figure.valueBusinessDays, f.businessDaysOne, f.businessDays)
  if (figure.valueDays != null) return interpolate(Number(figure.valueDays) === 1 ? f.daysOne : f.days, { n: formatDecimal(figure.valueDays, lang) })
  if (figure.valueCount != null) return String(figure.valueCount)
  if (figure.ratio != null) return `${figure.ratio.numerator}/${figure.ratio.denominator}`
  return null
}

/**
 * Where a figure comes from, as quiet text: the contract and the merchant's own records, or a dated publication
 * (a link to it when the API gives a web address). Only an assumption gets a chip, because it is the unusual case.
 */
function Source({ figure }: { figure: Figure }) {
  const { t } = useT()
  const f = t.channels.figure
  const facts = [
    figure.source ? interpolate(f.sourceName, { source: figure.source }) : null,
    figure.retrievedOn ? interpolate(f.retrievedHint, { date: formatDate(figure.retrievedOn) }) : null,
  ].filter((fact): fact is string => fact !== null)

  if (figure.status === 'ASSUMPTION') {
    return (
      <Tag title={facts.join(', ') || undefined}>{f.status.ASSUMPTION}</Tag>
    )
  }
  if (figure.status === 'PUBLISHED') {
    const text = figure.effectiveDate ? interpolate(f.publishedOn, { date: formatDate(figure.effectiveDate) }) : f.status.PUBLISHED
    if (figure.sourceUrl && isWebAddress(figure.sourceUrl)) {
      const name = [text, ...facts].join(', ')
      return (
        <a
          href={figure.sourceUrl}
          target="_blank"
          rel="noopener noreferrer"
          aria-label={interpolate(f.newTab, { name })}
          title={name}
          className="text-accent underline"
        >
          {text}
        </a>
      )
    }
    return (
      <span>
        {text}
        {facts.length > 0 && <span className="sr-only">{`, ${facts.join(', ')}`}</span>}
      </span>
    )
  }
  // A contract term names the contract; a figure worked out from the orders and the statement names the business's data.
  return <span>{figure.source === OWN_DATA ? f.ownData : f.status[figure.status]}</span>
}

/** One figure per row: its caption in the screen language, its value with the chips it needs, and its source. */
export function FigureTable({ figures, label }: { figures: Figure[]; label: string }) {
  const { t, lang } = useT()
  const e = t.channels.advice.evidenceHead
  // Below the width the three columns need, each figure stacks into a block of its own (caption, value with its
  // chips, source) so a value is never cut. The explicit roles keep the table for assistive technology when
  // the rows stop being table rows on the screen.
  return (
    <div className="@container">
      <TableScroll plain label={label}>
        <table role="table" aria-label={label} className="w-full border-collapse text-sm @max-[36rem]:block">
          <thead role="rowgroup" className="@max-[36rem]:sr-only">
            <tr role="row">
              <Th className="@min-[48rem]/table:w-[40%]">{e.figure}</Th>
              <Th align="right" className="@min-[48rem]/table:w-[28%]">{e.value}</Th>
              <Th className="@min-[48rem]/table:w-[32%]">{e.source}</Th>
            </tr>
          </thead>
          <tbody role="rowgroup" className="@max-[36rem]:block">
            {figures.map((figure, index) => {
              const value = valueText(figure, lang, t.channels.figure)
              return (
                <tr key={`${figure.code ?? figure.label}-${figure.termId ?? index}`} role="row" className="@max-[36rem]:block @max-[36rem]:border-b @max-[36rem]:border-rule @max-[36rem]:py-2 @max-[36rem]:last:border-b-0">
                  <Td role="cell" className="min-w-[9rem] py-2 @max-[36rem]:block @max-[36rem]:h-auto @max-[36rem]:border-b-0 @max-[36rem]:px-0 @max-[36rem]:py-0 @max-[36rem]:first:pl-0">
                    <span>{figure.caption?.[lang] ?? figure.label}</span>
                    {(figure.productLabel || figure.productText) && (
                      <span className="block text-[0.8125rem] text-muted">{figure.productLabel?.[lang] ?? figure.productText}</span>
                    )}
                  </Td>
                  <Td role="cell" className="py-2 text-right @max-[36rem]:block @max-[36rem]:h-auto @max-[36rem]:border-b-0 @max-[36rem]:px-0 @max-[36rem]:py-0 @max-[36rem]:text-left">
                    <span className="inline-flex flex-wrap items-center justify-end gap-x-2 gap-y-1 @max-[36rem]:justify-start">
                      {/* The tags come before the value, as with every amount (see Money), so values keep one right edge. */}
                      {value !== null && figure.excludesVat && <Badge tone="neutral">{t.channels.figure.excludesVat}</Badge>}
                      {value !== null && [...new Set(figure.labels)].map((l) => <LabelChip key={l} label={l} />)}{' '}
                      {value !== null ? (
                        <span className="tnum whitespace-nowrap font-medium">{value}</span>
                      ) : (
                        <span className="text-[0.8125rem] text-muted">{UNPUBLISHED.has(figure.code ?? '') ? t.channels.figure.notPublished : t.channels.figure.noData}</span>
                      )}
                    </span>
                  </Td>
                  <Td role="cell" className="py-2 text-[0.8125rem] text-muted @max-[36rem]:block @max-[36rem]:h-auto @max-[36rem]:border-b-0 @max-[36rem]:px-0 @max-[36rem]:py-0 @max-[36rem]:last:pr-0">
                    {/* A space of its own keeps the source from running into the value when the row is read as one string. */}
                    {' '}
                    {value !== null && <Source figure={figure} />}
                  </Td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </TableScroll>
    </div>
  )
}
