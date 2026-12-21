import { useEffect, useState, type ReactNode } from 'react'
import { ApiError, type ApiClient } from '../api/client'
import type { ErrorCode, OrderDetail, RootCause } from '../api/types'
import { Button } from '../components/Button'
import { CloseIcon } from '../components/Icons'
import { Code } from '../components/Code'
import { LabelChip, Money } from '../components/Money'
import { Panel } from '../components/Panel'
import { formatDate, formatDateTime, formatTimestampDate } from '../format'
import { interpolate, useT } from '../i18n'
import { pick } from '../i18n/lookup'
import { Bar } from '../components/Skeleton'
import { StatementCheck, hasStatementCheck } from './credits/StatementCheck'
import { causeLabel } from './shared/causeLabel'
import { Loading } from './shared/states'
import { StatusBadge } from './orderParts'
import { useSwap } from '../motion'
import { partyName } from './shared/partyName'

type Result = { orderId: string; detail: OrderDetail } | { orderId: string; code: ErrorCode }

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex gap-x-3 border-b border-rule py-1.5 last:border-b-0">
      <dt className="max-w-[60%] shrink-[4] text-[0.8125rem] text-muted">{label}</dt>
      <dd className="m-0 min-w-min flex-[1_1_auto] break-words text-right text-[0.8125rem]">{children}</dd>
    </div>
  )
}

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="mt-4 first:mt-0">
      <h3 className="mb-1 text-[0.8125rem] font-semibold">{title}</h3>
      {children}
    </div>
  )
}

