<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { FilePlus2, RefreshCw } from '@lucide/vue'

import { apiRequest, extractErrorMessage } from '../api/client'
import { useAuthStore } from '../stores/auth'
import type { AnalysisSummary, JobPosting } from '../types'

const auth = useAuthStore()
const jobs = ref<JobPosting[]>([])
const analyses = ref<AnalysisSummary[]>([])
const loading = ref(false)
const errorMessage = ref('')
const loaded = ref(false)

const completedAnalyses = computed(() => analyses.value.filter((analysis) => analysis.status === 'completed').length)
const pendingAnalyses = computed(() => analyses.value.filter((analysis) => analysis.status !== 'completed').length)

function formatDate(value: string): string {
  return new Date(value).toLocaleString('ko-KR', {
    dateStyle: 'short',
    timeStyle: 'short',
  })
}

function statusLabel(status: string): string {
  if (status === 'completed') return '분석 완료'
  if (status === 'failed') return '분석 실패'
  return '분석 중'
}

function analysisTitle(analysis: AnalysisSummary): string {
  return analysis.summary || '분석 준비 중'
}

function postingPreview(job: JobPosting): string {
  const compactText = job.raw_text.replace(/\s+/g, ' ').trim()
  if (!compactText) return '공고 원문 없음'
  return compactText.length > 72 ? `${compactText.slice(0, 72)}...` : compactText
}

async function loadDashboard() {
  if (!auth.isAuthenticated) return
  loading.value = true
  errorMessage.value = ''
  try {
    const [jobData, analysisData] = await Promise.all([
      apiRequest<JobPosting[]>('/api/job-postings/'),
      apiRequest<AnalysisSummary[]>('/api/analyses/'),
    ])
    jobs.value = jobData
    analyses.value = analysisData
    loaded.value = true
  } catch (error) {
    errorMessage.value =
      extractErrorMessage((error as { payload?: unknown }).payload) || '대시보드를 불러오지 못했습니다.'
  } finally {
    loading.value = false
  }
}

function clearDashboard() {
  jobs.value = []
  analyses.value = []
  errorMessage.value = ''
  loaded.value = false
}

onMounted(() => {
  if (auth.hydrated && auth.isAuthenticated) {
    loadDashboard()
  }
})

watch(
  () => [auth.hydrated, auth.isAuthenticated],
  ([hydrated, isAuthenticated], previous) => {
    if (!hydrated) return
    if (!isAuthenticated) {
      clearDashboard()
      return
    }
    const wasAuthenticated = previous?.[1]
    if (!wasAuthenticated || !loaded.value) {
      loadDashboard()
    }
  },
)
</script>

<template>
  <section v-if="!auth.hydrated" class="status-panel">
    로그인 상태를 확인하고 있습니다.
  </section>

  <section v-else-if="!auth.isAuthenticated" class="empty-state action-empty">
    <p class="eyebrow">로그인이 필요합니다</p>
    <h2>서비스 계정으로 분석 작업을 이어가세요</h2>
    <p>내 정보, 채용 분석, 전형 준비 자료는 로그인 후 안전하게 관리됩니다.</p>
    <RouterLink class="button primary" to="/login">로그인하러 가기</RouterLink>
  </section>

  <section v-else class="page-grid">
    <div class="section-head wide">
      <div>
        <p class="eyebrow">대시보드</p>
        <h2>오늘 이어갈 준비</h2>
      </div>
      <div class="toolbar">
        <button class="button subtle" :disabled="loading" @click="loadDashboard">
          <RefreshCw :size="16" :class="{ spin: loading }" />
          새로고침
        </button>
        <RouterLink class="button primary" to="/analyses/new">
          <FilePlus2 :size="16" />
          새 분석
        </RouterLink>
      </div>
    </div>

    <section v-if="errorMessage" class="empty-state action-empty wide" role="alert">
      <p class="eyebrow">불러오기 실패</p>
      <h2>대시보드 데이터를 불러오지 못했습니다.</h2>
      <p>{{ errorMessage }}</p>
      <button class="button primary" :disabled="loading" @click="loadDashboard">
        <RefreshCw :size="16" :class="{ spin: loading }" />
        다시 시도
      </button>
    </section>

    <section v-else-if="loading && !loaded" class="status-panel wide">
      대시보드 데이터를 불러오는 중입니다.
    </section>

    <template v-else>
      <section class="summary-grid wide" aria-label="작업 요약">
        <div class="summary-card">
          <span>{{ analyses.length }}</span>
          <strong>전체 분석</strong>
          <small>공고 원문과 내 정보 기준 분석</small>
        </div>
        <div class="summary-card">
          <span>{{ completedAnalyses }}</span>
          <strong>완료</strong>
          <small>바로 확인 가능한 결과</small>
        </div>
        <div class="summary-card">
          <span>{{ pendingAnalyses }}</span>
          <strong>진행 필요</strong>
          <small>실패 또는 생성 중인 작업</small>
        </div>
        <div class="summary-card">
          <span>{{ jobs.length }}</span>
          <strong>등록 공고</strong>
          <small>로드맵에 사용한 공고 원문</small>
        </div>
      </section>

      <section class="panel">
        <div class="section-head compact">
          <h3>최근 분석</h3>
          <RouterLink class="text-link" to="/analyses/new">추가하기</RouterLink>
        </div>
        <div v-if="loaded && !analyses.length" class="muted-box">
          아직 분석이 없습니다. 모집공고 원문을 붙여 넣으면 내 정보와 비교해 분석을 시작합니다.
        </div>
        <template v-else>
          <RouterLink
            v-for="analysis in analyses"
            :key="analysis.analysis_id"
            class="list-row"
            :to="`/analyses/${analysis.analysis_id}`"
          >
            <span>
              <strong>{{ analysisTitle(analysis) }}</strong>
              <small>{{ statusLabel(analysis.status) }} · {{ formatDate(analysis.created_at) }}</small>
            </span>
          </RouterLink>
        </template>
      </section>

      <section class="panel">
        <div class="section-head compact">
          <h3>분석에 사용한 공고</h3>
        </div>
        <div v-if="loaded && !jobs.length" class="muted-box">
          등록한 공고가 없습니다. 새 분석에서 모집공고 원문을 붙여 넣어 주세요.
        </div>
        <template v-else>
          <div v-for="job in jobs" :key="job.id" class="list-row">
            <span>
              <strong>공고 원문</strong>
              <small>{{ postingPreview(job) }}</small>
            </span>
          </div>
        </template>
      </section>
    </template>
  </section>
</template>
