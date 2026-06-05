<script setup lang="ts">
import { Image, Loader2 } from '@lucide/vue'

import type { PreparationPlan } from '../types'

defineProps<{
  plan: PreparationPlan | null
  loading: boolean
  errorMessage: string
  generateImage: boolean
  canGenerate: boolean
  disabledReason: string
}>()

const emit = defineEmits<{
  generate: []
  'update:generateImage': [value: boolean]
}>()
</script>

<template>
  <section class="stack">
    <div class="section-head">
      <div>
        <p class="eyebrow">2. 준비 플랜</p>
        <h3>4주 맞춤 준비 계획</h3>
      </div>
      <div class="toolbar">
        <label class="toggle-row">
          <input
            type="checkbox"
            :checked="generateImage"
            :disabled="!canGenerate"
            @change="emit('update:generateImage', ($event.target as HTMLInputElement).checked)"
          />
          <span><Image :size="16" />이미지 함께 만들기</span>
        </label>
        <button class="button primary" :disabled="loading || !canGenerate" @click="emit('generate')">
          <Loader2 v-if="loading" :size="16" class="spin" />
          {{ plan ? '플랜 다시 보기' : '플랜 만들기' }}
        </button>
      </div>
    </div>
    <p v-if="!canGenerate" class="muted-box">{{ disabledReason }}</p>
    <p v-if="errorMessage" class="error-message">{{ errorMessage }}</p>

    <div v-if="loading" class="status-panel">준비 플랜을 만드는 중입니다.</div>
    <div v-else-if="!plan" class="empty-state action-empty">
      <h3>아직 준비 플랜이 없습니다.</h3>
      <p>분석이 완료되면 4주 동안 무엇을 준비할지 계획을 만들 수 있습니다.</p>
      <button class="button primary" :disabled="!canGenerate" @click="emit('generate')">플랜 만들기</button>
    </div>
    <div v-else class="panel">
      <div class="plan-header">
        <span>
          <h3>{{ plan.title }}</h3>
          <small>{{ plan.summary }}</small>
        </span>
        <img v-if="plan.image_url" :src="plan.image_url" alt="준비 플랜 이미지" />
      </div>
      <div class="task-grid">
        <div v-for="task in plan.tasks" :key="task.id" class="task-card">
          <small>{{ task.week_no }}주차 / {{ task.day_no }}일차</small>
          <strong>{{ task.title }}</strong>
          <p>{{ task.description }}</p>
        </div>
      </div>
    </div>
  </section>
</template>
