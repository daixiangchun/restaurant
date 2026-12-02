<script setup>
defineProps({
  title: { type: String, required: true },
})
</script>

<template>
  <header class="page-header">
    <h1 class="page-header-title">{{ title }}</h1>
    <div class="page-header-actions">
      <slot />
    </div>
  </header>
</template>

<style scoped>
.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
  flex-wrap: wrap;
}
.page-header-title {
  font-size: 22px;
  font-weight: 700;
  margin: 0;
}
.page-header-actions {
  display: flex;
  gap: 8px;
  align-items: center;
}
</style>
