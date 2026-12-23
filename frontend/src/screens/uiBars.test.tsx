// The green bar marks a page-level section; a card title or a block inside a card does not carry it.
import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { SectionCard, SummaryCard } from '../components/Card'
import { SectionTitle } from './case/SectionTitle'

const hasBar = (el: HTMLElement) => /before:/.test(el.className)

describe('the green bar on titles', () => {
  it('marks the title of a page-level section', () => {
    render(<SectionCard title="Section">x</SectionCard>)
    expect(hasBar(screen.getByRole('heading', { name: 'Section' }))).toBe(true)
  })

  it('does not mark the title of a figure card', () => {
    render(<SummaryCard title="Figure" value="1" />)
    expect(hasBar(screen.getByRole('heading', { name: 'Figure' }))).toBe(false)
  })

  it('does not mark a title inside the case file card', () => {
    render(<SectionTitle>Inside</SectionTitle>)
    expect(hasBar(screen.getByRole('heading', { name: 'Inside' }))).toBe(false)
  })
})
