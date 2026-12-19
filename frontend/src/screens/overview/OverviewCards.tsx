import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { ExposureBreakdown, MerchantOverview } from '../../api/types'
import { Button } from '../../components/Button'
import { SummaryCard } from '../../components/Card'
import { Money, labelledParts } from '../../components/Money'
import { Bar } from '../../components/Skeleton'
import { useT } from '../../i18n'
import type { Loaded } from '../shared/useLoad'

type Key = 'earned' | 'received' | 'owed' | 'held'

/** A figure that opens the list it counts; a figure with no such list stays plain. */
function Figure({ vnd, to }: { vnd: number; to?: string }) {
  const money = <Money vnd={vnd} />
  if (!to) return money
  return (
    <Link to={to} className="rounded-control hover:underline">
      {money}
    </Link>
  )
}

/** What the money still owed is made of: the part the contract settles, then each part that rests on something else, with its label. */
function Composition({ parts }: { parts: ExposureBreakdown }) {
  const { t } = useT()
  const c = t.overview.cards
  const labelled = labelledParts(parts)
  return (
    <div className="min-w-[12rem] flex-1 text-[13px] leading-[18px]">
      <p className="m-0 text-muted">{c.composition}</p>
      <dl className="m-0 mt-1 flex flex-col gap-0.5">
        <div className="flex items-baseline justify-between gap-4">
          <dt>{c.contractual}</dt>
          <dd className="m-0 font-medium">
            <Money vnd={parts.contractualVnd} />
          </dd>
        </div>
        {labelled.map((part) => (
          <div key={part.label} className="flex items-baseline justify-between gap-4">
            <dt className="sr-only">{part.label}</dt>
            <dd className="m-0 ml-auto font-medium">
              <Money vnd={part.vnd} labels={[part.label]} wrap />
            </dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

/**
 * The four totals, with the money still owed leading: larger, and with what it is made of beside it. The
 * others are quieter and of one size. A figure links to the list of what it counts where such a list exists.
 */
export function OverviewCards({ overview, retry, merchantId }: { overview: Loaded<MerchantOverview>; retry: () => void; merchantId: string }) {
  const { t } = useT()
  const cards = t.overview.cards
  const base = `/merchants/${encodeURIComponent(merchantId)}`
  const links: Partial<Record<Key, string>> = { owed: `${base}/work?kind=LOSS`, held: `${base}/work?kind=EXCESS` }

  const failed = (
    <span className="block text-sm font-normal text-danger">
      {cards.error}
      {overview.status === 'error' && <span className="block">{t.common.errors[overview.code]}</span>}
    </span>
  )
  const value = (key: Key): ReactNode => {
    if (overview.status === 'loading') return <Bar className={key === 'owed' ? 'h-9 w-44' : 'h-6 w-28'} />
    if (overview.status === 'error') return failed
    const data = overview.data
    const vnd = key === 'earned' ? data.earnedVnd : key === 'received' ? data.receivedVnd : key === 'owed' ? data.owed.totalVnd : data.held.totalVnd
    return <Figure vnd={vnd} to={links[key]} />
  }
  const sub = (key: Key): ReactNode => {
    if (overview.status === 'error') return <Button onClick={retry}>{t.common.retry}</Button>
    if (key === 'owed') return cards.owed.sub
    const parts = overview.status === 'ready' ? (key === 'earned' ? overview.data.earnedParts : key === 'held' ? overview.data.held : null) : null
    const heldNone = key === 'held' && overview.status === 'ready' && overview.data.held.totalVnd === 0
    return (
      <>
        {parts &&
          labelledParts(parts).map((part) => (
            <div key={part.label} className="mb-0.5 text-text">
              <Money vnd={part.vnd} labels={[part.label]} />
            </div>
          ))}
        {heldNone ? cards.heldNone : cards[key].sub}
      </>
    )
  }

  const owedParts = overview.status === 'ready' ? overview.data.owed : null
  return (
    <section aria-label={t.overview.cardsLabel} className="mb-4 grid grid-cols-1 gap-4 sm:grid-cols-3 xl:grid-cols-[minmax(0,1.7fr)_repeat(3,minmax(0,1fr))]">
      {overview.status === 'loading' && (
        <p role="status" className="sr-only">
          {t.overview.loading}
        </p>
      )}
      <article className="min-w-0 rounded-card border border-accent-edge bg-sheet p-4 sm:col-span-3 sm:px-5 xl:col-span-1">
        <h2 className="m-0 font-sans text-sm font-semibold leading-5 text-text">{cards.owed.title}</h2>
        <div className="mt-2 flex flex-wrap items-end gap-x-8 gap-y-3">
          <div>
            <div className="font-display text-[34px] font-semibold leading-10">{value('owed')}</div>
            <div className="mt-1 text-[13px] leading-[18px] text-muted">{sub('owed')}</div>
          </div>
          {owedParts && owedParts.totalVnd > 0 && <Composition parts={owedParts} />}
        </div>
      </article>
      {(['earned', 'received', 'held'] as const).map((key) => (
        <SummaryCard key={key} quiet title={cards[key].title} value={value(key)} sub={sub(key)} />
      ))}
    </section>
  )
}
