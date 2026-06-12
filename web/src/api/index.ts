const BASE = '/api'

let _accessToken: string | null = localStorage.getItem('access_token')
let _refreshToken: string | null = localStorage.getItem('refresh_token')

export function setTokens(access: string, refresh: string) {
  _accessToken = access
  _refreshToken = refresh
  localStorage.setItem('access_token', access)
  localStorage.setItem('refresh_token', refresh)
}

export function clearTokens() {
  _accessToken = null
  _refreshToken = null
  localStorage.removeItem('access_token')
  localStorage.removeItem('refresh_token')
}

export function getAccessToken(): string | null {
  return _accessToken
}

async function apiFetch(url: string, options: RequestInit = {}): Promise<Response> {
  const headers = new Headers(options.headers || {})
  if (_accessToken) {
    headers.set('Authorization', `Bearer ${_accessToken}`)
  }
  const res = await fetch(url, { ...options, headers })
  if (res.status === 401 && _refreshToken) {
    const refreshed = await tryRefresh()
    if (refreshed) {
      headers.set('Authorization', `Bearer ${_accessToken}`)
      return fetch(url, { ...options, headers })
    }
  }
  return res
}

async function tryRefresh(): Promise<boolean> {
  if (!_refreshToken) return false
  try {
    const res = await fetch(`${BASE}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: _refreshToken }),
    })
    if (!res.ok) {
      clearTokens()
      return false
    }
    const data = await res.json()
    setTokens(data.access_token, data.refresh_token)
    return true
  } catch {
    clearTokens()
    return false
  }
}

export interface DocumentInfo {
  source: string
  doc_type: string
  chunks: number
}

export interface StatsInfo {
  total_documents: number
  total_chunks: number
  collection: string
  persist_dir: string
}

export interface SourceReference {
  source: string
  doc_type: string
  page_number: number | null
  section_header: string | null
  chunk_index: number
  score: number
}

export interface IngestResult {
  files: number
  chunks: number
  errors: string[]
}

export interface ConversationMeta {
  id: string
  title: string
  created_at: number
  updated_at: number
  turn_count: number
}

export interface ChatMessageInfo {
  role: 'user' | 'assistant'
  content: string
  sources: SourceReference[]
  timestamp: number
}

export interface ConversationDetail {
  id: string
  title: string
  created_at: number
  updated_at: number
  turn_count: number
  messages: ChatMessageInfo[]
  summary: string | null
}

export async function fetchDocuments(): Promise<DocumentInfo[]> {
  const res = await apiFetch(`${BASE}/documents`)
  if (!res.ok) throw new Error(`获取文档列表失败: ${res.statusText}`)
  return res.json()
}

export async function uploadFile(file: File): Promise<IngestResult> {
  const form = new FormData()
  form.append('file', file)
  const res = await apiFetch(`${BASE}/documents/upload`, { method: 'POST', body: form })
  if (!res.ok) throw new Error(`上传失败: ${res.statusText}`)
  return res.json()
}

export async function deleteDocument(source: string): Promise<void> {
  const res = await apiFetch(`${BASE}/documents/${encodeURIComponent(source)}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`删除失败: ${res.statusText}`)
}

export async function fetchStats(): Promise<StatsInfo> {
  const res = await apiFetch(`${BASE}/stats`)
  if (!res.ok) throw new Error(`获取统计失败: ${res.statusText}`)
  return res.json()
}

export async function fetchConversations(): Promise<ConversationMeta[]> {
  const res = await apiFetch(`${BASE}/conversations`)
  if (!res.ok) throw new Error(`获取会话列表失败: ${res.statusText}`)
  return res.json()
}

export async function createConversation(): Promise<{ id: string }> {
  const res = await apiFetch(`${BASE}/conversations`, { method: 'POST' })
  if (!res.ok) throw new Error(`创建会话失败: ${res.statusText}`)
  return res.json()
}

export async function deleteConversationApi(id: string): Promise<void> {
  const res = await apiFetch(`${BASE}/conversations/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`删除会话失败: ${res.statusText}`)
}

export async function fetchConversation(id: string): Promise<ConversationDetail> {
  const res = await apiFetch(`${BASE}/conversations/${id}`)
  if (!res.ok) throw new Error(`获取会话详情失败: ${res.statusText}`)
  return res.json()
}

export function streamChat(
  question: string,
  conversationId: string | null,
  onToken: (token: string) => void,
  onSources: (sources: SourceReference[]) => void,
  onMeta: (meta: { conversation_id: string }) => void,
  onDone: () => void,
  onError: (err: Error) => void,
) {
  const controller = new AbortController()
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  if (_accessToken) headers['Authorization'] = `Bearer ${_accessToken}`

  fetch(`${BASE}/chat`, {
    method: 'POST',
    headers,
    body: JSON.stringify({ question, conversation_id: conversationId }),
    signal: controller.signal,
  })
    .then(async (response) => {
      if (!response.ok) throw new Error(`请求失败: ${response.statusText}`)
      const reader = response.body!.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          const trimmed = line.trim()
          if (!trimmed.startsWith('data: ')) continue
          const data = trimmed.slice(6)

          if (data === '[DONE]') {
            onDone()
            return
          }

          try {
            const parsed = JSON.parse(data)
            if (parsed.type === 'token') {
              onToken(parsed.data)
            } else if (parsed.type === 'sources') {
              onSources(parsed.data)
            } else if (parsed.type === 'meta') {
              onMeta(parsed.data)
            }
          } catch {
            // skip malformed lines
          }
        }
      }
      onDone()
    })
    .catch((err) => {
      if (err.name !== 'AbortError') onError(err)
    })

  return controller
}

export interface UserInfo {
  id: string
  username: string
  email: string | null
  created_at: number
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
}

export async function loginApi(username: string, password: string): Promise<TokenResponse> {
  const res = await fetch(`${BASE}/auth/login/json`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
  if (!res.ok) {
    const detail = await res.json().catch(() => ({ detail: '登录失败' }))
    throw new Error(detail.detail || '登录失败')
  }
  return res.json()
}

export async function registerApi(username: string, password: string, email?: string): Promise<{ user: { id: string; username: string; email: string | null } } & TokenResponse> {
  const res = await fetch(`${BASE}/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password, email: email || null }),
  })
  if (!res.ok) {
    const detail = await res.json().catch(() => ({ detail: '注册失败' }))
    throw new Error(detail.detail || '注册失败')
  }
  return res.json()
}

export async function fetchMe(): Promise<UserInfo> {
  const res = await apiFetch(`${BASE}/auth/me`)
  if (!res.ok) throw new Error('获取用户信息失败')
  return res.json()
}
