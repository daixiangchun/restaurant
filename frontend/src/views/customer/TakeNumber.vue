<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

import { errorMessage } from '../../api/http'
import { takeTicket } from '../../api/ticket'
import { showToast } from '../../utils/toast'

const router = useRouter()

// 就餐人数与桌型一一对应
const TABLE_OPTIONS = [
  { value: 'small', title: '1-2 人小桌', desc: '适合 1-2 位顾客' },
  { value: 'medium', title: '3-4 人中桌', desc: '适合 3-4 位顾客' },
  { value: 'large', title: '5 人以上大桌', desc: '适合 5 人及以上' },
]

const tableType = ref('small')
const phone = ref('')
const submitting = ref(false)
const ticket = ref(null)

const phoneValid = computed(() => /^\d{11}$/.test(phone.value))
const selectedTitle = computed(() => TABLE_OPTIONS.find((o) => o.value === tableType.value)?.title)

async function handleTakeNumber() {
  if (submitting.value) return
  if (!phoneValid.value) {
    showToast('请输入 11 位手机号', 'error')
    return
  }
  submitting.value = true
  try {
    ticket.value = await takeTicket({ table_type: tableType.value, phone: phone.value })
    // 记住排队号和手机号，后续点菜、查看订单时自动使用
    sessionStorage.setItem(
      'myTicket',
      JSON.stringify({ ticketNo: ticket.value.ticket_no, phone: phone.value }),
    )
    showToast(`取号成功，排队号 ${ticket.value.ticket_no}`, 'success')
  } catch (e) {
    showToast(errorMessage(e), 'error')
  } finally {
    submitting.value = false
  }
}

function takeAnother() {
  ticket.value = null
  phone.value = ''
}
</script>

<template>
  <main class="take-page">
    <header class="hero">
      <h1>欢迎光临</h1>
      <p>请选择就餐人数</p>
    </header>

    <template v-if="!ticket">
      <section class="options" role="radiogroup" aria-label="就餐人数">
        <label
          v-for="opt in TABLE_OPTIONS"
          :key="opt.value"
          class="option"
          :class="{ active: tableType === opt.value }"
        >
          <input v-model="tableType" type="radio" name="tableType" :value="opt.value" class="sr-only" />
          <span class="option-title">{{ opt.title }}</span>
          <span class="option-desc">{{ opt.desc }}</span>
        </label>
      </section>

      <section class="field-card">
        <label class="field-row">
          <svg class="field-icon" viewBox="0 0 24 24" aria-hidden="true">
            <path
              d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z"
            />
          </svg>
          <input
            v-model.trim="phone"
            class="field-input"
            type="tel"
            inputmode="numeric"
            maxlength="11"
            placeholder="请输入 11 位手机号"
            autocomplete="tel"
          />
        </label>
        <p class="field-hint">同一手机号同时只能有一张排队中的号码</p>
      </section>

      <div class="bottom-bar">
        <button class="submit-btn" :disabled="submitting" @click="handleTakeNumber">
          {{ submitting ? '取号中…' : '立即取号' }}
        </button>
      </div>
    </template>

    <section v-else class="result-card">
      <p class="result-label">您的排队号</p>
      <div class="result-no">{{ ticket.ticket_no }}</div>
      <p class="result-info">{{ selectedTitle }} · 前面还有 {{ ticket.waiting_count }} 桌在等</p>
      <p class="result-tip">请留意叫号，可随时查看排队进度</p>
      <button class="primary-btn" @click="router.push('/status')">查看排队进度</button>
      <button class="ghost-btn" @click="takeAnother">重新取号</button>
    </section>
  </main>
</template>

<style scoped>
.take-page {
  min-height: 100vh;
  background: #f7f8fa;
  max-width: 430px;
  margin: 0 auto;
  padding-bottom: 120px;
  box-sizing: border-box;
  overflow-x: hidden;
}
.hero {
  background: linear-gradient(135deg, #ff9a44 0%, #fc6076 100%);
  color: #fff;
  padding: 36px 20px 40px;
  border-radius: 0 0 24px 24px;
  box-shadow: 0 6px 16px rgba(252, 96, 118, 0.25);
}
.hero h1 {
  margin: 0 0 6px;
  font-size: 28px;
  font-weight: 800;
}
.hero p {
  margin: 0;
  font-size: 15px;
  opacity: 0.9;
}
.options {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 20px 16px 0;
}
.option {
  height: 80px;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 0 18px;
  background: #fff;
  border: 2px solid transparent;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  cursor: pointer;
}
.option.active {
  border-color: #ff7a45;
  background: #fff4ee;
}
.option-title {
  font-size: 18px;
  font-weight: 700;
  color: #1f1f1f;
}
.option.active .option-title {
  color: #fa541c;
}
.option-desc {
  font-size: 13px;
  color: #8c8c8c;
  margin-top: 4px;
}
.field-card {
  margin: 20px 16px 0;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  padding: 4px 16px 12px;
}
.field-row {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 52px;
  border-bottom: 1px solid #f0f0f0;
}
.field-icon {
  width: 20px;
  height: 20px;
  fill: #ff7a45;
  flex-shrink: 0;
}
.field-input {
  flex: 1;
  min-width: 0;
  border: none;
  outline: none;
  font-size: 16px;
  background: transparent;
}
.field-hint {
  margin: 10px 0 0;
  font-size: 13px;
  color: #8c8c8c;
}
.bottom-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  max-width: 430px;
  margin: 0 auto;
  padding: 12px 16px calc(12px + env(safe-area-inset-bottom));
  background: #fff;
  box-shadow: 0 -2px 10px rgba(0, 0, 0, 0.05);
  box-sizing: border-box;
}
.submit-btn,
.primary-btn {
  width: 100%;
  height: 56px;
  border: none;
  border-radius: 28px;
  background: linear-gradient(135deg, #ff9a44 0%, #ff7a45 100%);
  color: #fff;
  font-size: 18px;
  font-weight: 700;
  box-shadow: 0 6px 16px rgba(255, 122, 69, 0.35);
  cursor: pointer;
}
.submit-btn:disabled {
  opacity: 0.6;
}
.result-card {
  margin: 24px 16px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  padding: 28px 20px;
  text-align: center;
}
.result-label {
  margin: 0;
  color: #8c8c8c;
}
.result-no {
  font-size: 64px;
  font-weight: 800;
  color: #ff7a45;
  margin: 8px 0;
  font-variant-numeric: tabular-nums;
}
.result-info {
  font-size: 16px;
  margin: 0 0 8px;
}
.result-tip {
  font-size: 14px;
  color: #8c8c8c;
  margin: 0 0 20px;
}
.primary-btn {
  display: block;
  margin-bottom: 12px;
}
.ghost-btn {
  width: 100%;
  height: 52px;
  border-radius: 26px;
  border: 1px solid #ff7a45;
  background: #fff;
  color: #ff7a45;
  font-size: 16px;
  cursor: pointer;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  opacity: 0;
  overflow: hidden;
}
</style>
