import type { ReactNode } from 'react'

/** A part of a card that stays closed until the reader opens it; its summary says how much is inside. */
export function Fold({ title, count, children }: { title: string; count: string | number; children: ReactNode }) {
  return (
    <details className="mt-3 border-t border-rule pt-2">
      <summary className="cursor-pointer rounded-control py-1 text-[0.8125rem] font-semibold">
        {title}
        <span className="font-normal text-muted">
          {' · '}
          {count}
        </span>
      </summary>
      <div className="mt-2">{children}</div>
    </details>
  )
}
