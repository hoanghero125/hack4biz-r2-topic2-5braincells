import { useCallback } from 'react'
import { useParams } from 'react-router-dom'
import type { AuditEvent, AuditEventsQuery } from '../../api/types'
import { EmptyState } from '../../components/EmptyState'
import { TableScroll, Td, Th, tableClass } from '../../components/Table'
import { formatDateTime } from '../../format'
import { useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { useSession } from '../../session'
import { Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'
import type { CaseData } from './caseData'
import { eventDetail } from './eventDetail'
import { keepWordsWhole } from './keepWordsWhole'

/** The events of the proposal, the investigation and the finding, read by their own ids and merged by sequence. */
export function HistoryTab({ data }: { data: CaseData }) {
  const { t } = useT()
  const { client } = useSession()
  const { merchantId = '' } = useParams()
  const c = t.caseFile.history
  const dash = t.common.emptyValue

  const queries: AuditEventsQuery[] = []
  if (data.proposal) queries.push({ subjectType: 'PROPOSAL', subjectId: data.proposal.proposalId, sortBy: 'sequence', pageSize: 100 })
  if (data.order.latestInvestigation)
    queries.push({ subjectType: 'INVESTIGATION', subjectId: data.order.latestInvestigation.investigationId, sortBy: 'sequence', pageSize: 100 })
  const finding = data.order.findings[0]
  if (finding) queries.push({ subjectType: 'FINDING', subjectId: finding.findingId, sortBy: 'sequence', pageSize: 100 })
  const key = JSON.stringify(queries)

  const load = useCallback(async (): Promise<AuditEvent[]> => {
    const pages = await Promise.all((JSON.parse(key) as AuditEventsQuery[]).map((q) => client.getAuditEvents(merchantId, q)))
    const bySequence = new Map<number, AuditEvent>()
    for (const page of pages) for (const event of page.data) bySequence.set(event.sequence, event)
    return [...bySequence.values()].sort((a, b) => a.sequence - b.sequence)
  }, [client, merchantId, key])
  const { state, retry } = useLoad(load)

  if (state.status === 'loading') return <Loading shape="table" columns={3} rows={4} />
  if (state.status === 'error') return <Failed message={t.caseFile.error} code={state.code} onRetry={retry} />
  if (state.data.length === 0) return <EmptyState message={c.empty} />

  return (
    <TableScroll label={c.tableLabel} plain>
      <table aria-label={c.tableLabel} className={tableClass}>
        <thead>
          <tr>
            <Th className="whitespace-nowrap">{c.columns.time}</Th>
            <Th className="whitespace-nowrap">{c.columns.actor}</Th>
            <Th className="w-full">{c.columns.event}</Th>
          </tr>
        </thead>
        <tbody>
          {state.data.map((e, i) => {
            const detail = eventDetail(t, e, state.data.slice(0, i + 1))
            const ours = pick(c.actorNames, e.actorKind, '')
            const role = e.actorRole ? pick(t.common.roles, e.actorRole, t.common.unknownRole) : pick(c.actorKinds, e.actorKind, dash)
            return (
              <tr key={e.sequence}>
                <Td className="tnum whitespace-nowrap">{formatDateTime(e.occurredAt)}</Td>
                <Td className="whitespace-nowrap">
                  {ours || e.actorDisplayName}
                  {!ours && <span className="block text-xs leading-5 text-muted">{role}</span>}
                </Td>
                <Td>
                  {pick(c.events, e.eventType, e.eventType)}
                  {detail && <span className="block break-words text-xs leading-5 text-muted">{keepWordsWhole(detail)}</span>}
                </Td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </TableScroll>
  )
}
