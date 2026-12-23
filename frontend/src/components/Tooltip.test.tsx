// A row action drawn as an icon keeps its words: as its accessible name, and in a tooltip on hover and on keyboard focus.
import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { IconButton } from './Button'
import { FlagIcon } from './Icons'

const tip = () => document.querySelector('[data-tooltip]')

describe('an icon button', () => {
  it('is named by its words, or by the longer name it is given', () => {
    render(
      <>
        <IconButton label="Khiếu nại" icon={<FlagIcon />} />
        <IconButton label="Khiếu nại" aria-label="Khiếu nại cho đơn A-1" icon={<FlagIcon />} />
      </>,
    )
    expect(screen.getByRole('button', { name: 'Khiếu nại' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Khiếu nại cho đơn A-1' })).toBeInTheDocument()
  })

  it('shows its words in a tooltip while the pointer rests on it, and hides them when it leaves', async () => {
    const user = userEvent.setup()
    render(<IconButton label="Hoàn tiền" icon={<FlagIcon />} />)
    expect(tip()).toBeNull()
    await user.hover(screen.getByRole('button'))
    expect(tip()).toHaveTextContent('Hoàn tiền')
    await user.unhover(screen.getByRole('button'))
    await act(() => new Promise((resolve) => setTimeout(resolve, 150)))
    expect(tip()).toBeNull()
  })

  it('shows the tooltip when the keyboard brings focus to it, and Escape hides it', async () => {
    const user = userEvent.setup()
    render(<IconButton label="Gửi chứng từ" icon={<FlagIcon />} />)
    await user.tab()
    expect(screen.getByRole('button')).toHaveFocus()
    expect(tip()).toHaveTextContent('Gửi chứng từ')
    await user.keyboard('{Escape}')
    expect(tip()).toBeNull()
  })

  it('keeps the tooltip out of the accessibility tree, since it repeats the name', async () => {
    const user = userEvent.setup()
    render(<IconButton label="Theo dõi" icon={<FlagIcon />} />)
    await user.tab()
    expect(tip()).toHaveAttribute('aria-hidden', 'true')
  })
})
