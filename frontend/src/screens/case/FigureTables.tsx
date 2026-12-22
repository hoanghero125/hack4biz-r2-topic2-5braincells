import type { ReactNode } from 'react'
import type { BooksGap, DueLine, Label } from '../../api/types'
import { Money, moneyText } from '../../components/Money'
import { Td, Th } from '../../components/Table'
import { formatDate } from '../../format'
import { interpolate, useT, type Language } from '../../i18n'
import { formatBps } from '../shared/formatRate'

/** A statement line, with what explains it on a line of its own; `code` marks a value that is a code, not a figure, so it keeps its own letter spacing. */
export function Row({ label, note, children, total = false, code = false }: { label: string; note?: string; children: ReactNode; total?: boolean; code?: boolean }) {
  return (
    <tr className={total ? 'bg-band font-semibold' : ''}>
      <Td className="first:rounded-l-control">
        {label}
        {note && <span className="tnum block whitespace-pre-line text-xs font-normal leading-5 text-muted">{note}</span>}
      </Td>
      {code ? (
        <Td className="text-right last:rounded-r-control">{children}</Td>
      ) : (
        <Td num className="last:rounded-r-control">
          {children}
        </Td>
      )}
    </tr>
  )
}

/** A short table that scrolls with the page: its header stays with its rows (`static`), or it would stop below the page's padding and let the rows show above it. */
export function Head({ first }: { first: string }) {
  const { t } = useT()
  return (
    <thead>
      <tr>
        <Th className="static! w-[60%]">{first}</Th>
        <Th align="right" className="static!">{t.caseFile.summary.statementColumns.amount}</Th>
      </tr>
    </thead>
  )
}

/** How a fee was worked out: each rate on the amount it is taken on, then the fixed part. */
function feeWorking(terms: NonNullable<DueLine['terms']>, lang: Language): string {
  return [
    ...terms.ratesBps.map((bps) => `${formatBps(bps, lang)} × ${moneyText(terms.baseVnd)}`),
    ...(terms.fixedVnd === 0 ? [] : [moneyText(terms.fixedVnd)]),
  ].join(' + ')
}

/** The amount due taken apart: each part with its sign, each fee with the contract's rate, and the total they add up to. */
export function WorkingTable({ lines, dueVnd, contractId, labels }: { lines: DueLine[]; dueVnd: number; contractId: string | null; labels: Label[] }) {
  const { t, lang } = useT()
  const c = t.caseFile.summary
  return (
    <table className="w-full table-fixed border-collapse text-left">
      <Head first={c.workingTitle} />
      <tbody>
        {lines.map((line) => (
          <Row key={line.part} label={c.dueParts[line.part]} note={line.terms ? feeWorking(line.terms, lang) : undefined}>
            <Money vnd={line.amountVnd} labels={line.part === 'PAYMENT_FEE' ? labels : []} />
          </Row>
        ))}
        <Row label={c.workingTotal} note={contractId ? interpolate(c.workingContract, { contract: contractId }) : undefined} total>
          <Money vnd={dueVnd} labels={labels} />
        </Row>
      </tbody>
    </table>
  )
}

/** The money is right and the books are not: what the payout shows beside what the books carry, each fee with its row's terms. */
export function BooksTable({ gap, titled = true }: { gap: BooksGap; titled?: boolean }) {
  const { t, lang } = useT()
  const c = t.caseFile.summary
  const source = (row: BooksGap['payoutPricedOn'], text: string) => {
    if (!row) return undefined
    const contract = interpolate(text, { contract: row.contractId, date: formatDate(row.effectiveFrom) })
    return row.terms ? `${feeWorking(row.terms, lang)}\n${contract}` : contract
  }
  return (
    <table aria-label={c.booksTitle} className="w-full table-fixed border-collapse text-left">
      <Head first={titled ? c.booksTitle : c.statementColumns.line} />
      <tbody>
        <Row label={c.booksPayout[gap.item]} note={source(gap.payoutPricedOn, c.booksInForce)}>
          <Money vnd={gap.onPayoutVnd} />
        </Row>
        <Row label={c.booksBooked} note={source(gap.bookedPricedOn, c.booksOldContract)}>
          <Money vnd={gap.bookedVnd} />
        </Row>
        <Row label={c.booksGap} total>
          <Money vnd={gap.gapVnd} />
        </Row>
      </tbody>
    </table>
  )
}
