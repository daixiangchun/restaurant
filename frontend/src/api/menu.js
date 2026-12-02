import { http } from './http'

// 顾客端：公开菜单，只返回可点的菜
export async function getMenu() {
  const { data } = await http.get('/menu')
  return data
}
