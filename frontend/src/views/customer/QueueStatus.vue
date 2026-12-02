<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { errorMessage } from '../../api/http'
import { getTicket } from '../../api/ticket'
import { useQueuePolling } from '../../composables/useQueuePolling'

const router = useRouter()

const STATUS_TEXT = {
  waiting: '等待中，请耐心等候',
  called: '已叫号，请尽快到前台',
  seated: '已入座，可以点菜啦',
  skipped: '已过号，如需用餐请重新取号',
}

const ticketNo = ref('')
const phone = ref('')
const info = ref(null)
const error = ref('')
const searching = ref(false)

// 等待中或已叫号时才需要持续刷新
const needsPolling = computed(() => info.value && ['waiting', 'called'].includes(info.value.status))

const poller = useQueuePolling(query, 5000)

async function query() {
  error.value = ''
  try {
    info.value = await getTicket(ticketNo.value.trim().toUpperCase(), phone.value)
    if (!needsPolling.value) poller.stop()
  } catch (e) {
    error.value = errorMessage(e)
    info.value = null
    poller.stop()
  }
}

async function search() {
  if (!ticketNo.value.trim() || !/^\d{11}$/.test(phone.value)) {
    error.value = '请输入排队号和 11 位手机号'
    return
  }
  searching.value = true
  await query()
  searching.value = false
  if (needsPolling.value) {
    sessionStorage.setItem(
      'myTicket',
      JSON.stringify({ ticketNo: ticketNo.value.trim().toUpperCase(), phone: phone.value }),
    )
    poller.start()
  }
}

onMounted(() => {
  // 从取号页带过来的信息自动填入并查询
  const saved = JSON.parse(sessionStorage.getItem('myTicket') || 'null')
  if (saved) {
    ticketNo.value = saved.ticketNo
    phone.value = saved.phone
    search()
  }
})

function goTake() {
  router.push('/take')
}
</script>

<template>
  <main class="page">
    <h1 class="page-title">排队进度</h1>

    <section class="card">
      <label class="field">
        <span class="field-label">排队号</span>
        <input
          v-model="ticketNo"
          class="input"
          placeholder="例如 A001"
          autocapitalize="characters"
          maxlength="10"
        />
      </label>

      <label class="field">
        <span class="field-label">手机号</span>
        <input
          v-model.trim="phone"
          class="input"
          type="tel"
          inputmode="numeric"
          maxlength="11"
          placeholder="取号时使用的手机号"
        />
      </label>

      <p v-if="error" class="error">{{ error }}</p>

      <button class="btn" :disabled="searching" @click="search">
        {{ searching ? '查询中…' : '查询' }}
      </button>
    </section>

    <section v-if="info" class="card">
      <p class="hint" style="text-align: center">排队号 {{ info.ticket_no }}</p>
      <p class="status-text">{{ STATUS_TEXT[info.status] || info.status }}</p>
      <p v-if="needsPolling" class="hint" style="text-align: center">
        页面会自动刷新，无需手动操作
      </p>
      <button v-if="info.status === 'seated'" class="btn" @click="router.push('/menu')">去点菜</button>
    </section>

    <button class="btn btn-ghost" @click="goTake">返回取号</button>
  </main>
</template>
