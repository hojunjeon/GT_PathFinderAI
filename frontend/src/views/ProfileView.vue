<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { FileText, Plus, Save, Trash2 } from '@lucide/vue'

import { apiRequest, extractErrorMessage } from '../api/client'
import DocumentConsentPanel from '../components/DocumentConsentPanel.vue'
import { useAuthStore } from '../stores/auth'
import type { ProjectExperience, UserProfile } from '../types'

interface ProjectForm {
  project_name: string
  role: string
  summary: string
  tech_stacks: string
}

const auth = useAuthStore()
const loadingProfile = ref(false)
const saving = ref(false)
const deleting = ref(false)
const errorMessage = ref('')
const successMessage = ref('')
const consentEnabled = ref(false)
const projects = ref<ProjectForm[]>([blankProject()])

const processOptions = [
  { value: 'interview', label: '면접' },
  { value: 'coding_test', label: '코딩 테스트' },
  { value: 'job_test', label: '직무 테스트' },
  { value: 'assignment', label: '과제' },
]
const allowedProcessTypes = new Set(processOptions.map((option) => option.value))

const form = reactive({
  tech_stacks: '',
  desired_roles: '',
  desired_companies: '',
  desired_industries: '',
  career_level: '',
  preferred_process_types: [] as string[],
  portfolio_url: '',
  github_url: '',
  resume_text: '',
  cover_letter_text: '',
})

function blankProject(): ProjectForm {
  return {
    project_name: '',
    role: '',
    summary: '',
    tech_stacks: '',
  }
}

