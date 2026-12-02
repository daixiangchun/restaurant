import { defineStore } from 'pinia'

const TOKEN_KEY = 'staff_token'
const EXPIRES_KEY = 'staff_token_expires_at'

// 与后端 ACCESS_TOKEN_EXPIRE_MINUTES（12 小时）保持一致
const TOKEN_LIFETIME_MS = 12 * 60 * 60 * 1000

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: '',
  }),

  getters: {
    isLoggedIn(state) {
      return Boolean(state.token)
    },
  },

  actions: {
    // 页面刷新后从 localStorage 恢复，已过期则直接清除
    restore() {
      const expiresAt = Number(localStorage.getItem(EXPIRES_KEY) || 0)
      const token = localStorage.getItem(TOKEN_KEY) || ''
      if (token && Date.now() < expiresAt) {
        this.token = token
      } else {
        this.logout()
      }
    },

    setToken(token) {
      this.token = token
      localStorage.setItem(TOKEN_KEY, token)
      localStorage.setItem(EXPIRES_KEY, String(Date.now() + TOKEN_LIFETIME_MS))
    },

    logout() {
      this.token = ''
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(EXPIRES_KEY)
    },
  },
})
