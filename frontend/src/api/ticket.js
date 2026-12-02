import { http } from './http'

// 顾客端接口，无需登录

// 取号：{ table_type, phone }
export async function takeTicket(payload) {
  const { data } = await http.post('/tickets', payload)
  return data
}

// 查询自己的票：排队号和手机号必须同时匹配
export async function getTicket(ticketNo, phone) {
  const { data } = await http.get(`/tickets/${ticketNo}`, { params: { phone } })
  return data
}

// 大屏与排队概览
export async function getQueueStatus() {
  const { data } = await http.get('/queue/status')
  return data
}
