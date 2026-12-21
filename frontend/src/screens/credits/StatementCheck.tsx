import type { BookedWithoutCredit, OrderCreditMatch } from '../../api/types'
import { moneyText } from '../../components/Money'
import { formatDate, formatDateTime } from '../../format'
import { interpolate, useT } from '../../i18n'

/** True when the order has something to say about the bank statement: a credit tied to it, or books with no credit behind them. */
export function hasStatementCheck(order: { creditMatch?: OrderCreditMatch | null; bookedWithoutCredit?: BookedWithoutCredit | null }): boolean {
  return Boolean(order.creditMatch ?? order.bookedWithoutCredit)
}

/**
 * What the bank statement says about one order: the credit the accountant tied to it (who, when), and the warning when
 * the books recorded the sale as received but no credit stands behind it.
 */
export function StatementCheck({ creditMatch, bookedWithoutCredit }: { creditMatch?: OrderCreditMatch | null; bookedWithoutCredit?: BookedWithoutCredit | null }) {
  const { t } = useT()
  const o = t.credits.order
  return (
    <div className="flex flex-col gap-2 text-[0.8125rem]" data-statement-check>
      {creditMatch && (
        <dl className="m-0">
          <div className="flex gap-x-3 border-b border-rule py-1.5">
            <dt className="max-w-[60%] shrink-[4] text-muted">{o.matchedWith}</dt>
            <dd className="m-0 min-w-min flex-[1_1_auto] text-right">
              {interpolate(o.matchedLine, { amount: moneyText(creditMatch.amountVnd), date: formatDate(creditMatch.bookingDate) })}
              <span className="block text-xs text-muted">{creditMatch.statementLineId}</span>
            </dd>
          </div>
          <div className="flex gap-x-3 py-1.5">
            <dt className="max-w-[60%] shrink-[4] text-muted">{o.decidedBy}</dt>
            <dd className="m-0 min-w-min flex-[1_1_auto] text-right">
              {creditMatch.decidedByName}
              <span className="block text-xs text-muted tnum">{formatDateTime(creditMatch.decidedAt)}</span>
            </dd>
          </div>
        </dl>
      )}
      {bookedWithoutCredit && (
        <p role="note" className="m-0 rounded-control bg-owed-bg px-3 py-2 text-owed-text">
          {interpolate(o.warning, { amount: moneyText(bookedWithoutCredit.bookedVnd), date: formatDate(bookedWithoutCredit.lastPostedOn) })}
        </p>
      )}
    </div>
  )
}
