import { useLayoutEffect, useState } from 'react'

/** True while the element is narrower than `limit` px; false before it is measured, so a first paint shows the table. */
export function useNarrowerThan(ref: { current: HTMLElement | null }, limit: number): boolean {
  const [narrow, setNarrow] = useState(false)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const measure = () => setNarrow(el.clientWidth > 0 && el.clientWidth < limit)
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    return () => observer.disconnect()
  }, [ref, limit])
  return narrow
}
