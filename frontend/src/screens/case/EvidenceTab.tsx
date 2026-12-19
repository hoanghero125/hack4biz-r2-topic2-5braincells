import { EmptyState } from '../../components/EmptyState'
import { Money } from '../../components/Money'
import { TableScroll, Td, Th } from '../../components/Table'
import { formatTimestampDate } from '../../format'
import { useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import type { CaseData } from './caseData'

/** The records the conclusion rests on, one row each. */
export function EvidenceTab({ data }: { data: CaseData }) {
  const { t } = useT()
  const c = t.caseFile.evidence
  const dash = t.common.emptyValue
  const records = data.order.evidence
  if (records.length === 0) return <EmptyState message={c.empty} />
  return (
    <TableScroll label={c.tableLabel} plain>
      <table className="w-full border-collapse text-[0.8125rem]">
        <thead>
          <tr>
            <Th>{c.columns.kind}</Th>
            <Th>{c.columns.recordId}</Th>
            <Th>{c.columns.time}</Th>
            <Th align="right">{c.columns.amount}</Th>
          </tr>
        </thead>
        <tbody>
          {records.map((r) => (
            <tr key={`${r.kind}-${r.recordId}`}>
              <Td>{pick(c.kinds, r.kind, r.kind)}</Td>
              <Td>{r.recordId}</Td>
              <Td className="tnum">{r.occurredAt ? formatTimestampDate(r.occurredAt) : dash}</Td>
              <Td num>{r.amountVnd === null ? dash : <Money vnd={r.amountVnd} />}</Td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableScroll>
  )
}
