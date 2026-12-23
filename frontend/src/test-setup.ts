import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { afterEach } from 'vitest'

// A first render under load can pass the default 1 s of a findBy or waitFor (FIRST_RENDER_MS in acceptance/harness.tsx).
configure({ asyncUtilTimeout: 10_000 })

afterEach(() => cleanup())
