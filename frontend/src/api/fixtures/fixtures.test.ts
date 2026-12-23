import { beforeEach, describe, expect, it } from 'vitest'
import { ApiError, createApiClient, type ApiClient } from '../client'
import type { BlankReason, OrderSummary } from '../types'
import { createFixtureFetch } from './fetch'
import { FIXTURE_IDS, fixtureOrderDetails, fixtureOrders } from './data'

let client: ApiClient

beforeEach(() => {
  client = createApiClient(createFixtureFetch())
})

async function signInAs(userId: string) {
  await client.signIn(userId)
}

async function errorOf(promise: Promise<unknown>): Promise<ApiError> {
  const error = await promise.then(
    () => undefined,
    (e: unknown) => e,
  )
  expect(error).toBeInstanceOf(ApiError)
  return error as ApiError
}

describe('fixture data', () => {
  it('covers every blank reason with a null net and date', () => {
    const reasons: BlankReason[] = [
      'NO_PAYMENT',
      'AWAITING_DELIVERY',
      'NO_CAPTURE',
      'CAPTURE_TIE',
      'NO_CONTRACT',
      'CONTRACT_OVERLAP',
      'SHARED_REFERENCE',
    ]
    for (const reason of reasons) {
      const order = fixtureOrders.find((o) => o.blankReason === reason)
      expect(order, reason).toBeDefined()
      expect(order?.contractualNetVnd).toBeNull()
      expect(order?.expectedPayoutDate).toBeNull()
    }
  })

  it('has at least 60 orders over 3 channels and 2 providers, in and past the window', () => {
    const own = fixtureOrders.filter((o) => FIXTURE_IDS.orderIdsOfMerchant1.includes(o.orderId))
    expect(own.length).toBeGreaterThanOrEqual(60)
    expect(new Set(own.map((o) => o.channel)).size).toBeGreaterThanOrEqual(3)
    expect(new Set(own.map((o) => o.provider).filter(Boolean)).size).toBeGreaterThanOrEqual(2)
    expect(own.some((o) => o.insideWindow === true)).toBe(true)
    expect(own.some((o) => o.insideWindow === false)).toBe(true)
    expect(own.some((o) => o.isException)).toBe(true)
    expect(own.some((o) => o.labels.includes('ASSUMED_CARD_RAIL'))).toBe(true)
  })

  it('keeps the named special orders as described', () => {
    const find = (id: string) => fixtureOrders.find((o) => o.orderId === id)
    expect(find(FIXTURE_IDS.exceptionOrderId)?.isException).toBe(true)
    expect(find(FIXTURE_IDS.inWindowOrderId)?.insideWindow).toBe(true)
    expect(find(FIXTURE_IDS.assumedCardRailInWindowOrderId)?.insideWindow).toBe(true)
    expect(find(FIXTURE_IDS.assumedCardRailPastWindowOrderId)?.insideWindow).toBe(false)
    expect(find(FIXTURE_IDS.largeAmountLongCodesOrderId)?.contractualNetVnd).toBeGreaterThan(1_000_000_000)
  })

  it('never marks an order inside its window as an exception', () => {
    expect(fixtureOrders.filter((o) => o.insideWindow === true && o.isException)).toEqual([])
  })
})

describe('session', () => {
  it('answers 401 NOT_SIGNED_IN when nobody is signed in', async () => {
    const error = await errorOf(client.getSession())
    expect(error).toMatchObject({ status: 401, code: 'NOT_SIGNED_IN' })
  })

  it('lists demo users for every role without signing in', async () => {
    const { data } = await client.getDemoUsers()
    expect(new Set(data.map((u) => u.role))).toEqual(
      new Set(['MERCHANT_OWNER', 'MERCHANT_ACCOUNTANT', 'SECOND_APPROVER', 'BANK_STAFF']),
    )
  })

  it('signs in, returns the user, and signs out', async () => {
    const user = await client.signIn(FIXTURE_IDS.accountantUserId)
    expect(user.userId).toBe(FIXTURE_IDS.accountantUserId)
    expect((await client.getSession()).userId).toBe(FIXTURE_IDS.accountantUserId)

    await client.signOut()
    expect(await errorOf(client.getSession())).toMatchObject({ status: 401 })
  })

  it('answers 404 NOT_FOUND for an unknown user', async () => {
    expect(await errorOf(client.signIn('nobody'))).toMatchObject({ status: 404, code: 'NOT_FOUND' })
  })

  it('keeps one session per fixture fetch', async () => {
    await signInAs(FIXTURE_IDS.accountantUserId)
    const other = createApiClient(createFixtureFetch())
    expect(await errorOf(other.getSession())).toMatchObject({ status: 401 })
  })

  it('serves meta', async () => {
    const meta = await client.getMeta()
    expect(meta.dataSource).toBe('SAMPLE')
    expect(meta.dataChecksum).toBeNull()
    expect(meta.commit).toBeNull()
    expect(typeof meta.aiAvailable).toBe('boolean')
  })

  it('serves meta with every part marked as sample content and nothing stored', async () => {
    const { availability } = await client.getMeta()
    const { writesStored, ...parts } = availability
    expect(writesStored).toBe(false)
    expect(Object.keys(parts).sort()).toEqual(
      [
        'auditEvents',
        'bankSummary',
        'consents',
        'findings',
        'investigations',
        'measures',
        'orders',
        'overview',
        'proposals',
        'recommendation',
        'rootCauses',
      ].sort(),
    )
    expect(new Set(Object.values(parts))).toEqual(new Set(['SAMPLE']))
  })
})

