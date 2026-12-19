import type { ApiClient } from '../api/client'
import type { DataCache } from '../dataCache'
import { loadOverview, overviewKey } from './overview/OverviewScreen'
import { loadProposals, proposalsKey } from './proposals/ProposalsScreen'
import { loadWatching, watchingKey } from './watching/WatchingScreen'
import { loadPage, workKey } from './work/WorkScreen'

const reading = new Set<string>()

/**
 * Reads the first data of the screen a side bar entry leads to, into the cache, so that opening it finds it there.
 * Nothing is shown and a failure is ignored: the screen asks again when it opens. Orders keeps its own state and has no entry.
 */
export function warm(client: ApiClient, cache: DataCache, merchantId: string, screen: string): void {
  const job: { key: string; load: () => Promise<unknown> } | null =
    screen === 'overview'
      ? { key: overviewKey(merchantId), load: () => loadOverview(client, merchantId) }
      : screen === 'work'
        ? { key: workKey(merchantId, null, 1), load: () => loadPage(client, merchantId, null, 1) }
        : screen === 'watching'
          ? { key: watchingKey(merchantId), load: () => loadWatching(client, merchantId) }
          : screen === 'proposals'
            ? { key: proposalsKey(merchantId, false, null), load: () => loadProposals(client, merchantId, false, null) }
            : screen === 'channels'
              ? { key: `measures:${merchantId}:CHANNEL`, load: () => client.getMeasures(merchantId, 'CHANNEL') }
              : null
  if (!job || reading.has(job.key)) return
  reading.add(job.key)
  job
    .load()
    .then((data) => cache.set(job.key, data))
    .catch(() => undefined)
    .finally(() => reading.delete(job.key))
}
