<template>
  <div class="lost-shell">
    <header class="shell-header">
      <h1 class="title">失物查看</h1>
    </header>

    <div class="shell-body">
      <div class="page">
        <p v-if="loadError" class="err">{{ loadError }}</p>
        <p v-else-if="loading" class="muted">加载中…</p>
        <p v-else-if="items.length === 0" class="empty">暂无失物信息。</p>
        <template v-else>
          <div class="grid">
            <div
              v-for="(item, idx) in currentPageItems"
              :key="item.id || idx"
              class="card"
              role="button"
              tabindex="0"
              @click="openDetail(item)"
              @keydown.enter.prevent="openDetail(item)"
            >
              <div class="card-title">{{ item.name || `物品 ${globalIndex(idx) + 1}` }}</div>
              <div class="img-wrap">
                <el-image
                  v-if="item.imageUrl"
                  :src="item.imageUrl"
                  fit="cover"
                  class="img"
                  lazy
                />
                <div v-else class="empty-slot">暂无图片</div>
              </div>
            </div>
          </div>
          <div v-if="items.length > 0" class="pagination">
            <el-pagination
              v-model:current-page="currentPage"
              :page-size="pageSize"
              :total="items.length"
              layout="prev, pager, next"
              @current-change="handlePageChange"
            />
          </div>
        </template>
      </div>
    </div>

    <el-dialog v-model="detailOpen" :title="active?.name || '物品详情'" width="480px" destroy-on-close>
      <div v-if="active" class="detail-body">
        <el-image v-if="active.imageUrl" :src="active.imageUrl" fit="contain" class="detail-img" />
        <dl class="dl">
          <template v-for="row in detailRows" :key="row.label">
            <dt>{{ row.label }}</dt>
            <dd>{{ row.value || '—' }}</dd>
          </template>
        </dl>
        <div v-if="active.description" class="desc-block">
          <div class="desc-label">补充说明</div>
          <div class="desc-text">{{ active.description }}</div>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { API_BASE_URL } from '@/utils/request'
import { getLostFoundList } from '@/api'

const items = ref([])
const loadError = ref('')
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(6)

const detailOpen = ref(false)
const active = ref(null)

const fullImageUrl = (p) => {
  const s = (p || '').trim()
  if (!s) return ''
  if (s.startsWith('http://') || s.startsWith('https://')) return s
  return `${API_BASE_URL}${s.startsWith('/') ? s : `/${s}`}`
}

const currentPageItems = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  const slice = items.value.slice(start, start + pageSize.value)
  return slice.map((x) => ({
    ...x,
    imageUrl: fullImageUrl(x.imagePath)
  }))
})

const globalIndex = (pageIndex) => (currentPage.value - 1) * pageSize.value + pageIndex

const detailRows = computed(() => {
  const a = active.value
  if (!a) return []
  return [
    { label: '形状', value: a.shape },
    { label: '大小', value: a.sizeDesc },
    { label: '颜色', value: a.color },
    { label: '丢失地点', value: a.lostLocation }
  ]
})

const openDetail = (item) => {
  active.value = { ...item, imageUrl: fullImageUrl(item.imagePath) }
  detailOpen.value = true
}

const handlePageChange = (page) => {
  currentPage.value = page
}

onMounted(async () => {
  loading.value = true
  try {
    const res = await getLostFoundList()
    if (res.code === 1) {
      items.value = Array.isArray(res.data) ? res.data : []
    } else {
      loadError.value = res.msg || '加载失败'
    }
  } catch (e) {
    console.error(e)
    loadError.value = '无法连接服务器，请稍后重试。'
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
/* 与校园展示 CampusShowcaseShell 一致的外壳 */
.lost-shell {
  max-width: 1100px;
  margin: 0 auto;
}

.shell-header {
  margin-bottom: 20px;
}

.title {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
  color: #0f172a;
}

.shell-body {
  min-height: 200px;
}

.page {
  padding-bottom: 32px;
}

.err {
  color: #b91c1c;
  font-size: 14px;
  margin-bottom: 12px;
}

.empty {
  color: #64748b;
  font-size: 15px;
}

.muted {
  color: #64748b;
  font-size: 14px;
}

.grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}

@media (max-width: 900px) {
  .grid {
    grid-template-columns: 1fr;
  }
}

.card {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
  cursor: pointer;
  transition: box-shadow 0.2s, transform 0.15s;
}

.card:hover {
  box-shadow: 0 6px 20px rgba(15, 23, 42, 0.1);
  transform: translateY(-1px);
}

.card:focus-visible {
  outline: 2px solid #0f766e;
  outline-offset: 2px;
}

.card-title {
  padding: 10px 12px;
  font-size: 13px;
  font-weight: 600;
  color: #334155;
  border-bottom: 1px solid #f1f5f9;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.img-wrap {
  height: 200px;
  background: #f8fafc;
}

.img {
  width: 100%;
  height: 100%;
  display: block;
}

.img :deep(.el-image__inner) {
  width: 100%;
  height: 100%;
}

.empty-slot {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #94a3b8;
  font-size: 14px;
}

.pagination {
  display: flex;
  justify-content: center;
  margin-top: 24px;
}

.pagination :deep(.el-pagination) {
  --el-pagination-button-bg-color: #f1f5f9;
  --el-pagination-hover-color: #0f766e;
}

.detail-body {
  padding: 0 4px;
}

.detail-img {
  width: 100%;
  max-height: 220px;
  margin-bottom: 16px;
  border-radius: 8px;
  background: #f8fafc;
}

.dl {
  margin: 0;
  display: grid;
  grid-template-columns: 88px 1fr;
  gap: 8px 12px;
  font-size: 14px;
  color: #334155;
}

.dl dt {
  margin: 0;
  color: #64748b;
  font-weight: 500;
}

.dl dd {
  margin: 0;
  word-break: break-word;
}

.desc-block {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid #f1f5f9;
}

.desc-label {
  font-size: 13px;
  font-weight: 600;
  color: #64748b;
  margin-bottom: 8px;
}

.desc-text {
  font-size: 14px;
  color: #334155;
  line-height: 1.6;
  white-space: pre-wrap;
}
</style>
