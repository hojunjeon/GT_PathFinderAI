import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiRequest } from '../api/client'
import { useAuthStore } from '../stores/auth'
import type { AuthMeResponse, UserProfile } from '../types'
import ProfileView from './ProfileView.vue'

vi.mock('../api/client', async () => {
  const actual = await vi.importActual<typeof import('../api/client')>('../api/client')
  return {
    ...actual,
    apiRequest: vi.fn(),
  }
})

const user = { id: 1, username: 'hojun', email: 'hojun@example.com', name: 'Hojun' }

function profile(overrides: Partial<UserProfile> = {}): UserProfile {
  return {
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
    has_resume_text: false,
    has_cover_letter_text: false,
    updated_at: '2026-05-31T00:00:00Z',
    ...overrides,
  }
}

function seedAuth(overrides: Partial<UserProfile> = {}) {
  setActivePinia(createPinia())
  const auth = useAuthStore()
  auth.user = user
  auth.profile = profile(overrides)
  auth.hydrated = true
  return auth
}

function mountView() {
  return mount(ProfileView, {
    global: {
      stubs: {
        RouterLink: { template: '<a><slot /></a>' },
      },
    },
  })
}

describe('ProfileView', () => {
  beforeEach(() => {
    vi.mocked(apiRequest).mockReset()
  })

  it('requires explicit consent before storing document originals', async () => {
    seedAuth()
    vi.mocked(apiRequest).mockResolvedValueOnce(profile())
    const wrapper = mountView()
    await flushPromises()
    vi.mocked(apiRequest).mockClear()

    ;(wrapper.vm as any).form.resume_text = 'resume original'
    await wrapper.find('form').trigger('submit')

    expect(apiRequest).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('원문을 저장하려면 먼저 명시적으로 동의해야 합니다.')
  })

  it('presents my info as a profile with applicant data sections', () => {
    seedAuth()
    const wrapper = mountView()

    expect(wrapper.text()).toContain('내 프로필')
    expect(wrapper.text()).toContain('기본 정보')
    expect(wrapper.text()).toContain('프로젝트 경험')
    expect(wrapper.text()).toContain('집중할 준비 유형')
    expect(wrapper.text()).toContain('문서 보관')
  })

  it('loads stored resume and cover letter originals into editable fields', async () => {
    seedAuth({ has_resume_text: true, has_cover_letter_text: true })
    vi.mocked(apiRequest).mockResolvedValueOnce(
      profile({
        resume_text: 'stored resume original',
        cover_letter_text: 'stored cover letter original',
        document_storage_consented: true,
        has_resume_text: true,
        has_cover_letter_text: true,
      }),
    )

    const wrapper = mountView()
    await flushPromises()

    expect(apiRequest).toHaveBeenCalledWith('/api/profile/')
    expect((wrapper.vm as any).form.resume_text).toBe('stored resume original')
    expect((wrapper.vm as any).form.cover_letter_text).toBe('stored cover letter original')
  })

  it('keeps loaded document originals when auth summary refreshes later', async () => {
    const auth = seedAuth({ has_resume_text: true, has_cover_letter_text: true })
    vi.mocked(apiRequest).mockResolvedValueOnce(
      profile({
        resume_text: 'stored resume original',
        cover_letter_text: 'stored cover letter original',
        document_storage_consented: true,
        has_resume_text: true,
        has_cover_letter_text: true,
      }),
    )

    const wrapper = mountView()
    await flushPromises()
    auth.profile = profile({ has_resume_text: true, has_cover_letter_text: true })
    await flushPromises()

    expect((wrapper.vm as any).form.resume_text).toBe('stored resume original')
    expect((wrapper.vm as any).form.cover_letter_text).toBe('stored cover letter original')
  })

  it('clears editable document fields after deleting stored documents', async () => {
    const savedProfile = profile({
      resume_text: 'stored resume original',
      cover_letter_text: 'stored cover letter original',
      document_storage_consented: true,
      has_resume_text: true,
      has_cover_letter_text: true,
    })
    seedAuth(savedProfile)
    vi.mocked(apiRequest).mockResolvedValueOnce(savedProfile)
    const wrapper = mountView()
    await flushPromises()
    vi.mocked(apiRequest).mockReset()
    vi.mocked(apiRequest)
      .mockResolvedValueOnce(undefined)
      .mockResolvedValueOnce({
        user,
        profile: profile({ has_resume_text: false, has_cover_letter_text: false }),
      } satisfies AuthMeResponse)

    const deleteButton = wrapper.findAll('button').find((button) => button.text().includes('저장된 문서 삭제'))
    await deleteButton?.trigger('click')
    await flushPromises()

    expect(apiRequest).toHaveBeenNthCalledWith(1, '/api/profile/documents/', { method: 'DELETE' })
    expect((wrapper.vm as any).form.resume_text).toBe('')
    expect((wrapper.vm as any).form.cover_letter_text).toBe('')
    expect((wrapper.vm as any).consentEnabled).toBe(false)
  })

  it('saves edited stored documents with explicit consent', async () => {
    const savedProfile = profile({
      resume_text: 'previous resume',
      cover_letter_text: 'previous cover letter',
      document_storage_consented: true,
      has_resume_text: true,
      has_cover_letter_text: true,
    })
    seedAuth(savedProfile)
    vi.mocked(apiRequest).mockResolvedValueOnce(savedProfile)
    const wrapper = mountView()
    await flushPromises()
    vi.mocked(apiRequest).mockReset()
    vi.mocked(apiRequest)
      .mockResolvedValueOnce({
        ...savedProfile,
        resume_text: 'edited resume',
        cover_letter_text: 'edited cover letter',
      })
      .mockResolvedValueOnce({ user, profile: savedProfile } satisfies AuthMeResponse)

    ;(wrapper.vm as any).form.resume_text = 'edited resume'
    ;(wrapper.vm as any).form.cover_letter_text = 'edited cover letter'
    ;(wrapper.vm as any).consentEnabled = true
    await wrapper.find('form').trigger('submit')

    expect(apiRequest).toHaveBeenNthCalledWith(
      1,
      '/api/profile/',
      expect.objectContaining({
        method: 'PATCH',
        body: expect.objectContaining({
          resume_text: 'edited resume',
          cover_letter_text: 'edited cover letter',
          document_storage_consented: true,
        }),
      }),
    )
  })

  it('preserves clearing all preferred preparation types when saving', async () => {
    const savedProfile = profile({ preferred_process_types: ['interview', 'coding_test'] })
    seedAuth(savedProfile)
    vi.mocked(apiRequest).mockResolvedValueOnce(savedProfile)
    const wrapper = mountView()
    await flushPromises()
    vi.mocked(apiRequest).mockReset()
    vi.mocked(apiRequest)
      .mockResolvedValueOnce({ ...savedProfile, preferred_process_types: [] })
      .mockResolvedValueOnce({ user, profile: { ...savedProfile, preferred_process_types: [] } } satisfies AuthMeResponse)

    ;(wrapper.vm as any).form.preferred_process_types = []
    await wrapper.find('form').trigger('submit')

    expect(apiRequest).toHaveBeenNthCalledWith(
      1,
      '/api/profile/',
      expect.objectContaining({
        method: 'PATCH',
        body: expect.objectContaining({
          preferred_process_types: [],
        }),
      }),
    )
  })

  it('preserves multiple project experiences when saving the profile', async () => {
    const savedProfile = profile({
      project_experiences: [
        { project_name: 'Alpha', role: 'Backend', summary: 'API work', tech_stacks: ['Django'] },
        { project_name: 'Beta', role: 'Data', summary: 'Analysis work', tech_stacks: ['Python'] },
      ],
    })
    seedAuth(savedProfile)
    vi.mocked(apiRequest).mockResolvedValueOnce(savedProfile)
    const wrapper = mountView()
    await flushPromises()
    vi.mocked(apiRequest).mockReset()

    vi.mocked(apiRequest)
      .mockResolvedValueOnce(savedProfile)
      .mockResolvedValueOnce({ user, profile: savedProfile } satisfies AuthMeResponse)

    await wrapper.find('form').trigger('submit')

    expect(apiRequest).toHaveBeenNthCalledWith(
      1,
      '/api/profile/',
      expect.objectContaining({
        method: 'PATCH',
        body: expect.objectContaining({
          project_experiences: [
            { project_name: 'Alpha', role: 'Backend', summary: 'API work', tech_stacks: ['Django'] },
            { project_name: 'Beta', role: 'Data', summary: 'Analysis work', tech_stacks: ['Python'] },
          ],
        }),
      }),
    )
  })
})
