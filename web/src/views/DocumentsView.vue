<template>
  <div style="height: 100%; display: flex; flex-direction: column;">
    <StatsCard :stats="stats" />

    <FileUpload @uploaded="refresh" />

    <el-card shadow="hover">
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center;">
          文档列表
          <el-button size="small" @click="refresh" :loading="loading">刷新</el-button>
        </div>
      </template>
      <el-table :data="documents" v-loading="loading" style="width: 100%;">
        <el-table-column prop="source" label="来源" min-width="300" show-overflow-tooltip />
        <el-table-column prop="doc_type" label="类型" width="100" />
        <el-table-column prop="chunks" label="分块数" width="100" />
        <el-table-column label="操作" width="100">
          <template #default="{ row }">
            <el-popconfirm
              title="确定删除此文档？"
              confirm-button-text="删除"
              cancel-button-text="取消"
              @confirm="handleDelete(row.source)"
            >
              <template #reference>
                <el-button type="danger" size="small" text>删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { fetchDocuments, fetchStats, deleteDocument } from '../api'
import type { DocumentInfo, StatsInfo } from '../api'
import { ElMessage } from 'element-plus'
import StatsCard from '../components/StatsCard.vue'
import FileUpload from '../components/FileUpload.vue'

const documents = ref<DocumentInfo[]>([])
const stats = ref<StatsInfo | null>(null)
const loading = ref(false)

async function refresh() {
  loading.value = true
  try {
    const [docs, st] = await Promise.all([fetchDocuments(), fetchStats()])
    documents.value = docs
    stats.value = st
  } catch (err: any) {
    ElMessage.error(err.message || '加载失败')
  } finally {
    loading.value = false
  }
}

async function handleDelete(source: string) {
  try {
    await deleteDocument(source)
    ElMessage.success('删除成功')
    await refresh()
  } catch (err: any) {
    ElMessage.error(err.message || '删除失败')
  }
}

onMounted(refresh)
</script>
