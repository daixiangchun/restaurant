import axios from 'axios'

import { useAuthStore } from '../stores/auth'

// 所有接口统一挂在 /api/v1 下，开发时由 Vite 代理到后端，上线时由 Nginx 同域转发
export const http = axios.create({
  baseURL: '/api/v1',
  timeout: 10000,
})

// 员工接口自动带上 JWT
http.interceptors.request.use((config) => {
  const auth = useAuthStore()
  if (auth.token) {
    config.headers.Authorization = `Bearer ${auth.token}`
  }
  return config
})

// token 失效（过期、被禁用）时清除登录态，回到登录页
// 这里不 import router，避免与路由文件形成循环依赖
http.interceptors.response.use(
  (response) => response,
  (error) => {
    const auth = useAuthStore()
    if (error.response?.status === 401 && auth.token) {
      auth.logout()
      window.location.href = '/admin/login'
    }
    return Promise.reject(error)
  },
)

// 把后端的错误信息转成可以直接展示的中文文本
export function errorMessage(error) {
  const detail = error?.response?.data?.detail
  if (Array.isArray(detail)) {
    // 422 校验错误：detail 是数组
    return detail.map((item) => item.msg).join('；')
  }
  if (typeof detail === 'string') {
    return detail
  }
  if (error?.response?.status === 429) {
    return '操作太频繁，请稍后再试'
  }
  return '网络异常，请稍后重试'
}
