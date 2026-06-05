import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import LoginView from './LoginView.vue'

const push = vi.fn()

vi.mock('vue-router', () => ({
  useRouter: () => ({ push }),
}))

describe('LoginView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    push.mockReset()
  })

  it('exposes login and registration as semantic tabs', () => {
    const wrapper = mount(LoginView)
    const tabs = wrapper.findAll('[role="tab"]')

    expect(tabs).toHaveLength(2)
    expect(tabs[0].attributes('aria-selected')).toBe('true')
    expect(tabs[1].attributes('aria-selected')).toBe('false')
  })

  it('announces validation errors and focuses the first invalid field', async () => {
    const wrapper = mount(LoginView, {
      attachTo: document.body,
    })

    await wrapper.find('form').trigger('submit')

    expect(wrapper.find('[role="alert"]').text()).toContain('입력한 내용을 확인해 주세요.')
    expect(document.activeElement).toBe(wrapper.find('#email').element)
    wrapper.unmount()
  })

  it('shows readable Korean copy for registration mode', async () => {
    const wrapper = mount(LoginView)

    await wrapper.find('#register-tab').trigger('click')

    expect(wrapper.text()).toContain('서비스 계정 만들기')
    expect(wrapper.text()).toContain('계정 만들기')
    expect(wrapper.text()).toContain('이름')
    expect(wrapper.text()).toContain('이메일')
    expect(wrapper.text()).toContain('비밀번호')
  })
})
