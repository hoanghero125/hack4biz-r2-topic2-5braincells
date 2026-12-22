import type { ExposureBreakdown, MerchantOverview } from '../../api/types'
import { Button } from '../../components/Button'
import { SummaryCard } from '../../components/Card'
import { Bar } from '../../components/Skeleton'
import { Money, labelledParts } from '../../components/Money'
import { useT } from '../../i18n'
import type { Loaded } from './useLoad'

type CardKey = 'earned' | 'received' | 'owed' | 'held'

/** The line under each card, and the one for a held total of zero. */
export type CardLines = Record<CardKey | 'heldNone', string>

function figureOf(overview: MerchantOverview, key: CardKey): { vnd: number; parts: ExposureBreakdown | null } {
  switch (key) {
    case 'earned':
      return { vnd: overview.earnedVnd, parts: overview.earnedParts }
    case 'received':
      return { vnd: overview.receivedVnd, parts: null }
    case 'owed':
      return { vnd: overview.owed.totalVnd, parts: overview.owed }
    case 'held':
      return { vnd: overview.held.totalVnd, parts: overview.held }
  }
}

/** The four totals: due, received, owed and held. `lines` and `titles` word the line and the title of a card for its reader. */
export function Cards({
  overview,
  retry,
  lines,
  titles = {},
}: {
  overview: Loaded<MerchantOverview>
  retry: () => void
  lines?: CardLines
  titles?: Partial<Record<CardKey, string>>
}) {
  const { t } = useT()
  const keys: CardKey[] = ['earned', 'received', 'owed', 'held']
  const cards = t.overview.cards
  const sub: CardLines = lines ?? {
    earned: cards.earned.sub,
    received: cards.received.sub,
    owed: cards.owed.sub,
    held: cards.held.sub,
    heldNone: cards.heldNone,
  }
  return (
    <section aria-label={t.overview.cardsLabel} className="mb-4 grid grid-cols-1 gap-4 @min-[40rem]:grid-cols-2 @min-[80rem]:grid-cols-4">
      {overview.status === 'loading' && (
        <p role="status" className="sr-only">
          {t.overview.loading}
        </p>
      )}
      {keys.map((key) => {
        const card = { ...cards[key], title: titles[key] ?? cards[key].title }
        if (overview.status === 'loading') {
          return <SummaryCard key={key} title={card.title} value={<Bar className="h-7 w-32" />} sub={sub[key]} />
        }
        if (overview.status === 'error') {
          return (
            <SummaryCard
              key={key}
              title={card.title}
              value={
                <span className="block text-sm font-normal text-danger">
                  {cards.error}
                  <span className="block">{t.common.errors[overview.code]}</span>
                </span>
              }
              sub={<Button onClick={retry}>{t.common.retry}</Button>}
            />
          )
        }
        const { vnd, parts } = figureOf(overview.data, key)
        return (
          <SummaryCard
            key={key}
            title={card.title}
            value={<Money vnd={vnd} />}
            sub={
              <>
                {parts &&
                  labelledParts(parts).map((part) => (
                    <div key={part.label} className="mb-0.5 text-text">
                      <Money start vnd={part.vnd} labels={[part.label]} />
                    </div>
                  ))}
                {key === 'held' && vnd === 0 ? sub.heldNone : sub[key]}
              </>
            }
          />
        )
      })}
    </section>
  )
}
