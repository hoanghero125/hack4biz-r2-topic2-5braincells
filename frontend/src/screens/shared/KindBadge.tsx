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

/** The kind of a difference as a chip: customer money, money owed to the merchant, books to correct, matched. */
export function KindBadge({ kind }: { kind: DifferenceType }) {
  const { t } = useT()
  return <Badge tone={KIND_TONES[kind]}>{t.common.kinds[kind]}</Badge>
}
