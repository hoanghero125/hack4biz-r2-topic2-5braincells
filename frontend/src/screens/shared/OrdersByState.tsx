import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { MerchantOverview, Pile } from '../../api/types'
import { SectionCard } from '../../components/Card'
import { Money, labelsOfParts } from '../../components/Money'
import { counted, useT } from '../../i18n'
import { ordersPath } from './ordersPath'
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
function Donut({ segments, total, centre, label, small }: { segments: Segment[]; total: number; centre: ReactNode; label: string; small: boolean }) {
  let offset = 0
  return (
    <div role="img" aria-label={label} className={`relative flex-none ${small ? 'size-24' : 'size-28'}`}>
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
  seeOnTheWay,
  merchantId,
  plain = false,
}: {
  overview: Loaded<MerchantOverview>
  retry: () => void
  needsActionNote?: string
  /** Where the money on the way is listed; a plain link under the piles, worded as navigation. */
  seeOnTheWay?: string
  /** The business whose Orders list the piles open; left out where the reader has no such list (the bank). */
  merchantId?: string
  /** Inside a frame shared with another block: no frame of its own, and a smaller ring. */
  plain?: boolean
}) {
  const { t } = useT()
  const s = t.overview.state

  let body
  if (overview.status === 'loading') body = <Loading shape="donut" />
  else if (overview.status === 'error') body = <Failed message={s.error} code={overview.code} onRetry={retry} />
  else {
    const { piles } = overview.data
    const entries: { key: keyof typeof s.piles; pile: Pile; colorVar: string; amount: boolean; orders?: Parameters<typeof ordersPath>[1] }[] = [
      { key: 'matched', pile: piles.matched, colorVar: '--color-g-matched', amount: true, orders: { status: 'NONE' } },
      { key: 'onTheWay', pile: piles.onTheWay, colorVar: '--color-g-way', amount: true, orders: { status: 'DELAY' } },
      { key: 'needsAction', pile: piles.needsAction, colorVar: '--color-g-action', amount: false, orders: { exceptions: true } },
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
      <div className={`flex items-center gap-x-[1.125rem] gap-y-2 ${plain ? 'flex-wrap @min-[70rem]:flex-nowrap' : 'flex-wrap'}`}>
        <Donut segments={segments} total={total} label={ringLabel} small={plain} centre={
            <>
              <span className="block font-display text-[1.375rem] font-semibold leading-6">{total}</span>{' '}
              <span className="block text-xs font-medium leading-4 text-muted">{total === 1 ? s.unitOne : s.unit}</span>
            </>
          }
        />
        <ul className={`m-0 flex min-w-0 flex-1 list-none flex-col p-0 ${plain ? 'gap-1.5' : 'gap-2'}`}>
          {entries.map((e) => {
            const detail = e.key === 'needsAction' ? (needsActionNote ?? s.needsActionNote) : e.amount ? <Money start vnd={e.pile.amountVnd} labels={labelsOfParts(e.pile.parts)} /> : null
            const inner = (
              <>
                <i className="mt-1 size-3 rounded-[3px]" style={{ background: `var(${e.colorVar})` }} />
                <div>
                  <b className="block font-semibold">
                    {merchantId !== undefined && e.orders && e.pile.orderCount > 0 ? (
                      <Link to={ordersPath(merchantId, e.orders)} className="text-brand underline-offset-2 hover:underline">
                        {s.piles[e.key]}
                      </Link>
                    ) : (
                      s.piles[e.key]
                    )}
                  </b>
                  <span className="block text-[0.8125rem] leading-[1.125rem] text-muted">
                    {counted(e.pile.orderCount, s.countOne, s.count)}
                    {detail !== null && <> · {detail}</>}
                  </span>
                </div>
              </>
            )
            return (
              <li key={e.key} className="grid grid-cols-[0.75rem_minmax(0,1fr)] gap-x-2">
                {inner}
              </li>
            )
          })}
        </ul>
      </div>
    )
    // The link sits under the ring and the legend, on a line of its own whatever their layout.
    if (seeOnTheWay) {
      body = (
        <>
          {body}
          <Link to={seeOnTheWay} className="mt-2 inline-block text-[0.8125rem] font-medium text-brand underline">
            {s.seeOnTheWay}
          </Link>
        </>
      )
    }
  }

  return (
    <SectionCard title={s.title} plain={plain}>
      {body}
    </SectionCard>
  )
}
