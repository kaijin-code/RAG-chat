<template>
  <div style="display: flex; gap: 8px; padding: 16px; border-top: 1px solid #e4e7ed; background: #fff;">
    <el-input
      v-model="input"
      placeholder="输入问题..."
      :disabled="disabled"
      @keyup.enter="handleSend"
      autofocus
      size="large"
    />
    <el-button
      type="primary"
      size="large"
      :disabled="disabled || !input.trim()"
      :loading="disabled"
      @click="handleSend"
    >
      发送
    </el-button>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'

const props = defineProps<{ disabled?: boolean }>()
const emit = defineEmits<{ send: [question: string] }>()

const input = ref('')

function handleSend() {
  const q = input.value.trim()
  if (!q || props.disabled) return
  emit('send', q)
  input.value = ''
}
</script>
