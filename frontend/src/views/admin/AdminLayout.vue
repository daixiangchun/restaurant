<script setup>
import { useRouter } from 'vue-router'

import { useAuthStore } from '../../stores/auth'

const router = useRouter()
const auth = useAuthStore()

const NAV = [
  { to: '/admin', label: '操作台' },
  { to: '/admin/orders', label: '订单' },
  { to: '/admin/menu', label: '菜单管理' },
]

function logout() {
  auth.logout()
  router.replace('/admin/login')
}
</script>

<template>
  <div class="admin">
    <nav class="admin-nav">
      <strong class="brand">排队后台</strong>
      <RouterLink v-for="item in NAV" :key="item.to" :to="item.to" class="nav-link" active-class="active" exact-active-class="active">
        {{ item.label }}
      </RouterLink>
      <button class="logout" @click="logout">退出</button>
    </nav>
    <main class="admin-main">
      <router-view />
    </main>
  </div>
</template>

<style scoped>
.admin {
  min-height: 100vh;
  background: #f1f3f5;
}
.admin-nav {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 10px 20px;
  background: #212529;
  color: #fff;
  flex-wrap: wrap;
}
.brand {
  margin-right: 16px;
}
.nav-link {
  color: #adb5bd;
  text-decoration: none;
  padding: 8px 12px;
  border-radius: 6px;
}
.nav-link.active {
  color: #fff;
  background: #495057;
}
.logout {
  margin-left: auto;
  background: transparent;
  color: #adb5bd;
  border: 1px solid #495057;
  border-radius: 6px;
  padding: 6px 12px;
  cursor: pointer;
}
.admin-main {
  padding: 20px;
  max-width: 1280px;
  margin: 0 auto;
}
</style>
