import { Money } from '../../components/Money'
import { Bar } from '../../components/Skeleton'
import { SectionCard } from '../../components/Card'
import { CloseIcon } from '../../components/Icons'
import { Th, TableScroll, Td, compactTable, tableClass } from '../../components/Table'
import type { HolderRow, Label, ReceivableHolders } from '../../api/types'
import { interpolate, useT } from '../../i18n'

/** The key a holder row is chosen by: its kind and its provider. */
export const holderKey = (kind: string, provider: string | null) => `${kind}|${provider ?? ''}`

const SKELETON_ROWS = 7

/** The height of a holder row; a row whose figure carries a note under it fits, so a row never changes height when its data arrives. */
const ROW = 'h-16'

/**
 * The block while its data is on the way: the title and the sentence are text, so they are there at once; the table is
 * bars in rows of the height a holder row has (six holders, the usual number in the data, and the row of totals), so
 * what arrives takes about the place of the bars.
 */
export function HoldersSkeleton() {
  const { t } = useT()
  const h = t.watching.holders
  return (
    <SectionCard title={h.title}>
      <p className="mb-3 mt-0 text-sm">{h.note}</p>
      <div role="status">
        <span className="sr-only">{t.overview.loading}</span>
        <div data-skeleton="table" aria-hidden="true" className="skeleton-delay flex flex-col">
          <div className="flex h-10 items-center gap-6 rounded-control bg-band px-4">
            <Bar className="h-2.5 w-24" />
            <Bar className="ml-auto h-2.5 w-16" />
            <Bar className="h-2.5 w-16" />
            <Bar className="hidden h-2.5 w-16 sm:block" />
            <Bar className="hidden h-2.5 w-16 sm:block" />
          </div>
          {Array.from({ length: SKELETON_ROWS }, (_, r) => (
            <div key={r} className="flex h-16 items-center gap-6 border-b border-rule px-4">
              <Bar className="h-3 w-28" />
              <Bar className="ml-auto h-3 w-16" />
              <Bar className="h-3 w-16" />
              <Bar className="hidden h-3 w-16 sm:block" />
              <Bar className="hidden h-3 w-16 sm:block" />
            </div>
          ))}
        </div>
      </div>
    </SectionCard>
  )
}

/** The holder takes the width the figures leave, never less than its names need on two lines. */
const HOLDER_COLUMN = 'w-full min-w-20 @max-[30rem]/table:w-auto @max-[30rem]/table:pl-2! @min-[48rem]/table:w-[36%]'

/** A figure of the table: the amount, or a quiet dash where there is none. */
function Amount({ vnd, labels = [], strong = false }: { vnd: number; labels?: Label[]; strong?: boolean }) {
  const { t } = useT()
  if (vnd === 0) return <span className="text-muted">{t.common.emptyValue}</span>
  return (
    <span className={strong ? 'font-semibold' : ''}>
      <Money vnd={vnd} labels={labels} />
    </span>
  )
}

/**
 * Who holds the money not yet received: one row per holder (the kind of holder and who it is), its amount not yet due,
 * its overdue amount and that overdue amount by age band. A row is a button: it filters the receivables below to that
 * holder, and the same button clears the filter. The footer row is the total of the receivables, so the block ties to the
 * three totals above it.
 */
