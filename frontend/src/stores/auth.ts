import { defineStore } from 'pinia'

import { apiRequest, getCookie } from '../api/client'
import type { AuthMeResponse, CurrentUser, UserProfile } from '../types'

interface LoginPayload {
  email: string
  password: string
}

interface RegisterPayload extends LoginPayload {
  name: string
}

export const useAuthStore = defineStore('auth', {
  state: () => ({
    user: null as CurrentUser | null,
    profile: null as UserProfile | null,
    loading: false,
    hydrated: false,
  }),
  getters: {
    isAuthenticated: (state) => Boolean(state.user),
  },
  actions: {
    async hydrate() {
      this.loading = true
      try {
        const data = await apiRequest<AuthMeResponse>('/api/auth/me/')
        this.user = data.user
        this.profile = data.profile
      } catch (error) {
        this.user = null
        this.profile = null
      } finally {
        this.loading = false
        this.hydrated = true
      }
    },
    applySession(data: AuthMeResponse) {
      this.user = data.user
      this.profile = data.profile
      this.hydrated = true
    },
    async ensureCsrfCookie() {
      if (!getCookie('csrftoken')) {
        await this.hydrate()
      }
    },
    async login(payload: LoginPayload) {
      await this.ensureCsrfCookie()
      const data = await apiRequest<AuthMeResponse>('/api/auth/login/', {
        method: 'POST',
        body: payload,
      })
      this.applySession(data)
    },
    async register(payload: RegisterPayload) {
      await this.ensureCsrfCookie()
      const data = await apiRequest<AuthMeResponse>('/api/auth/register/', {
        method: 'POST',
        body: payload,
      })
      this.applySession(data)
    },
    async logout() {
      await apiRequest<void>('/api/auth/logout/', { method: 'POST' })
      this.user = null
      this.profile = null
    },
  },
})
