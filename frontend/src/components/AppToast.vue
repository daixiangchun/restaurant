<script setup>
import { toastState } from '../utils/toast'
</script>

<template>
  <Transition name="toast">
    <div v-if="toastState.visible" class="toast" :class="`toast-${toastState.type}`" role="status">
      {{ toastState.text }}
    </div>
  </Transition>
</template>

<style scoped>
.toast {
  position: fixed;
  top: 20%;
  left: 50%;
  transform: translateX(-50%);
  max-width: 80vw;
  padding: 12px 20px;
  border-radius: 12px;
  background: rgba(31, 31, 31, 0.88);
  color: #fff;
  font-size: 15px;
  text-align: center;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.2);
  z-index: 999;
  pointer-events: none;
}
.toast-success {
  background: rgba(35, 160, 80, 0.92);
}
.toast-error {
  background: rgba(207, 19, 34, 0.92);
}
.toast-enter-active,
.toast-leave-active {
  transition: opacity 0.2s, transform 0.2s;
}
.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translate(-50%, -8px);
}
</style>
