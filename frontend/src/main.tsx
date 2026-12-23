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
    const answer = createFixtureFetch()
    // The browser tests set how long an answer takes, to see the screens as they are on a slow line.
    const latency = Number(sessionStorage.getItem('apiLatencyMs') ?? 0)
    fetchImpl = latency > 0 ? async (input, init) => (await new Promise((r) => setTimeout(r, latency)), answer(input, init)) : answer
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
