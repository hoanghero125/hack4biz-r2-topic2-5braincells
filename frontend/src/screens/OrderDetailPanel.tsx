import { useEffect, useState, type ReactNode } from 'react'
import { ApiError, type ApiClient } from '../api/client'
import type { ErrorCode, OrderDetail, RootCause } from '../api/types'
import { Badge } from '../components/Badge'
import { Button } from '../components/Button'
import { CloseIcon } from '../components/Icons'
import { Code } from '../components/Code'
import { Panel, PanelFrame } from '../components/Panel'
import { formatDate, formatDateTime, formatVnd } from '../format'
import { interpolate, useT, type Language } from '../i18n'
import { pick } from '../i18n/lookup'
import { StatusBadge } from './orderParts'

/** The cause's name in the language shown; Vietnamese stands in when there is no English name. */
function causeName(cause: RootCause, lang: Language): string {
  return lang === 'en' ? (cause.nameEn ?? cause.nameVi) : cause.nameVi
}

type Result = { orderId: string; detail: OrderDetail } | { orderId: string; code: ErrorCode }

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid grid-cols-[minmax(0,9.5rem)_minmax(0,1fr)] gap-x-3 border-b border-rule py-1.5 last:border-b-0">
      <dt className="text-[13px] text-muted">{label}</dt>
      <dd className="m-0 min-w-0 break-words text-right text-[13px]">{children}</dd>
    </div>
  )
}

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="mt-4 first:mt-0">
      <h3 className="mb-1 text-[13px] font-semibold">{title}</h3>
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
      .then((detail) => !cancelled && setResult({ orderId, detail }))
      .catch((e: unknown) => !cancelled && setResult({ orderId, code: e instanceof ApiError ? e.code : 'INTERNAL' }))
    return () => {
      cancelled = true
    }
  }, [client, merchantId, orderId])

  const current = result?.orderId === orderId ? result : null
  const d = t.orders.detail

  if (!current) {
    return (
      <PanelFrame label={d.loading} onClose={onClose}>
        <div className="flex items-center justify-between gap-2 px-4 py-3">
          <p role="status" className="text-muted">
            {d.loading}
          </p>
          <Button variant="ghost" onClick={onClose} aria-label={d.close} title={d.close}>
            <CloseIcon />
          </Button>
        </div>
      </PanelFrame>
    )
  }

  if ('code' in current) {
    return (
      <PanelFrame label={t.orders.states.detailError} onClose={onClose}>
        <div className="flex items-start justify-between gap-2 px-4 py-3">
          <div role="alert" className="rounded bg-alert-bg px-3 py-2 text-alert-text">
            <p className="font-semibold">{t.orders.states.detailError}</p>
            <p>{t.common.errors[current.code]}</p>
          </div>
          <Button variant="ghost" onClick={onClose} aria-label={d.close} title={d.close}>
            <CloseIcon />
          </Button>
        </div>
      </PanelFrame>
    )
  }

  const o = current.detail
  const dash = t.common.emptyValue
  const reason = o.blankReason ? pick(t.orders.blankReasons, o.blankReason, t.orders.unknownBlankReason) : null
  const labelBadges = o.labels.map((label, i) => {
    const entry = pick(t.orders.labels, label, t.orders.unknownLabel)
    return (
      <Badge key={`${label}-${i}`} tone="assume" title={entry.explanation}>
        {entry.label}
      </Badge>
    )
  })
  const rootCauseText = (code: string | null): string => {
    if (code === null || causes === null) return dash
    const cause = causes.find((c) => c.code === code)
    return cause ? causeName(cause, lang) : d.unknownRootCause
  }
  const money = (n: number) => `${formatVnd(n)} ${t.common.currencyUnit}`

  return (
    <Panel
      title={
        <>
          {d.title} {o.orderId}
        </>
      }
      closeLabel={d.close}
      onClose={onClose}
    >
      <Block title={d.summary}>
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <StatusBadge order={o} />
        </div>
        <p className="mb-2 text-[13px] text-muted">
          {o.insideWindow === true
            ? t.orders.status.insideWindowHint
            : o.insideWindow === false
              ? t.orders.status.pastWindowHint
              : t.orders.status.unknownHint}
        </p>
        {reason && (
          <div className="mb-2 rounded border border-rule bg-band px-3 py-2 text-[13px]">
            <p className="font-semibold">{reason.label}</p>
            <p className="text-muted">{reason.explanation}</p>
          </div>
        )}
        <dl className="m-0">
          <Field label={d.contractualNet}>
            <span className="tnum font-semibold">{o.contractualNetVnd === null ? dash : money(o.contractualNetVnd)}</span>
            {o.labels.length > 0 && <span className="mt-1 flex flex-wrap justify-end gap-1">{labelBadges}</span>}
          </Field>
          <Field label={d.expectedPayoutDate}>
            <span className="tnum">{o.expectedPayoutDate ? formatDate(o.expectedPayoutDate) : dash}</span>
          </Field>
          <Field label={d.graceEnds}>
            <span className="tnum">{o.graceEnds ? formatDate(o.graceEnds) : dash}</span>
          </Field>
          <Field label={d.channel}>
            <Code value={o.channel} />
          </Field>
          <Field label={d.provider}>
            {o.provider ? <Code value={o.provider} /> : dash}
          </Field>
        </dl>
      </Block>

      <Block title={d.feeBreakdown}>
        {o.labels.length > 0 && <div className="mb-1 flex flex-wrap gap-1">{labelBadges}</div>}
        {o.fees ? (
          <dl className="m-0">
            <Field label={d.processingFee}>
              <span className="tnum">{money(o.fees.processingFeeVnd)}</span>
            </Field>
            <Field label={d.commission}>
              <span className="tnum">{money(o.fees.commissionVnd)}</span>
            </Field>
            <Field label={d.payoutDeduction}>
              <span className="tnum">{money(o.fees.payoutDeductionVnd)}</span>
            </Field>
          </dl>
        ) : (
          <p className="text-[13px] text-muted">{d.noFees}</p>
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
          <ul className="m-0 mt-2 list-none space-y-1 p-0 text-[13px]">
            {o.baseDayMovedByCutoff === true && (
              <li className="rounded bg-wait-bg px-2 py-1 text-wait-text">
                {interpolate(d.movedForCutoff, { hour: o.cutoffHour ?? dash })}
              </li>
            )}
            {o.baseDayMovedByNonBusinessDay === true && (
              <li className="rounded bg-wait-bg px-2 py-1 text-wait-text">{d.movedForNonBusinessDay}</li>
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
