<template>
  <div class="lost-shell">
    <header class="shell-header">
      <h1 class="title">校园通知</h1>
      <p class="sub-hint">停水停电、活动安排、安全提醒等；约每 30 秒自动与服务器同步。</p>
    </header>

    <div class="shell-body">
      <div class="page">
        <p v-if="loadError" class="err">{{ loadError }}</p>
        <p v-else-if="loading" class="muted">加载中…</p>
        <p v-else-if="items.length === 0" class="empty">暂无校园通知。</p>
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
              <div class="card-head">
                <div class="card-title">{{ item.title || `通知 ${globalIndex(idx) + 1}` }}</div>
                <el-tag :type="categoryTagType(item.category)" size="small" class="cat-tag">
                  {{ categoryLabel(item.category) }}
                </el-tag>
              </div>
              <div class="img-wrap">
                <el-image
                  v-if="item.imageUrl"
                  :src="item.imageUrl"
                  fit="cover"
                  class="img"
                  lazy
                />
                <div v-else class="empty-slot">
                  <span class="excerpt">{{ excerpt(item.body) }}</span>
                </div>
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

    <el-dialog v-model="detailOpen" :title="active?.title || '通知详情'" width="520px" destroy-on-close>
      <div v-if="active" class="detail-body">
        <div class="detail-meta">
          <el-tag :type="categoryTagType(active.category)" size="small">{{ categoryLabel(active.category) }}</el-tag>
          <span v-if="active.updatedAt" class="time">{{ active.updatedAt }}</span>
        </div>
        <el-image v-if="active.imageUrl" :src="active.imageUrl" fit="contain" class="detail-img" />
        <div class="body-block">
          <div class="desc-label">正文</div>
          <div class="desc-text">{{ active.body }}</div>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { API_BASE_URL } from '@/utils/request'
import { getCampusNoticeList } from '@/api'

const items = ref([])
const loadError = ref('')
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(6)

const detailOpen = ref(false)
const active = ref(null)
let pollTimer = null

const CATEGORY_LABELS = {
  water_power: '停水停电',
  activity: '活动安排',
  safety: '安全提醒',
  general: '其他'
}

const categoryLabel = (c) => CATEGORY_LABELS[c] || '其他'

const categoryTagType = (c) => {
  if (c === 'water_power') return 'warning'
  if (c === 'safety') return 'danger'
  if (c === 'activity') return 'success'
  return 'info'
}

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

const excerpt = (body) => {
  const t = (body || '').replace(/\s+/g, ' ').trim()
  if (!t) return '（无配图）点击查看全文'
  return t.length > 80 ? `${t.slice(0, 80)}…` : t
}

const openDetail = (item) => {
  active.value = { ...item, imageUrl: fullImageUrl(item.imagePath) }
  detailOpen.value = true
}

const handlePageChange = (page) => {
  currentPage.value = page
}

const fingerprint = (list) =>
  list
    .map((x) => `${x.id}:${x.updatedAt || ''}`)
    .sort()
    .join('|')

const mergeList = (next, silent) => {
  const prevFp = fingerprint(items.value)
  const nextFp = fingerprint(next)
  if (silent && nextFp !== prevFp && items.value.length) {
    const oldIds = new Set(items.value.map((x) => x.id))
    const hasNew = next.some((x) => !oldIds.has(x.id))
    if (hasNew) ElMessage.success('有新通知，已同步')
  }
  items.value = next
  const maxPage = Math.max(1, Math.ceil(next.length / pageSize.value) || 1)
  if (currentPage.value > maxPage) currentPage.value = maxPage
}

const load = async (silent) => {
  if (!silent) {
    loadError.value = ''
    loading.value = true
  }
  try {
    const res = await getCampusNoticeList()
    if (res.code === 1) {
      const data = Array.isArray(res.data) ? res.data : []
      mergeList(data, silent)
    } else if (!silent) {
      loadError.value = res.msg || '加载失败'
    }
  } catch (e) {
    console.error(e)
    if (!silent) loadError.value = '无法连接服务器，请稍后重试。'
  } finally {
    if (!silent) loading.value = false
  }
}

onMounted(async () => {
  await load(false)
  pollTimer = window.setInterval(() => load(true), 30000)
})

onUnmounted(() => {
  if (pollTimer) window.clearInterval(pollTimer)
})
</script>

<style scoped>
.sub-hint {
  margin: 8px 0 0;
  font-size: 14px;
  color: #64748b;
  line-height: 1.5;
}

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

.card-head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  border-bottom: 1px solid #f1f5f9;
  min-width: 0;
}

.card-title {
  flex: 1;
  min-width: 0;
  font-size: 13px;
  font-weight: 600;
  color: #334155;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cat-tag {
  flex-shrink: 0;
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
  padding: 12px 14px;
  color: #64748b;
  font-size: 13px;
  line-height: 1.5;
  text-align: left;
}

.excerpt {
  display: -webkit-box;
  -webkit-line-clamp: 5;
  -webkit-box-orient: vertical;
  overflow: hidden;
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

.detail-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}

.detail-meta .time {
  font-size: 12px;
  color: #94a3b8;
}

.detail-img {
  width: 100%;
  max-height: 220px;
  margin-bottom: 16px;
  border-radius: 8px;
  background: #f8fafc;
}

.body-block {
  margin-top: 4px;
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
  line-height: 1.65;
  white-space: pre-wrap;
}
</style>
