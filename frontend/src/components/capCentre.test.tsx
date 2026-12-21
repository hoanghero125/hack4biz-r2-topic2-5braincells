// Words centred in a shape of fixed height are trimmed to their capitals and baseline (`cap-centre` in index.css), so
// a label, a count or a step number sits in the middle of its pill, ring or button at every text size.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Badge } from './Badge'
import { Button, capCentred } from './Button'
import { GearIcon } from './Icons'

const css = readFileSync(resolve(__dirname, '../index.css'), 'utf8')

describe('centring words by their letters', () => {
  it('trims the box to the capital height and the baseline, for a lone label and for a pill', () => {
    expect(css).toMatch(/\.cap-centre\s*\{\s*text-box:\s*trim-both cap alphabetic;/)
    expect(css).toMatch(/\.pill-words\s*\{[^}]*text-box:\s*trim-both cap alphabetic;[^}]*padding-block:\s*calc\(\(1\.5rem - 2px - 1cap\) \/ 2\);/)
  })

  it('puts the words of a button in one trimmed box and leaves an icon beside them as it is', () => {
    render(
      <Button>
        <GearIcon />
        Trang {2}
      </Button>,
    )
    const button = screen.getByRole('button', { name: 'Trang 2' })
    const words = button.querySelectorAll('.cap-centre')
    expect(words).toHaveLength(1)
    expect(words[0]).toHaveTextContent(/^Trang 2$/)
    expect(button.querySelector('svg')?.closest('.cap-centre')).toBeNull()
  })

  it('leaves a child that is not text untouched', () => {
    render(<>{capCentred(<span data-testid="own">Đã khớp</span>)}</>)
    expect(screen.getByTestId('own').closest('.cap-centre')).toBeNull()
  })

  it('keeps a status badge one element with its words, trimmed as a pill', () => {
    render(
      <Badge tone="action" dot>
        Chờ duyệt
      </Badge>,
    )
    const chip = screen.getByText('Chờ duyệt')
    expect(chip).toHaveAttribute('data-tone', 'action')
    expect(chip).toHaveClass('pill-words')
    expect(chip.querySelector('.pill-dot')).not.toBeNull()
  })
})