describe('merchants and access', () => {
  it('requires sign-in for merchants and orders', async () => {
    expect(await errorOf(client.getMerchants())).toMatchObject({ status: 401, code: 'NOT_SIGNED_IN' })
    expect(await errorOf(client.getOrders(FIXTURE_IDS.merchant1, {}))).toMatchObject({
      status: 401,
    })
  })

  it('lists only the merchants the user may open', async () => {
    await signInAs(FIXTURE_IDS.accountantUserId)
    const { data } = await client.getMerchants()
    expect(data.map((m) => m.merchantId)).toEqual([FIXTURE_IDS.merchant1])
  })

  it('answers 403 FORBIDDEN_MERCHANT for a merchant the user may not open', async () => {
    await signInAs(FIXTURE_IDS.accountantUserId)
    expect(await errorOf(client.getOrders(FIXTURE_IDS.merchant2, {}))).toMatchObject({
      status: 403,
      code: 'FORBIDDEN_MERCHANT',
    })
    expect(await errorOf(client.getOrders('unknown-merchant', {}))).toMatchObject({
      status: 403,
      code: 'FORBIDDEN_MERCHANT',
    })
  })
})

describe('bank staff', () => {
  it('has no merchant of its own, lists the merchants that shared with the bank, by trade name, and gets 403 on the order routes', async () => {
    const user = await client.signIn(FIXTURE_IDS.bankUserId)
    expect(user).toMatchObject({ role: 'BANK_STAFF', merchantId: null })
    const { data } = await client.getMerchants()
    expect(data.map((m) => m.merchantId)).toEqual([FIXTURE_IDS.merchant1, FIXTURE_IDS.merchant3])
    expect(data.every((m) => m.sharedWithBank)).toBe(true)
    expect(data.every((m) => m.tradeName.length > 0)).toBe(true)
    expect(await errorOf(client.getOrders(FIXTURE_IDS.merchant1, {}))).toMatchObject({
      status: 403,
      code: 'FORBIDDEN_MERCHANT',
    })
  })
})

describe('root cause catalogue', () => {
  it('needs a sign-in and lists causes typed by the contract', async () => {
    expect(await errorOf(client.getRootCauses())).toMatchObject({ status: 401, code: 'NOT_SIGNED_IN' })
    await signInAs(FIXTURE_IDS.accountantUserId)
    const { data } = await client.getRootCauses()
    expect(data.length).toBeGreaterThan(0)
    expect(data.every((c) => c.code.length > 0 && c.nameVi.length > 0)).toBe(true)
  })

  it('has every cause an order carries', async () => {
    await signInAs(FIXTURE_IDS.accountantUserId)
    const codes = new Set((await client.getRootCauses()).data.map((c) => c.code))
    for (const order of fixtureOrders) if (order.rootCause !== null) expect(codes.has(order.rootCause), order.rootCause).toBe(true)
  })
})

