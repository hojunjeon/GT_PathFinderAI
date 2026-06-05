import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiRequest } from '../api/client'
import { useAuthStore } from './auth'

vi.mock('../api/client', async () => {
  const actual = await vi.importActual<typeof import('../api/client')>('../api/client')
  return {
    ...actual,
    apiRequest: vi.fn(),
  }
})

describe('auth store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(apiRequest).mockReset()
    document.cookie = 'csrftoken=; Max-Age=0; path=/'
  })

  it('sets logged-out state when auth hydration fails', async () => {
    vi.mocked(apiRequest).mockRejectedValue(new Error('unauthenticated'))
    const store = useAuthStore()

    await store.hydrate()

    expect(store.user).toBeNull()
    expect(store.profile).toBeNull()
    expect(store.hydrated).toBe(true)
  })

  it('stores authenticated user and profile', async () => {
    vi.mocked(apiRequest).mockResolvedValue({
      user: { id: 1, username: 'hojun', email: 'hojun@example.com', name: 'Hojun' },
      profile: {
        email: 'hojun@example.com',
        name: 'Hojun',
        avatar_url: '',
        tech_stacks: ['Vue'],
        project_experiences: [],
        desired_roles: [],
        desired_companies: [],
        desired_industries: [],
        career_level: 'junior',
        preferred_process_types: [],
        portfolio_url: '',
        github_url: '',
        document_storage_consented: false,
        document_storage_consented_at: null,
        document_storage_consent_version: null,
        updated_at: '2026-05-31T00:00:00Z',
      },
    })
    const store = useAuthStore()

    await store.hydrate()

    expect(store.user?.email).toBe('hojun@example.com')
    expect(store.profile?.tech_stacks).toEqual(['Vue'])
  })

  it('logs in with service credentials and stores the returned session user', async () => {
    document.cookie = 'csrftoken=test-token'
    vi.mocked(apiRequest).mockResolvedValue({
      user: { id: 1, username: 'hojun@example.com', email: 'hojun@example.com', name: 'Hojun' },
      profile: {
        email: 'hojun@example.com',
        name: 'Hojun',
        avatar_url: '',
        tech_stacks: [],
        project_experiences: [],
        desired_roles: [],
        desired_companies: [],
        desired_industries: [],
        career_level: '',
        preferred_process_types: [],
        portfolio_url: '',
        github_url: '',
        document_storage_consented: false,
        document_storage_consented_at: null,
        document_storage_consent_version: null,
        updated_at: '2026-05-31T00:00:00Z',
      },
    })
    const store = useAuthStore()

    await store.login({ email: 'hojun@example.com', password: 'StrongPass123!' })

    expect(apiRequest).toHaveBeenCalledWith('/api/auth/login/', {
      method: 'POST',
      body: { email: 'hojun@example.com', password: 'StrongPass123!' },
    })
    expect(store.user?.email).toBe('hojun@example.com')
    expect(store.hydrated).toBe(true)
  })

  it('registers a service account and stores the returned session user', async () => {
    document.cookie = 'csrftoken=test-token'
    vi.mocked(apiRequest).mockResolvedValue({
      user: { id: 2, username: 'new@example.com', email: 'new@example.com', name: 'New User' },
      profile: {
        email: 'new@example.com',
        name: 'New User',
        avatar_url: '',
        tech_stacks: [],
        project_experiences: [],
        desired_roles: [],
        desired_companies: [],
        desired_industries: [],
        career_level: '',
        preferred_process_types: [],
        portfolio_url: '',
        github_url: '',
        document_storage_consented: false,
        document_storage_consented_at: null,
        document_storage_consent_version: null,
        updated_at: '2026-05-31T00:00:00Z',
      },
    })
    const store = useAuthStore()

    await store.register({
      email: 'new@example.com',
      password: 'StrongPass123!',
      name: 'New User',
    })

    expect(apiRequest).toHaveBeenCalledWith('/api/auth/register/', {
      method: 'POST',
      body: {
        email: 'new@example.com',
        password: 'StrongPass123!',
        name: 'New User',
      },
    })
    expect(store.user?.email).toBe('new@example.com')
  })

  it('hydrates before registering when the csrf cookie is missing', async () => {
    vi.mocked(apiRequest)
      .mockRejectedValueOnce(new Error('unauthenticated'))
      .mockResolvedValueOnce({
        user: { id: 3, username: 'first@example.com', email: 'first@example.com', name: 'First User' },
        profile: {
          email: 'first@example.com',
          name: 'First User',
          avatar_url: '',
          tech_stacks: [],
          project_experiences: [],
          desired_roles: [],
          desired_companies: [],
          desired_industries: [],
          career_level: '',
          preferred_process_types: [],
          portfolio_url: '',
          github_url: '',
          document_storage_consented: false,
          document_storage_consented_at: null,
          document_storage_consent_version: null,
          updated_at: '2026-05-31T00:00:00Z',
        },
      })
    const store = useAuthStore()

    await store.register({
      email: 'first@example.com',
      password: 'StrongPass123!',
      name: 'First User',
    })

    expect(apiRequest).toHaveBeenNthCalledWith(1, '/api/auth/me/')
    expect(apiRequest).toHaveBeenNthCalledWith(2, '/api/auth/register/', {
      method: 'POST',
      body: {
        email: 'first@example.com',
        password: 'StrongPass123!',
        name: 'First User',
      },
    })
    expect(store.user?.email).toBe('first@example.com')
  })
})
