<template>
  <el-drawer v-model="visible" title="来源详情" direction="rtl" size="400px">
    <template v-if="source">
      <el-descriptions :column="1" border>
        <el-descriptions-item label="文件路径">{{ source.source }}</el-descriptions-item>
        <el-descriptions-item label="文件类型">{{ source.doc_type }}</el-descriptions-item>
        <el-descriptions-item label="页码">{{ source.page_number ?? '-' }}</el-descriptions-item>
        <el-descriptions-item label="章节">{{ source.section_header ?? '-' }}</el-descriptions-item>
        <el-descriptions-item label="分块索引">{{ source.chunk_index }}</el-descriptions-item>
        <el-descriptions-item label="相关度">
          <el-progress :percentage="Number((source.score * 100).toFixed(1))" :stroke-width="16" />
        </el-descriptions-item>
      </el-descriptions>
    </template>
  </el-drawer>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import type { SourceReference } from '../api'

const props = defineProps<{ source: SourceReference | null }>()
const visible = ref(false)

watch(() => props.source, (val) => {
  visible.value = val !== null
})
</script>