export function HoldersBlock({
  data,
  selected,
  onSelect,
  labelsOf,
}: {
  data: ReceivableHolders
  selected: string | null
  onSelect: (key: string | null) => void
  /** The labels the orders of one holder carry on the figures of that holder's column. */
  labelsOf: (key: string, column: 'overdue' | 'notDue') => Label[]
}) {
  const { t } = useT()
  const h = t.watching.holders
  const bands = data.bands.map((b) =>
    interpolate(h.bandDays, { band: b.toDays === null ? interpolate(h.bandLast, { from: b.fromDays - 1 }) : interpolate(h.band, { from: b.fromDays, to: b.toDays }) }),
  )
  return (
    <SectionCard title={h.title}>
      <p className="mb-3 mt-0 text-sm">{h.note}</p>
      <TableScroll plain label={h.tableLabel}>
        <table className={`${tableClass} ${compactTable} @max-[30rem]/table:text-xs`} aria-label={h.tableLabel}>
          <thead>
            <tr>
              <Th className={HOLDER_COLUMN}>{h.columns.holder}</Th>
              <Th align="right" className="@min-[40rem]/table:whitespace-nowrap">
                {h.columns.notDue}
              </Th>
              <Th align="right" className="@min-[40rem]/table:whitespace-nowrap">
                {h.columns.overdue}
              </Th>
              {bands.map((band) => (
                <Th key={band} align="right" className="whitespace-nowrap">
                  <span className="block">{h.columns.byAge}</span> <span className="block font-normal">{band}</span>
                </Th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.holders.map((row) => (
              <HolderLine key={holderKey(row.kind, row.provider)} row={row} selected={selected} onSelect={onSelect} labelsOf={labelsOf} />
            ))}
          </tbody>
          <tfoot>
            <tr className="bg-band font-semibold">
              <Td className={`whitespace-nowrap ${ROW}`}>{h.columns.total}</Td>
              <Td num className={ROW}>
                <Amount vnd={data.notDueVnd} strong />
              </Td>
              <Td num className={ROW}>
                <Amount vnd={data.overdueVnd} strong />
              </Td>
              {data.overdueByAgeVnd.map((vnd, i) => (
                <Td key={bands[i]} num className={ROW}>
                  <Amount vnd={vnd} strong />
                </Td>
              ))}
            </tr>
          </tfoot>
        </table>
      </TableScroll>
    </SectionCard>
  )
}

function HolderLine({
  row,
  selected,
  onSelect,
  labelsOf,
}: {
  row: HolderRow
  selected: string | null
  onSelect: (key: string | null) => void
  labelsOf: (key: string, column: 'overdue' | 'notDue') => Label[]
}) {
  const { t } = useT()
  const h = t.watching.holders
  const key = holderKey(row.kind, row.provider)
  const chosen = selected === key
  const kind = h.kinds[row.kind]
  const name = row.provider === null ? kind : (t.common.providerNames[row.provider] ?? row.provider)
  return (
    <tr
      onClick={() => onSelect(chosen ? null : key)}
      className={`cursor-pointer transition-colors hover:bg-tint ${chosen ? 'bg-tint shadow-[inset_3px_0_0_var(--color-accent)]' : ''}`}
    >
      <Td className={`${HOLDER_COLUMN} ${ROW}`}>
        <button
          type="button"
          aria-pressed={chosen}
          onClick={(e) => {
            e.stopPropagation()
            onSelect(chosen ? null : key)
          }}
          className="flex min-h-9 w-full min-w-0 flex-col items-start justify-center rounded-sm text-left @max-[30rem]/table:w-[5rem]"
        >
          {/* The holder's name takes a second line rather than being cut. */}
          <span className="font-semibold text-brand">{name}</span>
          {row.provider && <span className="text-xs text-muted">{kind}</span>}
          <span className="sr-only">. {interpolate(h.pick, { holder: name })}. {interpolate(h.counts, { overdue: row.overdueCount, notDue: row.notDueCount })}</span>
        </button>
      </Td>
      <Td num className={ROW}>
        <Amount vnd={row.notDueVnd} labels={labelsOf(key, 'notDue')} />
      </Td>
      <Td num className={`font-medium ${ROW}`}>
        <Amount vnd={row.overdueVnd} labels={labelsOf(key, 'overdue')} />
      </Td>
      {row.overdueByAgeVnd.map((vnd, i) => (
        <Td key={i} num className={`${ROW} ${vnd === 0 ? '' : 'text-owed-text'}`}>
          <Amount vnd={vnd} />
        </Td>
      ))}
    </tr>
  )
}

/** The line above the table: what the table shows, and when it is filtered by a holder, which one, with a way to clear it. */
export function HolderFilterLine({
  holder,
  shown,
  total,
  onClear,
}: {
  holder: HolderRow | null
  shown: number
  total: number
  onClear: () => void
}) {
  const { t } = useT()
  const f = t.watching.holders.filter
  const kind = holder ? t.watching.holders.kinds[holder.kind] : ''
  // The line is always there, at one height, so a filter that is set or cleared moves nothing below it.
  return (
    <div className="mb-2 flex min-h-8 flex-wrap items-center gap-x-3 gap-y-1 text-[0.8125rem]" role="status">
      {holder && (
        <span className="inline-flex h-7 items-center gap-1.5 rounded-full border border-accent-edge bg-tint pl-3 pr-1 font-medium">
          <span className="cap-centre text-muted">{f.label}:</span>
          <span className="cap-centre">{holder.provider ? `${t.common.providerNames[holder.provider] ?? holder.provider} · ${kind}` : kind}</span>
          <button
            type="button"
            onClick={onClear}
            aria-label={f.clear}
            title={f.clear}
            className="inline-flex size-5 items-center justify-center rounded-full text-muted hover:bg-rule hover:text-text"
          >
            <CloseIcon className="size-3" />
          </button>
        </span>
      )}
      <span className="tnum ml-auto text-muted">{interpolate(f.showing, { shown, total })}</span>
    </div>
  )
}
