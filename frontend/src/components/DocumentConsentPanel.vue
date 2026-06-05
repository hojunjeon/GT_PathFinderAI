<script setup lang="ts">
defineProps<{
  enabled: boolean
  hasOriginals: boolean
}>()

const emit = defineEmits<{
  'update:enabled': [value: boolean]
}>()
</script>

<template>
  <div class="consent-panel" :class="{ active: enabled }">
    <label class="checkbox-row">
      <input
        type="checkbox"
        :checked="enabled"
        :disabled="!hasOriginals"
        @change="emit('update:enabled', ($event.target as HTMLInputElement).checked)"
      />
      <span>
        이력서와 자기소개서 원문 저장에 동의합니다.
        <small>저장된 원문은 맞춤 분석과 전형 준비 자료를 만들 때만 사용됩니다.</small>
      </span>
    </label>
  </div>
</template>