describe('orders list', () => {
  beforeEach(async () => {
    await signInAs(FIXTURE_IDS.accountantUserId)
  })

  it('pages 25 at a time by default', async () => {
    const page = await client.getOrders(FIXTURE_IDS.merchant1, {})
    const total = FIXTURE_IDS.orderIdsOfMerchant1.length
    expect(page.data).toHaveLength(25)
    expect(page.pagination).toEqual({
      page: 1,
      pageSize: 25,
      totalItems: total,
      totalPages: Math.ceil(total / 25),
    })
  })

  it('returns the requested page and a short last page', async () => {
    const total = FIXTURE_IDS.orderIdsOfMerchant1.length
    const last = Math.ceil(total / 25)
    const page = await client.getOrders(FIXTURE_IDS.merchant1, { page: last })
    expect(page.data).toHaveLength(total - (last - 1) * 25)
  })

  it('honours pageSize and returns an empty page past the end', async () => {
    const page = await client.getOrders(FIXTURE_IDS.merchant1, { pageSize: 10 })
    expect(page.data).toHaveLength(10)
    const beyond = await client.getOrders(FIXTURE_IDS.merchant1, { page: 999 })
    expect(beyond.data).toEqual([])
  })

  it('never returns an order of another merchant', async () => {
    const page = await client.getOrders(FIXTURE_IDS.merchant1, { pageSize: 100 })
    const ids = page.data.map((o) => o.orderId)
    expect(ids).not.toContain(FIXTURE_IDS.merchant2OrderId)
  })

  it('filters by channel and provider', async () => {
    const byChannel = await client.getOrders(FIXTURE_IDS.merchant1, {
      channel: FIXTURE_IDS.longChannel,
      pageSize: 100,
    })
    expect(byChannel.data.length).toBeGreaterThan(0)
    expect(byChannel.data.every((o) => o.channel === FIXTURE_IDS.longChannel)).toBe(true)

    const byProvider = await client.getOrders(FIXTURE_IDS.merchant1, {
      provider: FIXTURE_IDS.longProvider,
      pageSize: 100,
    })
    expect(byProvider.data.length).toBeGreaterThan(0)
    expect(byProvider.data.every((o) => o.provider === FIXTURE_IDS.longProvider)).toBe(true)
  })

  it('filters by isException both ways', async () => {
    const yes = await client.getOrders(FIXTURE_IDS.merchant1, { isException: true, pageSize: 100 })
    const no = await client.getOrders(FIXTURE_IDS.merchant1, { isException: false, pageSize: 100 })
    expect(yes.data.length).toBeGreaterThan(0)
    expect(yes.data.every((o) => o.isException)).toBe(true)
    expect(no.data.every((o) => !o.isException)).toBe(true)
    const notAssessed = fixtureOrders.filter(
      (o) => FIXTURE_IDS.orderIdsOfMerchant1.includes(o.orderId) && o.isException === null,
    )
    expect(notAssessed.length).toBeGreaterThan(0)
    expect(yes.pagination.totalItems + no.pagination.totalItems + notAssessed.length).toBe(
      FIXTURE_IDS.orderIdsOfMerchant1.length,
    )
  })

  it('combines filters', async () => {
    const page = await client.getOrders(FIXTURE_IDS.merchant1, {
      channel: FIXTURE_IDS.longChannel,
      isException: true,
      pageSize: 100,
    })
    expect(
      page.data.every((o) => o.channel === FIXTURE_IDS.longChannel && o.isException),
    ).toBe(true)
  })

  it('sorts by contractual net both ways with blanks last', async () => {
    const asc = await client.getOrders(FIXTURE_IDS.merchant1, {
      sortBy: 'contractualNetVnd',
      sortOrder: 'ASC',
      pageSize: 100,
    })
    const nets = (rows: OrderSummary[]) => rows.map((o) => o.contractualNetVnd)
    const filled = nets(asc.data).filter((n): n is number => n !== null)
    expect(filled).toEqual([...filled].sort((a, b) => a - b))
    expect(nets(asc.data).slice(filled.length).every((n) => n === null)).toBe(true)

    const desc = await client.getOrders(FIXTURE_IDS.merchant1, {
      sortBy: 'contractualNetVnd',
      sortOrder: 'DESC',
      pageSize: 100,
    })
    const filledDesc = nets(desc.data).filter((n): n is number => n !== null)
    expect(filledDesc).toEqual([...filledDesc].sort((a, b) => b - a))
    expect(nets(desc.data).slice(filledDesc.length).every((n) => n === null)).toBe(true)
  })

  it('sorts by expected payout date', async () => {
    const page = await client.getOrders(FIXTURE_IDS.merchant1, {
      sortBy: 'expectedPayoutDate',
      sortOrder: 'ASC',
      pageSize: 100,
    })
    const dates = page.data.map((o) => o.expectedPayoutDate).filter((d): d is string => d !== null)
    expect(dates).toEqual([...dates].sort())
  })

  it('sorts by order time ascending by default, and by exposure', async () => {
    const page = await client.getOrders(FIXTURE_IDS.merchant1, { pageSize: 100 })
    const times = page.data.map((o) => o.orderTime)
    expect(times).toEqual([...times].sort())
    const byExposure = await client.getOrders(FIXTURE_IDS.merchant1, { sortBy: 'exposureVnd', sortOrder: 'DESC', pageSize: 100 })
    const values = byExposure.data.map((o) => o.exposureVnd).filter((n): n is number => n !== null)
    expect(values).toEqual([...values].sort((a, b) => b - a))
  })

  it('has an order that is not assessed yet (isException null)', async () => {
    const page = await client.getOrders(FIXTURE_IDS.merchant1, { pageSize: 100 })
    expect(page.data.find((o) => o.orderId === FIXTURE_IDS.notAssessedOrderId)?.isException).toBeNull()
  })

  it('does not carry the detail-only fields on a list row', async () => {
    const page = await client.getOrders(FIXTURE_IDS.merchant1, {})
    for (const key of ['fees', 'contractId', 'capturePaymentId']) expect(page.data[0]).not.toHaveProperty(key)
  })

  it('answers 422 VALIDATION_ERROR for a pageSize over 100', async () => {
    expect(await errorOf(client.getOrders(FIXTURE_IDS.merchant1, { pageSize: 101 }))).toMatchObject({
      status: 422,
      code: 'VALIDATION_ERROR',
    })
  })

  it('answers 422 for page 0, pageSize 0, an unknown sortBy and a sortOrder that is not ASC or DESC', async () => {
    const stale = [{ sortBy: 'orderId' as never }, { sortBy: 'channel' as never }, { sortOrder: 'asc' as never }]
    for (const query of [{ page: 0 }, { pageSize: 0 }, { sortBy: 'buyerName' as never }, ...stale]) {
      expect(await errorOf(client.getOrders(FIXTURE_IDS.merchant1, query))).toMatchObject({
        status: 422,
        code: 'VALIDATION_ERROR',
      })
    }
  })
})

