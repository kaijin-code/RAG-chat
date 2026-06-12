<template>
  <div style="height: 100%; display: flex;">
    <ConversationSidebar
      :conversations="conversations"
      :active-id="activeId"
      @select="handleSelectConversation"
      @create="handleNewConversation"
      @delete="handleDeleteConversation"
    />
    <div style="flex: 1; display: flex; flex-direction: column;">
      <div ref="messagesContainer" style="flex: 1; overflow-y: auto;">
        <div v-if="messages.length === 0" style="display: flex; justify-content: center; align-items: center; height: 100%; color: #909399;">
          <div style="text-align: center;">
            <p style="font-size: 20px; margin-bottom: 8px;">RAG 知识库问答</p>
            <p>输入问题，基于知识库获取回答</p>
          </div>
        </div>
        <ChatMessage
          v-for="(msg, idx) in messages"
          :key="idx"
          :role="msg.role"
          :content="msg.content"
          :sources="msg.sources"
          :streaming="msg.streaming"
          @select-source="selectSource"
        />
      </div>
      <ChatInput :disabled="loading" @send="handleSend" />
      <SourcePanel :source="selectedSource" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { streamChat } from '../api'
import type { SourceReference, ChatMessageInfo } from '../api'
import ChatMessage from '../components/ChatMessage.vue'
import ChatInput from '../components/ChatInput.vue'
import SourcePanel from '../components/SourcePanel.vue'
import ConversationSidebar from '../components/ConversationSidebar.vue'
import { useConversations } from '../composables/useConversations'
import { ElMessage, ElMessageBox } from 'element-plus'
import { nextTick } from 'vue'

interface Message {
  role: 'user' | 'assistant'
  content: string
  sources: SourceReference[]
  streaming?: boolean
}

const { conversations, activeId, loadList, remove, loadDetail } = useConversations()

const messages = ref<Message[]>([])
const loading = ref(false)
const selectedSource = ref<SourceReference | null>(null)
const messagesContainer = ref<HTMLElement>()

function scrollToBottom() {
  nextTick(() => {
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    }
  })
}

function selectSource(source: SourceReference) {
  selectedSource.value = source
}

async function handleSelectConversation(id: string) {
  if (id === activeId.value) return
  activeId.value = id
  try {
    const history = await loadDetail(id)
    messages.value = history.map((m: ChatMessageInfo) => ({
      role: m.role,
      content: m.content,
      sources: m.sources || [],
    }))
    scrollToBottom()
  } catch (err: any) {
    ElMessage.error('加载对话历史失败')
  }
}

async function handleNewConversation() {
  activeId.value = null
  messages.value = []
}

async function handleDeleteConversation(id: string) {
  try {
    await ElMessageBox.confirm('确定删除此对话？删除后无法恢复。', '确认删除', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await remove(id)
    if (activeId.value === null) {
      messages.value = []
    }
  } catch {
    // cancelled
  }
}

async function handleSend(question: string) {
  messages.value.push({ role: 'user', content: question, sources: [] })
  scrollToBottom()

  const assistantMsg: Message = {
    role: 'assistant',
    content: '',
    sources: [],
    streaming: true,
  }
  messages.value.push(assistantMsg)
  loading.value = true

  streamChat(
    question,
    activeId.value,
    (token) => {
      assistantMsg.content += token
      scrollToBottom()
    },
    (sources) => {
      assistantMsg.sources = sources
    },
    (meta) => {
      if (!activeId.value) {
        activeId.value = meta.conversation_id
        loadList()
      }
    },
    () => {
      assistantMsg.streaming = false
      loading.value = false
    },
    (err) => {
      assistantMsg.content += `\n\n错误: ${err.message}`
      assistantMsg.streaming = false
      loading.value = false
      ElMessage.error('请求失败')
    },
  )
}

onMounted(async () => {
  await loadList()
  if (activeId.value) {
    try {
      const history = await loadDetail(activeId.value)
      messages.value = history.map((m: ChatMessageInfo) => ({
        role: m.role,
        content: m.content,
        sources: m.sources || [],
      }))
      scrollToBottom()
    } catch {
      activeId.value = null
    }
  }
})
</script>
