<template>
  <div v-if="!isLoggedIn && !loading" style="height: 100vh">
    <router-view />
  </div>
  <el-container v-else-if="loading" style="height: 100vh; display: flex; align-items: center; justify-content: center;">
    <el-text type="info">加载中...</el-text>
  </el-container>
  <el-container v-else style="height: 100vh">
    <el-header style="display: flex; align-items: center; border-bottom: 1px solid #e4e7ed; padding: 0 20px;">
      <h2 style="margin: 0 24px 0 0; font-size: 18px;">RAG 知识库</h2>
      <el-menu
        :default-active="route.path"
        mode="horizontal"
        :router="true"
        style="border: none; flex: 1;"
      >
        <el-menu-item index="/">对话</el-menu-item>
        <el-menu-item index="/documents">文档管理</el-menu-item>
      </el-menu>
      <div style="display: flex; align-items: center; gap: 12px;">
        <el-text type="info" size="small">{{ user?.username }}</el-text>
        <el-button type="danger" text size="small" @click="handleLogout">退出登录</el-button>
      </div>
    </el-header>
    <el-main style="padding: 0; overflow: hidden;">
      <router-view />
    </el-main>
  </el-container>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuth } from './composables/useAuth'

const route = useRoute()
const router = useRouter()
const { user, isLoggedIn, init, logout } = useAuth()
const loading = ref(true)

onMounted(async () => {
  await init()
  loading.value = false
})

function handleLogout() {
  logout()
  router.push('/login')
}
</script>

<style>
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}
</style>
