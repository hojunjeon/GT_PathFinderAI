<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { RefreshCw } from '@lucide/vue'

import { ApiError, apiRequest, extractErrorMessage } from '../api/client'
import AnalysisResultPanel from '../components/AnalysisResultPanel.vue'
import InterviewPrepPanel from '../components/InterviewPrepPanel.vue'
import PlanPanel from '../components/PlanPanel.vue'
import { useAuthStore } from '../stores/auth'
import type {
  AnalysisDetail,
  AnswerDraft,
  InterviewPrep,
  InterviewQuestion,
  PreparationPlan,
} from '../types'

const route = useRoute()
const auth = useAuthStore()
const analysis = ref<AnalysisDetail | null>(null)
const plan = ref<PreparationPlan | null>(null)
const prep = ref<InterviewPrep | null>(null)
const loading = ref(false)
const planLoading = ref(false)
const interviewLoading = ref(false)
const errorMessage = ref('')
const planError = ref('')
const interviewError = ref('')
const generateImage = ref(false)

const processTypeLabels: Record<string, string> = {
  interview: '면접',
  coding_test: '코딩 테스트',
  job_test: '직무 테스트',
  assignment: '과제',
}

const analysisId = computed(() => Number(route.params.id))
const canGeneratePrep = computed(() => analysis.value?.status === 'completed')
const appliedProcessTypeLabels = computed(() =>
  (analysis.value?.input_snapshot?.process_types ?? []).map((type) => processTypeLabels[type] ?? type),
)
const analyzedPostingText = computed(() => (analysis.value?.job_posting?.raw_text ?? '').trim())
const prepDisabledReason = computed(() => {
  if (analysis.value?.status === 'failed') return '분석이 실패해 준비 자료를 만들 수 없습니다. 새 분석을 다시 실행해 주세요.'
  return '분석이 완료되면 준비 자료를 만들 수 있습니다.'
})

async function loadDetail() {
  if (!auth.isAuthenticated || loading.value) return
  loading.value = true
  errorMessage.value = ''
  try {
    analysis.value = await apiRequest<AnalysisDetail>(`/api/analyses/${analysisId.value}/`)
    await Promise.all([loadPlan(), loadInterviewPrep()])
  } catch (error) {
    errorMessage.value =
      extractErrorMessage((error as { payload?: unknown }).payload) || '분석 결과를 불러오지 못했습니다.'
  } finally {
    loading.value = false
  }
}

async function loadPlan() {
  planError.value = ''
  try {
    plan.value = await apiRequest<PreparationPlan>(`/api/analyses/${analysisId.value}/plans/`)
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      plan.value = null
      return
    }
    planError.value = extractErrorMessage((error as { payload?: unknown }).payload)
  }
}

async function loadInterviewPrep() {
  interviewError.value = ''
  try {
    const [questions, answerDrafts] = await Promise.all([
      apiRequest<InterviewQuestion[]>(`/api/analyses/${analysisId.value}/interview-questions/`),
      apiRequest<AnswerDraft[]>(`/api/analyses/${analysisId.value}/answer-drafts/`),
    ])
    prep.value =
      questions.length || answerDrafts.length
        ? { analysis_id: analysisId.value, questions, answer_drafts: answerDrafts }
        : null
  } catch (error) {
    interviewError.value = extractErrorMessage((error as { payload?: unknown }).payload)
  }
}

async function generatePlan() {
  if (!canGeneratePrep.value) return
  planLoading.value = true
  planError.value = ''
  try {
    plan.value = await apiRequest<PreparationPlan>(`/api/analyses/${analysisId.value}/plans/`, {
      method: 'POST',
      body: { generate_image: generateImage.value },
    })
  } catch (error) {
    planError.value =
      extractErrorMessage((error as { payload?: unknown }).payload) || '준비 플랜을 만들지 못했습니다.'
  } finally {
    planLoading.value = false
  }
}

async function generateInterviewPrep() {
  if (!canGeneratePrep.value) return
  interviewLoading.value = true
  interviewError.value = ''
  try {
    prep.value = await apiRequest<InterviewPrep>(`/api/analyses/${analysisId.value}/interview-prep/`, {
      method: 'POST',
      body: {},
    })
  } catch (error) {
    interviewError.value =
      extractErrorMessage((error as { payload?: unknown }).payload) || '면접 준비 자료를 만들지 못했습니다.'
  } finally {
    interviewLoading.value = false
  }
}

onMounted(() => {
  if (auth.hydrated && auth.isAuthenticated) loadDetail()
})

watch(
  () => [auth.hydrated, auth.isAuthenticated, analysisId.value],
  ([hydrated, isAuthenticated]) => {
    if (hydrated && isAuthenticated) loadDetail()
  },
)
</script>

<template>
  <section v-if="!auth.isAuthenticated" class="empty-state action-empty">
    <h2>로그인이 필요합니다</h2>
    <RouterLink class="button primary" to="/login">로그인</RouterLink>
  </section>

  <section v-else class="stack">
    <div class="section-head">
      <div>
        <p class="eyebrow">분석 결과</p>
        <h2>{{ analysis?.summary || '분석 상세' }}</h2>
      </div>
      <button class="button subtle" :disabled="loading" @click="loadDetail">
        <RefreshCw :size="16" :class="{ spin: loading }" />
        새로고침
      </button>
    </div>
    <p v-if="errorMessage" class="error-message">{{ errorMessage }}</p>
    <div v-if="loading" class="status-panel">분석 결과를 불러오는 중입니다.</div>

    <template v-if="analysis">
      <section v-if="analyzedPostingText" class="panel prep-context">
        <p class="eyebrow">분석한 공고</p>
        <p class="hint">{{ analyzedPostingText }}</p>
      </section>
      <section v-if="appliedProcessTypeLabels.length" class="panel prep-context">
        <p class="eyebrow">준비 방향</p>
        <div class="tag-row" aria-label="분석에 반영된 준비 유형">
          <span v-for="label in appliedProcessTypeLabels" :key="label" class="tag">{{ label }}</span>
        </div>
      </section>
      <AnalysisResultPanel :analysis="analysis" />
      <PlanPanel
        v-model:generate-image="generateImage"
        :plan="plan"
        :loading="planLoading"
        :error-message="planError"
        :can-generate="canGeneratePrep"
        :disabled-reason="prepDisabledReason"
        @generate="generatePlan"
      />
      <InterviewPrepPanel
        :prep="prep"
        :loading="interviewLoading"
        :error-message="interviewError"
        :can-generate="canGeneratePrep"
        :disabled-reason="prepDisabledReason"
        @generate="generateInterviewPrep"
      />
    </template>
  </section>
</template>
