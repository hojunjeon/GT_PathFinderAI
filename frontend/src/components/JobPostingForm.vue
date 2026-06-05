<script setup lang="ts">
defineProps<{
  disabled?: boolean
}>()

const model = defineModel<{
  raw_text: string
}>({ required: true })
</script>

<template>
  <section class="panel form-grid">
    <label class="wide">
      모집공고 원문
      <textarea
        v-model="model.raw_text"
        :disabled="disabled"
        required
        rows="9"
        placeholder="담당업무, 자격요건, 우대사항, 전형 절차를 붙여 넣어 주세요."
      />
      <small class="field-help">이 내용이 역량 비교와 4주 준비 플랜의 기준이 됩니다.</small>
    </label>
  </section>
</template>
