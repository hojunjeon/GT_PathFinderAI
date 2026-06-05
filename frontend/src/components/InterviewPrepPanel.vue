<script setup lang="ts">
import { Loader2, MessagesSquare } from '@lucide/vue'

import type { AnswerDraft, InterviewPrep, InterviewQuestion } from '../types'

defineProps<{
  prep: InterviewPrep | null
  loading: boolean
  errorMessage: string
  canGenerate: boolean
  disabledReason: string
}>()

const emit = defineEmits<{
  generate: []
}>()

function answerFor(prep: InterviewPrep, questionKey: string): AnswerDraft | undefined {
  return prep.answer_drafts.find((answer) => answer.question_key === questionKey)
}

function questionTopic(question: InterviewQuestion): string {
  return question.related_skill_name || '예상 질문'
}
</script>

<template>
  <section class="stack">
    <div class="section-head">
      <div>
        <p class="eyebrow">3. 면접 준비</p>
        <h3>예상 질문과 답변 초안</h3>
      </div>
      <button class="button primary" :disabled="loading || !canGenerate" @click="emit('generate')">
        <Loader2 v-if="loading" :size="16" class="spin" />
        <MessagesSquare v-else :size="16" />
        {{ prep ? '면접 자료 다시 보기' : '면접 자료 만들기' }}
      </button>
    </div>
    <p v-if="!canGenerate" class="muted-box">{{ disabledReason }}</p>
    <p v-if="errorMessage" class="error-message">{{ errorMessage }}</p>

    <div v-if="loading" class="status-panel">면접 준비 자료를 만드는 중입니다.</div>
    <div v-else-if="!prep" class="empty-state action-empty">
      <h3>아직 면접 자료가 없습니다.</h3>
      <p>분석이 완료되면 내 프로젝트 경험을 바탕으로 예상 질문과 답변 초안을 만들 수 있습니다.</p>
      <button class="button primary" :disabled="!canGenerate" @click="emit('generate')">면접 자료 만들기</button>
    </div>
    <div v-else class="question-list">
      <article v-for="question in prep.questions" :key="question.question_id" class="panel">
        <p class="eyebrow">{{ questionTopic(question) }}</p>
        <h3>{{ question.question }}</h3>
        <p>{{ question.intent }}</p>
        <div class="answer-box">
          <strong>답변 초안</strong>
          <p>{{ answerFor(prep, question.question_key)?.draft || '아직 답변 초안이 없습니다.' }}</p>
        </div>
      </article>
    </div>
  </section>
</template>
