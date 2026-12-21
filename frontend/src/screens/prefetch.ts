import type { ApiClient } from '../api/client'
import { FRESH_MS, type DataCache } from '../dataCache'
import { loadOverview, overviewKey } from './overview/OverviewScreen'
import { periodKey } from './period/PeriodRevenueScreen'
import { loadPage, workKey } from './work/WorkScreen'

/**
 * Reads the first data of the screen a side bar entry leads to, into the cache, so that opening it finds it there.
 * Only first pages, and only for screens whose first read is short: Overview, To do, Channel analysis and Period revenue. On the way
 * and Proposals walk many pages, and Orders keeps its own state, so they are left to their own visit.
 * Nothing is shown and a failure is ignored: the screen asks again when it opens. A page read a moment ago is not read again,
 * and an answer that comes after the cache was cleared (a write, a new language, another person) is dropped.
 */
export function warm(client: ApiClient, cache: DataCache, merchantId: string, screen: string): void {
  const job: { key: string; load: () => Promise<unknown> } | null =
    screen === 'overview'
      ? { key: overviewKey(merchantId), load: () => loadOverview(client, merchantId) }
      : screen === 'work'
        ? { key: workKey(merchantId, null, 1), load: () => loadPage(client, merchantId, null, 1) }
        : screen === 'channels'
          ? { key: `measures:${merchantId}:CHANNEL`, load: () => client.getMeasures(merchantId, 'CHANNEL') }
          : screen === 'period-revenue'
            ? { key: periodKey(merchantId), load: () => client.getPeriodRevenue(merchantId) }
            : null
  if (!job || cache.inflight.has(job.key) || (cache.age(job.key) ?? Infinity) < FRESH_MS) return
  const generation = cache.generation
  cache.inflight.add(job.key)
  job
    .load()
    .then((data) => cache.set(job.key, data, generation))
    .catch(() => undefined)
    .finally(() => {
      if (cache.generation === generation) cache.inflight.delete(job.key)
    })
}
