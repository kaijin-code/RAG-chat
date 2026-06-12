<template>
  <el-card shadow="hover" style="margin-bottom: 16px;">
    <template #header>上传文档</template>
    <el-upload
      drag
      :auto-upload="false"
      :on-change="handleChange"
      :limit="1"
      accept=".pdf,.md,.markdown,.txt,.text"
    >
      <el-icon style="font-size: 48px; color: #909399;"><UploadFilled /></el-icon>
      <div>拖拽文件到此处，或点击上传</div>
      <template #tip>
        <div style="color: #909399; font-size: 12px;">支持 PDF、Markdown、TXT 格式</div>
      </template>
    </el-upload>
    <el-button
      type="primary"
      :loading="uploading"
      :disabled="!selectedFile"
      style="margin-top: 12px;"
      @click="handleUpload"
    >
      {{ uploading ? '导入中...' : '开始导入' }}
    </el-button>
  </el-card>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { UploadFilled } from '@element-plus/icons-vue'
import type { UploadFile } from 'element-plus'
import { uploadFile } from '../api'
import type { IngestResult } from '../api'
import { ElMessage } from 'element-plus'

const emit = defineEmits<{ uploaded: [result: IngestResult] }>()

const selectedFile = ref<File | null>(null)
const uploading = ref(false)

function handleChange(file: UploadFile) {
  selectedFile.value = file.raw ?? null
}

async function handleUpload() {
  if (!selectedFile.value) return
  uploading.value = true
  try {
    const result = await uploadFile(selectedFile.value)
    if (result.errors.length > 0) {
      ElMessage.warning(`导入完成，但有 ${result.errors.length} 个警告`)
    } else {
      ElMessage.success(`成功导入 ${result.files} 个文件，共 ${result.chunks} 个分块`)
    }
    emit('uploaded', result)
    selectedFile.value = null
  } catch (err: any) {
    ElMessage.error(err.message || '上传失败')
  } finally {
    uploading.value = false
  }
}
</script>
