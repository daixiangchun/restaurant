import { reactive } from 'vue'

// 全局轻提示状态，由 components/AppToast.vue 渲染
export const toastState = reactive({
  visible: false,
  text: '',
  type: 'info', // info | success | error
})

let timer = null

export function showToast(text, type = 'info', duration = 2200) {
  toastState.text = text
  toastState.type = type
  toastState.visible = true
  clearTimeout(timer)
  timer = setTimeout(() => {
    toastState.visible = false
  }, duration)
}
