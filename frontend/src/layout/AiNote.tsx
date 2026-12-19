import type { ReactNode } from 'react'
import type { Meta } from '../api/types'
import { useT } from '../i18n'

function Line({ warn = false, children }: { warn?: boolean; children: ReactNode }) {
  return (
    <p role="status" className={`m-0 flex items-start gap-1.5 text-xs leading-4 ${warn ? 'font-medium text-owed-text' : 'text-muted'}`}>
      <span aria-hidden="true" className={`mt-[0.3125rem] size-1.5 flex-none rounded-full ${warn ? 'bg-amber' : 'bg-accent'}`} />
      <span className="min-w-0">{children}</span>
    </p>
  )
}

/**
 * What the assistant may do and where the data comes from (GET /api/meta), as quiet status lines: in the side bar
 * above the account on a business's pages, at the right of the title where there is no side bar. The principle is
 * always there; the other two only when the meta says so.
 */
export function AiNote({ meta, stacked = false }: { meta: Meta | null; stacked?: boolean }) {
  const { t } = useT()
  const n = t.shell.aiNote
  return (
    <div className={stacked ? 'flex flex-col gap-1.5 px-2 pb-3' : 'flex flex-wrap items-center justify-end gap-x-4 gap-y-1'}>
      {meta?.dataSource === 'SAMPLE' && <Line warn>{n.sample}</Line>}
      {meta && !meta.aiAvailable && <Line warn>{n.off}</Line>}
      <Line>{n.principle}</Line>
    </div>
  )
}
