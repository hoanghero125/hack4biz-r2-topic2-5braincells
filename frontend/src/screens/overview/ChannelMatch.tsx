import { useCallback } from 'react'
import type { ApiClient } from '../../api/client'
import { SectionCard } from '../../components/Card'
import { Money, labelsOfParts } from '../../components/Money'
import { TableScroll, Td, Th, fillColumn, tableClass } from '../../components/Table'
import { OneLine } from '../../components/Tooltip'
import { interpolate, useT } from '../../i18n'
import { EmptyToOrders, Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'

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
              <Th className={fillColumn}>{c.columns.channel}</Th>
              <Th align="right" className="whitespace-nowrap">{c.columns.orders}</Th>
              <Th align="right" className="whitespace-nowrap">{c.columns.matched}</Th>
              <Th align="right" className="whitespace-nowrap">{c.columns.inTransit}</Th>
              <Th align="right" className="whitespace-nowrap">{c.columns.owed}</Th>
            </tr>
          </thead>
          <tbody>
            {state.data.rows.map((row) => (
              <tr key={row.key} className="hover:bg-tint">
                <Td className={`${fillColumn} font-semibold`}>
                  <OneLine text={row.key} />
                </Td>
                <Td num>{row.orders}</Td>
                <Td num>
                  {interpolate(c.matchedOf, { n: row.fullyMatched.numerator, m: row.dueOrders })}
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
