import { describe, expect, it, vi } from 'vitest'

import { ApiError, apiRequest } from './client'

describe('api client', () => {
  it('sends credentials and csrf header on mutations', async () => {
    Object.defineProperty(document, 'cookie', {
      writable: true,
      value: 'csrftoken=test-token',
    })
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      text: () => Promise.resolve('{"ok": true}'),
    })
    vi.stubGlobal('fetch', fetchMock)

    await apiRequest('/api/profile/', {
      method: 'PATCH',
      body: { career_level: 'junior' },
    })

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/profile/'),
      expect.objectContaining({
        credentials: 'include',
        headers: expect.objectContaining({
          'X-CSRFToken': 'test-token',
        }),
      }),
    )
  })

  it('turns non-json error responses into actionable api errors', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 500,
        text: () => Promise.resolve('<html>server error</html>'),
      }),
    )

    await expect(apiRequest('/api/job-postings/', { method: 'POST', body: { raw_text: '공고' } })).rejects.toMatchObject({
      status: 500,
      message: '서버 응답을 해석하지 못했습니다. 백엔드 로그와 마이그레이션 상태를 확인해 주세요.',
    } satisfies Partial<ApiError>)
  })
})
