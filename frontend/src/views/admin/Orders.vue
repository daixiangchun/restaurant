<script setup>
import { onMounted, ref, watch } from 'vue'

import { listOrders, markOrderServed } from '../../api/admin'
import { errorMessage } from '../../api/http'
import PageHeader from '../../components/PageHeader.vue'
import { useQueuePolling } from '../../composables/useQueuePolling'

const FILTERS = [
  { value: 'submitted', label: '待上菜' },
  { value: 'served', label: '已上菜' },
  { value: '', label: '全部' },
]

const filter = ref('submitted')
const orders = ref([])
const newIds = ref(new Set())
const message = ref('')
const isError = ref(false)
const busy = ref(false)

// 记录已经看过的订单，之后出现的新订单高亮提示
let knownIds = new Set()
let primed = false

function notify(text, error = false) {
  message.value = text
  isError.value = error
}

async function load() {
  try {
    const list = await listOrders(filter.value)
    if (primed) {
      newIds.value = new Set(list.filter((o) => !knownIds.has(o.id)).map((o) => o.id))
    }
    knownIds = new Set(list.map((o) => o.id))
    primed = true
    orders.value = list
  } catch (e) {
    notify(errorMessage(e), true)
  }
}

// 切换筛选时重置高亮，避免把整个列表都当成新订单
watch(filter, () => {
  primed = false
  newIds.value = new Set()
  load()
})

const poller = useQueuePolling(load, 4000)
onMounted(() => poller.start())

async function serve(order) {
  if (busy.value) return
  busy.value = true
  try {
    await markOrderServed(order.id)
    notify(`${order.ticket_no} 的订单已标记为已上菜`)
  } catch (e) {
    notify(errorMessage(e), true)
  } finally {
    busy.value = false
    await load()
  }
}

function fmtTime(value) {
  return new Date(value).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}
</script>

<template>
  <div>
    <PageHeader title="订单">
      <span v-if="message" :class="isError ? 'msg-error' : 'msg-ok'">{{ message }}</span>
    </PageHeader>

    <div class="tabs">
      <button
        v-for="f in FILTERS"
        :key="f.value"
        class="tab"
        :class="{ active: filter === f.value }"
        @click="filter = f.value"
      >
        {{ f.label }}
      </button>
    </div>

    <p v-if="!orders.length" class="empty">暂无订单</p>

    <section
      v-for="o in orders"
      :key="o.id"
      class="order"
      :class="{ fresh: newIds.has(o.id) }"
    >
      <div class="order-head">
        <strong class="ticket-no">{{ o.ticket_no }}</strong>
        <span>{{ o.table_no }} 桌</span>
        <span class="muted">{{ fmtTime(o.created_at) }}</span>
        <span class="status" :class="o.status">{{ o.status === 'served' ? '已上菜' : '待上菜' }}</span>
        <span v-if="newIds.has(o.id)" class="new-tag">新</span>
      </div>
      <ul class="items">
        <li v-for="(it, idx) in o.items" :key="idx">{{ it.name }} × {{ it.quantity }}</li>
      </ul>
      <div class="order-foot">
        <span>合计 ¥{{ o.total_amount }}</span>
        <button
          v-if="o.status === 'submitted'"
          class="btn-sm btn-primary"
          :disabled="busy"
          @click="serve(o)"
        >
          标记已上菜
        </button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.tabs {
  display: flex;
  gap: 6px;
  margin-bottom: 14px;
}
.tab {
  padding: 8px 16px;
  border: 1px solid #ced4da;
  border-radius: 999px;
  background: #fff;
  cursor: pointer;
}
.tab.active {
  background: #495057;
  color: #fff;
  border-color: #495057;
}
.order {
  background: #fff;
  border: 1px solid #dee2e6;
  border-left: 4px solid #adb5bd;
  border-radius: 10px;
  padding: 14px;
  margin-bottom: 12px;
  transition: background 0.3s;
}
.order.fresh {
  border-left-color: #d9480f;
  background: #fff4e6;
}
.order-head {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
}
.ticket-no {
  font-size: 18px;
}
.muted {
  color: #868e96;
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
.new-tag {
  background: #d9480f;
  color: #fff;
  font-size: 12px;
  padding: 1px 6px;
  border-radius: 4px;
}
.items {
  margin: 10px 0;
  padding-left: 20px;
}
.order-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.empty {
  color: #868e96;
}
.btn-sm {
  height: 34px;
  padding: 0 14px;
  border: 1px solid #ced4da;
  border-radius: 6px;
  background: #fff;
  cursor: pointer;
}
.btn-primary {
  background: #d9480f;
  color: #fff;
  border-color: #d9480f;
}
.btn-sm:disabled {
  opacity: 0.5;
}
.msg-ok {
  color: #2b8a3e;
  font-size: 14px;
}
.msg-error {
  color: #c92a2a;
  font-size: 14px;
}
</style>
