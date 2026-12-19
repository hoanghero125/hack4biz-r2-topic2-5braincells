import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { AppRoot } from './App'
import { startAppearance } from './appearance'
import { createApiClient } from './api/client'
import { LanguageProvider } from './i18n'
import './index.css'

async function start() {
  startAppearance()
  let fetchImpl: typeof fetch | undefined
  if (import.meta.env.VITE_API_MODE === 'fixtures') {
    const { createFixtureFetch } = await import('./api/fixtures/fetch')
    fetchImpl = createFixtureFetch()
  }
  const client = createApiClient(fetchImpl)

  createRoot(document.getElementById('root') as HTMLElement).render(
    <StrictMode>
      <LanguageProvider>
        {/* A screen leaves the page as soon as the address changes, not a moment after. */}
        <BrowserRouter useTransitions={false}>
          <AppRoot client={client} />
        </BrowserRouter>
      </LanguageProvider>
    </StrictMode>,
  )
}

void start()
