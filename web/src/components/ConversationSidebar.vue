<template>
  <div class="conversation-sidebar">
    <div class="sidebar-header">
      <el-button type="primary" style="width: 100%;" @click="$emit('create')">
        + 新建对话
      </el-button>
    </div>
    <div class="sidebar-list">
      <div
        v-for="conv in conversations"
        :key="conv.id"
        class="sidebar-item"
        :class="{ active: conv.id === activeId }"
        @click="$emit('select', conv.id)"
      >
        <span class="item-title">{{ conv.title }}</span>
        <el-icon
          class="item-delete"
          @click.stop="$emit('delete', conv.id)"
        >
          <Delete />
        </el-icon>
      </div>
      <div v-if="conversations.length === 0" class="sidebar-empty">
        暂无对话
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Delete } from '@element-plus/icons-vue'
import type { ConversationMeta } from '../api'

defineProps<{
  conversations: ConversationMeta[]
  activeId: string | null
}>()

defineEmits<{
  select: [id: string]
  create: []
  delete: [id: string]
}>()
</script>

<style scoped>
.conversation-sidebar {
  width: 260px;
  border-right: 1px solid #e4e7ed;
  display: flex;
  flex-direction: column;
  background: #fafafa;
}
.sidebar-header {
  padding: 12px;
}
.sidebar-list {
  flex: 1;
  overflow-y: auto;
  padding: 0 8px;
}
.sidebar-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  margin-bottom: 4px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 14px;
  transition: background 0.2s;
}
.sidebar-item:hover {
  background: #e8e8e8;
}
.sidebar-item.active {
  background: #d9ecff;
  color: #409eff;
}
.item-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
}
.item-delete {
  display: none;
  font-size: 14px;
  color: #909399;
  flex-shrink: 0;
  margin-left: 8px;
}
.sidebar-item:hover .item-delete {
  display: inline;
}
.item-delete:hover {
  color: #f56c6c;
}
.sidebar-empty {
  text-align: center;
  color: #909399;
  padding: 24px 0;
  font-size: 13px;
}
</style>
