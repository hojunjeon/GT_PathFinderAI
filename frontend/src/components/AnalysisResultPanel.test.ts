import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { AnalysisDetail } from '../types'
import AnalysisResultPanel from './AnalysisResultPanel.vue'

function analysis(overrides: Partial<AnalysisDetail> = {}): AnalysisDetail {
  return {
    analysis_id: 1,
    job_posting_id: 1,
    job_posting: null,
    status: 'completed',
    generation_method: 'ai',
    summary: 'Django API 중심 공고입니다.',
    recommendation: '배포 경험을 보완하세요.',
    created_at: '2026-06-01T00:00:00Z',
    updated_at: '2026-06-01T00:00:00Z',
    failure_code: '',
    failure_message: '',
    input_snapshot: null,
    required_skills: [],
    user_skills: [],
    skill_gaps: [],
    evidence_sources: [],
    next_actions: [],
    ...overrides,
  }
}

describe('AnalysisResultPanel', () => {
  it('frames results as a posting-text comparison instead of a company comparison', () => {
    const wrapper = mount(AnalysisResultPanel, {
      props: { analysis: analysis() },
    })

    expect(wrapper.text()).toContain('공고 원문과 내 정보 비교 결과')
    expect(wrapper.text()).not.toContain('회사와 내 정보 비교 결과')
  })
})
