import type { DifferenceType } from '../../api/types'
import { Badge, type Tone } from '../../components/Badge'
import { useT } from '../../i18n'

const TONES: Record<DifferenceType, Tone> = {
  EXCESS: 'customer',
  LOSS: 'owed',
  BOOKKEEPING: 'books',
  DELAY: 'wait',
  NONE: 'neutral',
  NOT_ASSESSED: 'neutral',
}

/** The kind of a difference as a chip: customer money, money owed to the merchant, books to correct. */
export function KindBadge({ kind }: { kind: DifferenceType }) {
  const { t } = useT()
  return <Badge tone={TONES[kind]}>{t.common.kinds[kind]}</Badge>
}
