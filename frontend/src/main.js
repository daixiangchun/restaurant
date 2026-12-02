import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import { useAuthStore } from './stores/auth'
import './assets/main.css'

const pinia = createPinia()
const app = createApp(App).use(pinia).use(router)

// 启动时从 localStorage 恢复员工登录态（已过期则清除）
useAuthStore(pinia).restore()

app.mount('#app')
