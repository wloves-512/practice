<template>
  <div class="page">
    <h1 class="h1">学校故障报修</h1>
    <p class="desc">填写报修信息（路灯、草坪、宿舍设施等），上传现场照片后提交；管理员在「损坏维修」中处理。</p>

    <div class="card">
      <el-form label-width="110px" class="form">
        <el-form-item label="报修人姓名" required>
          <el-input v-model="form.reporterName" maxlength="80" show-word-limit placeholder="您的姓名" />
        </el-form-item>
        <el-form-item label="报修物品" required>
          <el-input
            v-model="form.itemName"
            maxlength="120"
            show-word-limit
            placeholder="如：路灯、草坪喷灌、宿舍门锁"
          />
        </el-form-item>
        <el-form-item label="现场照片" required>
          <div class="up-row">
            <el-upload
              :show-file-list="false"
              accept="image/png,image/jpeg,image/gif,image/webp"
              :http-request="doUpload"
            >
              <el-button type="primary" plain>上传图片</el-button>
            </el-upload>
            <el-image v-if="form.imagePath" :src="imgUrl(form.imagePath)" class="up-preview" fit="cover" />
          </div>
          <p v-if="form.imagePath" class="hint">{{ form.imagePath }}</p>
        </el-form-item>
        <el-form-item label="报修位置" required>
          <el-input
            v-model="form.location"
            type="textarea"
            rows="2"
            maxlength="200"
            show-word-limit
            placeholder="尽量写明校区、楼栋或道路名称"
          />
        </el-form-item>
        <el-form-item label="联系电话" required>
          <el-input v-model="form.contactPhone" maxlength="22" placeholder="手机号或带区号的座机" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="submitting" @click="submit">提交报修</el-button>
          <el-button type="primary" @click="loadMine">刷新我的报修</el-button>
        </el-form-item>
      </el-form>
    </div>

    <h2 class="h2">我的报修</h2>
    <el-table v-loading="listLoading" :data="mine" stripe border style="width: 100%">
      <el-table-column prop="id" label="单号" width="80" />
      <el-table-column prop="itemName" label="物品" min-width="120" show-overflow-tooltip />
      <el-table-column prop="location" label="位置" min-width="120" show-overflow-tooltip />
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="statusTagType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="createdAt" label="提交时间" width="170" />
    </el-table>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { API_BASE_URL } from '@/utils/request'
import { repairUploadImage, repairSubmit, repairMyList } from '@/api'

const form = ref({
  reporterName: '',
  itemName: '',
  imagePath: '',
  location: '',
  contactPhone: ''
})

const submitting = ref(false)
const listLoading = ref(false)
const mine = ref([])

const imgUrl = (p) => {
  const s = (p || '').trim()
  if (!s) return ''
  if (s.startsWith('http://') || s.startsWith('https://')) return s
  return `${API_BASE_URL}${s.startsWith('/') ? s : `/${s}`}`
}

const statusLabel = (s) => {
  if (s === 'in_progress') return '维修中'
  if (s === 'completed') return '已完成'
  return '未维修'
}

const statusTagType = (s) => {
  if (s === 'completed') return 'success'
  if (s === 'in_progress') return 'warning'
  return 'info'
}

/** 与管理员失物招领 AdminLostFoundManage 相同的上传写法 */
const doUpload = async ({ file, onSuccess, onError }) => {
  const raw = file?.raw ?? file
  const fd = new FormData()
  fd.append('file', raw)
  try {
    const res = await repairUploadImage(fd)
    if (res.code === 1 && res.data?.imagePath) {
      form.value.imagePath = res.data.imagePath
      ElMessage.success('图片已上传')
      onSuccess?.(res)
    } else {
      ElMessage.error(res.msg || '上传失败')
      onError?.(new Error(res.msg || '上传失败'))
    }
  } catch (e) {
    ElMessage.error('上传失败')
    onError?.(e)
  }
}

const loadMine = async () => {
  listLoading.value = true
  try {
    const res = await repairMyList()
    if (res.code === 1) {
      mine.value = res.data || []
    } else {
      ElMessage.error(res.msg || '加载失败')
    }
  } catch {
    ElMessage.error('加载失败')
  } finally {
    listLoading.value = false
  }
}

const submit = async () => {
  const f = form.value
  if (!f.reporterName?.trim() || f.reporterName.trim().length < 2) {
    ElMessage.warning('请填写报修人姓名（至少 2 字）')
    return
  }
  if (!f.itemName?.trim() || f.itemName.trim().length < 2) {
    ElMessage.warning('请填写报修物品名称')
    return
  }
  if (!f.imagePath?.trim()) {
    ElMessage.warning('请先上传现场照片')
    return
  }
  if (!f.location?.trim() || f.location.trim().length < 2) {
    ElMessage.warning('请填写报修位置')
    return
  }
  if (!f.contactPhone?.trim()) {
    ElMessage.warning('请填写联系电话')
    return
  }
  submitting.value = true
  try {
    const res = await repairSubmit({
      reporterName: f.reporterName.trim(),
      itemName: f.itemName.trim(),
      imagePath: f.imagePath.trim(),
      location: f.location.trim(),
      contactPhone: f.contactPhone.trim()
    })
    if (res.code === 1) {
      ElMessage.success('报修已提交')
      form.value = {
        reporterName: '',
        itemName: '',
        imagePath: '',
        location: '',
        contactPhone: ''
      }
      await loadMine()
    } else {
      ElMessage.error(res.msg || '提交失败')
    }
  } catch {
    ElMessage.error('提交失败')
  } finally {
    submitting.value = false
  }
}

onMounted(() => loadMine())
</script>

<style scoped>
.page {
  max-width: 720px;
  margin: 0 auto;
  padding-bottom: 40px;
}

.h1 {
  margin: 0 0 8px;
  font-size: 22px;
  font-weight: 700;
  color: #0f172a;
}

.desc {
  margin: 0 0 16px;
  font-size: 14px;
  color: #64748b;
  line-height: 1.5;
}

.card {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 20px 16px 8px;
  margin-bottom: 28px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
}

.form {
  max-width: 560px;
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

.h2 {
  margin: 0 0 12px;
  font-size: 16px;
  font-weight: 600;
  color: #334155;
}
</style>
