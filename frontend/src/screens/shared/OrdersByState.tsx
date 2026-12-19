import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { MerchantOverview, Pile } from '../../api/types'
import { SectionCard } from '../../components/Card'
import { Money, labelsOfParts } from '../../components/Money'
import { counted, useT } from '../../i18n'
import type { Loaded } from './useLoad'
import { Failed, Loading } from './states'

const RADIUS = 54
const CIRCUMFERENCE = 2 * Math.PI * RADIUS

interface Segment {
  key: string
  label: string
  value: number
  colorVar: string
}

/** A ring drawn from counts: each slice's length is its share of the total. The centre text and the legend carry the numbers. */
function Donut({ segments, total, centre, label }: { segments: Segment[]; total: number; centre: ReactNode; label: string }) {
  let offset = 0
  return (
    <div role="img" aria-label={label} className="relative size-[112px] flex-none">
      <svg viewBox="0 0 132 132" aria-hidden="true" focusable="false" className="block size-full">
        <g transform="rotate(-90 66 66)" fill="none" strokeWidth="20">
          {total === 0 && <circle cx="66" cy="66" r={RADIUS} style={{ stroke: 'var(--color-tint)' }} />}
          {total > 0 &&
            segments
              .filter((s) => s.value > 0)
              .map((s) => {
                const length = (s.value / total) * CIRCUMFERENCE
                const circle = (
                  <circle
                    key={s.key}
                    cx="66"
                    cy="66"
                    r={RADIUS}
                    style={{ stroke: `var(${s.colorVar})` }}
                    strokeDasharray={`${length} ${CIRCUMFERENCE}`}
                    strokeDashoffset={-offset}
                  />
                )
                offset += length
                return circle
              })}
        </g>
      </svg>
      <div className="absolute inset-0 grid place-items-center text-center">
        <div>{centre}</div>
      </div>
    </div>
  )
}

/** The orders split into the piles of the overview: matched, on the way, needing action, and (only when there are some) not assessed. */
export function OrdersByState({
  overview,
  retry,
  needsActionNote,
  links = {},
}: {
  overview: Loaded<MerchantOverview>
  retry: () => void
  needsActionNote?: string
  /** Where a pile's list is, for the piles that have one. */
  links?: Partial<Record<'matched' | 'onTheWay' | 'needsAction' | 'notAssessed', string>>
}) {
  const { t } = useT()
  const s = t.overview.state

  let body
  if (overview.status === 'loading') body = <Loading shape="donut" />
  else if (overview.status === 'error') body = <Failed message={s.error} code={overview.code} onRetry={retry} />
  else {
    const { piles } = overview.data
    const entries: { key: keyof typeof s.piles; pile: Pile; colorVar: string; amount: boolean }[] = [
      { key: 'matched', pile: piles.matched, colorVar: '--color-g-matched', amount: true },
      { key: 'onTheWay', pile: piles.onTheWay, colorVar: '--color-g-way', amount: true },
      { key: 'needsAction', pile: piles.needsAction, colorVar: '--color-amber', amount: false },
    ]
    if (piles.notAssessed.orderCount > 0) {
      entries.push({ key: 'notAssessed', pile: piles.notAssessed, colorVar: '--color-rule-strong', amount: false })
    }
    const total = entries.reduce((sum, e) => sum + e.pile.orderCount, 0)
    const segments = entries.map((e) => ({ key: e.key, label: s.piles[e.key], value: e.pile.orderCount, colorVar: e.colorVar }))
    const ringLabel = counted(total, s.ringLabelOne, s.ringLabel, {
      parts: segments.map((seg) => `${seg.label} ${seg.value}`).join(', '),
    })
    body = (
      <div className="flex flex-wrap items-center gap-x-[18px] gap-y-2">
        <Donut segments={segments} total={total} label={ringLabel} centre={
            <>
              <span className="block font-display text-[22px] font-semibold leading-6">{total}</span>{' '}
              <span className="block text-xs font-medium leading-4 text-muted">{total === 1 ? s.unitOne : s.unit}</span>
            </>
          }
        />
        <ul className="m-0 flex min-w-0 list-none flex-col gap-2 p-0">
          {entries.map((e) => {
            const detail = e.key === 'needsAction' ? (needsActionNote ?? s.needsActionNote) : e.amount ? <Money vnd={e.pile.amountVnd} labels={labelsOfParts(e.pile.parts)} /> : null
            const inner = (
              <>
                <i className="mt-1 size-3 rounded-[3px]" style={{ background: `var(${e.colorVar})` }} />
                <div>
                  <b className="block font-semibold">{s.piles[e.key]}</b>
                  <span className="block text-[13px] leading-[18px] text-muted">
                    {counted(e.pile.orderCount, s.countOne, s.count)}
                    {detail !== null && <> · {detail}</>}
                  </span>
                </div>
              </>
            )
            const to = links[e.key]
            const row = 'grid grid-cols-[12px_minmax(0,1fr)] gap-x-2'
            return (
              <li key={e.key}>
                {to ? (
                  <Link to={to} className={`${row} -mx-1.5 rounded-control px-1.5 py-0.5 hover:bg-tint`}>
                    {inner}
                  </Link>
                ) : (
                  <div className={row}>{inner}</div>
                )}
              </li>
            )
          })}
        </ul>
      </div>
    )
  }

  return <SectionCard title={s.title}>{body}</SectionCard>
}
