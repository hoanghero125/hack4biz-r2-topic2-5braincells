import { useEffect, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import type { Proposal, ProposalLetter as Letter } from '../../api/types'
import logo from '../../assets/brand/revia-horizontal.svg'
import { Badge, Tag } from '../../components/Badge'
import { Button } from '../../components/Button'
import { formatDateTime, formatTimestampDate } from '../../format'
import { interpolate, useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { keepWordsWhole } from './keepWordsWhole'
import { useFilledText } from './RefText'
import { SectionTitle } from './SectionTitle'

/** The letter in the language shown: its title, its body with the values filled in, and the rows of its reference block. */
function useLetterText(letter: Letter) {
  const { t, lang } = useT()
  const fill = useFilledText(letter.references)
  const c = t.caseFile.letter
  return {
    title: interpolate(c.title, { to: letter.recipientName[lang] }),
    body: fill(letter.body[lang], true),
    // a sign of the calculation stays on the line of the amount after it
    rows: letter.details.map((d) => ({ kind: d.kind, label: c.details[d.kind], value: d.text[lang].replace(/ ([−+=]) /g, ' $1\u00a0') })),
    /** What the amount rests on, such as an assumption: its label goes with the figure wherever the letter does. */
    labels: letter.labels.map((label) => pick(t.orders.labels, label, t.orders.unknownLabel)),
  }
}
type LetterText = ReturnType<typeof useLetterText>

/** The rows as they leave the screen, with the labels of the amount in words beside it. */
function labelledRows({ rows, labels }: LetterText) {
  return rows.map((row) => (row.kind === 'AMOUNT' ? { ...row, value: [row.value, ...labels.map((l) => l.label)].join(' · ') } : row))
}

function ReferenceTable({ rows, cell }: { rows: { kind: string; label: string; value: ReactNode }[]; cell: string }) {
  return (
    <table className="w-full border-collapse">
      <tbody>
        {rows.map((row) => (
          <tr key={row.kind} className="border-t border-rule align-top">
            <th scope="row" className={`w-[30%] pr-4 text-left font-normal text-muted ${cell}`}>
              {row.label}
            </th>
            <td className={`tnum break-words ${cell} ${row.kind === 'AMOUNT' ? 'font-semibold' : ''}`}>{typeof row.value === 'string' ? keepWordsWhole(row.value) : row.value}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

/**
 * The letter as an A4 page. It is not on the screen: it stands beside the app in the document, and it is the only thing
 * printed while it is there (see `.letter-sheet` in index.css). Always in the light palette, whatever the theme.
 */
function LetterSheet({ letter, proposal }: { letter: Letter; proposal: Proposal }) {
  const { t, lang } = useT()
  const c = t.caseFile.letter
  const text = useLetterText(letter)
  const { title, body, labels } = text
  const approvals = proposal.approvalsGiven.filter((a) => a.decision === 'APPROVE')
  const last = approvals.at(-1)
  return createPortal(
    <article className="letter-sheet font-sans text-[10.5pt] leading-[1.55] text-text" data-preview="light" lang={lang}>
      <header className="flex items-center justify-between border-b border-rule pb-[5mm]">
        <img src={logo} alt={t.common.appName} className="h-[9mm] w-auto" />
        <div className="text-right">
          <p className="m-0 font-semibold">{letter.senderName}</p>
          {last && <p className="tnum m-0 text-[9.5pt] text-muted">{formatTimestampDate(last.decidedAt)}</p>}
        </div>
      </header>
      <h1 className="mb-[4mm] mt-[8mm] font-display text-[15pt] font-semibold leading-tight">{title}</h1>
      <p className="m-0 whitespace-pre-line">{keepWordsWhole(body)}</p>
      <p className="mb-0 mt-[6mm]">{c.regards}</p>
      <p className="m-0 font-semibold">{letter.senderName}</p>
      <section className="mt-[9mm] break-inside-avoid">
        <h2 className="mb-[2mm] mt-0 text-[10.5pt] font-semibold">{c.references}</h2>
        <ReferenceTable rows={labelledRows(text)} cell="py-[1.6mm]" />
        {labels.map((l) => (
          <p key={l.label} className="mb-0 mt-[2mm] text-[9pt] text-muted">
            {l.label}: {l.explanation}
          </p>
        ))}
      </section>
      <footer className="mt-[10mm] break-inside-avoid border-t border-rule pt-[4mm] text-[9pt] text-muted">
        <p className="m-0">{c.approvedBy}</p>
        <ul className="m-0 list-none p-0">
          {approvals.map((a) => (
            <li key={a.userId}>
              <span className="font-semibold text-text">{a.displayName}</span>
              {' · '}
              {a.role ? pick(t.common.roles, a.role, t.common.unknownRole) : t.common.unknownRole}
              {' · '}
              <span className="tnum">{formatDateTime(a.decidedAt)}</span>
            </li>
          ))}
        </ul>
        <p className="mb-0 mt-[2mm] break-all">
          {c.auditCode}: {letter.auditCode}
        </p>
        <p className="mb-0 mt-[2mm]">{c.notSent}</p>
      </footer>
    </article>,
    document.body,
  )
}

/** Prints the page under the letter's name, which the browser offers as the name of the PDF file. */
function printAs(title: string) {
  const before = document.title
  document.title = title
  window.addEventListener('afterprint', () => (document.title = before), { once: true })
  window.print()
}

/** How long "copied" stays on the button. */
const COPIED_MS = 2500

/** The letter that leaves the company, as the approver reads it; once approved it can be printed, saved as a PDF or copied. */
export function ProposalLetter({ letter, proposal }: { letter: Letter; proposal: Proposal }) {
  const { t } = useT()
  const c = t.caseFile.letter
  const text = useLetterText(letter)
  const { title, body, rows, labels } = text
  const [copy, setCopy] = useState<'idle' | 'copied' | 'failed'>('idle')
  const approved = letter.auditCode !== null
  const order = rows.find((row) => row.kind === 'ORDER')?.value
  const fileName = !order || title.includes(order) ? title : `${title} - ${order}`

  useEffect(() => {
    if (copy === 'idle') return
    const timer = window.setTimeout(() => setCopy('idle'), COPIED_MS)
    return () => window.clearTimeout(timer)
  }, [copy])

  async function copyText() {
    const lines = [...labelledRows(text).map((row) => `${row.label}: ${row.value}`), ...labels.map((l) => `${l.label}: ${l.explanation}`)]
    try {
      await navigator.clipboard.writeText([body, lines.join('\n'), `${c.regards}\n${letter.senderName}`].join('\n\n'))
      setCopy('copied')
    } catch {
      setCopy('failed')
    }
  }

  return (
    <section aria-label={title}>
      {/* The row keeps the height of its buttons before they are there, so an approval does not move the letter. */}
      <div className="flex min-h-8 flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <SectionTitle>{title}</SectionTitle>
          <Badge tone="neutral">{c.sources[letter.source]}</Badge>
        </div>
        {approved && (
          <div className="title-in flex gap-2">
            <Button onClick={() => void copyText()}>{c.copy[copy]}</Button>
            <Button variant="primary" onClick={() => printAs(fileName)}>
              {c.print}
            </Button>
          </div>
        )}
      </div>
      <div className="mt-2 rounded-card border border-rule bg-sheet px-5 py-4">
        <p className="m-0 max-w-[70ch] whitespace-pre-line text-[0.9375rem] leading-6">{keepWordsWhole(body)}</p>
        <div className="mt-4 text-[0.8125rem]">
          <ReferenceTable
            rows={rows.map((row) =>
              row.kind === 'AMOUNT' && labels.length > 0
                ? {
                    ...row,
                    value: (
                      <span className="inline-flex flex-wrap items-baseline gap-x-2">
                        {row.value}
                        {labels.map((l) => (
                          <Tag key={l.label} title={l.explanation}>
                            {l.label}
                          </Tag>
                        ))}
                      </span>
                    ),
                  }
                : row,
            )}
            cell="py-1.5"
          />
        </div>
      </div>
      <p className="mb-0 mt-2 text-xs leading-5 text-muted">
        {approved ? c.approvedNote : c.waitingNote} {c.notSent}
      </p>
      {approved && <LetterSheet letter={letter} proposal={proposal} />}
    </section>
  )
}
