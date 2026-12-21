import type { ExposureBreakdown, Label } from '../api/types'
import { formatVnd } from '../format'
import { Tag } from './Badge'
import { useT } from '../i18n'
import { pick } from '../i18n/lookup'

const CURRENCY_SIGN = '₫'

/** The note of one label: a footnote under the amount, its explanation in a tip (see Tag). */
export function LabelChip({ label }: { label: Label }) {
  const { t } = useT()
  const entry = pick(t.orders.labels, label, t.orders.unknownLabel)
  return <Tag title={entry.explanation}>{entry.label}</Tag>
}

/** The parts of a figure that rest on something other than the contract and are not zero, each with its label. */
export function labelledParts(parts: ExposureBreakdown): { label: Label; vnd: number }[] {
  const all: { label: Label; vnd: number }[] = [
    { label: 'ASSUMED_CARD_RAIL', vnd: parts.assumedCardRailVnd },
    { label: 'PROJECTION', vnd: parts.projectedVnd },
    { label: 'CONFLICTING_EVIDENCE', vnd: parts.conflictingEvidenceVnd },
    { label: 'REPORTING_CONVENTION', vnd: parts.reportingConventionVnd },
  ]
  return all.filter((part) => part.vnd !== 0)
}

/** The labels of those parts. */
export function labelsOfParts(parts: ExposureBreakdown): Label[] {
  return labelledParts(parts).map((part) => part.label)
}

/** An amount inside a sentence: whole VND as `d.ddd ₫`. */
export function moneyText(vnd: number): string {
  return `${formatVnd(vnd)} ${CURRENCY_SIGN}`
}

/**
 * The only way an amount is printed: whole VND as `d.ddd ₫`, with a note for each label it carries.
 *
 * Placement rule for label notes (provisional, assumed rail, conflicting evidence, reporting convention), the same in
 * every table, card and panel: the amount first, its notes on a line of their own right under it, like a footnote. The
 * block is right-aligned, so the last digit sits on the right edge whether the figure has a note or not and the tabular
 * figures of a column line up digit under digit; a note never pushes an amount sideways or squeezes it. Where the text
 * around the amount is left-aligned (a summary card, a line of text), `start` keeps the amount on the left edge, on the
 * line of the words before it, and the note under it.
 */
export function Money({ vnd, labels = [], start = false }: { vnd: number; labels?: Label[]; start?: boolean }) {
  const tags = [...new Set(labels)]
  if (tags.length === 0) return <span className="tnum whitespace-nowrap">{moneyText(vnd)}</span>
  return (
    <span className={`inline-flex flex-col gap-0.5 ${start ? 'items-start align-baseline' : 'items-end align-middle'}`}>
      <span className="tnum whitespace-nowrap">{moneyText(vnd)}</span>
      {/* A space of its own keeps the amount from running into the first note when the text is read as one string. */}{' '}
      <span className={`inline-flex flex-wrap gap-x-2 gap-y-0.5 ${start ? '' : 'justify-end'}`}>
        {tags.map((label) => (
          <LabelChip key={label} label={label} />
        ))}
      </span>
    </span>
  )
}
