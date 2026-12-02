<script setup>
import { computed } from 'vue'

const props = defineProps({
  status: { type: String, required: true },
})

const LABELS = { free: '空闲', occupied: '占用', cleaning: '待清理' }
const label = computed(() => LABELS[props.status] || props.status)
</script>

<template>
  <span class="badge" :class="`badge-${status}`">{{ label }}</span>
</template>

<style scoped>
.badge {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 600;
  color: #fff;
}
.badge-free { background: #2b8a3e; }
.badge-occupied { background: #c92a2a; }
.badge-cleaning { background: #e8590c; }
</style>