/** The order detail beside the list: fee breakdown and the reasons behind the amount and the date. */
export function OrderDetailPanel({
  client,
  merchantId,
  orderId,
  onClose,
}: {
  client: ApiClient
  merchantId: string
  orderId: string
  onClose: () => void
}) {
  const { t, lang } = useT()
  const [result, setResult] = useState<Result | null>(null)
  // The detail replaces the loading line through the transition of the block the panel sits in.
  const run = useSwap()
  // The catalogue of cause names; until it arrives, or when it cannot be loaded, the cause shows the dash.
  const [causes, setCauses] = useState<RootCause[] | null>(null)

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

  useEffect(() => {
    let cancelled = false
    client
      .getOrder(merchantId, orderId)
      .then((detail) => !cancelled && run(() => setResult({ orderId, detail })))
      .catch((e: unknown) => !cancelled && run(() => setResult({ orderId, code: e instanceof ApiError ? e.code : 'INTERNAL' })))
    return () => {
      cancelled = true
    }
  }, [client, merchantId, orderId, run])

  const current = result?.orderId === orderId ? result : null
  const d = t.orders.detail

  if (!current) {
    return (
      <Panel label={d.loading} closeLabel={d.close} onClose={onClose} from="xl">
        <div className="flex items-center justify-between gap-2 px-4 py-3">
          <Bar className="h-4 w-44" />
          <Button variant="ghost" onClick={onClose} aria-label={d.close} title={d.close}>
            <CloseIcon />
          </Button>
        </div>
        <Loading shape="detail" label={d.loading} />
      </Panel>
    )
  }

  if ('code' in current) {
    return (
      <Panel label={t.orders.states.detailError} closeLabel={d.close} onClose={onClose} from="xl">
        <div className="flex items-start justify-between gap-2 px-4 py-3">
          <div role="alert" className="rounded-control bg-danger-bg px-3 py-2 text-danger">
            <p className="font-semibold">{t.orders.states.detailError}</p>
            <p>{t.common.errors[current.code]}</p>
          </div>
          <Button variant="ghost" onClick={onClose} aria-label={d.close} title={d.close}>
            <CloseIcon />
          </Button>
        </div>
      </Panel>
    )
  }

  const o = current.detail
  const dash = t.common.emptyValue
  const reason = o.blankReason ? pick(t.orders.blankReasons, o.blankReason, t.orders.unknownBlankReason) : null
  const labelBadges = o.labels.map((label, i) => <LabelChip key={`${label}-${i}`} label={label} />)
  const rootCauseText = (code: string | null): string => {
    if (code === null || causes === null) return dash
    const cause = causes.find((c) => c.code === code)
    // Vietnamese stands in when nothing names the cause in English.
    return causeLabel(t, lang, code, cause) ?? cause?.nameVi ?? d.unknownRootCause
  }

  return (
    <Panel
      title={
        <>
          {d.title} <span className="inline-block break-normal whitespace-nowrap" data-order-id>{o.orderId}</span>
        </>
      }
      closeLabel={d.close}
      onClose={onClose}
      from="xl"
    >
      <Block title={d.summary}>
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <StatusBadge order={o} />
        </div>
        <p className="mb-2 text-[0.8125rem] text-muted">
          {o.insideWindow === true
            ? t.orders.status.insideWindowHint
            : o.insideWindow === false
              ? t.orders.status.pastWindowHint
              : t.orders.status.unknownHint}
        </p>
        {reason && (
          <div className="mb-2 rounded-control border border-rule bg-band px-3 py-2 text-[0.8125rem]">
            <p className="font-semibold">{reason.label}</p>
            <p className="text-muted">{reason.explanation}</p>
          </div>
        )}
        <dl className="m-0">
          <Field label={d.contractualNet}>
            <span className="font-semibold">{o.contractualNetVnd === null ? dash : <Money vnd={o.contractualNetVnd} labels={o.labels} />}</span>
          </Field>
          <Field label={d.orderTime}>
            <span className="tnum">{formatTimestampDate(o.orderTime)}</span>
          </Field>
          <Field label={d.expectedPayoutDate}>
            <span className="tnum">{o.expectedPayoutDate ? formatDate(o.expectedPayoutDate) : dash}</span>
          </Field>
          <Field label={d.graceEnds}>
            <span className="tnum">{o.graceEnds ? formatDate(o.graceEnds) : dash}</span>
          </Field>
          <Field label={d.channel}>
            <Code value={partyName(t, o.channel)} />
          </Field>
          <Field label={d.provider}>
            {o.provider ? <Code value={partyName(t, o.provider)} /> : dash}
          </Field>
        </dl>
      </Block>

      {hasStatementCheck(o) && (
        <Block title={t.credits.order.title}>
          <StatementCheck creditMatch={o.creditMatch} bookedWithoutCredit={o.bookedWithoutCredit} />
        </Block>
      )}

      <Block title={d.feeBreakdown}>
        {o.labels.length > 0 && <div className="mb-1 flex flex-wrap gap-1">{labelBadges}</div>}
        {o.fees ? (
          <dl className="m-0">
            <Field label={d.processingFee}>
              <Money vnd={o.fees.processingFeeVnd} />
            </Field>
            <Field label={d.commission}>
              <Money vnd={o.fees.commissionVnd} />
            </Field>
            <Field label={d.payoutDeduction}>
              <Money vnd={o.fees.payoutDeductionVnd} />
            </Field>
          </dl>
        ) : (
          <p className="text-[0.8125rem] text-muted">{d.noFees}</p>
        )}
      </Block>

      <Block title={d.derivation}>
        <dl className="m-0">
          <Field label={d.contract}>
            {o.contractId ? <Code value={o.contractId} /> : dash}
          </Field>
          <Field label={d.capturePayment}>
            {o.capturePaymentId ? <Code value={o.capturePaymentId} /> : dash}
          </Field>
          <Field label={d.clockStartedAt}>
            <span className="tnum">{o.clockStartedAt ? formatDateTime(o.clockStartedAt) : dash}</span>
          </Field>
          <Field label={d.baseDay}>
            <span className="tnum">{o.baseDay ? formatDate(o.baseDay) : dash}</span>
          </Field>
          <Field label={d.slaBusinessDays}>
            {o.slaBusinessDays === null ? dash : interpolate(d.businessDays, { n: o.slaBusinessDays })}
          </Field>
          <Field label={d.rootCause}>{rootCauseText(o.rootCause)}</Field>
          <Field label={d.cutoffHour}>
            <span className="tnum">{o.cutoffHour === null ? dash : `${String(o.cutoffHour).padStart(2, '0')}:00`}</span>
          </Field>
        </dl>
        {o.baseDay && (
          <ul className="m-0 mt-2 list-none space-y-1 p-0 text-[0.8125rem]">
            {o.baseDayMovedByCutoff === true && (
              <li className="flex min-h-7 items-center rounded-control bg-wait-bg px-2 py-1.5 text-wait-text">
                <span className="cap-centre">{interpolate(d.movedForCutoff, { hour: o.cutoffHour ?? dash })}</span>
              </li>
            )}
            {o.baseDayMovedByNonBusinessDay === true && (
              <li className="flex min-h-7 items-center rounded-control bg-wait-bg px-2 py-1.5 text-wait-text">
                <span className="cap-centre">{d.movedForNonBusinessDay}</span>
              </li>
            )}
            {o.baseDayMovedByCutoff === false && o.baseDayMovedByNonBusinessDay === false && (
              <li className="text-muted">{d.notMoved}</li>
            )}
          </ul>
        )}
      </Block>

    </Panel>
  )
}
