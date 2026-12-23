import { useCallback, useRef } from 'react'
import { useParams } from 'react-router-dom'
import type { AuditEvent, AuditEventsQuery, AuditEventType } from '../../api/types'
import { EmptyState } from '../../components/EmptyState'
import { TableScroll, Td, Th, tableClass } from '../../components/Table'
import { formatDateTime } from '../../format'
import { interpolate, useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { useSession } from '../../session'
import { internalWords } from '../shared/internalWork'
import { Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'
import type { CaseData } from './caseData'
import { eventDetail } from './eventDetail'
import { useNarrowerThan } from './useNarrowerThan'
import { keepWordsWhole } from '../shared/keepWordsWhole'

/** Steps the trail records with the AI's run but the rules take: checking its answer and comparing it with their own. */
const BY_THE_RULES: AuditEventType[] = ['CHECK_REPORTED', 'AGREEMENT_COMPUTED']

/** The width the three columns need for the event to be in view; narrower, each event is a list entry. */
const COLUMNS_FROM = 480

/** The same step several times in a row, by the same hand and with the same words, is one entry that says how many. */
interface Entry {
  event: AuditEvent
  last: AuditEvent
  times: number
  who: string
  role: string | null
  what: string
  detail: string | null
}

/** The events of every proposal of the case, of every AI run and of the finding, read by their own ids and merged by sequence. */
export function HistoryTab({ data }: { data: CaseData }) {
  const { t } = useT()
  const { client } = useSession()
  const { merchantId = '' } = useParams()
  const c = t.caseFile.history
  const dash = t.common.emptyValue

  const queries: AuditEventsQuery[] = []
  // A returned proposal stays part of the case after it is redrafted: who returned it, and why.
  const proposals = new Set([...(data.order.proposalIds ?? []), data.proposal?.proposalId])
  for (const id of proposals) if (id) queries.push({ subjectType: 'PROPOSAL', subjectId: id, sortBy: 'sequence', pageSize: 100 })
  const runs = new Set([data.order.latestInvestigation?.investigationId, ...(data.investigation?.attempts ?? []).map((a) => a.investigationId)])
  for (const id of runs) if (id) queries.push({ subjectType: 'INVESTIGATION', subjectId: id, sortBy: 'sequence', pageSize: 100 })
  const finding = data.order.findings[0]
  if (finding) queries.push({ subjectType: 'FINDING', subjectId: finding.findingId, sortBy: 'sequence', pageSize: 100 })
  const key = JSON.stringify(queries)
  // A decision taken beside the open tab adds events, so they are read again; what is shown stays until then.
  const version = JSON.stringify([data.proposal, data.order.determination])

  const load = useCallback(async (): Promise<AuditEvent[]> => {
    const pages = await Promise.all((JSON.parse(key) as AuditEventsQuery[]).map((q) => client.getAuditEvents(merchantId, q)))
    const bySequence = new Map<number, AuditEvent>()
    for (const page of pages) for (const event of page.data) bySequence.set(event.sequence, event)
    return [...bySequence.values()].sort((a, b) => a.sequence - b.sequence)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [client, merchantId, key, version])
  const { state, retry } = useLoad(load, undefined, { keepPrevious: true })

  if (state.status === 'loading') return <Loading shape="table" columns={3} rows={4} />
  if (state.status === 'error') return <Failed message={t.caseFile.error} code={state.code} onRetry={retry} />
  if (state.data.length === 0) return <EmptyState message={c.empty} />

  const internal = data.proposal && internalWords(t, data.proposal)
  const entries: Entry[] = []
  state.data.forEach((e, i) => {
    const ours = BY_THE_RULES.includes(e.eventType) ? c.actorNames.RULES : pick(c.actorNames, e.actorKind, '')
    const entry: Entry = {
      event: e,
      last: e,
      times: 1,
      who: ours || e.actorDisplayName,
      role: ours ? null : e.actorRole ? pick(t.common.roles, e.actorRole, t.common.unknownRole) : pick(c.actorKinds, e.actorKind, dash),
      what: e.eventType === 'PROPOSAL_SENT' && internal ? internal.confirm : pick(c.events, e.eventType, e.eventType),
      detail: eventDetail(t, e, state.data.slice(0, i + 1), data),
    }
    const before = entries.at(-1)
    if (before && before.event.eventType === e.eventType && before.who === entry.who && before.detail === entry.detail) {
      before.last = e
      before.times += 1
    } else entries.push(entry)
  })
  return <Entries entries={entries} />
}

function Entries({ entries }: { entries: Entry[] }) {
  const { t } = useT()
  const c = t.caseFile.history
  const ref = useRef<HTMLDivElement>(null)
  const narrow = useNarrowerThan(ref, COLUMNS_FROM)
  const said = ({ last, times, detail }: Entry) => (
    <>
      {times > 1 && <span className="block text-xs leading-5 text-muted">{interpolate(c.repeated, { n: times, time: formatDateTime(last.occurredAt) })}</span>}
      {detail && <span className="block break-words text-xs leading-5 text-muted">{keepWordsWhole(detail)}</span>}
    </>
  )

  return (
    <div ref={ref}>
      {narrow ? (
        <ul aria-label={c.tableLabel} className="m-0 list-none p-0 text-[0.8125rem] leading-5">
          {entries.map((entry) => (
            <li key={entry.event.sequence} className="border-b border-rule py-2 last:border-b-0">
              <span className="font-medium">{entry.what}</span>
              {said(entry)}
              <span className="flex items-baseline justify-between gap-3 text-xs leading-5 text-muted">
                <span className="min-w-0">
                  {entry.who}
                  {entry.role && ` · ${entry.role}`}
                </span>
                <span className="tnum whitespace-nowrap">{formatDateTime(entry.event.occurredAt)}</span>
              </span>
            </li>
          ))}
        </ul>
      ) : (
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
              {entries.map((entry) => (
                <tr key={entry.event.sequence}>
                  <Td className="tnum whitespace-nowrap">{formatDateTime(entry.event.occurredAt)}</Td>
                  <Td className="whitespace-nowrap">
                    {entry.who}
                    {entry.role && <span className="block text-xs leading-5 text-muted">{entry.role}</span>}
                  </Td>
                  <Td>
                    {entry.what}
                    {said(entry)}
                  </Td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableScroll>
      )}
    </div>
  )
}
