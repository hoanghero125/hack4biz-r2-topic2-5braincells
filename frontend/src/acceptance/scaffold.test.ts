import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { ApiError, createApiClient } from '../api/client'
import { createFixtureFetch } from '../api/fixtures/fetch'

const read = (rel: string) => readFileSync(new URL(rel, import.meta.url), 'utf8')
const rootPkg = JSON.parse(read('../../../package.json')) as { scripts: Record<string, string> }
const webPkg = JSON.parse(read('../../package.json')) as {
  scripts: Record<string, string>
  dependencies?: Record<string, string>
  devDependencies?: Record<string, string>
}

describe('AC-1 scaffold', () => {
  it('AC-1 the front end has dev, build, lint and test scripts', () => {
    for (const name of ['dev', 'build', 'lint', 'test']) expect(webPkg.scripts[name], name).toBeTruthy()
    expect(webPkg.scripts.dev).toContain('5173')
    expect(webPkg.scripts.lint).toContain('eslint')
    expect(webPkg.scripts.lint).toContain('tsc')
    expect(webPkg.scripts.test).toContain('vitest')
  })

  it('AC-1 the dev server listens on 5173 and proxies /api to port 8000', () => {
    const config = read('../../vite.config.ts')
    expect(config).toContain('5173')
    expect(config).toMatch(/proxy[\s\S]*['"]\/api['"][\s\S]*8000/)
  })

  it('AC-1 uses React, TypeScript, Vite and Tailwind', () => {
    const deps = { ...webPkg.dependencies, ...webPkg.devDependencies }
    for (const name of ['react', 'typescript', 'vite', 'tailwindcss']) expect(deps[name], name).toBeTruthy()
    expect(read('../index.css')).toContain('tailwindcss')
  })

  it('AC-1 the root scripts reach the front end: dev:web and build, and lint and test include it', () => {
    const s = rootPkg.scripts
    expect(s['dev:web']).toMatch(/frontend/)
    expect(s['dev:web']).toMatch(/\bdev\b/)
    expect(s.build).toMatch(/frontend/)
    expect(s.build).toMatch(/\bbuild\b/)
    expect(s.lint).toMatch(/frontend\s+run\s+lint/)
    expect(s.test).toMatch(/frontend\s+(run\s+)?test/)
  })
})

describe('AC-7 typed API client', () => {
  it('AC-7 the one error shape becomes an ApiError with status, code and message, with no server', async () => {
    const client = createApiClient(createFixtureFetch())
    await client.signIn('FXT-USR-ACCT')
    const error = await client.getOrder('FXT-MER-001', 'FXT-ORD-9999').catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 404, code: 'NOT_FOUND' })
    expect((error as ApiError).message).toBeTruthy()
  })
})
