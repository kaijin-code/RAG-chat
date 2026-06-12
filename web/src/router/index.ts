import { createRouter, createWebHistory } from 'vue-router'
import ChatView from '../views/ChatView.vue'
import DocumentsView from '../views/DocumentsView.vue'
import LoginView from '../views/LoginView.vue'
import RegisterView from '../views/RegisterView.vue'
import { getAccessToken } from '../api'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: LoginView, meta: { guest: true } },
    { path: '/register', component: RegisterView, meta: { guest: true } },
    { path: '/', component: ChatView, meta: { requiresAuth: true } },
    { path: '/documents', component: DocumentsView, meta: { requiresAuth: true } },
  ],
})

router.beforeEach((to) => {
  const hasToken = !!getAccessToken()
  if (to.meta.requiresAuth && !hasToken) {
    return { path: '/login' }
  }
  if (to.meta.guest && hasToken) {
    return { path: '/' }
  }
})

export default router
