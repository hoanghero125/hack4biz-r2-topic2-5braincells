import type { Meta } from '../api/types'
import { useT } from '../i18n'

/** A compact status chip: the first phrase shows, the rest is read out and shown on hover. */
function Chip({ text }: { text: string }) {
  const [head, ...rest] = text.split(' · ')
  const tail = rest.join(' · ')
  return (
    <span
      role="status"
      title={text}
      className="inline-flex h-6 cursor-help items-center whitespace-nowrap rounded-full bg-owed-bg px-2.5 text-xs font-semibold leading-4 text-owed-text"
    >
      <span aria-hidden="true" className="mr-1.5 size-1.5 flex-none rounded-full bg-amber" />
      <span className="cap-centre">{head}</span>
      {tail && <span className="sr-only"> · {tail}</span>}
    </span>
  )
}

/**
 * Where the data comes from and whether the assistant is on (GET /api/meta), as small chips: in the side bar above
 * the account on a business's pages, at the right of the title where there is no side bar. Nothing shows when the
 * data is the engine's and the assistant is on.
 */
export function AiNote({ meta, stacked = false }: { meta: Meta | null; stacked?: boolean }) {
  const { t } = useT()
  const n = t.shell.aiNote
  const sample = meta?.dataSource === 'SAMPLE'
  const off = meta !== null && !meta.aiAvailable
  if (!sample && !off) return null
  return (
    <div className={`flex flex-wrap items-center gap-1.5 ${stacked ? 'px-2 pb-3' : 'justify-end'}`}>
      {sample && <Chip text={n.sample} />}
      {off && <Chip text={n.off} />}
    </div>
  )
}
