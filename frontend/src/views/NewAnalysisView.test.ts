import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiRequest } from '../api/client'
import { useAuthStore } from '../stores/auth'
import NewAnalysisView from './NewAnalysisView.vue'

const push = vi.fn()

vi.mock('vue-router', () => ({
  useRouter: () => ({ push }),
}))

vi.mock('../api/client', async () => {
  const actual = await vi.importActual<typeof import('../api/client')>('../api/client')
  return {
    ...actual,
    apiRequest: vi.fn(),
  }
})

function seedAuth(profileOverrides = {}) {
  setActivePinia(createPinia())
  const auth = useAuthStore()
  auth.user = { id: 1, username: 'hojun', email: 'hojun@example.com', name: 'Hojun' }
  auth.profile = {
    email: 'hojun@example.com',
    name: 'Hojun',
    avatar_url: '',
    tech_stacks: ['Vue', 'Django'],
    project_experiences: [],
    desired_roles: ['Backend Engineer'],
    desired_companies: [],
    desired_industries: [],
    career_level: 'junior',
    preferred_process_types: ['interview'],
    portfolio_url: '',
    github_url: '',
    document_storage_consented: false,
    document_storage_consented_at: null,
    document_storage_consent_version: null,
    updated_at: '2026-05-31T00:00:00Z',
    ...profileOverrides,
  }
}

describe('NewAnalysisView', () => {
  beforeEach(() => {
    seedAuth()
    push.mockReset()
    vi.mocked(apiRequest).mockReset()
  })

  it('renders only the posting text field without metadata or applicant inputs', () => {
    const wrapper = mountView()

    expect(wrapper.text()).toContain('모집공고 원문')
    expect(wrapper.text()).not.toContain('회사명')
    expect(wrapper.text()).not.toContain('지원 직무')
    expect(wrapper.text()).not.toContain('채용공고 URL')
    expect(wrapper.text()).not.toContain('지원자 정보')
    expect(wrapper.text()).not.toContain('이력서 원문')
    expect(wrapper.text()).not.toContain('자기소개서 원문')
    expect(wrapper.findAll('input')).toHaveLength(0)
    expect(wrapper.findAll('textarea')).toHaveLength(1)
    expect(wrapper.text()).toContain('준비 유형 면접')
  })

  it('creates a job and analysis using profile-backed applicant data', async () => {
    vi.mocked(apiRequest)
      .mockResolvedValueOnce({
        id: 10,
        raw_text: '회사: SSAFY\n직무: Backend Engineer',
        created_at: '2026-05-31T00:00:00Z',
        updated_at: '2026-05-31T00:00:00Z',
      })
      .mockResolvedValueOnce({
        analysis_id: 20,
        job_posting_id: 10,
        status: 'completed',
        generation_method: 'ai',
        summary: 'Good fit',
        recommendation: 'Prepare Django gaps',
        created_at: '2026-05-31T00:00:00Z',
        updated_at: '2026-05-31T00:00:00Z',
        failure_code: '',
        failure_message: '',
        input_snapshot: null,
        required_skills: [],
        user_skills: [],
        skill_gaps: [],
        evidence_sources: [],
        next_actions: [],
      })

    const wrapper = mountView()
    Object.assign((wrapper.vm as any).job, {
      raw_text: '담당업무: Django API 개발\n자격요건: Vue 협업 경험',
    })

    await wrapper.find('form').trigger('submit')

    expect(apiRequest).toHaveBeenCalledTimes(2)
    expect(apiRequest).toHaveBeenNthCalledWith(1, '/api/job-postings/', {
      method: 'POST',
      body: {
        raw_text: '담당업무: Django API 개발\n자격요건: Vue 협업 경험',
      },
    })
    expect(apiRequest).toHaveBeenNthCalledWith(2, '/api/analyses/', {
      method: 'POST',
      body: { job_posting_id: 10, process_types: ['interview'] },
    })
    expect((vi.mocked(apiRequest).mock.calls[1][1]?.body as Record<string, unknown>)).not.toHaveProperty(
      'session_key',
    )
    expect(push).toHaveBeenCalledWith('/analyses/20')
  })

  it('ignores invalid stored preparation types before displaying or submitting', async () => {
    seedAuth({ preferred_process_types: ['zv', 'interview'] })
    vi.mocked(apiRequest)
      .mockResolvedValueOnce({
        id: 10,
        raw_text: '담당업무: Django API 개발',
        created_at: '2026-05-31T00:00:00Z',
        updated_at: '2026-05-31T00:00:00Z',
      })
      .mockResolvedValueOnce({
        analysis_id: 20,
        job_posting_id: 10,
        job_posting: null,
        status: 'completed',
        generation_method: 'ai',
        summary: 'Good fit',
        recommendation: 'Prepare Django gaps',
        created_at: '2026-05-31T00:00:00Z',
        updated_at: '2026-05-31T00:00:00Z',
        failure_code: '',
        failure_message: '',
        input_snapshot: null,
        required_skills: [],
        user_skills: [],
        skill_gaps: [],
        evidence_sources: [],
        next_actions: [],
      })

    const wrapper = mountView()
    expect(wrapper.text()).toContain('준비 유형 면접')
    expect(wrapper.text()).not.toContain('준비 유형 zv')
    Object.assign((wrapper.vm as any).job, {
      raw_text: '담당업무: Django API 개발',
    })

    await wrapper.find('form').trigger('submit')

    expect(apiRequest).toHaveBeenNthCalledWith(2, '/api/analyses/', {
      method: 'POST',
      body: { job_posting_id: 10, process_types: ['interview'] },
    })
  })

  it('blocks submission when stored preparation types are all invalid', async () => {
    seedAuth({ preferred_process_types: ['zv'] })
    const wrapper = mountView()
    Object.assign((wrapper.vm as any).job, {
      raw_text: '담당업무: Django API 개발',
    })

    await wrapper.find('form').trigger('submit')

    expect(apiRequest).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('내 정보에서 집중할 준비 유형을 먼저 선택해 주세요.')
    expect(wrapper.text()).not.toContain('준비 유형 zv')
  })

  it('does not create an analysis when job posting creation fails', async () => {
    vi.mocked(apiRequest).mockRejectedValueOnce({
      payload: { raw_text: ['모집공고 원문을 입력해 주세요.'] },
    })

    const wrapper = mountView()
    Object.assign((wrapper.vm as any).job, {
      raw_text: '담당업무: Django API 개발',
    })

    await wrapper.find('form').trigger('submit')

    expect(apiRequest).toHaveBeenCalledTimes(1)
    expect(push).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('모집공고 원문을 입력해 주세요.')
  })

  it('blocks submission when posting text is empty', async () => {
    const wrapper = mountView()
    Object.assign((wrapper.vm as any).job, {
      raw_text: '',
    })

    await wrapper.find('form').trigger('submit')

    expect(apiRequest).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('모집공고 원문을 입력해 주세요.')
  })

  it('blocks submission when no preparation type is selected in profile', async () => {
    seedAuth({ preferred_process_types: [] })
    const wrapper = mountView()
    Object.assign((wrapper.vm as any).job, {
      raw_text: '담당업무: Django API 개발',
    })

    await wrapper.find('form').trigger('submit')

    expect(apiRequest).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('내 정보에서 집중할 준비 유형을 먼저 선택해 주세요.')
  })
})

function mountView() {
  return mount(NewAnalysisView, {
    global: {
      stubs: {
        RouterLink: { template: '<a><slot /></a>' },
      },
    },
  })
}
