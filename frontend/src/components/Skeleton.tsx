/** One grey bar that stands where text or a figure will be; it pulses unless the reader asked for less motion. */
export function Bar({ className = '' }: { className?: string }) {
  return <span aria-hidden="true" className={`skeleton-bar block rounded-control bg-rule ${className}`} />
}

/** The shape of a table: a header band and `rows` rows of `columns` cells, the first one wider. */
export function TableShape({ columns = 5, rows = 4 }: { columns?: number; rows?: number }) {
  return (
    <div data-skeleton="table" aria-hidden="true" className="skeleton-delay flex flex-col">
      <div className="flex h-9 items-center gap-6 rounded-control bg-band px-3">
        {Array.from({ length: columns }, (_, c) => (
          <Bar key={c} className={`h-2.5 ${c === 0 ? 'w-24' : 'w-16'} ${c === 2 ? 'flex-1' : ''}`} />
        ))}
      </div>
      {Array.from({ length: rows }, (_, r) => (
        <div key={r} className="flex h-10 items-center gap-6 border-b border-rule px-3">
          {Array.from({ length: columns }, (_, c) => (
            <Bar key={c} className={`h-3 ${c === 0 ? 'w-24' : 'w-16'} ${c === 2 ? 'flex-1' : ''}`} />
          ))}
        </div>
      ))}
    </div>
  )
}

/** A few lines of text, the last one shorter. */
export function LinesShape({ lines = 3 }: { lines?: number }) {
  return (
    <div data-skeleton="lines" aria-hidden="true" className="skeleton-delay flex flex-col gap-2.5 py-1">
      {Array.from({ length: lines }, (_, i) => (
        <Bar key={i} className={`h-3 ${i === lines - 1 ? 'w-2/5' : 'w-full'}`} />
      ))}
    </div>
  )
}

/** A row of day tiles over a short list. */
export function TilesShape({ tiles = 4, rows = 3 }: { tiles?: number; rows?: number }) {
  return (
    <div data-skeleton="tiles" aria-hidden="true" className="skeleton-delay flex flex-col gap-3">
      <div className="flex gap-2">
        {Array.from({ length: tiles }, (_, i) => (
          <Bar key={i} className="h-[4.5rem] flex-1" />
        ))}
      </div>
      {Array.from({ length: rows }, (_, i) => (
        <Bar key={i} className="h-3 w-full" />
      ))}
    </div>
  )
}

/** A ring with a legend of three entries. */
export function DonutShape() {
  return (
    <div data-skeleton="donut" aria-hidden="true" className="skeleton-delay flex items-center gap-[1.125rem]">
      <span className="skeleton-bar block size-28 shrink-0 rounded-full border-[14px] border-rule" />
      <div className="flex flex-1 flex-col gap-3">
        {[0, 1, 2].map((i) => (
          <div key={i} className="flex flex-col gap-1.5">
            <Bar className="h-3 w-24" />
            <Bar className="h-2.5 w-36" />
          </div>
        ))}
      </div>
    </div>
  )
}

/** The case file: its tabs and body on the left, the decision card on the right. */
export function CaseShape() {
  return (
    <div data-skeleton="case" aria-hidden="true" className="skeleton-delay grid items-start gap-4 @min-[70rem]:grid-cols-[minmax(0,1fr)_18rem] @min-[80rem]:grid-cols-[minmax(0,1fr)_21rem]">
      <div className="order-2 flex flex-col gap-5 rounded-card border border-rule bg-sheet px-[1.125rem] py-4 @min-[70rem]:order-1">
        <div className="flex gap-5 border-b border-rule pb-3">
          {[0, 1, 2, 3, 4].map((i) => (
            <Bar key={i} className="h-3 w-16" />
          ))}
        </div>
        <Bar className="h-4 w-3/4" />
        <TableShape columns={2} rows={3} />
        <TableShape columns={2} rows={4} />
      </div>
      <div className="order-1 flex flex-col gap-3 rounded-card border border-rule bg-sheet px-[1.125rem] py-3.5 @min-[70rem]:order-2">
        <Bar className="h-3.5 w-20" />
        <Bar className="h-4 w-4/5" />
        <Bar className="h-8 w-40" />
        <Bar className="h-3 w-full" />
        <div className="flex gap-2">
          <Bar className="h-10 flex-1" />
          <Bar className="h-10 flex-[2]" />
        </div>
      </div>
    </div>
  )
}

