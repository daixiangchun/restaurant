<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

import {
  callNext,
  listTables,
  seatTicket,
  setPriority,
  skipTicket,
  updateTableStatus,
} from '../../api/admin'
import { errorMessage } from '../../api/http'
import { getQueueStatus } from '../../api/ticket'
import PageHeader from '../../components/PageHeader.vue'
import TableStatusBadge from '../../components/TableStatusBadge.vue'
import { useQueuePolling } from '../../composables/useQueuePolling'
import { showToast } from '../../utils/toast'

const TABLE_TYPES = [
  { value: 'small', label: '小桌' },
  { value: 'medium', label: '中桌' },
  { value: 'large', label: '大桌' },
]
// 快捷键：1 小桌、2 中桌、3 大桌
const SHORTCUTS = { 1: 'small', 2: 'medium', 3: 'large' }

const queue = ref({ current_calling: [], waiting_list: [] })
const tables = ref([])
// 当前叫号按钮作用的桌型
const callType = ref('small')
// 正在执行的操作，用于按钮 loading 状态，防止连续点击
const pending = ref('')
// 当前在卡片上选中的票和入座桌台
const selectedCalled = ref('')
const selectedWaiting = ref('')
const seatTableId = ref(null)

const freeTables = computed(() => tables.value.filter((t) => t.status === 'free'))
const callingTickets = computed(() => queue.value.current_calling)
const waitingTickets = computed(() => queue.value.waiting_list)

async function refresh() {
  try {
    const [q, t] = await Promise.all([getQueueStatus(), listTables()])
    queue.value = q
    tables.value = t
    // 选中的票已经不在列表中（被入座、过号），清除选择
    if (selectedCalled.value && !q.current_calling.includes(selectedCalled.value)) selectedCalled.value = ''
    if (selectedWaiting.value && !q.waiting_list.includes(selectedWaiting.value)) selectedWaiting.value = ''
    if (seatTableId.value && !freeTables.value.some((t) => t.id === seatTableId.value)) seatTableId.value = null
  } catch (e) {
    showToast(errorMessage(e), 'error')
  }
}

// 每 4 秒刷新一次，切后台时自动暂停
const poller = useQueuePolling(refresh, 4000)

// 执行一个操作：忙碌时忽略，成功或失败都给出 Toast，完成后刷新数据
async function act(key, fn, format = (res) => res.message) {
  if (pending.value) return
  pending.value = key
  try {
    const res = await fn()
    showToast(format(res), 'success')
  } catch (e) {
    showToast(errorMessage(e), 'error')
  } finally {
    pending.value = ''
    await refresh()
  }
}

function doCall(type = callType.value) {
  callType.value = type
  act(
    'call',
    () => callNext(type),
    (res) => `叫号成功：${res.ticket_no}`,
  )
}

function doSeat() {
  if (!selectedCalled.value) {
    showToast('请先在“已叫号”中选择一位顾客', 'error')
    return
  }
  if (!seatTableId.value) {
    showToast('请选择要入座的空闲桌台', 'error')
    return
  }
  const no = selectedCalled.value
  act(
    'seat',
    () => seatTicket(no, seatTableId.value),
    () => `${no} 已入座`,
  ).then(() => {
    selectedCalled.value = ''
    seatTableId.value = null
  })
}

function doSkip() {
  if (!selectedWaiting.value) {
    showToast('请先在“等待中”选择一位顾客', 'error')
    return
  }
  const no = selectedWaiting.value
  act('skip', () => skipTicket(no), () => `${no} 已过号`).then(() => {
    selectedWaiting.value = ''
  })
}

function doPriority(priority) {
  if (!selectedWaiting.value) {
    showToast('请先在“等待中”选择一位顾客', 'error')
    return
  }
  const no = selectedWaiting.value
  act(
    'priority',
    () => setPriority(no, priority),
    () => (priority === 1 ? `${no} 已设为 VIP` : `${no} 已取消 VIP`),
  )
}

function tableAction(table) {
  if (table.status === 'occupied') return { label: '开始清理', next: 'cleaning' }
  if (table.status === 'cleaning') return { label: '清理完成', next: 'free' }
  return null
}

