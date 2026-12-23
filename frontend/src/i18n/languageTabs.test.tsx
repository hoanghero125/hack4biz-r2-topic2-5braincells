// A language chosen in another tab reaches this one, as the colour mode and the text size do.
import { act, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it } from 'vitest'
import { LanguageProvider, useT } from '.'

function Probe() {
  const { lang } = useT()
  return <p data-testid="lang">{lang}</p>
}

beforeEach(() => localStorage.clear())

describe('the language follows another tab', () => {
  it('changes when revia.language changes in storage, and the page language with it', () => {
    render(
      <LanguageProvider>
        <Probe />
      </LanguageProvider>,
    )
    expect(screen.getByTestId('lang')).toHaveTextContent('vi')
    act(() => {
      localStorage.setItem('revia.language', 'en')
      window.dispatchEvent(new StorageEvent('storage', { key: 'revia.language', newValue: 'en' }))
    })
    expect(screen.getByTestId('lang')).toHaveTextContent('en')
    expect(document.documentElement.lang).toBe('en')
  })

  it('ignores another key and a value that is not a language', () => {
    render(
      <LanguageProvider initialLanguage="en">
        <Probe />
      </LanguageProvider>,
    )
    act(() => {
      localStorage.setItem('revia.language', 'xx')
      window.dispatchEvent(new StorageEvent('storage', { key: 'revia.language', newValue: 'xx' }))
      window.dispatchEvent(new StorageEvent('storage', { key: 'other', newValue: 'vi' }))
    })
    expect(screen.getByTestId('lang')).toHaveTextContent('en')
  })
})
