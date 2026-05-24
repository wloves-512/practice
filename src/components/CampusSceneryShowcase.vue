<template>
  <div class="page">
    <p v-if="loadError" class="err">{{ loadError }}</p>
    <div class="grid">
      <div v-for="(item, idx) in currentPageItems" :key="idx" class="card">
        <div class="card-title">{{ item.title || `图片 ${globalIndex(idx) + 1}` }}</div>
        <div class="img-wrap">
          <el-image
            v-if="item.url"
            :src="item.url"
            fit="cover"
            class="img"
            :preview-src-list="previewList"
            :initial-index="previewIndexFor(idx)"
            preview-teleported
            lazy
          />
          <div v-else class="empty-slot">暂无配置</div>
        </div>
      </div>
    </div>
    <div v-if="totalPages > 1" class="pagination">
      <el-pagination
        v-model:current-page="currentPage"
        :page-size="pageSize"
        :total="items.length"
        layout="prev, pager, next"
        @current-change="handlePageChange"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'

const items = ref([])
const loadError = ref('')
const currentPage = ref(1)
const pageSize = ref(6)

const totalPages = computed(() => Math.ceil(items.value.length / pageSize.value))

const currentPageItems = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  const end = start + pageSize.value
  const pageItems = items.value.slice(start, end)
  
  const out = pageItems.map((x) => ({
    title: x.title || '',
    url: typeof x.url === 'string' ? x.url.trim() : ''
  }))
  
  return out
})

const previewList = computed(() => currentPageItems.value.map((x) => x.url).filter(Boolean))

const globalIndex = (pageIndex) => {
  return (currentPage.value - 1) * pageSize.value + pageIndex
}

const previewIndexFor = (idx) => {
  const url = currentPageItems.value[idx]?.url
  if (!url) return 0
  const i = previewList.value.indexOf(url)
  return i >= 0 ? i : 0
}

const handlePageChange = (page) => {
  currentPage.value = page
}

onMounted(async () => {
  try {
    const base = import.meta.env.BASE_URL || '/'
    const url = `${base}campus-showcase-manifest.json`.replace(/([^:])\/+/g, '$1')
    const res = await fetch(url)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const data = await res.json()
    items.value = Array.isArray(data.scenery) ? data.scenery : []
  } catch (e) {
    console.error(e)
    loadError.value = '无法读取 campus-showcase-manifest.json，请确认文件位于 public 目录。'
  }
})
</script>

<style scoped>
.page {
  padding-bottom: 32px;
}

.hint {
  margin: 0 0 16px;
  font-size: 13px;
  color: #64748b;
  line-height: 1.6;
}

.hint code {
  font-size: 12px;
  background: #f1f5f9;
  padding: 2px 6px;
  border-radius: 4px;
}

.err {
  color: #b91c1c;
  font-size: 14px;
  margin-bottom: 12px;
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
</style>
