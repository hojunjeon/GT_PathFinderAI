import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import InterviewPrepPanel from './InterviewPrepPanel.vue'
import PlanPanel from './PlanPanel.vue'

describe('preparation panels', () => {
  it('does not expose raw gap keys in interview prep labels', () => {
    const wrapper = mount(InterviewPrepPanel, {
      props: {
        prep: {
          analysis_id: 1,
          questions: [
            {
              question_id: 1,
              question_key: 'q1',
              question: '왜 이 직무인가요?',
              intent: '지원 동기 확인',
              related_skill_name: null,
              related_gap_key: 'gap_1',
              evaluation_reason: '',
              confidence: 0.9,
            },
          ],
          answer_drafts: [],
        },
        loading: false,
        errorMessage: '',
        canGenerate: true,
        disabledReason: '',
      },
    })

    expect(wrapper.text()).toContain('예상 질문')
    expect(wrapper.text()).not.toContain('gap_1')
  })

  it('disables preparation actions while analysis is not completed', () => {
    const wrapper = mount(PlanPanel, {
      props: {
        plan: null,
        loading: false,
        errorMessage: '',
        generateImage: false,
        canGenerate: false,
        disabledReason: '분석이 완료되면 준비 자료를 만들 수 있습니다.',
      },
    })

    expect(wrapper.text()).toContain('분석이 완료되면 준비 자료를 만들 수 있습니다.')
    expect(wrapper.find('button.button.primary').attributes('disabled')).toBeDefined()
  })

  it('emits plan generation and image preference changes when enabled', async () => {
    const wrapper = mount(PlanPanel, {
      props: {
        plan: null,
        loading: false,
        errorMessage: '',
        generateImage: false,
        canGenerate: true,
        disabledReason: '',
      },
    })

    await wrapper.find('input[type="checkbox"]').setValue(true)
    await wrapper.find('button.button.primary').trigger('click')

    expect(wrapper.emitted('update:generateImage')).toEqual([[true]])
    expect(wrapper.emitted('generate')).toHaveLength(1)
  })

  it('does not emit interview generation while disabled', async () => {
    const wrapper = mount(InterviewPrepPanel, {
      props: {
        prep: null,
        loading: false,
        errorMessage: '',
        canGenerate: false,
        disabledReason: '분석이 완료되면 준비 자료를 만들 수 있습니다.',
      },
    })

    await wrapper.find('button.button.primary').trigger('click')

    expect(wrapper.find('button.button.primary').attributes('disabled')).toBeDefined()
    expect(wrapper.emitted('generate')).toBeUndefined()
  })
})
