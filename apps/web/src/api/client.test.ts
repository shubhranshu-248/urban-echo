import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError } from './client'

afterEach(() => vi.restoreAllMocks())

describe('api client', () => {
  it('sends the CSRF header and same-origin credentials', async () => {
    const spy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{"ok":true}'))
    await api('/health')
    const [url, init] = spy.mock.calls[0]!
    expect(url).toBe('/api/v1/health')
    const opts = init as RequestInit
    expect(opts.credentials).toBe('same-origin')
    expect((opts.headers as Record<string, string>)['x-requested-with']).toBe('urban-echo')
  })

  it('turns FastAPI validation errors into a readable message', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ detail: [{ msg: 'Value error, Too short' }] }), { status: 422 }),
    )
    await expect(api('/x')).rejects.toEqual(new ApiError(422, 'Too short'))
  })

  it('returns undefined for 204', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status: 204 }))
    await expect(api('/auth/logout', { method: 'POST' })).resolves.toBeUndefined()
  })
})
