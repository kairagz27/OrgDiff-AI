import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError, request } from './api'
afterEach(() => vi.unstubAllGlobals())
describe('local API client', () => {
  it('does not send empty JSON content type for multipart upload', async () => {
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: 'd1' }), { status: 201 }))
    vi.stubGlobal('fetch', fetch)
    await api.upload('p1', 'before', new File(['department,title'], 'roles.csv'))
    expect(fetch.mock.calls[0][0]).toBe('/api/projects/p1/documents')
    const options = fetch.mock.calls[0][1] as RequestInit
    expect(options.body).toBeInstanceOf(FormData)
    expect(options.headers).not.toHaveProperty('Content-Type')
  })
  it('surfaces actual API validation errors', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Документ повреждён' }), { status: 422 })))
    await expect(request('/projects')).rejects.toThrow('Документ повреждён')
  })
  it('provides a local backend recovery path on connection failure', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    await expect(request('/projects')).rejects.toThrow('127.0.0.1:8000')
  })
  it('accepts deletion with no response body', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 204 })))
    await expect(api.deleteProject('p1')).resolves.toBeUndefined()
    expect(new ApiError('failure', 500).status).toBe(500)
  })
})