function doTableAction(table) {
  const action = tableAction(table)
  if (!action) return
  act('table', () => updateTableStatus(table.id, action.next), () => `${table.table_no} 状态已更新`)
}

// 键盘快捷键。焦点在输入框或下拉框时不触发，避免误操作
function onKeydown(e) {
  if (e.ctrlKey || e.metaKey || e.altKey) return
  if (['INPUT', 'SELECT', 'TEXTAREA'].includes(e.target?.tagName)) return
  const type = SHORTCUTS[e.key]
  if (!type) return
  e.preventDefault()
  doCall(type)
}

onMounted(() => {
  poller.start()
  window.addEventListener('keydown', onKeydown)
})
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <div class="console">
    <PageHeader title="叫号操作台" />

    <!-- 桌型切换：决定“呼叫下一号”叫哪一类桌 -->
    <div class="segment" role="tablist">
      <button
        v-for="t in TABLE_TYPES"
        :key="t.value"
        class="segment-item"
        :class="{ active: callType === t.value }"
        role="tab"
        :aria-selected="callType === t.value"
        @click="callType = t.value"
      >
        {{ t.label }}
      </button>
    </div>

    <!-- 当前叫号大卡片 -->
    <section class="hero-card">
      <p class="hero-label">当前叫号</p>
      <div v-if="callingTickets.length" class="hero-list">
        <button
          v-for="no in callingTickets"
          :key="no"
          class="hero-no"
          :class="{ selected: selectedCalled === no }"
          @click="selectedCalled = selectedCalled === no ? '' : no"
        >
          {{ no }}
        </button>
      </div>
      <p v-else class="hero-empty">暂无排队</p>
      <p class="hero-tip">点击号码选中，再点击“确认入座”</p>
    </section>

    <!-- 三个主操作按钮 -->
    <section class="actions">
      <button class="big-btn btn-call" :disabled="!!pending" @click="doCall()">
        {{ pending === 'call' ? '处理中…' : '呼叫下一号' }}
      </button>
      <button class="big-btn btn-seat" :disabled="!!pending" @click="doSeat">
        {{ pending === 'seat' ? '处理中…' : '确认入座' }}
      </button>
      <button class="big-btn btn-skip" :disabled="!!pending" @click="doSkip">
        {{ pending === 'skip' ? '处理中…' : '标记过号' }}
      </button>
    </section>

    <section class="seat-bar">
      <span class="seat-text">
        已选顾客：<strong>{{ selectedCalled || '未选择' }}</strong>
      </span>
      <label class="seat-text">
        入座桌台
        <select v-model="seatTableId" class="table-select">
          <option :value="null">请选择空闲桌台</option>
          <option v-for="t in freeTables" :key="t.id" :value="t.id">
            {{ t.table_no }}（{{ t.capacity }} 人）
          </option>
        </select>
      </label>
    </section>

    <div class="grid">
      <!-- 等待中：可选中后设置 VIP 或过号 -->
      <section class="panel">
        <h2 class="panel-title">等待中（{{ waitingTickets.length }}）</h2>
        <p v-if="!waitingTickets.length" class="empty">暂无等待</p>
        <div class="chips">
          <button
            v-for="no in waitingTickets"
            :key="no"
            class="chip"
            :class="{ selected: selectedWaiting === no }"
            @click="selectedWaiting = selectedWaiting === no ? '' : no"
          >
            {{ no }}
          </button>
        </div>
        <div v-if="selectedWaiting" class="chip-actions">
          <span class="hint">已选 {{ selectedWaiting }}</span>
          <button class="btn-sm" :disabled="!!pending" @click="doPriority(1)">设为 VIP</button>
          <button class="btn-sm" :disabled="!!pending" @click="doPriority(0)">取消 VIP</button>
        </div>
        <p class="hint">快捷键：按 1 叫小桌，2 叫中桌，3 叫大桌</p>
      </section>

      <!-- 桌台 -->
      <section class="panel">
        <h2 class="panel-title">桌台</h2>
        <div class="table-grid">
          <div v-for="table in tables" :key="table.id" class="table-card">
            <div class="table-head">
              <strong>{{ table.table_no }}</strong>
              <TableStatusBadge :status="table.status" />
            </div>
            <div class="hint">{{ table.table_type }} · {{ table.capacity }} 人</div>
            <div v-if="table.current_ticket_no" class="hint">排队号 {{ table.current_ticket_no }}</div>
            <button
              v-if="tableAction(table)"
              class="btn-sm btn-block"
              :disabled="!!pending"
              @click="doTableAction(table)"
            >
              {{ tableAction(table).label }}
            </button>
          </div>
        </div>
        <p v-if="!tables.length" class="empty">还没有桌台</p>
      </section>
    </div>
  </div>