describe('order detail', () => {
  beforeEach(async () => {
    await signInAs(FIXTURE_IDS.accountantUserId)
  })

  it('returns the derivation for a moved base day', async () => {
    const detail = await client.getOrder(FIXTURE_IDS.merchant1, FIXTURE_IDS.movedForCutoffOrderId)
    expect(detail.orderId).toBe(FIXTURE_IDS.movedForCutoffOrderId)
    expect(detail.baseDayMovedByCutoff).toBe(true)
    expect(detail.clockStartedAt).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+07:00$/)
    expect(detail.fees).not.toBeNull()
    expect(detail.slaBusinessDays).toBeGreaterThan(0)
  })

  it('says which way the base day moved, for each kind of move', async () => {
    const both = await client.getOrder(FIXTURE_IDS.merchant1, FIXTURE_IDS.movedForBothOrderId)
    expect(both).toMatchObject({ baseDayMovedByCutoff: true, baseDayMovedByNonBusinessDay: true })
    const weekend = await client.getOrder(FIXTURE_IDS.merchant1, FIXTURE_IDS.movedForNonBusinessDayOrderId)
    expect(weekend.baseDayMovedByNonBusinessDay).toBe(true)
    expect(weekend.contractId).not.toBeNull()
    expect(weekend.capturePaymentId).not.toBeNull()
  })

  it('answers 404 NOT_FOUND for an unknown order', async () => {
    expect(await errorOf(client.getOrder(FIXTURE_IDS.merchant1, 'nope'))).toMatchObject({
      status: 404,
      code: 'NOT_FOUND',
    })
  })

  it('answers 404 NOT_FOUND for an order of another merchant', async () => {
    expect(
      await errorOf(client.getOrder(FIXTURE_IDS.merchant1, FIXTURE_IDS.merchant2OrderId)),
    ).toMatchObject({ status: 404, code: 'NOT_FOUND' })
  })

  it('answers 403 FORBIDDEN_MERCHANT before looking for the order', async () => {
    expect(
      await errorOf(client.getOrder(FIXTURE_IDS.merchant2, FIXTURE_IDS.merchant2OrderId)),
    ).toMatchObject({ status: 403, code: 'FORBIDDEN_MERCHANT' })
  })
})

describe('receivables by holder', () => {
  it('ties to the orders with a shortfall and the findings still watched, and the holders add up to the totals', async () => {
    await signInAs(FIXTURE_IDS.ownerUserId)
    const id = FIXTURE_IDS.merchant1
    const holders = await client.getReceivableHolders(id)
    const loss = fixtureOrderDetails(id).filter((o) => o.differenceType === 'LOSS')
    expect(holders.overdueCount).toBe(loss.length)
    expect(holders.overdueVnd).toBe(loss.reduce((sum, o) => sum + Math.abs(o.exposureVnd ?? 0), 0))
    expect(holders.holders.reduce((sum, h) => sum + h.overdueVnd, 0)).toBe(holders.overdueVnd)
    expect(holders.holders.reduce((sum, h) => sum + h.notDueVnd, 0)).toBe(holders.notDueVnd)
    expect(holders.overdueByAgeVnd.reduce((sum, v) => sum + v, 0)).toBe(holders.overdueVnd)
    expect(holders.bands.map((b) => b.toDays)).toEqual([30, 60, 90, null])
  })

  it('is not open to another business', async () => {
    await signInAs(FIXTURE_IDS.ownerUserId)
    expect((await errorOf(client.getReceivableHolders(FIXTURE_IDS.merchant2))).code).toBe('FORBIDDEN_MERCHANT')
  })
})
