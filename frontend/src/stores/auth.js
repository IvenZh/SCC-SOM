import { defineStore } from 'pinia'
import { login as apiLogin, getMe } from '../api'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('som_token') || '',
    user: JSON.parse(localStorage.getItem('som_user') || 'null')
  }),
  getters: {
    isLoggedIn: (s) => !!s.token,
    role: (s) => s.user?.role || '',
    // 角色中文名
    roleLabel: (s) => ({
      planner: '车间计划员',
      director: '车间主任',
      management: '生产管理部',
      admin: '管理员'
    })[s.user?.role] || '',
    // 是否生产管理部/管理员
    isManagement: (s) => ['management', 'admin'].includes(s.user?.role)
  },
  actions: {
    async login(username, password) {
      const body = new URLSearchParams({ username, password })
      const data = await apiLogin(body)
      this.token = data.access_token
      localStorage.setItem('som_token', data.access_token)
      await this.fetchMe()
    },
    async fetchMe() {
      this.user = await getMe()
      localStorage.setItem('som_user', JSON.stringify(this.user))
    },
    logout() {
      this.token = ''
      this.user = null
      localStorage.removeItem('som_token')
      localStorage.removeItem('som_user')
    }
  }
})
