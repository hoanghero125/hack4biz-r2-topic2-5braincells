import type { ExposureBreakdown, Label } from '../api/types'
import { formatVnd } from '../format'
import { Tag } from './Badge'
import { useT } from '../i18n'
import { pick } from '../i18n/lookup'

const CURRENCY_SIGN = '₫'

/**
 * The marker of one label: a small, quiet tag beside the amount (the explanation is its title). It is square-cornered
 * and grey so it never reads as a status, and it never breaks away from its amount.
 */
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

/** The only way an amount is printed: whole VND as `d.ddd ₫`, with a small tag for each label it carries. */
export function Money({ vnd, labels = [], wrap = false }: { vnd: number; labels?: Label[]; wrap?: boolean }) {
  return (
    <span className={`inline-flex items-center gap-x-1.5 ${wrap ? 'flex-wrap justify-end gap-y-1' : ''}`}>
      <span className="tnum whitespace-nowrap">{moneyText(vnd)}</span>
      {[...new Set(labels)].map((label) => (
        <LabelChip key={label} label={label} />
      ))}
    </span>
  )
}
