<script setup lang="ts">
import type { AnalysisDetail } from '../types'

defineProps<{
  analysis: AnalysisDetail
}>()
</script>

<template>
  <section class="stack">
    <div class="section-head">
      <div>
        <p class="eyebrow">1. 역량 비교</p>
        <h3>공고 원문과 내 정보 비교 결과</h3>
      </div>
    </div>

    <div v-if="analysis.status === 'failed'" class="error-message">
      {{ analysis.failure_message || 'AI 분석에 실패했습니다.' }}
    </div>
    <div v-else class="result-summary">
      <h3>{{ analysis.summary }}</h3>
      <p>{{ analysis.recommendation }}</p>
    </div>

    <div class="split">
      <section class="panel">
        <h3>공고에서 중요한 역량</h3>
        <div v-if="!analysis.required_skills.length" class="muted-box">아직 표시할 역량이 없습니다.</div>
        <div v-for="skill in analysis.required_skills" :key="skill.id" class="metric-row">
          <span>
            <strong>{{ skill.name }}</strong>
            <small>{{ skill.evidence }}</small>
          </span>
          <meter
            min="0"
            max="5"
            :value="skill.importance ?? 0"
            :aria-label="`${skill.name} 중요도`"
          ></meter>
        </div>
      </section>

      <section class="panel">
        <h3>내 정보에서 확인된 역량</h3>
        <div v-if="!analysis.user_skills.length" class="muted-box">내 정보에서 확인된 역량이 없습니다.</div>
        <div v-for="skill in analysis.user_skills" :key="skill.id" class="metric-row">
          <span>
            <strong>{{ skill.name }}</strong>
            <small>{{ skill.evidence }}</small>
          </span>
          <meter
            min="0"
            max="5"
            :value="skill.proficiency ?? 0"
            :aria-label="`${skill.name} 숙련도`"
          ></meter>
        </div>
      </section>
    </div>

    <section class="panel">
      <h3>우선 보완할 부분</h3>
      <div v-if="!analysis.skill_gaps.length" class="muted-box">보완할 부분이 아직 없습니다.</div>
      <div v-for="gap in analysis.skill_gaps" :key="gap.id" class="gap-row">
        <span class="rank">{{ gap.priority }}</span>
        <div>
          <strong>{{ gap.name }}</strong>
          <p>{{ gap.reason }}</p>
          <small>{{ gap.recommendation }}</small>
        </div>
      </div>
    </section>
  </section>
</template>
