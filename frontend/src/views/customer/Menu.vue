<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { getMenu } from '../../api/menu'
import { errorMessage } from '../../api/http'
import { placeOrder } from '../../api/order'
import { getTicket } from '../../api/ticket'
import { showToast } from '../../utils/toast'
import { uuid } from '../../utils/uuid'

const router = useRouter()

const saved = JSON.parse(sessionStorage.getItem('myTicket') || 'null')
const ticketNo = ref(saved?.ticketNo || '')
const phone = ref(saved?.phone || '')

const ticket = ref(null)
const menu = ref([])
// 购物车：菜品 id → 数量，存 localStorage，切后台或刷新不丢失
const cart = reactive({})
const error = ref('')
const loading = ref(true)
const submitting = ref(false)
const activeCategory = ref('')
// 同一份购物车的提交共用一个幂等键；购物车变化后重新生成
let requestId = null

const cartKey = computed(() => `cart:${ticketNo.value}`)
const canOrder = computed(() => ticket.value?.status === 'seated')

// 分类由菜品的 category 字段生成，保持菜单接口返回的排序
const categories = computed(() => {
  const names = []
  for (const item of menu.value) {
    if (!names.includes(item.category)) names.push(item.category)
  }
  return names
})
const visibleItems = computed(() => menu.value.filter((m) => m.category === activeCategory.value))

const lines = computed(() =>
  Object.entries(cart)
    .filter(([, qty]) => qty > 0)
    .map(([id, qty]) => ({ menu_item_id: Number(id), quantity: qty })),
)
const totalCount = computed(() => lines.value.reduce((s, l) => s + l.quantity, 0))

// 仅用于展示，最终金额以服务端计算为准
const estimate = computed(() => {
  const total = lines.value.reduce((sum, line) => {
    const dish = menu.value.find((m) => m.id === line.menu_item_id)
    return sum + (dish ? Number(dish.price) * line.quantity : 0)
  }, 0)
  return total.toFixed(2)
})

function add(item) {
  cart[item.id] = Math.min((cart[item.id] || 0) + 1, 99)
}

function minus(item) {
  const next = (cart[item.id] || 0) - 1
  if (next <= 0) delete cart[item.id]
  else cart[item.id] = next
}

// 购物车变化时持久化，并作废上一次的幂等键
watch(
  cart,
  () => {
    requestId = null
    if (ticketNo.value) localStorage.setItem(cartKey.value, JSON.stringify(cart))
  },
  { deep: true },
)

