import { useId, useState, type ReactNode } from 'react'
import type { Proposal } from '../../api/types'
import { Money } from '../../components/Money'
import { TableScroll, Td, Th, tableClass } from '../../components/Table'
import { formatDate } from '../../format'
import { useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { Reveal } from '../../motion'
import { useSession } from '../../session'
import type { CaseData } from './caseData'
import { CaseLifecycle } from './CaseLifecycle'
import { BooksTable } from './FigureTables'
import { keepWordsWhole } from '../shared/keepWordsWhole'
import { ProposalLetter } from './ProposalLetter'
import { SectionTitle } from './SectionTitle'

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 gap-3 border-b border-rule py-1.5">
      <dt className="w-36 shrink-0 text-[0.8125rem] text-muted">{label}</dt>
      <dd className="m-0 min-w-0 break-words text-[0.8125rem]">{children}</dd>
    </div>
  )
}

/** The proposal in full: where the case stands, what is asked, who approved, the letter, the journal lines, the dates and the memo. */
export function ProposalTab({ data, merchantId, onProposal }: { data: CaseData; merchantId: string; onProposal: (next: Proposal) => void }) {
  const { t, lang } = useT()
  const { meta } = useSession()
  const [memoOpen, setMemoOpen] = useState(false)
  const memoId = useId()
  const c = t.caseFile.proposal
  const dash = t.common.emptyValue
  const p = data.proposal
  if (!p) return <p className="m-0 text-muted">{c.none}</p>

  const memo = <pre className="mb-0 mt-2 whitespace-pre-wrap break-words rounded-control bg-band p-3 font-sans text-[0.8125rem] leading-5">{keepWordsWhole(p.draft[lang])}</pre>
  return (
    <div className="flex flex-col gap-5">
      <CaseLifecycle proposal={p} merchantId={merchantId} onChanged={onProposal} />
      {p.letter && <ProposalLetter letter={p.letter} proposal={p} />}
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

      {/* Why the books change, right above the entry that changes them. */}
      {data.order.booksGap && p.changesBooks && (
        <section>
          <SectionTitle>{t.caseFile.summary.booksTitle}</SectionTitle>
          <div className="mt-2">
            <BooksTable gap={data.order.booksGap} titled={false} />
          </div>
        </section>
      )}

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
            {p.referenceDates.map((d, i) => {
              // A date already over at the data date says so, so that it never reads as a deadline still ahead.
              const passed = !!meta?.cutoffDate && d.date < meta.cutoffDate
              const advice = passed ? pick(c.datePassedAdvice, d.kind, '') : ''
              return (
                <li key={i} className="border-b border-rule py-1.5 text-[0.8125rem]">
                  <span className="tnum font-semibold">{formatDate(d.date)}</span>
                  {' · '}
                  {pick(c.dateKinds, d.kind, d.kind)}
                  {passed && <span className="text-muted"> · {c.datePassed}</span>}
                  {advice && <span className="block font-medium">{advice}</span>}
                  <span className="block text-muted">{pick(c.dateCitations, d.kind, '')}</span>
                </li>
              )
            })}
          </ul>
        </section>
      )}

      {/* Beside a letter the memo repeats what the tab already says, so it folds away; without one it is what the approver reads. */}
      {p.letter ? (
        <section>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <SectionTitle>{c.draftTitle}</SectionTitle>
            <button
              type="button"
              aria-expanded={memoOpen}
              aria-controls={memoId}
              onClick={() => setMemoOpen((v) => !v)}
              className="rounded-control px-1 py-1 text-[0.8125rem] font-medium text-accent hover:underline"
            >
              {memoOpen ? c.draftHide : c.draftShow}
            </button>
          </div>
          <Reveal id={memoId} open={memoOpen}>
            {memo}
          </Reveal>
        </section>
      ) : (
        <section>
          <SectionTitle>{c.draftTitle}</SectionTitle>
          {memo}
        </section>
      )}
    </div>
  )
}
