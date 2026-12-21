import { Link } from 'react-router-dom'
import type { BookedWithoutCreditList, RootCause } from '../../api/types'
import { useEffect, useState } from 'react'
import { Code } from '../../components/Code'
import { EmptyState } from '../../components/EmptyState'
import { Money } from '../../components/Money'
import { TableScroll, Td, Th, fillColumn, share, tableClass } from '../../components/Table'
import { OneLine } from '../../components/Tooltip'
import { formatDate } from '../../format'
import { counted, useT } from '../../i18n'
import { useSession } from '../../session'
import { causeName } from '../shared/WorkTable'
import { Failed, Loading } from '../shared/states'
import type { Loaded } from '../shared/useLoad'
import { partyName } from '../shared/partyName'

/** Orders the books recorded as received through the bank with no credit behind them, each linking to its order. */
export function BooksTable({ merchantId, state, retry }: { merchantId: string; state: Loaded<BookedWithoutCreditList>; retry: () => void }) {
  const { t, lang } = useT()
  const { client } = useSession()
  const b = t.credits.books
  const [causes, setCauses] = useState<RootCause[]>([])
  useEffect(() => {
    let cancelled = false
    client
      .getRootCauses()
      .then((list) => !cancelled && setCauses(list.data))
      .catch(() => undefined)
    return () => {
      cancelled = true
    }
  }, [client])

  if (state.status === 'loading') return <Loading shape="table" columns={5} rows={5} label={t.credits.loading} />
  if (state.status === 'error') return <Failed message={b.error} code={state.code} onRetry={retry} />
  const rows = state.data.data
  return (
    <div className="flex flex-col gap-3">
      <p className="m-0 max-w-3xl text-[0.8125rem] text-muted">{b.intro}</p>
      {rows.length === 0 ? (
        <EmptyState message={b.empty} />
      ) : (
        <>
          <TableScroll plain label={b.tableLabel}>
            <table className={tableClass}>
              <thead>
                <tr>
                  <Th className={`${share.l} whitespace-nowrap`}>{b.columns.order}</Th>
                  <Th className={share.l}>{b.columns.channel}</Th>
                  <Th align="right" className={`${share.l} whitespace-nowrap`}>{b.columns.booked}</Th>
                  <Th className={`${share.m} whitespace-nowrap`}>{b.columns.postedOn}</Th>
                  <Th className={fillColumn}>{b.columns.cause}</Th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.orderId}>
                    <Td className="whitespace-nowrap">
                      <Link to={`/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(row.orderId)}`} className="font-semibold text-brand underline-offset-2 hover:underline">
                        {row.orderId}
                      </Link>
                    </Td>
                    <Td>
                      <Code value={partyName(t, row.channel)} />
                    </Td>
                    <Td num className="font-medium">
                      <Money vnd={row.bookedVnd} />
                    </Td>
                    <Td className="tnum whitespace-nowrap">{formatDate(row.lastPostedOn)}</Td>
                    <Td className={fillColumn}>
                      <OneLine text={row.rootCause ? causeName(t, lang, row.rootCause, causes.find((c) => c.code === row.rootCause), t.overview.work.unknownCause) : t.common.emptyValue} />
                    </Td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableScroll>
          <p className="m-0 text-[0.8125rem] text-muted">{counted(rows.length, b.countOne, b.count)}</p>
        </>
      )}
    </div>
  )
}
