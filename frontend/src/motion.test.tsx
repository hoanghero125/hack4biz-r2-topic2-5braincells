import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Reveal, swap, swapWindow } from './motion'

type Started = { update: () => void; types?: string[] }

/** Gives `el` a scoped transition that records what it was asked and runs the update when `finish` is called. */
function scopedTransitions(el: HTMLElement) {
  const started: Started[] = []
  Object.assign(el, {
    startViewTransition: (options: Started) => {
      started.push(options)
      return { ready: Promise.resolve(), finished: Promise.resolve() }
    },
  })
  return { started, finish: () => started.forEach((s) => s.update()) }
}

function setReducedMotion(reduce: boolean) {
  window.matchMedia = ((query: string) => ({ matches: reduce && query.includes('reduce'), media: query, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia
}

afterEach(() => {
  document.body.innerHTML = ''
  setReducedMotion(false)
})

describe('swap', () => {
  it('makes the change at once where the browser cannot scope a transition to an element', () => {
    const el = document.body.appendChild(document.createElement('div'))
    const update = vi.fn()
    swap(el, update)
    expect(update).toHaveBeenCalledTimes(1)
  })

  it('runs the change inside a transition of the block, with the kind as its type', () => {
    setReducedMotion(false)
    const el = document.body.appendChild(document.createElement('div'))
    const { started, finish } = scopedTransitions(el)
    const update = vi.fn()
    swap(el, update, 'rise')
    expect(started).toHaveLength(1)
    expect(started[0]!.types).toEqual(['rise'])
    expect(update, 'the change waits until the block has been captured').not.toHaveBeenCalled()
    finish()
    expect(update).toHaveBeenCalledTimes(1)
  })

  it('changes asked for before the block is captured join one transition, in order', () => {
    const el = document.body.appendChild(document.createElement('div'))
    const { started, finish } = scopedTransitions(el)
    const order: string[] = []
    swap(el, () => order.push('first'))
    swap(el, () => order.push('second'))
    expect(started).toHaveLength(1)
    finish()
    expect(order).toEqual(['first', 'second'])
  })

  it('starts nothing when the reader asked for less motion', () => {
    setReducedMotion(true)
    const el = document.body.appendChild(document.createElement('div'))
    const { started } = scopedTransitions(el)
    const update = vi.fn()
    swap(el, update)
    expect(started).toHaveLength(0)
    expect(update).toHaveBeenCalledTimes(1)
  })

  it('starts nothing while a sheet over the screen sits in the block', () => {
    const el = document.body.appendChild(document.createElement('div'))
    el.innerHTML = '<aside role="dialog" aria-modal="true"></aside>'
    const { started } = scopedTransitions(el)
    const update = vi.fn()
    swap(el, update)
    expect(started).toHaveLength(0)
    expect(update).toHaveBeenCalledTimes(1)
  })

  it('starts nothing for a block that has left the page', () => {
    const el = document.createElement('div')
    const { started } = scopedTransitions(el)
    const update = vi.fn()
    swap(el, update)
    expect(started).toHaveLength(0)
    expect(update).toHaveBeenCalledTimes(1)
  })
})

describe('swapWindow', () => {
  it('runs the change in a document transition of type "window", or at once under reduced motion', () => {
    const started: Started[] = []
    const original = document.startViewTransition
    document.startViewTransition = ((options: Started) => {
      started.push(options)
      options.update()
      return { ready: Promise.resolve(), finished: Promise.resolve(), updateCallbackDone: Promise.resolve(), skipTransition() {} }
    }) as unknown as typeof document.startViewTransition
    try {
      const update = vi.fn()
      swapWindow(update)
      expect(started.map((s) => s.types)).toEqual([['window']])
      expect(update).toHaveBeenCalledTimes(1)
      setReducedMotion(true)
      swapWindow(update)
      expect(started).toHaveLength(1)
      expect(update).toHaveBeenCalledTimes(2)
    } finally {
      document.startViewTransition = original
    }
  })
})

describe('Reveal', () => {
  function Disclosure() {
    const [open, setOpen] = useState(false)
    return (
      <>
        <button type="button" aria-expanded={open} aria-controls="more" onClick={() => setOpen((v) => !v)}>
          More
        </button>
        <Reveal id="more" open={open}>
          <p>Inside</p>
        </Reveal>
      </>
    )
  }

  it('is hidden and empty while shut, shows its content when open, and drops it once shut again', async () => {
    const user = userEvent.setup()
    render(<Disclosure />)
    const block = document.getElementById('more')!
    expect(block).toHaveAttribute('hidden')
    expect(screen.queryByText('Inside')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'More' }))
    expect(block).not.toHaveAttribute('hidden')
    expect(screen.getByText('Inside')).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'More' }))
    expect(block).toHaveAttribute('hidden')
    // With no closing animation to wait for (no CSS here), the content goes at once.
    await act(async () => undefined)
    expect(screen.queryByText('Inside')).toBeNull()
  })

  it('keeps its content drawn until its closing animation has finished', async () => {
    let finish: () => void = () => undefined
    const finished = new Promise<void>((resolve) => (finish = resolve))
    const user = userEvent.setup()
    render(<Disclosure />)
    const block = document.getElementById('more')!
    await user.click(screen.getByRole('button', { name: 'More' }))
    Object.assign(block, { getAnimations: () => [{ finished }] })
    await user.click(screen.getByRole('button', { name: 'More' }))
    expect(block).toHaveAttribute('hidden')
    expect(screen.getByText('Inside'), 'still drawn while the block closes').toBeInTheDocument()
    await act(async () => {
      finish()
      await finished
    })
    expect(screen.queryByText('Inside')).toBeNull()
  })
})
