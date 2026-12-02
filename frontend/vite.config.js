import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [vue()],
  server: {
    // 允许局域网内手机访问（微信扫码测试时需要）
    host: true,
    port: 5173,
    proxy: {
      // 开发时把 /api 转发到后端，避免跨域
      '/api': 'http://localhost:8000',
    },
  },
})
