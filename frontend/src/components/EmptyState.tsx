import type { ReactNode } from 'react'

/** An empty or missing result: one clear sentence, and the next step beside it. */
export function EmptyState({ message, action, alert = false }: { message: string; action?: ReactNode; alert?: boolean }) {
  return (
    <div
      data-empty
      role={alert ? 'alert' : undefined}
      className="flex max-w-xl flex-col items-start gap-3 rounded-card border border-rule bg-sheet px-5 py-5"
    >
      <p className="m-0 text-sm font-medium text-text">{message}</p>
      {action}
    </div>
  )
}
