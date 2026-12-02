<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { getMyOrders } from '../../api/order'
import { errorMessage } from '../../api/http'
import { useQueuePolling } from '../../composables/useQueuePolling'

const router = useRouter()

const saved = JSON.parse(sessionStorage.getItem('myTicket') || 'null')
const orders = ref([])
const error = ref('')
const loaded = ref(false)

async function load() {
  if (!saved) {
    error.value = '请先取号'
    loaded.value = true
    return
  }
  try {
    orders.value = await getMyOrders(saved.ticketNo, saved.phone)
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loaded.value = true
  }
}

// 员工标记上菜后，顾客页面自动更新
const poller = useQueuePolling(load, 5000)
onMounted(() => poller.start())

function fmtTime(value) {
  return new Date(value).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}
</script>

<template>
  <main class="page">
    <h1 class="page-title">我的订单</h1>

    <p v-if="!loaded" class="hint">加载中…</p>
    <section v-else-if="error" class="card">
      <p class="error">{{ error }}</p>
      <button class="btn" @click="router.push('/take')">去取号</button>
    </section>

    <template v-else>
      <p v-if="!orders.length" class="hint" style="text-align: center">还没有点过菜</p>

      <section v-for="o in orders" :key="o.id" class="card">
        <div class="order-head">
          <strong>订单 #{{ o.id }}</strong>
          <span class="muted">{{ fmtTime(o.created_at) }}</span>
          <span class="status" :class="o.status">{{ o.status === 'served' ? '已上菜' : '已提交，等待上菜' }}</span>
        </div>
        <ul class="items">
          <li v-for="(it, idx) in o.items" :key="idx">
            {{ it.name }} × {{ it.quantity }}
            <span class="muted">¥{{ it.price }}</span>
          </li>
        </ul>
        <div class="total">合计 ¥{{ o.total_amount }}</div>
      </section>

      <button class="btn" @click="router.push('/menu')">继续点菜</button>
      <button class="btn btn-ghost" @click="router.push('/status')">返回排队进度</button>
    </template>
  </main>
</template>

<style scoped>
.order-head {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}
.muted {
  color: var(--color-muted);
  font-size: 14px;
}
.status {
  font-size: 13px;
  padding: 2px 8px;
  border-radius: 999px;
  background: #fff3bf;
}
.status.served {
  background: #d3f9d8;
}
.items {
  margin: 10px 0;
  padding-left: 20px;
  line-height: 1.8;
}
.total {
  text-align: right;
  font-weight: 700;
  color: var(--color-primary);
}
</style>
