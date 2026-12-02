// 生成 UUID v4，用作下单的幂等键。
// 不用 crypto.randomUUID：它只在 HTTPS 或 localhost 下可用，局域网 http://IP 访问时会不存在。
// crypto.getRandomValues 在非安全上下文中仍然可用。
export function uuid() {
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6] & 0x0f) | 0x40
  bytes[8] = (bytes[8] & 0x3f) | 0x80
  const hex = [...bytes].map((b) => b.toString(16).padStart(2, '0')).join('')
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
}