const hasNewOriginals = computed(() => Boolean(form.resume_text || form.cover_letter_text))
const hasStoredDocuments = computed(
  () => Boolean(auth.profile?.has_resume_text || auth.profile?.has_cover_letter_text),
)
const missingDocumentConsent = computed(() => hasNewOriginals.value && !consentEnabled.value)
const canSave = computed(() => !loadingProfile.value && !saving.value && !missingDocumentConsent.value)
const initials = computed(() => {
  const source = auth.profile?.name || auth.profile?.email || 'P'
  return source.slice(0, 1).toUpperCase()
})
const updatedAt = computed(() => {
  if (!auth.profile?.updated_at) return '아직 저장 전'
  return new Date(auth.profile.updated_at).toLocaleString('ko-KR', {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
})

function fillProfileForm(profile: UserProfile, includeDocuments = false) {
  form.tech_stacks = profile.tech_stacks.join(', ')
  form.desired_roles = profile.desired_roles.join(', ')
  form.desired_companies = profile.desired_companies.join(', ')
  form.desired_industries = profile.desired_industries.join(', ')
  form.career_level = profile.career_level
  form.preferred_process_types = profile.preferred_process_types.filter((type) =>
    allowedProcessTypes.has(type),
  )
  form.portfolio_url = profile.portfolio_url
  form.github_url = profile.github_url

  if (includeDocuments) {
    form.resume_text = profile.resume_text ?? ''
    form.cover_letter_text = profile.cover_letter_text ?? ''
    consentEnabled.value = Boolean(
      profile.document_storage_consented && (form.resume_text || form.cover_letter_text),
    )
  }

  projects.value = profile.project_experiences.length
    ? profile.project_experiences.map((project) => ({
        project_name: project.project_name ?? '',
        role: project.role ?? '',
        summary: project.summary ?? '',
        tech_stacks: (project.tech_stacks ?? []).join(', '),
      }))
    : [blankProject()]
}

watch(
  () => auth.profile,
  (profile) => {
    if (profile) fillProfileForm(profile)
  },
  { immediate: true },
)

async function loadProfileDetail() {
  if (!auth.isAuthenticated || loadingProfile.value) return
  loadingProfile.value = true
  errorMessage.value = ''
  try {
    const profile = await apiRequest<UserProfile>('/api/profile/')
    if (profile) fillProfileForm(profile, true)
  } catch (error) {
    errorMessage.value =
      extractErrorMessage((error as { payload?: unknown }).payload) || '내 정보를 불러오지 못했습니다.'
  } finally {
    loadingProfile.value = false
  }
}

function toList(value: string): string[] {
  return value
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean)
}

function projectExperiences(): ProjectExperience[] {
  return projects.value
    .filter((project) => project.project_name || project.summary || project.role)
    .map((project) => ({
      project_name: project.project_name,
      summary: project.summary,
      role: project.role,
      tech_stacks: toList(project.tech_stacks),
    }))
}

function addProject() {
  projects.value.push(blankProject())
}

function removeProject(index: number) {
  projects.value.splice(index, 1)
  if (!projects.value.length) projects.value.push(blankProject())
}

async function saveProfile() {
  if (missingDocumentConsent.value) {
    errorMessage.value = '원문을 저장하려면 먼저 명시적으로 동의해야 합니다.'
    return
  }
  saving.value = true
  errorMessage.value = ''
  successMessage.value = ''
  try {
    const payload: Record<string, unknown> = {
      tech_stacks: toList(form.tech_stacks),
      project_experiences: projectExperiences(),
      desired_roles: toList(form.desired_roles),
      desired_companies: toList(form.desired_companies),
      desired_industries: toList(form.desired_industries),
      career_level: form.career_level,
      preferred_process_types: form.preferred_process_types.filter((type) =>
        allowedProcessTypes.has(type),
      ),
      portfolio_url: form.portfolio_url,
      github_url: form.github_url,
    }
    if (hasNewOriginals.value) {
      payload.resume_text = form.resume_text
      payload.cover_letter_text = form.cover_letter_text
      payload.document_storage_consented = consentEnabled.value
    }
    const updatedProfile = await apiRequest<UserProfile>('/api/profile/', {
      method: 'PATCH',
      body: payload,
    })
    await auth.hydrate()
    if (updatedProfile) fillProfileForm(updatedProfile, true)
    successMessage.value = '내 정보가 저장되었습니다.'
  } catch (error) {
    errorMessage.value =
      extractErrorMessage((error as { payload?: unknown }).payload) || '내 정보를 저장하지 못했습니다.'
  } finally {
    saving.value = false
  }
}

async function deleteDocuments() {
  deleting.value = true
  errorMessage.value = ''
  successMessage.value = ''
  try {
    await apiRequest<void>('/api/profile/documents/', { method: 'DELETE' })
    await auth.hydrate()
    form.resume_text = ''
    form.cover_letter_text = ''
    consentEnabled.value = false
    successMessage.value = '저장된 문서를 삭제했습니다.'
  } catch (error) {
    errorMessage.value =
      extractErrorMessage((error as { payload?: unknown }).payload) || '문서를 삭제하지 못했습니다.'
  } finally {
    deleting.value = false
  }
}

onMounted(loadProfileDetail)
</script>

<template>
  <section v-if="!auth.isAuthenticated" class="empty-state action-empty">
    <h2>로그인이 필요합니다</h2>
    <RouterLink class="button primary" to="/login">로그인</RouterLink>
  </section>

  <form v-else class="stack" @submit.prevent="saveProfile">
    <section class="profile-hero panel">
      <div class="profile-avatar">{{ initials }}</div>
      <div>
        <p class="eyebrow">내 정보</p>
        <h2>내 프로필</h2>
        <p class="hint">{{ auth.profile?.email }}</p>
        <small>마지막 저장 {{ updatedAt }}</small>
      </div>
      <button class="button primary" :disabled="!canSave" type="submit">
        <Save :size="16" />
        저장
      </button>
    </section>

    <p v-if="errorMessage" class="error-message">{{ errorMessage }}</p>
    <p v-if="successMessage" class="success-message">{{ successMessage }}</p>

    <section class="panel form-grid">
      <h3 class="wide">기본 정보</h3>
      <label>기술 스택<input v-model="form.tech_stacks" placeholder="Python, Django, Vue" /></label>
      <label>경력 수준<input v-model="form.career_level" placeholder="신입, 주니어, 3년차" /></label>
      <label>희망 직무<input v-model="form.desired_roles" placeholder="백엔드 개발자, AI 엔지니어" /></label>
      <label>관심 산업<input v-model="form.desired_industries" placeholder="핀테크, AI, 커머스" /></label>
      <label>희망 기업<input v-model="form.desired_companies" placeholder="삼성전자, 네이버" /></label>
    </section>

    <section class="panel form-grid">
      <div class="wide section-head compact">
        <h3>프로젝트 경험</h3>
        <button class="button subtle" type="button" @click="addProject">
          <Plus :size="16" />
          추가
        </button>
      </div>
      <div
        v-for="(project, index) in projects"
        :key="index"
        class="wide form-grid nested-form"
      >
        <div class="wide section-head compact">
          <strong>프로젝트 {{ index + 1 }}</strong>
          <button
            class="button danger"
            type="button"
            :disabled="projects.length === 1"
            @click="removeProject(index)"
          >
            <Trash2 :size="16" />
            삭제
          </button>
        </div>
        <label>프로젝트명<input v-model="project.project_name" placeholder="대표 프로젝트명" /></label>
        <label>역할<input v-model="project.role" placeholder="백엔드, 데이터 분석, 팀장" /></label>
        <label class="wide">프로젝트 요약<textarea v-model="project.summary" rows="5" /></label>
        <label class="wide">사용 기술<input v-model="project.tech_stacks" placeholder="Django, PostgreSQL, Docker" /></label>
      </div>
    </section>

    <section class="panel form-grid">
      <h3 class="wide">링크와 준비 선호</h3>
      <label>포트폴리오<input v-model="form.portfolio_url" placeholder="https://..." /></label>
      <label>GitHub<input v-model="form.github_url" placeholder="https://github.com/..." /></label>
      <fieldset class="wide segmented">
        <legend>집중할 준비 유형</legend>
        <label v-for="option in processOptions" :key="option.value">
          <input v-model="form.preferred_process_types" :value="option.value" type="checkbox" />
          <span>{{ option.label }}</span>
        </label>
        <p class="field-help">선택한 유형은 분석 뒤 준비 플랜과 면접/테스트 자료 생성 방향에 반영됩니다.</p>
      </fieldset>
    </section>

    <section class="panel form-grid">
      <div class="wide section-head compact">
        <div>
          <p class="eyebrow">문서 보관</p>
          <h3>이력서와 자기소개서</h3>
          <p class="hint">
            새 분석은 여기 저장된 내 정보와 문서를 공고 원문과 비교합니다.
          </p>
        </div>
        <button
          class="button danger"
          type="button"
          :disabled="deleting || !hasStoredDocuments"
          @click="deleteDocuments"
        >
          <Trash2 :size="16" />
          저장된 문서 삭제
        </button>
      </div>
      <div class="document-status wide">
        <span><FileText :size="16" /> 이력서 {{ auth.profile?.has_resume_text ? '저장됨' : '없음' }}</span>
        <span>자기소개서 {{ auth.profile?.has_cover_letter_text ? '저장됨' : '없음' }}</span>
      </div>
      <p v-if="loadingProfile" class="muted-box wide">저장된 이력서와 자기소개서를 불러오는 중입니다.</p>
      <label class="wide">이력서 원문<textarea v-model="form.resume_text" rows="6" /></label>
      <label class="wide">자기소개서 원문<textarea v-model="form.cover_letter_text" rows="6" /></label>
      <DocumentConsentPanel
        class="wide"
        :enabled="consentEnabled"
        :has-originals="hasNewOriginals"
        @update:enabled="consentEnabled = $event"
      />
    </section>
  </form>
</template>
