import { act, render, screen } from '@testing-library/react'
import { useCallback, useState } from 'react'
import { describe, expect, it } from 'vitest'
import { ApiError } from '../../api/client'
import { DataCache, DataCacheContext } from '../../dataCache'
import { useLoad } from './useLoad'

/** Answers each page when the test says so. */
function controlled() {
  const pending = new Map<number, { resolve: (v: string) => void; reject: (e: unknown) => void }>()
  const read = (page: number) => new Promise<string>((resolve, reject) => pending.set(page, { resolve, reject }))
  const answer = async (page: number, value: string) => act(async () => pending.get(page)!.resolve(value))
  const fail = async (page: number) => act(async () => pending.get(page)!.reject(new ApiError(500, 'INTERNAL', 'down')))
  return { read, answer, fail }
}

function List({ read, keepPrevious }: { read: (page: number) => Promise<string>; keepPrevious: boolean }) {
  const [page, setPage] = useState(1)
  const load = useCallback(() => read(page), [read, page])
  const { state, stale } = useLoad(load, `list:${page}`, { keepPrevious })
  return (
    <>
      <button type="button" onClick={() => setPage((p) => p + 1)}>
        Next
      </button>
      <p data-testid="shown" aria-busy={stale}>
        {state.status === 'ready' ? state.data : state.status}
      </p>
    </>
  )
}

function renderList(read: (page: number) => Promise<string>, keepPrevious = true, cache = new DataCache('u')) {
  render(
    <DataCacheContext value={cache}>
      <List read={read} keepPrevious={keepPrevious} />
    </DataCacheContext>,
  )
  return cache
}

describe('useLoad with keepPrevious', () => {
  it('keeps the rows on show, marked stale, until the next ones are there', async () => {
    const api = controlled()
    renderList(api.read)
    await api.answer(1, 'rows of page 1')
    expect(screen.getByTestId('shown')).toHaveTextContent('rows of page 1')
    await act(async () => screen.getByRole('button', { name: 'Next' }).click())
    expect(screen.getByTestId('shown'), 'no placeholder in between').toHaveTextContent('rows of page 1')
    expect(screen.getByTestId('shown')).toHaveAttribute('aria-busy', 'true')
    await api.answer(2, 'rows of page 2')
    expect(screen.getByTestId('shown')).toHaveTextContent('rows of page 2')
    expect(screen.getByTestId('shown')).toHaveAttribute('aria-busy', 'false')
  })

  it('without it, the next read starts from the loading state', async () => {
    const api = controlled()
    renderList(api.read, false)
    await api.answer(1, 'rows of page 1')
    await act(async () => screen.getByRole('button', { name: 'Next' }).click())
    expect(screen.getByTestId('shown')).toHaveTextContent('loading')
  })

  it('drops the kept rows when the next read fails', async () => {
    const api = controlled()
    renderList(api.read)
    await api.answer(1, 'rows of page 1')
    await act(async () => screen.getByRole('button', { name: 'Next' }).click())
    await api.fail(2)
    expect(screen.getByTestId('shown')).toHaveTextContent('error')
  })

  it('never shows kept rows from before a clear of the cache (a write, another person)', async () => {
    const api = controlled()
    const cache = renderList(api.read)
    await api.answer(1, 'rows of page 1')
    act(() => cache.clear())
    await act(async () => screen.getByRole('button', { name: 'Next' }).click())
    expect(screen.getByTestId('shown')).toHaveTextContent('loading')
  })
})
