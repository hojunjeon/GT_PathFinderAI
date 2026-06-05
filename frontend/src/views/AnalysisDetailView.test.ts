import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiRequest } from '../api/client'
import { useAuthStore } from '../stores/auth'
import AnalysisDetailView from './AnalysisDetailView.vue'

vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { id: '20' } }),
  RouterLink: { template: '<a><slot /></a>' },
}))

vi.mock('../api/client', async () => {
  const actual = await vi.importActual<typeof import('../api/client')>('../api/client')
  return {
    ...actual,
    apiRequest: vi.fn(),
  }
})

const user = { id: 1, username: 'hojun', email: 'hojun@example.com', name: 'Hojun' }

describe('AnalysisDetailView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    const auth = useAuthStore()
    auth.user = user
    auth.profile = null
    auth.hydrated = true
    vi.mocked(apiRequest).mockReset()
  })

  it('shows the preparation types that drove the analysis', async () => {
    vi.mocked(apiRequest).mockImplementation(async (path) => {
      if (path === '/api/analyses/20/') {
        return {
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
          job_posting: {
            id: 10,
            raw_text: '담당업무: Django API 개발\n자격요건: PostgreSQL 운영 경험',
            created_at: '2026-05-31T00:00:00Z',
            updated_at: '2026-05-31T00:00:00Z',
          },
          input_snapshot: {
            process_types: ['interview', 'coding_test'],
          },
          required_skills: [],
          user_skills: [],
          skill_gaps: [],
          evidence_sources: [],
          next_actions: [],
        }
      }
      if (path.endsWith('/plans/')) return null
      if (path.endsWith('/interview-questions/')) return []
      if (path.endsWith('/answer-drafts/')) return []
      return null
    })

    const wrapper = mount(AnalysisDetailView)
    await flushPromises()

    expect(wrapper.text()).toContain('준비 방향')
    expect(wrapper.text()).toContain('면접')
    expect(wrapper.text()).toContain('코딩 테스트')
    expect(wrapper.text()).toContain('분석한 공고')
    expect(wrapper.text()).toContain('담당업무: Django API 개발')
  })
})
