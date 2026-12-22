import { useCallback } from 'react'
import { Link } from 'react-router-dom'
import type { ApiClient } from '../../api/client'
import { SectionCard } from '../../components/Card'
import { Money, labelsOfParts } from '../../components/Money'
import { TableScroll, Td, Th, tableClass } from '../../components/Table'
import { OneLine } from '../../components/Tooltip'
import { interpolate, useT } from '../../i18n'
import { EmptyToOrders, Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'
import { ordersPath } from '../shared/ordersPath'
import { partyName } from '../shared/partyName'

/** How much of the money due was matched by itself, for each sales channel: one row per measures row. */
export function ChannelMatch({ client, merchantId }: { client: ApiClient; merchantId: string }) {
  const { t } = useT()
  const c = t.overview.channels
  const load = useCallback(() => client.getMeasures(merchantId, 'CHANNEL'), [client, merchantId])
  const { state, retry } = useLoad(load, `measures:${merchantId}:CHANNEL`)

  let body
  if (state.status === 'loading') body = <Loading shape="table" columns={5} rows={3} />
  else if (state.status === 'error') body = <Failed message={c.error} code={state.code} onRetry={retry} />
  else if (state.data.rows.length === 0) body = <EmptyToOrders message={c.empty} merchantId={merchantId} />
  else {
    body = (
      <TableScroll plain label={c.tableLabel}>
        <table className={`${tableClass} min-w-[27.5rem]`} aria-label={c.tableLabel}>
          <thead>
            <tr>
              <Th className="w-full max-w-0 @min-[48rem]/table:w-[30%]">{c.columns.channel}</Th>
              <Th align="right" className="whitespace-nowrap @min-[48rem]/table:w-[17.5%]">{c.columns.orders}</Th>
              <Th align="right" className="whitespace-nowrap @min-[48rem]/table:w-[17.5%]">{c.columns.matched}</Th>
              <Th align="right" className="whitespace-nowrap @min-[48rem]/table:w-[17.5%]">{c.columns.inTransit}</Th>
              <Th align="right" className="whitespace-nowrap @min-[48rem]/table:w-[17.5%]">{c.columns.owed}</Th>
            </tr>
          </thead>
          <tbody>
            {state.data.rows.map((row) => (
              <tr key={row.key} className="hover:bg-tint">
                <Td className="max-w-0 font-semibold">
                  <OneLine text={partyName(t, row.key)} />
                </Td>
                <Td num>{row.orders}</Td>
                <Td num>
                  {row.dueOrders === 0 ? (
                    interpolate(c.matchedOf, { n: row.fullyMatched.numerator, m: row.dueOrders })
                  ) : (
                    <Link
                      to={ordersPath(merchantId, { group: 'CHANNEL', key: row.key, status: 'DUE' })}
                      aria-label={interpolate(c.seeDue, { n: row.fullyMatched.numerator, m: row.dueOrders, channel: partyName(t, row.key) })}
                      className="text-brand underline-offset-2 hover:underline"
                    >
                      {interpolate(c.matchedOf, { n: row.fullyMatched.numerator, m: row.dueOrders })}
                    </Link>
                  )}
                </Td>
                <Td num>{row.inTransitOrders}</Td>
                <Td num>
                  <Money vnd={row.openOwed.totalVnd} labels={labelsOfParts(row.openOwed)} />
                </Td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableScroll>
    )
  }

  return <SectionCard title={c.title}>{body}</SectionCard>
}