async function load() {
  if (!ticketNo.value || !phone.value) {
    error.value = '请先取号，再回来点菜'
    loading.value = false
    return
  }
  try {
    ticket.value = await getTicket(ticketNo.value, phone.value)
    menu.value = await getMenu()
    activeCategory.value = categories.value[0] || ''
    const stored = JSON.parse(localStorage.getItem(cartKey.value) || '{}')
    const validIds = new Set(menu.value.map((m) => String(m.id)))
    for (const [id, qty] of Object.entries(stored)) {
      if (validIds.has(id)) cart[id] = qty
    }
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}

async function handleSubmit() {
  if (!lines.value.length || submitting.value) return
  submitting.value = true
  requestId ||= uuid()
  try {
    await placeOrder(ticketNo.value, phone.value, lines.value, requestId)
    requestId = null
    Object.keys(cart).forEach((k) => delete cart[k])
    localStorage.removeItem(cartKey.value)
    showToast('下单成功，请稍候上菜', 'success')
    router.push('/orders')
  } catch (e) {
    showToast(errorMessage(e), 'error')
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

<template>
  <main class="menu-page">
    <header class="page-head">
      <h1>扫码点餐</h1>
      <button v-if="ticket" class="head-link" @click="router.push('/orders')">我的订单</button>
    </header>

    <p v-if="loading" class="notice">加载中…</p>

    <section v-else-if="error && !ticket" class="notice-card">
      <p class="notice-text">{{ error }}</p>
      <button class="primary-btn" @click="router.push('/take')">去取号</button>
    </section>

    <template v-else>
      <section v-if="!canOrder" class="notice-card">
        <p class="notice-title">{{ ticket.ticket_no }} 尚未入座</p>
        <p class="notice-text">入座后才能点菜，请在前台等待叫号。</p>
        <button class="ghost-btn" @click="router.push('/status')">查看排队进度</button>
      </section>

      <div v-else class="shop">
        <!-- 左侧分类导航 -->
        <nav class="sidebar" aria-label="菜品分类">
          <button
            v-for="cat in categories"
            :key="cat"
            class="side-item"
            :class="{ active: cat === activeCategory }"
            @click="activeCategory = cat"
          >
            {{ cat }}
          </button>
        </nav>

        <!-- 右侧菜品列表 -->
        <section class="dish-list">
          <p v-if="!menu.length" class="notice-text">菜单暂时为空</p>
          <article v-for="item in visibleItems" :key="item.id" class="dish-card">
            <img v-if="item.image_url" :src="item.image_url" :alt="item.name" class="dish-img" loading="lazy" />
            <div v-else class="dish-img dish-img-empty">{{ item.name.slice(0, 1) }}</div>

            <div class="dish-body">
              <h2 class="dish-name">{{ item.name }}</h2>
              <div class="dish-foot">
                <span class="dish-price">¥{{ item.price }}</span>
                <div class="stepper">
                  <template v-if="cart[item.id]">
                    <button class="step" aria-label="减少" @click="minus(item)">−</button>
                    <span class="qty">{{ cart[item.id] }}</span>
                  </template>
                  <button class="step step-add" aria-label="增加" @click="add(item)">+</button>
                </div>
              </div>
            </div>
          </article>
        </section>
      </div>

      <!-- 底部购物车栏 -->
      <footer v-if="canOrder" class="cart-bar">
        <div class="cart-icon" aria-label="购物车">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M7 18a2 2 0 1 0 0 4 2 2 0 0 0 0-4zm10 0a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM1 2h3l2.7 12.4a2 2 0 0 0 2 1.6h9.7a2 2 0 0 0 2-1.6L22 6H6" />
          </svg>
          <span v-if="totalCount" class="badge">{{ totalCount }}</span>
        </div>
        <div class="cart-total">
          <span class="cart-label">合计</span>
          <span class="cart-amount">¥{{ estimate }}</span>
        </div>
        <button class="checkout-btn" :disabled="!lines.length || submitting" @click="handleSubmit">
          {{ submitting ? '提交中…' : '去结算' }}
        </button>
      </footer>
    </template>
  </main>
</template>

<style scoped>
.menu-page {
  min-height: 100vh;
  max-width: 430px;
  margin: 0 auto;
  background: #f7f8fa;
  box-sizing: border-box;
  padding-bottom: 96px;
  overflow-x: hidden;
}
.page-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 16px 12px;
  background: #fff;
}
.page-head h1 {
  margin: 0;
  font-size: 20px;
  font-weight: 800;
}
.head-link {
  border: none;
  background: transparent;
  color: #ff7a45;
  font-size: 15px;
  cursor: pointer;
}
.notice {
  text-align: center;
  color: #8c8c8c;
  padding: 40px 0;
}
.notice-card {
  margin: 24px 16px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  padding: 24px 20px;
  text-align: center;
}
.notice-title {
  font-size: 18px;
  font-weight: 700;
  margin: 0 0 8px;
}
.notice-text {
  color: #8c8c8c;
  font-size: 14px;
  margin: 0 0 16px;
}
.primary-btn,
.ghost-btn {
  display: block;
  width: 100%;
  height: 48px;
  border-radius: 24px;
  font-size: 16px;
  cursor: pointer;
}
.primary-btn {
  border: none;
  background: linear-gradient(135deg, #ff9a44 0%, #ff7a45 100%);
  color: #fff;
  font-weight: 700;
}
.ghost-btn {
  border: 1px solid #ff7a45;
  background: #fff;
  color: #ff7a45;
  margin-top: 10px;
}

/* 左右分栏：左侧分类 88px，右侧菜品列表自适应 */
.shop {
  display: flex;
  align-items: stretch;
  min-height: calc(100vh - 120px);
}
.sidebar {
  width: 88px;
  flex-shrink: 0;
  background: #fff;
  overflow-y: auto;
  position: sticky;
  top: 0;
  align-self: flex-start;
  max-height: calc(100vh - 120px);
}
.side-item {
  display: block;
  width: 100%;
  padding: 16px 8px;
  border: none;
  background: transparent;
  font-size: 14px;
  color: #595959;
  text-align: center;
  position: relative;
  cursor: pointer;
}
.side-item.active {
  color: #ff7a45;
  font-weight: 700;
  background: #fff4ee;
}
.side-item.active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 50%;
  transform: translateY(-50%);
  width: 4px;
  height: 18px;
  border-radius: 0 4px 4px 0;
  background: #ff7a45;
}
.dish-list {
  flex: 1;
  min-width: 0;
  padding: 12px;
  box-sizing: border-box;
}
.dish-card {
  display: flex;
  gap: 12px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  padding: 10px;
  margin-bottom: 12px;
}
.dish-img {
  width: 80px;
  height: 80px;
  border-radius: 12px;
  object-fit: cover;
  flex-shrink: 0;
}
.dish-img-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  background: #fff1e8;
  color: #ff7a45;
  font-size: 28px;
  font-weight: 700;
}
.dish-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.dish-name {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: #1f1f1f;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.dish-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.dish-price {
  color: #f5222d;
  font-weight: 700;
  font-size: 17px;
}
.stepper {
  display: flex;
  align-items: center;
  gap: 8px;
}
.step {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  border: 1px solid #ff7a45;
  background: #fff;
  color: #ff7a45;
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
}
.step-add {
  background: #ff7a45;
  color: #fff;
}
.qty {
  min-width: 18px;
  text-align: center;
  font-weight: 600;
}

/* 底部购物车栏 */
.cart-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  max-width: 430px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 16px calc(10px + env(safe-area-inset-bottom));
  background: #fff;
  box-shadow: 0 -2px 10px rgba(0, 0, 0, 0.06);
  box-sizing: border-box;
}
.cart-icon {
  position: relative;
  width: 48px;
  height: 48px;
  border-radius: 50%;
  background: #fff4ee;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.cart-icon svg {
  width: 24px;
  height: 24px;
  fill: none;
  stroke: #ff7a45;
  stroke-width: 2;
  stroke-linejoin: round;
}
.badge {
  position: absolute;
  top: -4px;
  right: -4px;
  min-width: 20px;
  height: 20px;
  padding: 0 5px;
  border-radius: 10px;
  background: #f5222d;
  color: #fff;
  font-size: 12px;
  line-height: 20px;
  text-align: center;
}
.cart-total {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.cart-label {
  font-size: 12px;
  color: #8c8c8c;
}
.cart-amount {
  font-size: 20px;
  font-weight: 800;
  color: #f5222d;
}
.checkout-btn {
  height: 48px;
  padding: 0 24px;
  border: none;
  border-radius: 24px;
  background: linear-gradient(135deg, #ff9a44 0%, #ff7a45 100%);
  color: #fff;
  font-size: 16px;
  font-weight: 700;
  cursor: pointer;
  flex-shrink: 0;
}
.checkout-btn:disabled {
  opacity: 0.5;
}
</style>
