<script setup>
import { onMounted, reactive, ref } from 'vue'

import { createMenuItem, listMenu, updateMenuItem, uploadMenuImage } from '../../api/admin'
import { errorMessage } from '../../api/http'
import PageHeader from '../../components/PageHeader.vue'

const items = ref([])
const message = ref('')
const isError = ref(false)

const form = reactive({ name: '', category: '', price: '', sort_order: 0 })

function notify(text, error = false) {
  message.value = text
  isError.value = error
}

async function load() {
  try {
    items.value = await listMenu()
  } catch (e) {
    notify(errorMessage(e), true)
  }
}

async function create() {
  if (!form.name || !form.category) {
    notify('请填写菜名和分类', true)
    return
  }
  if (!/^\d+(\.\d{1,2})?$/.test(String(form.price)) || Number(form.price) <= 0) {
    notify('价格必须大于 0，最多两位小数', true)
    return
  }
  try {
    await createMenuItem({
      name: form.name,
      category: form.category,
      price: String(form.price),
      sort_order: Number(form.sort_order) || 0,
    })
    form.name = ''
    form.price = ''
    notify('已添加菜品')
    await load()
  } catch (e) {
    notify(errorMessage(e), true)
  }
}

// 保存某一行的修改（名称、分类、价格、排序）
async function saveRow(item) {
  try {
    await updateMenuItem(item.id, {
      name: item.name,
      category: item.category,
      price: String(item.price),
      sort_order: Number(item.sort_order),
    })
    notify(`已保存「${item.name}」`)
    await load()
  } catch (e) {
    notify(errorMessage(e), true)
  }
}

async function toggleAvailable(item) {
  try {
    await updateMenuItem(item.id, { is_available: !item.is_available })
    notify(item.is_available ? `「${item.name}」已下架` : `「${item.name}」已上架`)
    await load()
  } catch (e) {
    notify(errorMessage(e), true)
  }
}

// 与后端 MENU_IMAGE_MAX_BYTES 保持一致，提前提示，避免无谓的上传
const MAX_IMAGE_BYTES = 2 * 1024 * 1024
const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/webp']

async function uploadImage(item, event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  if (!ALLOWED_TYPES.includes(file.type)) {
    notify('仅支持 JPG、PNG、WebP 图片', true)
    return
  }
  if (file.size > MAX_IMAGE_BYTES) {
    notify('图片不能超过 2MB', true)
    return
  }
  try {
    const updated = await uploadMenuImage(item.id, file)
    item.image_url = updated.image_url
    notify(`已更新「${item.name}」的图片`)
  } catch (e) {
    notify(errorMessage(e), true)
  }
}

onMounted(load)
</script>

<template>
  <div>
    <PageHeader title="菜单管理">
      <span v-if="message" :class="isError ? 'msg-error' : 'msg-ok'">{{ message }}</span>
    </PageHeader>

    <section class="panel">
      <h2 class="panel-title">新增菜品</h2>
      <div class="form-row">
        <input v-model.trim="form.name" class="input" placeholder="菜名" maxlength="100" />
        <input v-model.trim="form.category" class="input" placeholder="分类，如 热菜" maxlength="50" />
        <input v-model="form.price" class="input input-narrow" placeholder="价格" inputmode="decimal" />
        <input v-model.number="form.sort_order" class="input input-narrow" type="number" placeholder="排序" />
        <button class="btn btn-primary" @click="create">添加</button>
      </div>
    </section>

    <section class="panel">
      <h2 class="panel-title">全部菜品（{{ items.length }}）</h2>
      <table class="menu-table">
        <thead>
          <tr>
            <th>图片</th>
            <th>菜名</th>
            <th>分类</th>
            <th>价格</th>
            <th>排序</th>
            <th>状态</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in items" :key="item.id" :class="{ off: !item.is_available }">
            <td class="img-cell">
              <img v-if="item.image_url" :src="item.image_url" :alt="item.name" class="thumb" />
              <span v-else class="no-img">无图</span>
              <label class="btn-sm upload-btn">
                {{ item.image_url ? '更换' : '上传' }}
                <input type="file" accept="image/jpeg,image/png,image/webp" hidden @change="uploadImage(item, $event)" />
              </label>
            </td>
            <td><input v-model="item.name" class="input-sm" maxlength="100" /></td>
            <td><input v-model="item.category" class="input-sm" maxlength="50" /></td>
            <td><input v-model="item.price" class="input-sm input-narrow" inputmode="decimal" /></td>
            <td><input v-model.number="item.sort_order" class="input-sm input-narrow" type="number" /></td>
            <td>{{ item.is_available ? '可点' : '已下架' }}</td>
            <td class="actions">
              <button class="btn-sm" @click="saveRow(item)">保存</button>
              <button class="btn-sm" @click="toggleAvailable(item)">
                {{ item.is_available ? '下架' : '上架' }}
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-if="!items.length" class="empty">还没有菜品</p>
    </section>
  </div>
</template>

<style scoped>
.panel {
  background: #fff;
  border: 1px solid #dee2e6;
  border-radius: 10px;
  padding: 16px;
  margin-bottom: 16px;
}
.panel-title {
  font-size: 16px;
  margin: 0 0 12px;
}
.form-row {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.form-row .input {
  flex: 1;
  min-width: 140px;
}
.input,
.input-sm {
  height: 38px;
  border: 1px solid #ced4da;
  border-radius: 6px;
  padding: 0 10px;
  font-size: 15px;
}
.input-sm {
  width: 100%;
}
.input-narrow {
  width: 110px !important;
  flex: none !important;
}
.menu-table {
  width: 100%;
  border-collapse: collapse;
}
.menu-table th,
.menu-table td {
  padding: 8px;
  border-bottom: 1px solid #f1f3f5;
  text-align: left;
  vertical-align: middle;
}
.menu-table tr.off td {
  color: #868e96;
}
.actions {
  white-space: nowrap;
  display: flex;
  gap: 6px;
}
.btn {
  height: 38px;
  padding: 0 18px;
  border-radius: 6px;
  border: 1px solid #ced4da;
  cursor: pointer;
  font-size: 15px;
}
.btn-primary {
  background: #d9480f;
  color: #fff;
  border-color: #d9480f;
}
.btn-sm {
  height: 30px;
  padding: 0 10px;
  border: 1px solid #ced4da;
  border-radius: 6px;
  background: #fff;
  cursor: pointer;
}
.empty {
  color: #868e96;
}
.img-cell {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 150px;
}
.thumb {
  width: 56px;
  height: 56px;
  object-fit: cover;
  border-radius: 6px;
  border: 1px solid #dee2e6;
}
.no-img {
  width: 56px;
  color: #adb5bd;
  font-size: 13px;
}
.upload-btn {
  cursor: pointer;
  display: inline-block;
}
.msg-ok {
  color: #2b8a3e;
  font-size: 14px;
}
.msg-error {
  color: #c92a2a;
  font-size: 14px;
}
</style>
