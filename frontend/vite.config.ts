import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// `--mode fixtures` runs the app against local fixtures instead of the API.
export default defineConfig(({ mode }) => ({
  plugins: [react(), tailwindcss()],
  define:
    mode === 'fixtures'
      ? { 'import.meta.env.VITE_API_MODE': JSON.stringify('fixtures') }
      : {},
  server: {
    port: 5173,
    strictPort: true,
    proxy: { '/api': 'http://localhost:8000' },
  },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.{ts,tsx}'],
    setupFiles: ['./src/test-setup.ts'],
    // A test of about 1 s took 5 to 6 s with two full runs sharing the cores; the default 5 s cut those off.
    testTimeout: 30_000,
  },
}))
