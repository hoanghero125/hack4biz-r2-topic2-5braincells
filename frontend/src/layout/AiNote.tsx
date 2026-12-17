import type { ReactNode } from 'react'
import type { Meta } from '../api/types'
import { useT } from '../i18n'

function Pill({ warn = false, children }: { warn?: boolean; children: ReactNode }) {
  return (
    <span
      role="status"
      className={`inline-flex min-h-7 items-center rounded-full border px-3 py-1 text-xs leading-4 ${
        warn ? 'border-transparent bg-owed-bg font-semibold text-owed-text' : 'border-rule bg-sheet font-medium text-muted'
      }`}
    >
      {children}
    </span>
  )
}

/**
 * What the assistant may do and where the data comes from, as status pills (GET /api/meta).
 * The principle is always shown; the other two only when the meta says so.
 */
export function AiNote({ meta }: { meta: Meta | null }) {
  const { t } = useT()
  const n = t.shell.aiNote
  return (
    <div className="flex flex-wrap items-center justify-end gap-2">
      <Pill>{n.principle}</Pill>
      {meta && !meta.aiAvailable && <Pill warn>{n.off}</Pill>}
      {meta?.dataSource === 'SAMPLE' && <Pill warn>{n.sample}</Pill>}
    </div>
  )
}
