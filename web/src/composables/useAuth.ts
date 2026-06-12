import { ref } from 'vue'
import {
  loginApi,
  registerApi,
  fetchMe,
  setTokens,
  clearTokens,
  getAccessToken,
} from '../api'
import type { UserInfo } from '../api'

const user = ref<UserInfo | null>(null)
const isLoggedIn = ref(false)

let initialized = false

async function init() {
  if (initialized) return
  initialized = true
  if (getAccessToken()) {
    try {
      user.value = await fetchMe()
      isLoggedIn.value = true
    } catch {
      clearTokens()
      user.value = null
      isLoggedIn.value = false
    }
  }
}

async function login(username: string, password: string) {
  const data = await loginApi(username, password)
  setTokens(data.access_token, data.refresh_token)
  user.value = await fetchMe()
  isLoggedIn.value = true
}

async function register(username: string, password: string, email?: string) {
  const data = await registerApi(username, password, email)
  setTokens(data.access_token, data.refresh_token)
  user.value = { id: data.user.id, username: data.user.username, email: data.user.email, created_at: Date.now() / 1000 }
  isLoggedIn.value = true
}

function logout() {
  clearTokens()
  user.value = null
  isLoggedIn.value = false
}

export function useAuth() {
  return {
    user,
    isLoggedIn,
    init,
    login,
    register,
    logout,
  }
}
