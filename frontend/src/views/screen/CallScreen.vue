<script setup>
import { computed, onMounted, ref, onBeforeUnmount } from 'vue'

import { useQueuePolling } from '../../composables/useQueuePolling'
import { useQueueStore } from '../../stores/queue'

// 大屏：挂在墙上或横屏显示，不需要登录。深色背景，字号大，便于远距离阅读。
const NEXT_LIMIT = 5

const queue = useQueueStore()
const poller = useQueuePolling(() => queue.refresh(), 3000)

const now = ref(new Date())
let clockTimer = null

onMounted(() => {
  poller.start()
  clockTimer = setInterval(() => (now.value = new Date()), 1000)
})
onBeforeUnmount(() => clearInterval(clockTimer))

// 当前叫号：后端不提供叫号时间的排序，所以如实显示全部正在叫的号
const current = computed(() => queue.currentCalling)
const nextTickets = computed(() => queue.waitingList.slice(0, NEXT_LIMIT))
const waitingHidden = computed(() => Math.max(0, queue.waitingList.length - NEXT_LIMIT))

const clock = computed(() =>
  now.value.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
)

function enterFullscreen() {
  document.documentElement.requestFullscreen?.()
}
</script>

<template>
  <main class="screen">
    <header class="top">
      <span class="time">{{ clock }}</span>
      <span v-if="queue.error" class="warn">{{ queue.error }}</span>
      <button class="full" @click="enterFullscreen">全屏</button>
    </header>

    <div class="body">
      <section class="current">
        <p class="label">当前叫号</p>
        <div v-if="current.length" class="current-list">
          <div v-for="no in current" :key="no" class="current-no">{{ no }}</div>
        </div>
        <div v-else class="empty">暂无叫号</div>
        <p class="hint">请到前台取餐，号码请留意</p>
      </section>

      <section class="next">
        <p class="label">接下来</p>
        <ol v-if="nextTickets.length" class="next-list">
          <li v-for="no in nextTickets" :key="no">{{ no }}</li>
        </ol>
        <p v-else class="empty-small">暂无等待</p>
        <p v-if="waitingHidden" class="more">还有 {{ waitingHidden }} 位在等待</p>
      </section>
    </div>
  </main>
</template>

<style scoped>
.screen {
  min-height: 100vh;
  background: linear-gradient(160deg, #0b1d33 0%, #111827 100%);
  color: #f9fafb;
  padding: 24px 40px;
  display: flex;
  flex-direction: column;
  gap: 20px;
  box-sizing: border-box;
  overflow-x: hidden;
}
.top {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 16px;
}
.time {
  font-size: 28px;
  color: #9ca3af;
  font-variant-numeric: tabular-nums;
  margin-right: auto;
}
.warn {
  color: #fdba74;
  font-size: 16px;
}
.full {
  background: transparent;
  color: #9ca3af;
  border: 1px solid #374151;
  border-radius: 12px;
  padding: 6px 14px;
  cursor: pointer;
}
.body {
  flex: 1;
  display: grid;
  grid-template-columns: 3fr 2fr;
  gap: 32px;
}
.current,
.next {
  background: rgba(255, 255, 255, 0.04);
  border-radius: 24px;
  padding: 28px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.3);
}
.label {
  font-size: 26px;
  color: #9ca3af;
  margin: 0 0 12px;
  letter-spacing: 2px;
}
.current-list {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 24px;
}
.current-no {
  font-size: 140px;
  font-weight: 800;
  line-height: 1.1;
  text-align: center;
  color: #ff7a45;
  animation: flash 1.2s ease-in-out 3;
  font-variant-numeric: tabular-nums;
}
@keyframes flash {
  0%,
  100% {
    opacity: 1;
    text-shadow: 0 0 0 rgba(255, 122, 69, 0);
  }
  50% {
    opacity: 0.35;
    text-shadow: 0 0 40px rgba(255, 122, 69, 0.9);
  }
}
.hint {
  text-align: center;
  font-size: 24px;
  color: #d1d5db;
  margin: 16px 0 0;
}
.empty {
  font-size: 56px;
  color: #4b5563;
  text-align: center;
}
.next-list {
  list-style: none;
  margin: 0;
  padding: 0;
  font-size: 40px;
  color: #9ca3af;
}
.next-list li {
  padding: 10px 0;
  border-bottom: 1px solid #1f2937;
  font-variant-numeric: tabular-nums;
}
.empty-small {
  font-size: 32px;
  color: #4b5563;
}
.more {
  font-size: 20px;
  color: #6b7280;
  margin-top: 12px;
}
/* 竖屏或窄屏：上下排列，避免横向滚动 */
@media (max-width: 900px) {
  .body {
    grid-template-columns: 1fr;
  }
  .current-no {
    font-size: 96px;
  }
}
</style>
