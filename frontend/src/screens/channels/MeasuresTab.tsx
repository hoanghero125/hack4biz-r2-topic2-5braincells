import { useCallback, useState, type ReactNode } from 'react'
import type { MeasureGroupBy, MeasureRow, Rate } from '../../api/types'
import { Badge } from '../../components/Badge'
import { Code } from '../../components/Code'
import { LabelChip, Money, labelsOfParts } from '../../components/Money'
import { TableScroll, Td, Th } from '../../components/Table'
import { interpolate, useT } from '../../i18n'
import { useSession } from '../../session'
import { EmptyToOrders, Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'
import { formatBps, formatDecimal } from '../shared/formatRate'

type Group = NonNullable<MeasureGroupBy>
const GROUPS: Group[] = ['CHANNEL', 'PROVIDER']

/** The grouping toggle: two buttons, the pressed one is the current view. */
function GroupToggle({ value, onChange }: { value: Group; onChange: (group: Group) => void }) {
  const { t } = useT()
  return (
    <div role="group" aria-label={t.channels.measures.groupLabel} className="inline-flex h-8 overflow-hidden rounded-control border border-rule-strong bg-sheet">
      {GROUPS.map((group) => (
        <button
          key={group}
          type="button"
          aria-pressed={value === group}
          onClick={() => onChange(group)}
          className={`px-3 text-[13px] transition-colors duration-150 ${value === group ? 'bg-brand font-semibold text-white' : 'bg-sheet font-medium text-muted hover:bg-tint'}`}
        >
          {t.channels.measures.group[group]}
        </button>
      ))}
    </div>
  )
}

/** `n/m` with the percentage the API computed; a dash when nothing was due. */
function RateCell({ rate }: { rate: Rate }) {
  const { t, lang } = useT()
  if (rate.denominator === 0) return <>{t.common.emptyValue}</>
  return (
    <>
      <span>{interpolate(t.channels.measures.ratioOf, { n: rate.numerator, m: rate.denominator })}</span>
      {rate.bps !== null && (
        <>
          {' '}
          <span className="ml-1 text-muted">{formatBps(rate.bps, lang)}</span>
        </>
      )}
    </>
  )
}

/** A column label: up to three words stay on one line (from `sm`); a longer one breaks once, into two even lines, so it fits the 36 px band. */
function HeadLabel({ children }: { children: string }) {
  return <span className={children.split(' ').length <= 3 ? 'sm:whitespace-nowrap' : 'inline-block min-w-[5.5rem] text-balance'}>{children}</span>
}

function Row({ row, first, sticky }: { row: MeasureRow; first: ReactNode; sticky: string }) {
  const { t, lang } = useT()
  const dash = t.common.emptyValue
  const bps = (value: number | null) => (value === null ? dash : formatBps(value, lang))
  return (
    <tr className="group hover:bg-tint">
      <Td className={`max-w-56 ${sticky}`}>{first}</Td>
      <Td num>
        <Money vnd={row.openOwed.totalVnd} labels={labelsOfParts(row.openOwed)} wrap />
      </Td>
      <Td num>
        <Money vnd={row.openHeld.totalVnd} labels={labelsOfParts(row.openHeld)} wrap />
      </Td>
      <Td num className="whitespace-nowrap">
        <RateCell rate={row.moneyMatched} />
      </Td>
      <Td num className="whitespace-nowrap">
        <RateCell rate={row.fullyMatched} />
      </Td>
      <Td num className="whitespace-nowrap">
        {bps(row.effectiveFeeBps)}
      </Td>
      <Td num className="whitespace-nowrap">
        {bps(row.settlement.onTimeRateBps)}
      </Td>
      <Td num className="whitespace-nowrap">
        {row.settlement.medianDays === null ? dash : formatDecimal(row.settlement.medianDays, lang)}
      </Td>
      <Td num className="whitespace-nowrap">
        <span className="inline-flex items-center gap-x-2">
          {bps(row.contractFeeBps)}
          {[...new Set(row.contractFeeLabels)].map((label) => (
            <LabelChip key={label} label={label} />
          ))}
        </span>
      </Td>
      <Td num className="whitespace-nowrap">
        {bps(row.totalDeductionRateBps)}
      </Td>
      <Td num className="whitespace-nowrap leading-4">
        {row.orders}{' '}
        <span className="block text-xs text-muted">{interpolate(t.channels.measures.columns.dueOf, { n: row.dueOrders })}</span>
      </Td>
    </tr>
  )
}

/** The measures of the merchant for each channel or each provider; the merchant's own row is the one the API calls `total`. */
export function MeasuresTab({ merchantId }: { merchantId: string }) {
  const { t } = useT()
  const { client } = useSession()
  const m = t.channels.measures
  const [group, setGroup] = useState<Group>('CHANNEL')
  const load = useCallback(() => client.getMeasures(merchantId, group), [client, merchantId, group])
  const { state, retry } = useLoad(load, `measures:${merchantId}:${group}`)

  const sticky = 'sticky left-0 z-[1] bg-sheet group-hover:bg-tint'
  let body
  if (state.status === 'loading') body = <Loading shape="table" columns={8} rows={3} />
  else if (state.status === 'error') body = <Failed message={m.error} code={state.code} onRetry={retry} />
  else if (state.data.rows.length === 0) body = <EmptyToOrders message={m.empty} merchantId={merchantId} />
  else {
    const c = m.columns
    body = (
      <TableScroll plain shadow label={m.tableLabel[group]}>
        <table className="w-full border-collapse text-[13px] [&_td]:px-1.5 [&_th]:px-1.5 [&_th]:align-middle [&_th]:leading-4">
          <thead>
            <tr>
              <Th className="left-0 z-20">{m.group[group]}</Th>
              <Th align="right"><HeadLabel>{c.owed}</HeadLabel></Th>
              <Th align="right"><HeadLabel>{c.held}</HeadLabel></Th>
              <Th align="right"><HeadLabel>{c.money}</HeadLabel></Th>
              <Th align="right"><HeadLabel>{c.full}</HeadLabel></Th>
              <Th align="right"><HeadLabel>{c.effectiveFee}</HeadLabel></Th>
              <Th align="right"><HeadLabel>{c.onTime}</HeadLabel></Th>
              <Th align="right"><HeadLabel>{c.medianDays}</HeadLabel></Th>
              <Th align="right"><HeadLabel>{c.contractFee}</HeadLabel></Th>
              <Th align="right"><HeadLabel>{c.deduction}</HeadLabel></Th>
              <Th align="right"><HeadLabel>{c.orders}</HeadLabel></Th>
            </tr>
          </thead>
          <tbody>
            {state.data.rows.map((row) => (
              <Row
                key={row.key}
                row={row}
                sticky={sticky}
                first={
                  <span className="inline-flex flex-col items-start gap-0.5 sm:flex-row sm:items-center sm:gap-2">
                    <span className="font-semibold">
                      <Code value={row.key} />
                    </span>
                    {row.lowVolume && (
                      <Badge tone="neutral" title={m.lowVolumeHint}>
                        {m.lowVolume}
                      </Badge>
                    )}
                  </span>
                }
              />
            ))}
            <Row row={state.data.total} sticky={sticky} first={<span className="font-semibold">{m.total}</span>} />
          </tbody>
        </table>
      </TableScroll>
    )
  }

  return (
    <div className="flex flex-col gap-3">
      <div>
        <GroupToggle value={group} onChange={setGroup} />
      </div>
      {body}
    </div>
  )
}
