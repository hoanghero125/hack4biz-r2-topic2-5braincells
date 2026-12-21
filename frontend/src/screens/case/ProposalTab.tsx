import type { ReactNode } from 'react'
import type { Proposal } from '../../api/types'
import { Money } from '../../components/Money'
import { TableScroll, Td, Th, tableClass } from '../../components/Table'
import { formatDate } from '../../format'
import { useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { useSession } from '../../session'
import type { CaseData } from './caseData'
import { CaseLifecycle } from './CaseLifecycle'
import { SectionTitle } from './SectionTitle'

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 gap-3 border-b border-rule py-1.5">
      <dt className="w-36 shrink-0 text-[0.8125rem] text-muted">{label}</dt>
      <dd className="m-0 min-w-0 break-words text-[0.8125rem]">{children}</dd>
    </div>
  )
}

/** The proposal in full: where the case stands, what is asked, who approved, the journal lines, the dates and the draft. */
export function ProposalTab({ data, merchantId, onProposal }: { data: CaseData; merchantId: string; onProposal: (next: Proposal) => void }) {
  const { t, lang } = useT()
  const { meta } = useSession()
  const c = t.caseFile.proposal
  const dash = t.common.emptyValue
  const p = data.proposal
  if (!p) return <p className="m-0 text-muted">{c.none}</p>

  return (
    <div className="flex flex-col gap-5">
      <CaseLifecycle proposal={p} merchantId={merchantId} onChanged={onProposal} />
      <dl className="m-0">
        <Fact label={c.components}>
          {/* The API gives each component's action only; the recipient and the amount belong to the whole proposal and stand in the rail. */}
          <ol className="m-0 list-inside list-decimal p-0">
            {p.components.map((component, i) => (
              <li key={`${component}-${i}`}>{pick(t.common.actions, component, component)}</li>
            ))}
          </ol>
        </Fact>
        <Fact label={c.owner}>{pick(c.ownerTeams, p.ownerTeam, c.unknownOwner)}</Fact>
      </dl>

      {p.journalLines.length > 0 && (
        <section>
          <SectionTitle>{c.journalTitle}</SectionTitle>
          <div className="mt-2">
            <TableScroll label={c.journalLabel} plain>
              <table aria-label={c.journalLabel} className={tableClass}>
                <thead>
                  <tr>
                    <Th className="@min-[32rem]/table:w-[30%]">{c.journalColumns.account}</Th>
                    <Th align="right" className="@min-[32rem]/table:w-[22%]">{c.journalColumns.debit}</Th>
                    <Th align="right" className="@min-[32rem]/table:w-[22%]">{c.journalColumns.credit}</Th>
                    <Th className="@min-[32rem]/table:w-[26%]">{c.journalColumns.order}</Th>
                  </tr>
                </thead>
                <tbody>
                  {p.journalLines.map((line, i) => (
                    <tr key={i}>
                      <Td className="whitespace-nowrap">{line.account}</Td>
                      <Td num>{line.debitVnd === 0 ? dash : <Money vnd={line.debitVnd} />}</Td>
                      <Td num>{line.creditVnd === 0 ? dash : <Money vnd={line.creditVnd} />}</Td>
                      <Td className="whitespace-nowrap">{line.orderId ?? dash}</Td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableScroll>
          </div>
        </section>
      )}

      {p.referenceDates.length > 0 && (
        <section>
          <SectionTitle>{c.datesTitle}</SectionTitle>
          <ul className="m-0 mt-2 list-none p-0">
            {p.referenceDates.map((d, i) => (
              <li key={i} className="border-b border-rule py-1.5 text-[0.8125rem]">
                <span className="tnum font-semibold">{formatDate(d.date)}</span>
                {' · '}
                {pick(c.dateKinds, d.kind, d.kind)}
                {/* A date already over at the data date says so, so that it never reads as a deadline still ahead. */}
                {meta?.cutoffDate && d.date < meta.cutoffDate && <span className="text-muted"> · {c.datePassed}</span>}
                <span className="block text-muted">{pick(c.dateCitations, d.kind, '')}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <SectionTitle>{c.draftTitle}</SectionTitle>
        <pre className="mb-0 mt-2 whitespace-pre-wrap break-words rounded-control bg-band p-3 font-sans text-[0.8125rem] leading-5">{keepWordsWhole(p.draft[lang])}</pre>
      </section>
    </div>
  )
}

/** A word joined by a hyphen (a reference such as an order) is kept on one line: the browser would otherwise break the line after its hyphen. */
function keepWordsWhole(text: string): ReactNode[] {
  return text.split(/(\S+-\S+)/).map((part, i) => (i % 2 === 1 ? <span key={i} className="whitespace-nowrap">{part}</span> : part))
}
