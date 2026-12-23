import type { DifferenceType } from '../../api/types'
import { Badge, type Tone } from '../../components/Badge'
import { useT } from '../../i18n'

export const KIND_TONES: Record<DifferenceType, Tone> = {
  EXCESS: 'customer',
  LOSS: 'action',
  BOOKKEEPING: 'problem',
  DELAY: 'neutral',
  NONE: 'ok',
  NOT_ASSESSED: 'neutral',
}

/**
 * Placement rule for the kind chip (and every status chip), the same in every table: it has a column of its own,
 * left-aligned, and never shares a cell with text; the column is one width wherever the chip appears, wide enough for
 * the longest kind in either language, so the column after it starts at the same edge on every row.
 */
export const KIND_COLUMN = 'w-[9.5rem] whitespace-nowrap'

/** The kind of a difference as a chip: customer money, money owed to the merchant, books to correct, matched. */
export function KindBadge({ kind }: { kind: DifferenceType }) {
  const { t } = useT()
  return <Badge tone={KIND_TONES[kind]}>{t.common.kinds[kind]}</Badge>
}
