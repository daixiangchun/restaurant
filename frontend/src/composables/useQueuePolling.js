import { onBeforeUnmount, onMounted } from 'vue'

/**
 * 轮询组合函数。
 * - start() 开始轮询，立即执行一次，之后每 interval 毫秒执行一次
 * - stop() 停止轮询
 * - 页面切到后台（微信切换、锁屏）时自动暂停，回到前台时立即刷新并恢复
 * - 组件卸载时自动清理定时器和事件监听
 */
export function useQueuePolling(fn, interval = 4000) {
  let timer = null
  let active = false

  const tick = async () => {
    try {
      await fn()
    } catch {
      // 单次失败不中断轮询，错误由调用方在 fn 内部展示
    }
  }

  const stop = () => {
    if (timer) {
      clearInterval(timer)
      timer = null
    }
  }

  const start = () => {
    active = true
    stop()
    if (document.hidden) return
    tick()
    timer = setInterval(tick, interval)
  }

  const onVisibilityChange = () => {
    if (!active) return
    if (document.hidden) {
      stop()
    } else {
      start()
    }
  }

  const cancel = () => {
    active = false
    stop()
  }

  onMounted(() => document.addEventListener('visibilitychange', onVisibilityChange))
  onBeforeUnmount(() => {
    cancel()
    document.removeEventListener('visibilitychange', onVisibilityChange)
  })

  return { start, stop: cancel }
}
