<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'
import { BarChart3, FilePlus2, Loader2, LogIn, LogOut, UserRound } from '@lucide/vue'

import { useAuthStore } from './stores/auth'

const auth = useAuthStore()
const router = useRouter()
const logoutPending = ref(false)
const logoutError = ref('')

const initials = computed(() => {
  const source = auth.user?.name || auth.user?.email || 'P'
  return source.slice(0, 1).toUpperCase()
})

onMounted(() => {
  auth.hydrate()
})

async function logout() {
  logoutPending.value = true
  logoutError.value = ''
  try {
    await auth.logout()
    router.push('/login')
  } catch (error) {
    logoutError.value = '로그아웃하지 못했습니다. 잠시 후 다시 시도해 주세요.'
  } finally {
    logoutPending.value = false
  }
}
</script>

<template>
  <div class="app-shell">
    <aside class="side-nav">
      <RouterLink class="brand" to="/">
        <span class="brand-mark">P</span>
        <span>
          <strong>Pathfinder AI</strong>
          <small>취업 준비 워크스페이스</small>
        </span>
      </RouterLink>

      <nav class="nav-links" aria-label="주요 메뉴">
        <RouterLink to="/"><BarChart3 :size="18" />대시보드</RouterLink>
        <RouterLink to="/analyses/new"><FilePlus2 :size="18" />새 분석</RouterLink>
        <RouterLink to="/profile"><UserRound :size="18" />내 정보</RouterLink>
      </nav>
    </aside>

    <main class="workspace">
      <header class="top-bar">
        <div>
          <p class="eyebrow">서비스 계정</p>
          <h1>AI 취업 준비</h1>
        </div>
        <div class="top-actions">
          <div v-if="auth.isAuthenticated" class="user-chip">
            <span>{{ initials }}</span>
            <strong>{{ auth.user?.email }}</strong>
          </div>
          <RouterLink v-else class="button primary" to="/login">
            <LogIn :size="18" />
            로그인
          </RouterLink>
          <button
            v-if="auth.isAuthenticated"
            class="icon-button"
            title="로그아웃"
            aria-label="로그아웃"
            :disabled="logoutPending"
            @click="logout"
          >
            <Loader2 v-if="logoutPending" :size="18" class="spin" />
            <LogOut v-else :size="18" />
          </button>
        </div>
      </header>
      <p v-if="logoutError" class="error-message" role="alert">
        {{ logoutError }}
      </p>

      <RouterView />
    </main>
  </div>
</template>
