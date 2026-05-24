<template>
  <div class="page">
    <h1 class="h1">损坏维修</h1>
    <p class="desc">查看学生报修；点击图片可看详情。状态：未维修 → 维修中 → 完成后可删除记录。</p>
    <div class="toolbar">
      <el-button type="primary" @click="load">刷新</el-button>
    </div>

    <el-table v-loading="loading" :data="rows" stripe border style="width: 100%">
      <el-table-column label="图" width="88">
        <template #default="{ row }">
          <el-image
            v-if="row.imagePath"
            :src="imgUrl(row.imagePath)"
            fit="cover"
            class="thumb click"
            @click="openDetail(row)"
          />
          <span v-else class="muted">无图</span>
        </template>
      </el-table-column>
      <el-table-column prop="reporterName" label="报修人" width="100" />
      <el-table-column prop="itemName" label="物品" min-width="110" show-overflow-tooltip />
      <el-table-column prop="location" label="位置" min-width="110" show-overflow-tooltip />
      <el-table-column prop="contactPhone" label="电话" width="120" />
      <el-table-column prop="studentUsername" label="学号" width="120" show-overflow-tooltip />
      <el-table-column label="状态" width="130">
        <template #default="{ row }">
          <el-select
            :model-value="row.status"
            size="small"
            style="width: 118px"
            @update:model-value="(v) => onStatusChange(row, v)"
          >
            <el-option label="未维修" value="pending" />
            <el-option label="维修中" value="in_progress" />
            <el-option label="已完成" value="completed" />
          </el-select>
        </template>
      </el-table-column>
      <el-table-column prop="createdAt" label="提交时间" width="160" />
      <el-table-column label="操作" width="88">
        <template #default="{ row }">
          <el-button
            link
            type="danger"
            :disabled="row.status !== 'completed'"
            @click="onDelete(row)"
          >
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="detailOpen" title="报修详情" width="520px" destroy-on-close>
      <div v-if="active" class="detail">
        <el-image v-if="active.imageUrl" :src="active.imageUrl" fit="contain" class="detail-img" />
        <dl class="dl">
          <dt>报修人</dt>
          <dd>{{ active.reporterName || '—' }}</dd>
          <dt>物品</dt>
          <dd>{{ active.itemName || '—' }}</dd>
          <dt>位置</dt>
          <dd>{{ active.location || '—' }}</dd>
          <dt>电话</dt>
          <dd>{{ active.contactPhone || '—' }}</dd>
          <dt>学号</dt>
          <dd>{{ active.studentUsername || '—' }}</dd>
          <dt>状态</dt>
          <dd>{{ statusLabel(active.status) }}</dd>
          <dt>提交时间</dt>
          <dd>{{ active.createdAt || '—' }}</dd>
        </dl>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { API_BASE_URL } from '@/utils/request'
import { adminRepairList, adminRepairUpdateStatus, adminRepairDelete } from '@/api'

const loading = ref(false)
const rows = ref([])
const detailOpen = ref(false)
const active = ref(null)

const imgUrl = (p) => {
  const s = (p || '').trim()
  if (!s) return ''
  if (s.startsWith('http')) return s
  return `${API_BASE_URL}${s.startsWith('/') ? s : `/${s}`}`
}

const statusLabel = (s) => {
  if (s === 'in_progress') return '维修中'
  if (s === 'completed') return '已完成'
  return '未维修'
}

const load = async () => {
  loading.value = true
  try {
    const res = await adminRepairList()
    if (res.code === 1) {
      rows.value = res.data || []
    } else {
      ElMessage.error(res.msg || '加载失败')
    }
  } catch {
    ElMessage.error('加载失败')
  } finally {
    loading.value = false
  }
}

const openDetail = (row) => {
  active.value = { ...row, imageUrl: imgUrl(row.imagePath) }
  detailOpen.value = true
}

const onStatusChange = async (row, val) => {
  const prev = row.status
  try {
    const res = await adminRepairUpdateStatus({ id: row.id, status: val })
    if (res.code === 1) {
      row.status = val
      ElMessage.success('状态已更新')
      if (active.value?.id === row.id) {
        active.value.status = val
      }
    } else {
      ElMessage.error(res.msg || '更新失败')
      row.status = prev
      await load()
    }
  } catch {
    ElMessage.error('更新失败')
    row.status = prev
    await load()
  }
}

const onDelete = (row) => {
  if (row.status !== 'completed') return
  ElMessageBox.confirm(`确定删除报修单 #${row.id} 吗？图片将一并删除。`, '提示', {
    type: 'warning',
    confirmButtonText: '删除',
    cancelButtonText: '取消'
  })
    .then(async () => {
      const res = await adminRepairDelete(row.id)
      if (res.code === 1) {
        ElMessage.success('已删除')
        detailOpen.value = false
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
.page {
  max-width: 1200px;
}
.h1 {
  margin: 0 0 8px;
  font-size: 22px;
  color: #0f172a;
}
.desc {
  margin: 0 0 12px;
  color: #64748b;
  font-size: 14px;
  line-height: 1.5;
}
.toolbar {
  margin-bottom: 16px;
}
.thumb {
  width: 56px;
  height: 56px;
  border-radius: 8px;
}
.thumb.click {
  cursor: pointer;
}
.muted {
  color: #94a3b8;
  font-size: 13px;
}
.detail-img {
  width: 100%;
  max-height: 240px;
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
</style>
