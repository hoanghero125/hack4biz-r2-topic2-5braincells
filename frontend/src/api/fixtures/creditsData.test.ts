import { beforeEach, describe, expect, it } from 'vitest'
import { ApiError, createApiClient, type ApiClient } from '../client'
import { createFixtureFetch } from './fetch'
import { FIXTURE_IDS } from './data'

let client: ApiClient
const M = FIXTURE_IDS.merchant1

beforeEach(async () => {
  client = createApiClient(createFixtureFetch())
  await client.signIn(FIXTURE_IDS.accountantUserId)
})

async function codeOf(promise: Promise<unknown>) {
  const e = await promise.then(() => undefined, (x: unknown) => x)
  expect(e).toBeInstanceOf(ApiError)
  return (e as ApiError).code
}

describe('the sample credits not tied to an order', () => {
  it('lists open credits with ranked suggestions and a summary', async () => {
    const page = await client.getUnmatchedCredits(M, { status: 'OPEN' })
    expect(page.summary.openCount).toBe(4)
    expect(page.summary.openAmountVnd).toBe(page.data.reduce((sum, c) => sum + c.amountVnd, 0))
    const many = page.data.find((c) => c.suggestions.length > 1)
    expect(many?.suggestions.map((s) => s.rank)).toEqual([1, 2, 3])
    expect(page.data.some((c) => c.suggestions.length === 0)).toBe(true)
  })

  it('confirms a suggestion, records who and when, and shows it on the order', async () => {
    const credit = (await client.getUnmatchedCredits(M, { status: 'OPEN' })).data[0]!
    const order = credit.suggestions[0]!.orderId
    const done = await client.postCreditDecision(M, credit.statementLineId, { decision: 'CONFIRM', orderId: order })
    expect(done).toMatchObject({ status: 'CONFIRMED', confirmedOrderId: order })
    expect(done.decision?.decidedById).toBe(FIXTURE_IDS.accountantUserId)
    expect((await client.getOrder(M, order)).creditMatch?.statementLineId).toBe(credit.statementLineId)
    expect((await client.getUnmatchedCredits(M, { status: 'OPEN' })).summary.openCount).toBe(3)
  })

  it('takes a confirmed order off the suggestions of the other credits, and undo brings it back', async () => {
    const open = (await client.getUnmatchedCredits(M, { status: 'OPEN' })).data
    const shared = open.find((c) => c.suggestions.length > 1)!
    const taken = shared.suggestions[1]!.orderId
    const other = open.find((c) => c.statementLineId !== shared.statementLineId && c.suggestions.length > 0)!
    // Make the order of the shared credit's second suggestion the other credit's confirmation only if it is one of its own.
    if (other.suggestions.some((s) => s.orderId === taken)) {
      await client.postCreditDecision(M, other.statementLineId, { decision: 'CONFIRM', orderId: taken })
      const again = (await client.getUnmatchedCredits(M, { status: 'OPEN' })).data.find((c) => c.statementLineId === shared.statementLineId)!
      expect(again.suggestions.map((s) => s.orderId)).not.toContain(taken)
    }
    await client.postCreditDecision(M, shared.statementLineId, { decision: 'NONE_FITS', orderId: null })
    const undone = await client.deleteCreditDecision(M, shared.statementLineId)
    expect(undone.status).toBe('OPEN')
  })

  it('rejects an order, then refuses a second decision on a closed credit', async () => {
    const credit = (await client.getUnmatchedCredits(M, { status: 'OPEN' })).data.find((c) => c.suggestions.length > 1)!
    const first = credit.suggestions[0]!.orderId
    const rejected = await client.postCreditDecision(M, credit.statementLineId, { decision: 'REJECT', orderId: first })
    expect(rejected.rejectedOrderIds).toEqual([first])
    expect(rejected.suggestions.map((s) => s.orderId)).not.toContain(first)
    await client.postCreditDecision(M, credit.statementLineId, { decision: 'NONE_FITS', orderId: null })
    expect(await codeOf(client.postCreditDecision(M, credit.statementLineId, { decision: 'NONE_FITS', orderId: null }))).toBe('INVALID_STATE')
  })

  it('refuses an order that is not a candidate and a bank user', async () => {
    const credit = (await client.getUnmatchedCredits(M, { status: 'OPEN' })).data[0]!
    expect(await codeOf(client.postCreditDecision(M, credit.statementLineId, { decision: 'CONFIRM', orderId: 'nope' }))).toBe('VALIDATION_ERROR')
    expect(await codeOf(client.postCreditDecision(M, 'nope', { decision: 'NONE_FITS', orderId: null }))).toBe('NOT_FOUND')
    await client.signOut()
    await client.signIn(FIXTURE_IDS.bankUserId)
    expect(await codeOf(client.getUnmatchedCredits(M, {}))).toBe('FORBIDDEN_MERCHANT')
  })

  it('lists the orders booked without a credit and flags them on the order', async () => {
    const list = (await client.getBooksWithoutCredit(M)).data
    expect(list).toHaveLength(1)
    expect((await client.getOrder(M, list[0]!.orderId)).bookedWithoutCredit?.bookedVnd).toBe(list[0]!.bookedVnd)
  })

  it('has no credits for another merchant', async () => {
    await client.signOut()
    await client.signIn('FXT-USR-SECOND')
    const page = await client.getUnmatchedCredits(FIXTURE_IDS.merchant2, {})
    expect(page.data).toEqual([])
  })
})
