<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Loader2, Sparkles, UserRound } from '@lucide/vue'

import { apiRequest, extractErrorMessage } from '../api/client'
import JobPostingForm from '../components/JobPostingForm.vue'
import { useAuthStore } from '../stores/auth'
import type { AnalysisDetail, JobPosting } from '../types'

const router = useRouter()
const auth = useAuthStore()
const submitting = ref(false)
const errorMessage = ref('')

const job = ref({
  raw_text: '',
})

const processTypeLabels: Record<string, string> = {
  interview: '면접',
  coding_test: '코딩 테스트',
  job_test: '직무 테스트',
  assignment: '과제',
}
const allowedProcessTypes = new Set(Object.keys(processTypeLabels))

const profileSummary = computed(() => {
  const profile = auth.profile
  if (!profile) return '내 정보가 아직 없습니다.'
  const processLabels = selectedProcessTypes.value.map((type) => processTypeLabels[type])
  const parts = [
    profile.tech_stacks.length ? `기술 ${profile.tech_stacks.length}개` : '',
    profile.project_experiences.length ? `프로젝트 ${profile.project_experiences.length}개` : '',
    processLabels.length ? `준비 유형 ${processLabels.join(', ')}` : '',
  ].filter(Boolean)
  return parts.length ? parts.join(' · ') : '내 정보에서 기술, 프로젝트, 준비 유형을 채워 주세요.'
})

const selectedProcessTypes = computed(() =>
  (auth.profile?.preferred_process_types ?? []).filter((type) => allowedProcessTypes.has(type)),
)

async function submitAnalysis() {
  if (!job.value.raw_text.trim()) {
    errorMessage.value = '모집공고 원문을 입력해 주세요.'
    return
  }
  if (!selectedProcessTypes.value.length) {
    errorMessage.value = '내 정보에서 집중할 준비 유형을 먼저 선택해 주세요.'
    return
  }
  submitting.value = true
  errorMessage.value = ''
  try {
    const createdJob = await apiRequest<JobPosting>('/api/job-postings/', {
      method: 'POST',
      body: { raw_text: job.value.raw_text },
    })
    const analysis = await apiRequest<AnalysisDetail>('/api/analyses/', {
      method: 'POST',
      body: {
        job_posting_id: createdJob.id,
        process_types: selectedProcessTypes.value,
      },
    })
    router.push(`/analyses/${analysis.analysis_id}`)
  } catch (error) {
    errorMessage.value =
      extractErrorMessage((error as { payload?: unknown }).payload) || '분석을 시작하지 못했습니다.'
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section v-if="!auth.isAuthenticated" class="empty-state action-empty">
    <h2>로그인이 필요합니다.</h2>
    <RouterLink class="button primary" to="/login">로그인</RouterLink>
  </section>

  <form v-else class="stack" @submit.prevent="submitAnalysis">
    <div class="section-head">
      <div>
        <p class="eyebrow">새 분석</p>
        <h2>공고 원문만 붙여 넣으면 바로 분석합니다.</h2>
      </div>
      <button class="button primary" type="submit" :disabled="submitting">
        <Loader2 v-if="submitting" :size="16" class="spin" />
        <Sparkles v-else :size="16" />
        분석 시작
      </button>
    </div>

    <p v-if="errorMessage" class="error-message">{{ errorMessage }}</p>

    <JobPostingForm v-model="job" :disabled="submitting" />

    <section class="panel profile-check">
      <div>
        <p class="eyebrow">내 프로필로 비교</p>
        <h3>내 정보와 공고 원문을 비교해 로드맵을 만듭니다.</h3>
        <p class="hint">{{ profileSummary }}</p>
      </div>
      <RouterLink class="button subtle" to="/profile">
        <UserRound :size="16" />
        내 정보 수정
      </RouterLink>
    </section>
  </form>
</template>
