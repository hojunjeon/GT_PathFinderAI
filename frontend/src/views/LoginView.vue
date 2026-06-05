<script setup lang="ts">
import { computed, nextTick, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Eye, EyeOff, Loader2, LogIn, UserPlus } from '@lucide/vue'

import { extractErrorMessage } from '../api/client'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()

const mode = ref<'login' | 'register'>('login')
const showPassword = ref(false)
const submitting = ref(false)
const formError = ref('')
const validationError = ref('')
const nameInput = ref<HTMLInputElement | null>(null)
const emailInput = ref<HTMLInputElement | null>(null)
const passwordInput = ref<HTMLInputElement | null>(null)
const fieldErrors = reactive({
  name: '',
  email: '',
  password: '',
})
const form = reactive({
  name: '',
  email: '',
  password: '',
})

const isRegistering = computed(() => mode.value === 'register')
const title = computed(() => (isRegistering.value ? '서비스 계정 만들기' : '서비스 로그인'))
const submitLabel = computed(() => (isRegistering.value ? '계정 만들기' : '로그인'))

function resetErrors() {
  formError.value = ''
  validationError.value = ''
  fieldErrors.name = ''
  fieldErrors.email = ''
  fieldErrors.password = ''
}

function validateForm() {
  resetErrors()
  if (isRegistering.value && !form.name.trim()) {
    fieldErrors.name = '이름을 입력해 주세요.'
  }
  if (!form.email.trim()) {
    fieldErrors.email = '이메일을 입력해 주세요.'
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) {
    fieldErrors.email = '올바른 이메일 형식으로 입력해 주세요.'
  }
  if (!form.password) {
    fieldErrors.password = '비밀번호를 입력해 주세요.'
  } else if (isRegistering.value && form.password.length < 8) {
    fieldErrors.password = '비밀번호는 8자 이상이어야 합니다.'
  }
  return !fieldErrors.name && !fieldErrors.email && !fieldErrors.password
}

async function focusFirstInvalidField() {
  await nextTick()
  if (fieldErrors.name) {
    nameInput.value?.focus()
  } else if (fieldErrors.email) {
    emailInput.value?.focus()
  } else if (fieldErrors.password) {
    passwordInput.value?.focus()
  }
}

function switchMode(nextMode: 'login' | 'register') {
  mode.value = nextMode
  resetErrors()
}

async function submit() {
  if (!validateForm()) {
    validationError.value = '입력한 내용을 확인해 주세요.'
    await focusFirstInvalidField()
    return
  }
  submitting.value = true
  formError.value = ''
  try {
    if (isRegistering.value) {
      await auth.register({
        name: form.name.trim(),
        email: form.email.trim(),
        password: form.password,
      })
    } else {
      await auth.login({
        email: form.email.trim(),
        password: form.password,
      })
    }
    router.push('/')
  } catch (error) {
    formError.value =
      extractErrorMessage((error as { payload?: unknown }).payload) || '이메일 또는 비밀번호를 확인해 주세요.'
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section class="auth-screen service-auth">
    <div class="auth-copy">
      <p class="eyebrow">Pathfinder AI</p>
      <h2>지원 준비를 한곳에서 관리하세요</h2>
      <p>
        내 정보를 먼저 정리해 두면, 새 분석에서는 모집공고 원문만으로 맞춤 분석을 시작할 수 있습니다.
      </p>
      <ul class="trust-list">
        <li>내 정보는 로그인한 계정에만 연결됩니다.</li>
        <li>이력서와 자기소개서 원문은 동의한 경우에만 저장됩니다.</li>
        <li>분석 결과, 준비 플랜, 면접 자료를 같은 흐름에서 확인할 수 있습니다.</li>
      </ul>
    </div>

    <form class="auth-panel auth-form" novalidate @submit.prevent="submit">
      <div class="section-head compact">
        <div>
          <p class="eyebrow">서비스 계정</p>
          <h2>{{ title }}</h2>
        </div>
      </div>

      <div class="segmented auth-mode" role="tablist" aria-label="인증 방식 선택">
        <button
          id="login-tab"
          role="tab"
          type="button"
          :class="{ active: mode === 'login' }"
          :aria-selected="mode === 'login'"
          aria-controls="auth-form-panel"
          @click="switchMode('login')"
        >
          로그인
        </button>
        <button
          id="register-tab"
          role="tab"
          type="button"
          :class="{ active: mode === 'register' }"
          :aria-selected="mode === 'register'"
          aria-controls="auth-form-panel"
          @click="switchMode('register')"
        >
          계정 만들기
        </button>
      </div>

      <div
        id="auth-form-panel"
        role="tabpanel"
        :aria-labelledby="isRegistering ? 'register-tab' : 'login-tab'"
        class="auth-form-fields"
      >
        <p v-if="formError" class="error-message" role="alert" aria-live="polite">
          {{ formError }}
        </p>

        <p v-if="validationError" class="error-message" role="alert" aria-live="assertive">
          {{ validationError }}
        </p>

        <label v-if="isRegistering" for="name">
          이름
          <input
            id="name"
            ref="nameInput"
            v-model="form.name"
            autocomplete="name"
            :aria-invalid="Boolean(fieldErrors.name)"
            aria-describedby="name-error"
          />
          <small v-if="fieldErrors.name" id="name-error" class="field-error" role="alert">{{ fieldErrors.name }}</small>
        </label>

        <label for="email">
          이메일
          <input
            id="email"
            ref="emailInput"
            v-model="form.email"
            type="email"
            autocomplete="email"
            inputmode="email"
            :aria-invalid="Boolean(fieldErrors.email)"
            aria-describedby="email-error"
          />
          <small v-if="fieldErrors.email" id="email-error" class="field-error" role="alert">{{ fieldErrors.email }}</small>
        </label>

        <label for="password">
          비밀번호
          <span class="password-field">
            <input
              id="password"
              ref="passwordInput"
              v-model="form.password"
              :type="showPassword ? 'text' : 'password'"
              :autocomplete="isRegistering ? 'new-password' : 'current-password'"
              :aria-invalid="Boolean(fieldErrors.password)"
              aria-describedby="password-hint password-error"
            />
            <button
              class="icon-button"
              type="button"
              :title="showPassword ? '비밀번호 숨기기' : '비밀번호 보기'"
              :aria-label="showPassword ? '비밀번호 숨기기' : '비밀번호 보기'"
              @click="showPassword = !showPassword"
            >
              <EyeOff v-if="showPassword" :size="18" />
              <Eye v-else :size="18" />
            </button>
          </span>
          <small id="password-hint" class="hint">브라우저 비밀번호 관리자를 사용할 수 있습니다.</small>
          <small v-if="fieldErrors.password" id="password-error" class="field-error" role="alert">{{ fieldErrors.password }}</small>
        </label>

        <button class="button primary" type="submit" :disabled="submitting">
          <Loader2 v-if="submitting" :size="18" class="spin" />
          <UserPlus v-else-if="isRegistering" :size="18" />
          <LogIn v-else :size="18" />
          {{ submitLabel }}
        </button>
      </div>
    </form>
  </section>
</template>
