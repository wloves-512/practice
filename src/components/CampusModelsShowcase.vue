<template>
  <div class="page">
    <p v-if="loadError" class="err">{{ loadError }}</p>
    <div class="grid">
      <div v-for="(item, idx) in currentPageItems" :key="idx" class="card">
        <div class="card-title">{{ item.title || `模型 ${globalIndex(idx) + 1}` }}</div>
        <div class="viewer-wrap">
          <!-- Only show model-viewer when it's properly loaded -->
          <model-viewer
            v-if="item.url && modelViewerLoaded"
            :src="item.url"
            camera-controls
            loading="lazy"
            class="model-viewer"
            :alt="item.title"
            @error="onModelError(item)"
            @load="onModelLoad(item)"
          />
          <div v-else-if="!modelViewerLoaded" class="loading-slot">
            正在加载3D查看器...
          </div>
          <div v-else class="empty-slot">暂无配置</div>
          
          <!-- Debug info -->
          <div v-if="debugMode" class="debug-info">
            {{ item.url }}
          </div>
          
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
import { ref, computed, onMounted, nextTick } from 'vue'

const items = ref([])
const loadError = ref('')
const currentPage = ref(1)
const pageSize = ref(6)
const debugMode = ref(true) // Enable debug mode temporarily
const modelViewerLoaded = ref(false)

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

const globalIndex = (pageIndex) => {
  return (currentPage.value - 1) * pageSize.value + pageIndex
}

const handlePageChange = (page) => {
  currentPage.value = page
}

const onModelLoad = (item) => {
  console.log('模型加载成功:', item.title, item.url)
}

const onModelError = (item) => {
  console.error('模型加载失败:', item.title, item.url)
  loadError.value = `模型 "${item.title}" 加载失败，请检查文件路径: ${item.url}`
}

const showFallback = (item) => {
  // Show fallback info if debug mode is on or if there's an error
  return debugMode.value || loadError.value
}

onMounted(async () => {
  try {
    // Dynamically import model-viewer
    await import('@google/model-viewer')
    
    // Wait for next tick to ensure component is registered
    await nextTick()
    
    // Test if model-viewer is available
    if (typeof customElements.get('model-viewer') === 'undefined') {
      console.error('model-viewer component is not registered')
      loadError.value = 'model-viewer组件未正确加载，请检查依赖安装'
      return
    } else {
      console.log('model-viewer component is registered successfully')
      modelViewerLoaded.value = true
    }
    
    const base = import.meta.env.BASE_URL || '/'
    const url = `${base}campus-showcase-manifest.json`.replace(/([^:])\/+/g, '$1')
    const res = await fetch(url)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const data = await res.json()
    items.value = Array.isArray(data.models) ? data.models : []
    
    console.log('加载的模型数据:', items.value)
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

.viewer-wrap {
  height: 220px;
  background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
  position: relative;
}

.model-viewer {
  width: 100%;
  height: 100%;
  display: block;
}

.empty-slot {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #94a3b8;
  font-size: 14px;
}

.loading-slot {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #3b82f6;
  font-size: 14px;
  font-weight: 500;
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

.debug-info {
  position: absolute;
  bottom: 2px;
  left: 2px;
  background: rgba(0, 0, 0, 0.8);
  color: white;
  font-size: 10px;
  padding: 2px 4px;
  border-radius: 2px;
  z-index: 10;
}

.fallback-info {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  text-align: center;
  color: white;
  background: rgba(0, 0, 0, 0.7);
  padding: 10px;
  border-radius: 8px;
  z-index: 5;
}

.model-name {
  font-weight: bold;
  margin-bottom: 5px;
}

.model-path {
  font-size: 11px;
  opacity: 0.8;
  margin-bottom: 5px;
}

.model-note {
  font-size: 12px;
  color: #fbbf24;
}
</style>
