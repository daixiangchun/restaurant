import { createRouter, createWebHistory } from 'vue-router'

import { useAuthStore } from '../stores/auth'

// 员工端路由挂在 AdminLayout 下，父路由带 requiresAuth，未登录会跳转到登录页。
// /screen 是大屏，公开访问，不需要登录。
const routes = [
  { path: '/', redirect: '/take' },
  {
    path: '/take',
    name: 'take',
    component: () => import('../views/customer/TakeNumber.vue'),
  },
  {
    path: '/status',
    name: 'status',
    component: () => import('../views/customer/QueueStatus.vue'),
  },
  {
    path: '/menu',
    name: 'menu',
    component: () => import('../views/customer/Menu.vue'),
  },
  {
    path: '/orders',
    name: 'orders',
    component: () => import('../views/customer/Orders.vue'),
  },
  {
    path: '/screen',
    name: 'screen',
    component: () => import('../views/screen/CallScreen.vue'),
  },
  {
    path: '/admin/login',
    name: 'admin-login',
    component: () => import('../views/admin/Login.vue'),
  },
  {
    path: '/admin',
    component: () => import('../views/admin/AdminLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      { path: '', name: 'admin-dashboard', component: () => import('../views/admin/Dashboard.vue') },
      { path: 'orders', name: 'admin-orders', component: () => import('../views/admin/Orders.vue') },
      { path: 'menu', name: 'admin-menu', component: () => import('../views/admin/MenuManage.vue') },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/take' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to) => {
  if (to.meta.requiresAuth && !useAuthStore().isLoggedIn) {
    return { path: '/admin/login', query: { redirect: to.fullPath } }
  }
  return true
})

export default router
