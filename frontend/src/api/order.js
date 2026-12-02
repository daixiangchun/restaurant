import { http } from './http'

// 顾客端：凭排队号 + 手机号下单、查看订单

// lines: [{ menu_item_id, quantity }]；clientRequestId 由前端生成，防止重复提交
export async function placeOrder(ticketNo, phone, lines, clientRequestId) {
  const { data } = await http.post(
    `/tickets/${ticketNo}/orders`,
    { lines, client_request_id: clientRequestId },
    { params: { phone } },
  )
  return data
}

export async function getMyOrders(ticketNo, phone) {
  const { data } = await http.get(`/tickets/${ticketNo}/orders`, { params: { phone } })
  return data
}
