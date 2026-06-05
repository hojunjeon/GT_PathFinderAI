import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiRequest } from '../api/client'
import { useAuthStore } from '../stores/auth'
import DashboardView from './DashboardView.vue'

vi.mock('../api/client', async () => {
  const actual = await vi.importActual<typeof import('../api/client')>('../api/client')
  return {
    ...actual,
    apiRequest: vi.fn(),
  }
})

function mountView() {
  return mount(DashboardView, {
    global: {
      stubs: {
        RouterLink: { template: '<a><slot /></a>' },
      },
    },
  })
}

describe('DashboardView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(apiRequest).mockReset()
  })

  it('waits for auth hydration before deciding the user is logged out', () => {
    const auth = useAuthStore()
    auth.hydrated = false
    auth.user = null

    const wrapper = mountView()

    expect(wrapper.text()).toContain('로그인 상태를 확인하고 있습니다.')
    expect(wrapper.text()).not.toContain('서비스 계정으로 분석 작업을 이어가세요')
  })

  it('loads dashboard data after auth hydration resolves to an authenticated user', async () => {
    vi.mocked(apiRequest).mockResolvedValueOnce([]).mockResolvedValueOnce([])
    const auth = useAuthStore()
    auth.hydrated = false
    auth.user = null

    mountView()
    auth.hydrated = true
    auth.user = { id: 1, username: 'hojun@example.com', email: 'hojun@example.com', name: 'Hojun' }
    await flushPromises()

    expect(apiRequest).toHaveBeenCalledWith('/api/job-postings/')
    expect(apiRequest).toHaveBeenCalledWith('/api/analyses/')
  })

  it('shows a failure state without empty-account messaging when dashboard loading fails', async () => {
    vi.mocked(apiRequest).mockRejectedValue(new Error('network down'))
    const auth = useAuthStore()
    auth.hydrated = true
    auth.user = { id: 1, username: 'hojun@example.com', email: 'hojun@example.com', name: 'Hojun' }

    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('대시보드 데이터를 불러오지 못했습니다')
    expect(wrapper.text()).not.toContain('아직 생성된 분석이 없습니다')
    expect(wrapper.text()).not.toContain('저장된 채용공고가 없습니다')
  })

  it('does not present company, role, or URL as required analysis inputs', async () => {
    vi.mocked(apiRequest)
      .mockResolvedValueOnce([
        {
          id: 10,
          raw_text: '담당업무: Django API 개발',
          created_at: '2026-05-31T00:00:00Z',
          updated_at: '2026-05-31T00:00:00Z',
        },
      ])
      .mockResolvedValueOnce([
        {
          analysis_id: 20,
          job_posting_id: 10,
          status: 'completed',
          generation_method: 'ai',
          summary: 'Django API 중심 공고',
          recommendation: '테스트와 배포 경험을 보완하세요.',
          created_at: '2026-05-31T00:00:00Z',
          updated_at: '2026-05-31T00:00:00Z',
        },
      ])
    const auth = useAuthStore()
    auth.hydrated = true
    auth.user = { id: 1, username: 'hojun@example.com', email: 'hojun@example.com', name: 'Hojun' }

    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('공고 원문')
    expect(wrapper.text()).toContain('Django API 중심 공고')
    expect(wrapper.text()).not.toContain('회사명')
    expect(wrapper.text()).not.toContain('지원 직무')
    expect(wrapper.text()).not.toContain('회사와 직무')
    expect(wrapper.text()).not.toContain('직무 미입력')
    expect(wrapper.text()).not.toContain('회사 미입력')
  })
})
