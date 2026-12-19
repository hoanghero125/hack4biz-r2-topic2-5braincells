import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError } from '../../api/client'
import type { Consent, ConsentPurpose, ErrorCode } from '../../api/types'
import { Button } from '../../components/Button'
import { Dialog } from '../../components/Dialog'
import { TableScroll, Td, Th } from '../../components/Table'
import { formatDateTime } from '../../format'
import { interpolate, useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { useSession } from '../../session'
import { Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'

const OWNER = 'MERCHANT_OWNER'

/** What the owner has agreed to share with the bank, purpose by purpose; only the owner can change it. */
export function SharingTab({ merchantId }: { merchantId: string }) {
  const { t } = useT()
  const { client, user, meta } = useSession()
  const s = t.channels.sharing
  const load = useCallback(() => client.getConsents(merchantId), [client, merchantId])
  const { state, retry } = useLoad(load, `consents:${merchantId}`)
  // Consents the owner changed here, by purpose; they replace what was read.
  const [changed, setChanged] = useState<Partial<Record<ConsentPurpose, Consent>>>({})
  const [asking, setAsking] = useState<ConsentPurpose | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ErrorCode | null>(null)
  // The last change that worked, read out by the status line.
  const [recorded, setRecorded] = useState<Consent | null>(null)
  const opener = useRef<HTMLElement | null>(null)
  const returnFocus = useRef(false)
  const [refocus, setRefocus] = useState(0)

  const mayDecide = user?.role === OWNER
  const writes = meta?.availability.writesStored !== false

  // The page is inert while the dialog is open, so focus goes back to the opener once the dialog has left the page.
  useEffect(() => {
    if (asking === null && returnFocus.current) {
      returnFocus.current = false
      opener.current?.focus()
    }
  }, [asking, refocus])

  async function decide(purpose: ConsentPurpose, decision: 'GRANT' | 'WITHDRAW') {
    setBusy(true)
    setError(null)
    setRecorded(null)
    try {
      const textVersion = purpose === 'BANK_ADVISORY' ? s.textVersion : s.textVersionFinancing
      const saved = await client.postConsent(merchantId, { purpose, decision, textVersion })
      setChanged((current) => ({ ...current, [purpose]: saved }))
      setRecorded(saved)
      // Focus goes back to the row's button, which now offers the other choice.
      returnFocus.current = true
      setRefocus((n) => n + 1)
      setAsking(null)
    } catch (e) {
      returnFocus.current = true
      setAsking(null)
      setError(e instanceof ApiError ? e.code : 'INTERNAL')
    } finally {
      setBusy(false)
    }
  }

  function ask(purpose: ConsentPurpose) {
    opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
    setError(null)
    setAsking(purpose)
  }

  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <Failed message={s.error} code={state.code} onRetry={retry} />

  const consents = state.data.data.map((consent) => changed[consent.purpose] ?? consent)
  return (
    <div className="flex flex-col gap-3">
      <p className="m-0 text-[0.8125rem] text-muted">{s.intro}</p>
      <TableScroll plain label={s.tableLabel}>
        <table className="w-full min-w-[40rem] border-collapse text-sm">
          <thead>
            <tr>
              <Th>{s.columns.purpose}</Th>
              <Th>{s.columns.shared}</Th>
              <Th>{s.columns.status}</Th>
              <Th>{s.columns.setBy}</Th>
              <Th>{s.columns.date}</Th>
              {mayDecide && <Th align="right">{s.columns.action}</Th>}
            </tr>
          </thead>
          <tbody>
            {consents.map((consent) => {
              const purpose = pick(s.purposes, consent.purpose, null)
              const name = purpose?.name ?? consent.purpose
              return (
                <tr key={consent.purpose}>
                  <Td className="whitespace-nowrap font-semibold">{name}</Td>
                  <Td className="max-w-[28rem] py-2 text-[0.8125rem] leading-[1.125rem]">{purpose?.shared ?? t.common.emptyValue}</Td>
                  <Td className="whitespace-nowrap">{pick(s.status, consent.status, consent.status)}</Td>
                  {/* Who set it, as the API gives it; the signed-in person by their name. */}
                  <Td className="whitespace-nowrap text-[0.8125rem]">
                    {consent.userId === null ? t.common.emptyValue : consent.userId === user?.userId ? user.displayName : consent.userId}
                  </Td>
                  <Td className="tnum whitespace-nowrap">{formatDateTime(consent.recordedAt)}</Td>
                  {mayDecide && (
                    <Td num className="whitespace-nowrap">
                      {consent.status === 'GRANTED' ? (
                        <Button
                          variant="outline"
                          disabled={!writes || busy}
                          aria-label={interpolate(s.withdrawFor, { purpose: name })}
                          onClick={(e) => {
                            opener.current = e.currentTarget
                            void decide(consent.purpose, 'WITHDRAW')
                          }}
                        >
                          {s.withdraw}
                        </Button>
                      ) : (
                        <Button
                          variant="outline"
                          disabled={!writes || busy}
                          aria-label={interpolate(s.grantFor, { purpose: name })}
                          onClick={() => ask(consent.purpose)}
                        >
                          {s.grant}
                        </Button>
                      )}
                    </Td>
                  )}
                </tr>
              )
            })}
          </tbody>
        </table>
      </TableScroll>
      {!mayDecide && <p className="m-0 text-[0.8125rem] text-muted">{s.ownerOnly}</p>}
      {mayDecide && !writes && <p className="m-0 text-[0.8125rem] text-muted">{s.sample}</p>}
      <p role="status" className="m-0 text-[0.8125rem] text-muted">
        {recorded &&
          interpolate(s.recorded, {
            purpose: pick(s.purposes, recorded.purpose, null)?.name ?? recorded.purpose,
            status: pick(s.status, recorded.status, recorded.status),
          })}
      </p>
      {error && (
        <div role="alert" className="text-danger">
          <p className="m-0 font-semibold">{s.actionFailed}</p>
          <p className="m-0">{t.common.errors[error]}</p>
        </div>
      )}
      <Dialog
        title={s.dialogTitle}
        open={asking !== null}
        onClose={() => {
          returnFocus.current = true
          setAsking(null)
        }}
        actions={
          <>
            <Button
              onClick={() => {
                returnFocus.current = true
                setAsking(null)
              }}
            >
              {s.cancel}
            </Button>
            <Button variant="primary" disabled={busy} onClick={() => asking && void decide(asking, 'GRANT')}>
              {s.grant}
            </Button>
          </>
        }
      >
        {asking && <p className="m-0 text-sm">{s.purposes[asking].consentText}</p>}
      </Dialog>
    </div>
  )
}
