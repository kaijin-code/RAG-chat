<template>
  <div class="chat-message" :class="{ user: role === 'user' }">
    <div class="avatar">
      <el-tag :type="role === 'user' ? 'primary' : 'success'" size="small" round>
        {{ role === 'user' ? '您' : 'AI' }}
      </el-tag>
    </div>
    <div class="content">
      <div v-if="role === 'user'" class="text">{{ content }}</div>
      <div v-else class="text markdown-body" v-html="renderedContent"></div>
      <div v-if="streaming" class="cursor">|</div>
      <div v-if="sources.length > 0 && !streaming" class="sources">
        <el-divider content-position="left">引用来源</el-divider>
        <div v-for="(src, idx) in sources" :key="idx" class="source-item" @click="$emit('select-source', src)">
          <el-tag size="small" type="info">[{{ idx + 1 }}]</el-tag>
          <span class="source-name">{{ getFileName(src.source) }}</span>
          <span v-if="src.page_number" class="source-detail">第{{ src.page_number }}页</span>
          <span v-if="src.section_header" class="source-detail">{{ src.section_header }}</span>
          <span class="source-score">{{ (src.score * 100).toFixed(1) }}%</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import type { SourceReference } from '../api'

const props = defineProps<{
  role: 'user' | 'assistant'
  content: string
  sources: SourceReference[]
  streaming?: boolean
}>()

defineEmits<{ 'select-source': [source: SourceReference] }>()

const renderedContent = computed(() => {
  const raw = marked.parse(props.content, { async: false }) as string
  return DOMPurify.sanitize(raw)
})

function getFileName(path: string): string {
  return path.split(/[/\\]/).pop() || path
}
</script>

<style scoped>
.chat-message {
  display: flex;
  gap: 12px;
  padding: 16px 20px;
}
.chat-message.user {
  background: #f5f7fa;
}
.avatar {
  flex-shrink: 0;
  padding-top: 2px;
}
.content {
  flex: 1;
  min-width: 0;
  position: relative;
}
.text {
  line-height: 1.7;
  word-break: break-word;
}
.cursor {
  display: inline-block;
  animation: blink 1s step-end infinite;
  font-weight: bold;
  color: #409eff;
}
@keyframes blink {
  50% { opacity: 0; }
}
.sources {
  margin-top: 12px;
}
.source-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 0;
  cursor: pointer;
  font-size: 13px;
}
.source-item:hover {
  color: #409eff;
}
.source-name {
  font-weight: 500;
}
.source-detail {
  color: #909399;
  font-size: 12px;
}
.source-score {
  margin-left: auto;
  color: #67c23a;
  font-size: 12px;
}
</style>
