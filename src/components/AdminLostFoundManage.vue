<template>
  <div class="lost-shell">
    <header class="shell-header">
      <h1 class="title">失物招领</h1>
      <p class="admin-hint">布局与学生端「失物查看」一致；点击卡片查看详情，在此发布或编辑。</p>
    </header>

    <div class="shell-body">
      <div class="toolbar-inner">
        <el-button type="primary" @click="load">刷新</el-button>
        <el-button type="success" @click="openCreate">新增失物</el-button>
      </div>

      <div class="page">
        <p v-if="loadError" class="err">{{ loadError }}</p>
        <p v-else-if="loading" class="muted">加载中…</p>
        <p v-else-if="items.length === 0" class="empty">暂无失物记录，请点击「新增失物」。</p>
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
                <div class="card-title">{{ item.name || `物品 ${globalIndex(idx) + 1}` }}</div>
                <el-tag
                  :type="item.published ? 'success' : 'info'"
                  size="small"
                  class="pub-tag"
                  @click.stop
                >
                  {{ item.published ? '已发布' : '未发布' }}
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

    <!-- 详情（与学生端失物查看弹窗一致，并增加管理操作） -->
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
        <div class="detail-actions">
          <span class="pub-label">学生端展示</span>
          <el-switch
            :model-value="active.published"
            @update:model-value="(v) => onDetailPublish(v)"
          />
        </div>
      </div>
      <template #footer>
        <el-button @click="detailOpen = false">关闭</el-button>
        <el-button type="danger" plain @click="onDeleteFromDetail">删除</el-button>
        <el-button type="primary" @click="openEditFromDetail">编辑</el-button>
      </template>
    </el-dialog>

    <!-- 新增/编辑表单（原逻辑保留） -->
    <el-dialog v-model="visible" :title="edit.id ? '编辑失物' : '新增失物'" width="560px" destroy-on-close>
      <el-form label-width="100px">
        <el-form-item label="物品照片" required>
          <div class="up-row">
            <el-upload
              :show-file-list="false"
              accept="image/png,image/jpeg,image/gif,image/webp"
              :http-request="doUpload"
            >
              <el-button type="primary" plain>上传图片</el-button>
            </el-upload>
            <el-image v-if="edit.imagePath" :src="imgUrl(edit.imagePath)" class="up-preview" fit="cover" />
          </div>
          <p v-if="edit.imagePath" class="hint">{{ edit.imagePath }}</p>
        </el-form-item>
        <el-form-item label="名称" required>
          <el-input v-model="edit.name" maxlength="120" show-word-limit placeholder="如：黑色双肩包" />
        </el-form-item>
        <el-form-item label="形状">
          <el-input v-model="edit.shape" maxlength="80" placeholder="如：长方形、圆形" />
        </el-form-item>
        <el-form-item label="大小">
          <el-input v-model="edit.sizeDesc" maxlength="120" placeholder="如：长约30cm" />
        </el-form-item>
        <el-form-item label="颜色">
          <el-input v-model="edit.color" maxlength="80" placeholder="如：藏青色" />
        </el-form-item>
        <el-form-item label="丢失地点">
          <el-input v-model="edit.lostLocation" maxlength="200" placeholder="如：航空港校区足球场附近" />
        </el-form-item>
        <el-form-item label="详细说明">
          <el-input v-model="edit.description" type="textarea" rows="4" maxlength="2000" show-word-limit />
        </el-form-item>
        <el-form-item label="排序值">
          <el-input-number v-model="edit.sortOrder" :min="0" :max="99999" controls-position="right" />
        </el-form-item>
        <el-form-item label="已发布">
          <el-switch v-model="edit.published" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { API_BASE_URL } from '@/utils/request'
import {
  adminGetLostFoundList,
  adminCreateLostFound,
  adminUpdateLostFound,
  adminDeleteLostFound,
  adminUploadLostFoundImage
} from '@/api'

const loading = ref(false)
const loadError = ref('')
const items = ref([])
const currentPage = ref(1)
const pageSize = ref(6)

const detailOpen = ref(false)
const active = ref(null)

const visible = ref(false)
const saving = ref(false)

const emptyEdit = () => ({
  id: null,
  imagePath: '',
  name: '',
  shape: '',
  sizeDesc: '',
  color: '',
  lostLocation: '',
  description: '',
  published: false,
  sortOrder: 0
})

const edit = ref(emptyEdit())

const imgUrl = (p) => {
  const s = (p || '').trim()
  if (!s) return ''
  if (s.startsWith('http://') || s.startsWith('https://')) return s
  return `${API_BASE_URL}${s.startsWith('/') ? s : `/${s}`}`
}

const fullImageUrl = (p) => imgUrl(p)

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
    { label: '丢失地点', value: a.lostLocation },
    { label: '排序', value: a.sortOrder != null ? String(a.sortOrder) : '' },
    { label: '创建时间', value: a.createdAt || '' },
    { label: '更新时间', value: a.updatedAt || '' }
  ]
})

