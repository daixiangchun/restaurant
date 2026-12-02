import { http } from './http'

// 员工端接口，需要 JWT（由 http 拦截器自动附加）

// 登录使用表单格式（OAuth2PasswordRequestForm）
export async function login(username, password) {
  const body = new URLSearchParams({ username, password })
  const { data } = await http.post('/admin/login', body, {
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  })
  return data
}

// 叫号：按桌型叫下一位（VIP 优先）
export async function callNext(tableType) {
  const { data } = await http.post('/admin/call-next', null, { params: { table_type: tableType } })
  return data
}

// 就餐入座：票 called → seated，桌台 free → occupied
export async function seatTicket(ticketNo, tableId) {
  const { data } = await http.post(`/admin/tickets/${ticketNo}/seated`, { table_id: tableId })
  return data
}

// 过号：只有等待中的票可以过号
export async function skipTicket(ticketNo) {
  const { data } = await http.post(`/admin/tickets/${ticketNo}/skip`)
  return data
}

// 设置优先级：1 = VIP，0 = 普通
export async function setPriority(ticketNo, priority) {
  const { data } = await http.patch(`/admin/tickets/${ticketNo}/priority`, { priority })
  return data
}

export async function listTables() {
  const { data } = await http.get('/admin/tables')
  return data
}

// 桌台流转：occupied → cleaning → free（入座请用 seatTicket）
export async function updateTableStatus(tableId, status) {
  const { data } = await http.patch(`/admin/tables/${tableId}/status`, { status })
  return data
}

export async function listMenu() {
  const { data } = await http.get('/admin/menu')
  return data
}

export async function createMenuItem(payload) {
  const { data } = await http.post('/admin/menu', payload)
  return data
}

// 上传或替换菜品图片。使用 FormData，浏览器会自动设置 multipart 的 Content-Type
export async function uploadMenuImage(itemId, file) {
  const form = new FormData()
  form.append('file', file)
  const { data } = await http.post(`/admin/menu/${itemId}/image`, form)
  return data
}

export async function updateMenuItem(itemId, payload) {
  const { data } = await http.patch(`/admin/menu/${itemId}`, payload)
  return data
}

// 订单列表，status 可为 submitted / served，不传则全部
export async function listOrders(status) {
  const { data } = await http.get('/admin/orders', { params: status ? { status } : {} })
  return data
}

export async function markOrderServed(orderId) {
  const { data } = await http.patch(`/admin/orders/${orderId}/status`, { status: 'served' })
  return data
}
