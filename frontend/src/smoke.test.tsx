import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { AppRoot } from './App'
import { createApiClient } from './api/client'
import { createFixtureFetch } from './api/fixtures/fetch'
import { LanguageProvider, dictionaries } from './i18n'

describe('AppRoot', () => {
  it('renders with the fixture client and sends an unsigned visitor to the chooser', async () => {
    render(
      <LanguageProvider>
        <MemoryRouter>
          <AppRoot client={createApiClient(createFixtureFetch())} />
        </MemoryRouter>
      </LanguageProvider>,
    )
    expect(await screen.findByRole('heading', { name: dictionaries.vi.signIn.title })).toBeInTheDocument()
  })
})