const syncItemPublished = (id, published) => {
  const row = items.value.find((x) => x.id === id)
  if (row) row.published = published
}

const load = async () => {
  loadError.value = ''
  loading.value = true
  try {
    const res = await adminGetLostFoundList()
    if (res.code === 1) {
      items.value = res.data || []
      const maxPage = Math.max(1, Math.ceil(items.value.length / pageSize.value) || 1)
      if (currentPage.value > maxPage) currentPage.value = maxPage
    } else {
      loadError.value = res.msg || '加载失败'
    }
  } catch {
    loadError.value = '无法连接服务器，请稍后重试。'
  } finally {
    loading.value = false
  }
}

const handlePageChange = (page) => {
  currentPage.value = page
}

const openDetail = (item) => {
  active.value = { ...item, imageUrl: fullImageUrl(item.imagePath) }
  detailOpen.value = true
}

const onDetailPublish = async (val) => {
  const a = active.value
  if (!a?.id) return
  try {
    const res = await adminUpdateLostFound({ id: a.id, published: val })
    if (res.code === 1) {
      a.published = val
      syncItemPublished(a.id, val)
      ElMessage.success(val ? '已发布' : '已下架')
    } else {
      ElMessage.error(res.msg || '更新失败')
    }
  } catch {
    ElMessage.error('更新失败')
  }
}

const openCreate = () => {
  edit.value = emptyEdit()
  visible.value = true
}

const openEditFromDetail = () => {
  const a = active.value
  if (!a) return
  edit.value = {
    id: a.id,
    imagePath: a.imagePath || '',
    name: a.name || '',
    shape: a.shape || '',
    sizeDesc: a.sizeDesc || '',
    color: a.color || '',
    lostLocation: a.lostLocation || '',
    description: a.description || '',
    published: !!a.published,
    sortOrder: a.sortOrder ?? 0
  }
  detailOpen.value = false
  visible.value = true
}

const doUpload = async ({ file, onSuccess, onError }) => {
  const raw = file?.raw ?? file
  const fd = new FormData()
  fd.append('file', raw)
  try {
    const res = await adminUploadLostFoundImage(fd)
    if (res.code === 1 && res.data?.imagePath) {
      edit.value.imagePath = res.data.imagePath
      ElMessage.success('图片已上传')
      onSuccess?.(res)
    } else {
      ElMessage.error(res.msg || '上传失败')
      onError?.(new Error(res.msg))
    }
  } catch (e) {
    onError?.(e)
  }
}

const save = async () => {
  const p = edit.value
  if (!p.imagePath?.trim()) {
    ElMessage.warning('请先上传物品照片')
    return
  }
  if (!p.name?.trim()) {
    ElMessage.warning('请填写物品名称')
    return
  }
  saving.value = true
  try {
    const body = {
      name: p.name,
      imagePath: p.imagePath,
      shape: p.shape,
      sizeDesc: p.sizeDesc,
      color: p.color,
      lostLocation: p.lostLocation,
      description: p.description,
      published: p.published,
      sortOrder: p.sortOrder
    }
    let res
    if (p.id) {
      res = await adminUpdateLostFound({ id: p.id, ...body })
    } else {
      res = await adminCreateLostFound(body)
    }
    if (res.code === 1) {
      ElMessage.success('已保存')
      visible.value = false
      await load()
    } else {
      ElMessage.error(res.msg || '保存失败')
    }
  } catch {
    ElMessage.error('保存失败')
  } finally {
    saving.value = false
  }
}

const onDeleteFromDetail = () => {
  const a = active.value
  if (!a?.id) return
  ElMessageBox.confirm(`确定删除「${a.name || '该物品'}」吗？`, '提示', {
    type: 'warning',
    confirmButtonText: '删除',
    cancelButtonText: '取消'
  })
    .then(async () => {
      const res = await adminDeleteLostFound(a.id)
      if (res.code === 1) {
        ElMessage.success('已删除')
        detailOpen.value = false
        active.value = null
        await load()
      } else {
        ElMessage.error(res.msg || '删除失败')
      }
    })
    .catch(() => {})
}

onMounted(() => load())
</script>

<style scoped>
.admin-hint {
  margin: 8px 0 0;
  font-size: 14px;
  color: #64748b;
  line-height: 1.5;
}

.toolbar-inner {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 16px;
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

.pub-tag {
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

.detail-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid #f1f5f9;
}

.pub-label {
  font-size: 13px;
  color: #64748b;
}

.up-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.up-preview {
  width: 120px;
  height: 120px;
  border-radius: 8px;
  border: 1px solid #e2e8f0;
}

.hint {
  margin: 6px 0 0;
  font-size: 12px;
  color: #94a3b8;
  word-break: break-all;
}
</style>