/** The sign-in list: a search box, then one sheet with a line per business, its name and a button per account. */
export function AccountsShape({ groups = 8, rows = 2 }: { groups?: number; rows?: number }) {
  return (
    <div data-skeleton="accounts" aria-hidden="true" className="skeleton-delay">
      <Bar className="mb-1.5 h-3 w-28" />
      <Bar className="mb-5 h-10 w-full" />
      <div className="divide-y divide-rule overflow-hidden rounded-card border border-rule bg-sheet">
        <div className="hidden h-8 items-center bg-band px-4 sm:flex">
          <Bar className="h-2.5 w-20" />
        </div>
        {Array.from({ length: groups }, (_, g) => (
          <div key={g} className="flex flex-col gap-2 px-4 py-2.5 sm:flex-row sm:items-center sm:gap-4">
            <Bar className="h-3 w-24 sm:w-28 sm:flex-none" />
            <div className="flex flex-1 gap-2">
              {Array.from({ length: rows }, (_, r) => (
                <Bar key={r} className={`h-9 rounded-full ${r % 2 === 0 ? 'w-40' : 'w-48'}`} />
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

/** The body of the order detail panel: blocks of label and value rows (the panel's own header stays real). */
export function DetailShape() {
  return (
    <div data-skeleton="detail" aria-hidden="true" className="skeleton-delay flex flex-col px-4 pb-3">
      {[2, 4, 3].map((rows, b) => (
        <div key={b} className="mt-4 first:mt-0">
          <Bar className="mb-2 h-3 w-24" />
          {b === 0 && <Bar className="mb-2 h-5 w-28 rounded-full" />}
          {Array.from({ length: rows }, (_, r) => (
            <div key={r} className="flex h-7 items-center justify-between gap-4">
              <Bar className="h-3 w-32" />
              <Bar className="h-3 w-20" />
            </div>
          ))}
        </div>
      ))}
    </div>
  )
}

/** Verdict cards: a title and a badge, a few lines of reasons, and a small table of providers. */
export function VerdictsShape({ cards = 2 }: { cards?: number }) {
  return (
    <div data-skeleton="verdicts" aria-hidden="true" className="skeleton-delay flex flex-col gap-4">
      {Array.from({ length: cards }, (_, i) => (
        <div key={i} className="flex min-w-0 flex-col gap-3 rounded-card border border-rule bg-sheet px-[1.125rem] py-3.5">
          <div className="flex items-center justify-between gap-3">
            <Bar className="h-4 w-48" />
            <Bar className="h-5 w-20 rounded-full" />
          </div>
          <Bar className="h-3 w-full" />
          <Bar className="h-3 w-3/5" />
          <TableShape columns={4} rows={2} />
        </div>
      ))}
    </div>
  )
}

/** The sharing list: an intro line, then one entry per purpose with its name, status badge, a line and a button. */
export function ConsentsShape({ items = 2 }: { items?: number }) {
  return (
    <div data-skeleton="consents" aria-hidden="true" className="skeleton-delay flex flex-col gap-3">
      <Bar className="h-3 w-3/4" />
      <div>
        {Array.from({ length: items }, (_, i) => (
          <div key={i} className="flex flex-col gap-1.5 border-b border-rule py-3 first:pt-1 last:border-b-0">
            <div className="flex items-center justify-between gap-3">
              <Bar className="h-3.5 w-40" />
              <Bar className="h-5 w-24 rounded-full" />
            </div>
            <Bar className="h-3 w-4/5 max-w-[60ch]" />
            <div className="flex justify-end">
              <Bar className="h-9 w-28" />
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

/** A screen still being opened: a row of summary cards over a table. */
export function PageShape() {
  return (
    <div data-skeleton="page" aria-hidden="true" className="skeleton-delay flex flex-col gap-4">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="flex flex-col gap-2 rounded-card border border-rule bg-sheet px-4 py-3.5">
            <Bar className="h-3 w-24" />
            <Bar className="h-7 w-32" />
            <Bar className="h-3 w-3/4" />
          </div>
        ))}
      </div>
      <div className="rounded-card border border-rule bg-sheet px-4 py-3">
        <TableShape columns={5} rows={5} />
      </div>
    </div>
  )
}
