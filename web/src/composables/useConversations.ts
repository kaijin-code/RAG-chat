import { ref, watch } from 'vue'
import {
  fetchConversations,
  createConversation,
  deleteConversationApi,
  fetchConversation,
} from '../api'
import type { ConversationMeta, ConversationDetail, ChatMessageInfo } from '../api'

export function useConversations() {
  const conversations = ref<ConversationMeta[]>([])
  const activeId = ref<string | null>(localStorage.getItem('activeConversation'))
  const loading = ref(false)

  async function loadList() {
    try {
      conversations.value = await fetchConversations()
    } catch {
      conversations.value = []
    }
  }

  async function create(): Promise<string> {
    const result = await createConversation()
    await loadList()
    activeId.value = result.id
    return result.id
  }

  async function remove(id: string) {
    await deleteConversationApi(id)
    if (activeId.value === id) {
      activeId.value = null
    }
    await loadList()
  }

  async function loadDetail(id: string): Promise<ChatMessageInfo[]> {
    const detail: ConversationDetail = await fetchConversation(id)
    return detail.messages
  }

  watch(activeId, (id) => {
    if (id) localStorage.setItem('activeConversation', id)
    else localStorage.removeItem('activeConversation')
  })

  return {
    conversations,
    activeId,
    loading,
    loadList,
    create,
    remove,
    loadDetail,
  }
}
