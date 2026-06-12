<template>
  <el-card shadow="hover" style="margin-bottom: 16px;">
    <template #header>知识库统计</template>
    <el-row :gutter="20">
      <el-col :span="6">
        <el-statistic title="文档总数" :value="stats?.total_documents ?? 0" />
      </el-col>
      <el-col :span="6">
        <el-statistic title="分块总数" :value="stats?.total_chunks ?? 0" />
      </el-col>
      <el-col :span="6">
        <el-statistic title="集合名称" :value="stats?.collection ?? '-'" />
      </el-col>
      <el-col :span="6">
        <el-statistic title="存储路径" :value="stats?.persist_dir ?? '-'" />
      </el-col>
    </el-row>
  </el-card>
</template>

<script setup lang="ts">
import type { StatsInfo } from '../api'

defineProps<{ stats: StatsInfo | null }>()
</script>
