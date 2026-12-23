import { useRef } from 'react'
import { EmptyState } from '../../components/EmptyState'
import { Money } from '../../components/Money'
import { TableScroll, Td, Th, tableClass } from '../../components/Table'
import { OneLine } from '../../components/Tooltip'
import { formatDate, formatTimestampDate } from '../../format'
import { interpolate, useT, type Dictionary } from '../../i18n'
import { pick } from '../../i18n/lookup'
import type { CaseData } from './caseData'
import { useNarrowerThan } from './useNarrowerThan'

/** The width the five columns need (measured: narrower, the amount leaves the block), and with half the space between them. */
const COLUMNS_FROM = 640
const TIGHT_COLUMNS_FROM = 540

/** The records the conclusion rests on, one row each, then the credit that is missing when that is the finding. */
export function EvidenceTab({ data }: { data: CaseData }) {
  const { t } = useT()
  const c = t.caseFile.evidence
  const ref = useRef<HTMLDivElement>(null)
  const tight = useNarrowerThan(ref, COLUMNS_FROM)
  const narrow = useNarrowerThan(ref, TIGHT_COLUMNS_FROM)
  const { evidence: records, missingCredit } = data.order
  if (records.length === 0 && !missingCredit) return <EmptyState message={c.empty} />
  return (
    <div ref={ref}>
      {narrow ? <RecordList data={data} /> : <RecordTable data={data} tight={tight} />}
    </div>
  )
}

/** The words of the missing credit: with no expected date on the order, its date is a projection and says so. */
function missingWords(t: Dictionary, order: CaseData['order']) {
  const m = t.caseFile.evidence.missing
  return order.expectedPayoutDate ? { due: m.due, note: m.note } : { due: m.dueProjected, note: m.noteProjected }
}

/** Where the columns do not fit, a record is two lines: what it is and its amount, then its id, its state and its date. */
function RecordList({ data }: { data: CaseData }) {
  const { t } = useT()
  const c = t.caseFile.evidence
  const dash = t.common.emptyValue
  const { evidence: records, missingCredit } = data.order
  const missing = missingWords(t, data.order)
  return (
    <ul aria-label={c.tableLabel} className="m-0 list-none p-0 text-[0.8125rem] leading-5">
      {records.map((r) => (
        <li key={`${r.kind}-${r.recordId}`} className="border-b border-rule py-2 last:border-b-0">
          <div className="flex items-baseline justify-between gap-3">
            <span className="font-medium">{pick(c.kinds, r.kind, r.kind)}</span>
            {r.amountVnd !== null && <Money vnd={r.amountVnd} />}
          </div>
          <div className="flex items-baseline justify-between gap-3 text-muted">
            <span className="min-w-0">{r.status ? pick(c.statuses, r.status, r.status) : dash}</span>
            {r.occurredAt && <span className="tnum whitespace-nowrap">{formatTimestampDate(r.occurredAt)}</span>}
          </div>
          <OneLine text={r.recordId} className="text-xs text-muted" />
          {r.partnerRef && <OneLine text={r.partnerRef} className="text-xs text-muted" />}
        </li>
      ))}
      {missingCredit && (
        <li className="rounded-control bg-owed-bg px-3 py-2 text-owed-text">
          <div className="flex items-baseline justify-between gap-3 font-semibold">
            <span>{c.missing.title}</span>
            <Money vnd={missingCredit.expectedVnd} labels={missingCredit.labels} />
          </div>
          <div className="flex items-baseline justify-between gap-3">
            <span>{c.missing.status}</span>
            <span className="tnum whitespace-nowrap">{interpolate(missing.due, { date: formatDate(missingCredit.dueDate) })}</span>
          </div>
          <span className="block text-xs">{missing.note}</span>
        </li>
      )}
    </ul>
  )
}

function RecordTable({ data, tight }: { data: CaseData; tight: boolean }) {
  const { t } = useT()
  const c = t.caseFile.evidence
  const dash = t.common.emptyValue
  const { evidence: records, missingCredit } = data.order
  const missing = missingWords(t, data.order)
  return (
    <TableScroll label={c.tableLabel} plain>
      <table className={tableClass}>
        <thead>
          <tr>
            <Th tight={tight} className="whitespace-nowrap @min-[32rem]/table:w-[17%]">{c.columns.kind}</Th>
            <Th tight={tight} className={`w-full max-w-0 ${tight ? 'min-w-24 @min-[30rem]/table:w-[26%]' : 'min-w-32 @min-[32rem]/table:w-[23%]'}`}>{c.columns.recordId}</Th>
            <Th tight={tight} className={tight ? 'min-w-20 @min-[30rem]/table:w-[22%]' : 'min-w-28 @min-[32rem]/table:w-[25%]'}>{c.columns.status}</Th>
            <Th tight={tight} className="whitespace-nowrap @min-[32rem]/table:w-[17%]">{c.columns.time}</Th>
            <Th tight={tight} align="right" className="@min-[32rem]/table:w-[18%]">{c.columns.amount}</Th>
          </tr>
        </thead>
        <tbody>
          {records.map((r) => (
            <tr key={`${r.kind}-${r.recordId}`}>
              <Td tight={tight} className="whitespace-nowrap">{pick(c.kinds, r.kind, r.kind)}</Td>
              <Td tight={tight} className={`max-w-0 ${tight ? 'min-w-24' : 'min-w-32'}`}>
                <OneLine text={r.recordId} />
                {r.partnerRef && <OneLine text={r.partnerRef} className="text-xs text-muted" />}
              </Td>
              <Td tight={tight}>{r.status ? pick(c.statuses, r.status, r.status) : dash}</Td>
              <Td tight={tight} className="tnum whitespace-nowrap">{r.occurredAt ? formatTimestampDate(r.occurredAt) : dash}</Td>
              <Td tight={tight} num>{r.amountVnd === null ? dash : <Money vnd={r.amountVnd} />}</Td>
            </tr>
          ))}
          {missingCredit && (
            <tr className="bg-owed-bg text-owed-text">
              <Td tight={tight} colSpan={2}>
                <span className="block font-semibold">{c.missing.title}</span>
                <span className="block text-xs">{missing.note}</span>
              </Td>
              <Td tight={tight} className="font-semibold">{c.missing.status}</Td>
              <Td tight={tight} className="tnum">{interpolate(missing.due, { date: formatDate(missingCredit.dueDate) })}</Td>
              <Td tight={tight} num className="font-semibold">
                <Money vnd={missingCredit.expectedVnd} labels={missingCredit.labels} />
              </Td>
            </tr>
          )}
        </tbody>
      </table>
    </TableScroll>
  )
}
