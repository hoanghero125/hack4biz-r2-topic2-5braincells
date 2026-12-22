import { EmptyState } from '../../components/EmptyState'
import { Money } from '../../components/Money'
import { TableScroll, Td, Th, tableClass } from '../../components/Table'
import { OneLine } from '../../components/Tooltip'
import { formatDate, formatTimestampDate } from '../../format'
import { interpolate, useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import type { CaseData } from './caseData'

/** The records the conclusion rests on, one row each, then the credit that is missing when that is the finding. */
export function EvidenceTab({ data }: { data: CaseData }) {
  const { t } = useT()
  const c = t.caseFile.evidence
  const dash = t.common.emptyValue
  const { evidence: records, missingCredit } = data.order
  if (records.length === 0 && !missingCredit) return <EmptyState message={c.empty} />
  // With no expected date on the order, the date of the missing credit is a projection.
  const projected = !data.order.expectedPayoutDate
  return (
    <TableScroll label={c.tableLabel} plain>
      <table className={tableClass}>
        <thead>
          <tr>
            <Th className="whitespace-nowrap @min-[32rem]/table:w-[17%]">{c.columns.kind}</Th>
            <Th className="w-full max-w-0 min-w-32 @min-[32rem]/table:w-[23%]">{c.columns.recordId}</Th>
            <Th className="min-w-28 @min-[32rem]/table:w-[25%]">{c.columns.status}</Th>
            <Th className="whitespace-nowrap @min-[32rem]/table:w-[17%]">{c.columns.time}</Th>
            <Th align="right" className="@min-[32rem]/table:w-[18%]">{c.columns.amount}</Th>
          </tr>
        </thead>
        <tbody>
          {records.map((r) => (
            <tr key={`${r.kind}-${r.recordId}`}>
              <Td className="whitespace-nowrap">{pick(c.kinds, r.kind, r.kind)}</Td>
              <Td className="max-w-0 min-w-32">
                <OneLine text={r.recordId} />
                {r.partnerRef && <OneLine text={r.partnerRef} className="text-xs text-muted" />}
              </Td>
              <Td>{r.status ? pick(c.statuses, r.status, r.status) : dash}</Td>
              <Td className="tnum whitespace-nowrap">{r.occurredAt ? formatTimestampDate(r.occurredAt) : dash}</Td>
              <Td num>{r.amountVnd === null ? dash : <Money vnd={r.amountVnd} />}</Td>
            </tr>
          ))}
          {missingCredit && (
            <tr className="bg-owed-bg text-owed-text">
              <Td colSpan={2}>
                <span className="block font-semibold">{c.missing.title}</span>
                <span className="block text-xs">{projected ? c.missing.noteProjected : c.missing.note}</span>
              </Td>
              <Td className="font-semibold">{c.missing.status}</Td>
              <Td className="tnum">{interpolate(projected ? c.missing.dueProjected : c.missing.due, { date: formatDate(missingCredit.dueDate) })}</Td>
              <Td num className="font-semibold">
                <Money vnd={missingCredit.expectedVnd} labels={missingCredit.labels} />
              </Td>
            </tr>
          )}
        </tbody>
      </table>
    </TableScroll>
  )
}
