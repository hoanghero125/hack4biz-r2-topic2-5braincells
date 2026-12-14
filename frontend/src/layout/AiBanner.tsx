import type { Meta } from '../api/types'
import { formatDate } from '../format'
import { useT } from '../i18n'

/** What the AI assistant can do right now, from GET /api/meta. Shown on every screen. */
export function AiBanner({ meta }: { meta: Meta | null }) {
  const { t } = useT()
  if (!meta) return null
  const available = meta.aiAvailable
  return (
    <div
      role="status"
      className={`flex flex-wrap items-center gap-x-4 gap-y-0.5 border-b px-4 py-1.5 text-[13px] ${
        available ? 'border-rule bg-accent-soft text-wait-text' : 'border-rule bg-[#f6efd9] text-assume-text'
      }`}
    >
      <span>{available ? t.shell.aiBanner.available : t.shell.aiBanner.unavailable}</span>
      <span>
        {t.shell.aiBanner.dataCutoff} <span className="tnum font-semibold">{formatDate(meta.cutoffDate)}</span>
      </span>
      {meta.dataSource === 'SAMPLE' && <span className="font-semibold">{t.shell.aiBanner.sample}</span>}
    </div>
  )
}
