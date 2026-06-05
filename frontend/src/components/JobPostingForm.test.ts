import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import JobPostingForm from './JobPostingForm.vue'

function mountHarness() {
  return mount({
    components: { JobPostingForm },
    data() {
      return {
        job: {
          raw_text: '',
        },
      }
    },
    template: '<JobPostingForm v-model="job" />',
  })
}

describe('JobPostingForm', () => {
  it('only asks for the posting text that drives analysis and roadmap quality', async () => {
    const wrapper = mountHarness()

    await wrapper.find('textarea').setValue('담당업무: Django API 개발')

    expect(wrapper.findAll('input')).toHaveLength(0)
    expect((wrapper.vm as any).job).toEqual({
      raw_text: '담당업무: Django API 개발',
    })
  })

  it('keeps the posting text visibly tied to analysis and plan quality', () => {
    const wrapper = mountHarness()

    expect(wrapper.text()).toContain('모집공고 원문')
    expect(wrapper.text()).not.toContain('회사명')
    expect(wrapper.text()).not.toContain('지원 직무')
    expect(wrapper.text()).not.toContain('채용공고 URL')
    expect(wrapper.text()).toContain('역량 비교와 4주 준비 플랜의 기준')
  })
})
