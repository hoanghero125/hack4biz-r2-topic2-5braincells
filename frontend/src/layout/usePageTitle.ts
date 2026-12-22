import { useEffect } from 'react'

const PRODUCT = 'REVIA'

/** The browser tab names the page, so several open pages can be told apart. */
export function usePageTitle(page: string | null | undefined) {
  useEffect(() => {
    document.title = page ? `${page} · ${PRODUCT}` : PRODUCT
  }, [page])
}