</template>

<style scoped>
.console {
  max-width: 1100px;
  margin: 0 auto;
  color: #1f1f1f;
}
.segment {
  display: inline-flex;
  background: #fff;
  border-radius: 12px;
  padding: 4px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  margin-bottom: 16px;
}
.segment-item {
  border: none;
  background: transparent;
  padding: 8px 22px;
  border-radius: 10px;
  font-size: 15px;
  color: #595959;
  cursor: pointer;
}
.segment-item.active {
  background: #ff7a45;
  color: #fff;
  font-weight: 700;
}
.hero-card {
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  padding: 24px;
  text-align: center;
  margin-bottom: 16px;
}
.hero-label {
  margin: 0 0 12px;
  color: #8c8c8c;
  font-size: 15px;
}
.hero-list {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 16px;
}
.hero-no {
  min-width: 180px;
  padding: 18px 24px;
  border: 2px solid #ff7a45;
  border-radius: 12px;
  background: #fff4ee;
  color: #fa541c;
  font-size: 56px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  cursor: pointer;
}
.hero-no.selected {
  background: #ff7a45;
  color: #fff;
}
.hero-empty {
  font-size: 32px;
  color: #bfbfbf;
  margin: 12px 0;
}
.hero-tip {
  margin: 12px 0 0;
  font-size: 13px;
  color: #8c8c8c;
}
.actions {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-bottom: 12px;
}
.big-btn {
  height: 64px;
  border: none;
  border-radius: 12px;
  font-size: 20px;
  font-weight: 700;
  color: #fff;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.12);
  cursor: pointer;
}
.big-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.btn-call {
  background: linear-gradient(135deg, #ff9a44 0%, #ff7a45 100%);
}
.btn-seat {
  background: #52c41a;
}
.btn-skip {
  background: #8c8c8c;
}
.seat-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  padding: 12px 16px;
  margin-bottom: 16px;
}
.seat-text {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 15px;
}
.table-select {
  height: 36px;
  border: 1px solid #d9d9d9;
  border-radius: 8px;
  padding: 0 10px;
  font-size: 15px;
  min-width: 200px;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
  gap: 16px;
}
.panel {
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  padding: 16px;
}
.panel-title {
  font-size: 16px;
  margin: 0 0 12px;
}
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.chip {
  min-width: 96px;
  height: 44px;
  padding: 0 14px;
  border: 1px solid #d9d9d9;
  border-radius: 22px;
  background: #fff;
  font-size: 18px;
  font-weight: 600;
  cursor: pointer;
}
.chip.selected {
  border-color: #ff7a45;
  background: #fff4ee;
  color: #fa541c;
}
.chip-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 12px;
}
.table-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
  gap: 12px;
}
.table-card {
  border: 1px solid #f0f0f0;
  border-radius: 12px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.table-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.btn-sm {
  height: 34px;
  padding: 0 12px;
  border: 1px solid #d9d9d9;
  border-radius: 8px;
  background: #fff;
  cursor: pointer;
}
.btn-sm:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.btn-block {
  width: 100%;
}
.empty,
.hint {
  color: #8c8c8c;
  font-size: 14px;
  margin: 6px 0;
}
@media (max-width: 720px) {
  .actions {
    grid-template-columns: 1fr;
  }
  .hero-no {
    min-width: 0;
    font-size: 40px;
  }
}
</style>
