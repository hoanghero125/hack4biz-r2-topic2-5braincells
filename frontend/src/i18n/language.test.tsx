// The language the reader chose is kept: a reload or a link opened later starts in it.
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it } from 'vitest'
import { AppRoot } from '../App'
import { createApiClient } from '../api/client'
import { createFixtureFetch } from '../api/fixtures/fetch'
import { LanguageSwitch } from '../layout/LanguageSwitch'
import { LanguageProvider, useT, dictionaries } from '.'

const KEY = 'revia.language'

function Probe() {
  const { lang } = useT()
  return <p data-testid="lang">{lang}</p>
}

beforeEach(() => localStorage.clear())

describe('the chosen language is stored', () => {
  it('starts in Vietnamese when nothing is stored', () => {
    render(
      <LanguageProvider>
        <Probe />
      </LanguageProvider>,
    )
    expect(screen.getByTestId('lang')).toHaveTextContent('vi')
  })

  it('writes the choice when the reader switches, and the next start reads it', async () => {
    const user = userEvent.setup()
    const first = render(
      <LanguageProvider>
        <LanguageSwitch />
        <Probe />
      </LanguageProvider>,
    )
    await user.click(screen.getByRole('button', { name: dictionaries.vi.common.language.switchToEn }))
    expect(screen.getByTestId('lang')).toHaveTextContent('en')
    expect(localStorage.getItem(KEY)).toBe('en')
    first.unmount()
    render(
      <LanguageProvider>
        <Probe />
      </LanguageProvider>,
    )
    expect(screen.getByTestId('lang')).toHaveTextContent('en')
    expect(document.documentElement.lang).toBe('en')
  })

  it('ignores a stored value that is not a language', () => {
    localStorage.setItem(KEY, 'fr')
    render(
      <LanguageProvider>
        <Probe />
      </LanguageProvider>,
    )
    expect(screen.getByTestId('lang')).toHaveTextContent('vi')
  })

  it('an explicit starting language wins over the stored one', () => {
    localStorage.setItem(KEY, 'en')
    render(
      <LanguageProvider initialLanguage="vi">
        <Probe />
      </LanguageProvider>,
    )
    expect(screen.getByTestId('lang')).toHaveTextContent('vi')
  })

  it('a direct link to a screen opens in the stored language', async () => {
    localStorage.setItem(KEY, 'en')
    const client = createApiClient(createFixtureFetch())
    await client.signIn('FXT-USR-ACCT')
    render(
      <LanguageProvider>
        <MemoryRouter initialEntries={['/merchants/FXT-MER-001/orders']}>
          <AppRoot client={client} />
        </MemoryRouter>
      </LanguageProvider>,
    )
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(dictionaries.en.orders.title), { timeout: 10_000 })
  })
})
