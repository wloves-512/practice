<template>
  <div class="page">
    <h1 class="h1">已注册用户（学号）</h1>
    <p class="desc">
      可修改学号、姓名、性别与密码；修改学号后课表归属一并更新。已锁定账号可删除，将清除库中学生注册记录及该学号全部课表。
    </p>

    <div class="toolbar">
      <el-input v-model="keyword" clearable placeholder="筛选姓名或学号" style="max-width: 280px" />
      <el-button type="primary" @click="loadList">刷新列表</el-button>
    </div>

    <el-table v-loading="loading" :data="filteredList" stripe border style="width: 100%">
      <el-table-column prop="username" label="学号" width="160" />
      <el-table-column prop="name" label="姓名" width="120" />
      <el-table-column prop="gender" label="性别" width="80" />
      <el-table-column label="账号状态" width="100">
        <template #default="{ row }">
          <el-tag v-if="row.accountDisabled" type="danger" size="small">已锁定</el-tag>
          <el-tag v-else type="success" size="small">正常</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="loginFailCount" label="连续失败" width="90" />
      <el-table-column label="操作" width="340">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">管理</el-button>
          <el-button
            v-if="row.accountDisabled"
            link
            type="warning"
            @click="unlockRow(row)"
          >
            解锁
          </el-button>
          <el-button
            v-if="row.accountDisabled"
            link
            type="danger"
            @click="confirmDeleteRow(row)"
          >
            删除账号
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" title="管理学生" width="520px" destroy-on-close @closed="resetForm">
      <el-form label-width="100px">
        <el-form-item label="用户 ID">
          <span>{{ form.studentId != null ? form.studentId : '—' }}</span>
        </el-form-item>
        <el-form-item label="原学号">
          <span>{{ form.oldUsername }}</span>
        </el-form-item>
        <el-form-item label="课表条数">
          <span>{{ detailCount >= 0 ? detailCount : '—' }}</span>
        </el-form-item>
        <el-form-item v-if="detailLocked" label="锁定状态">
          <el-tag type="danger" size="small">因连续输错密码已锁定</el-tag>
          <el-button type="warning" size="small" plain style="margin-left: 8px" @click="unlockCurrent">
            解锁账号
          </el-button>
          <el-button type="danger" size="small" plain style="margin-left: 8px" @click="confirmDeleteCurrent">
            删除账号
          </el-button>
        </el-form-item>
        <el-form-item label="学号" required>
          <el-input v-model="form.newUsername" placeholder="登录学号" />
        </el-form-item>
        <el-form-item label="姓名" required>
          <el-input v-model="form.name" placeholder="2-50 个字符" />
        </el-form-item>
        <el-form-item label="性别" required>
          <el-input v-model="form.gender" maxlength="20" show-word-limit placeholder="如：男、女" />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="form.newPassword" type="password" show-password placeholder="留空则不修改密码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  getStudentList,
  getAdminStudentDetail,
  adminUpdateStudent,
  adminUnlockStudent,
  adminDeleteLockedStudent
} from '@/api'

const loading = ref(false)
const list = ref([])
const keyword = ref('')
const dialogVisible = ref(false)
const saving = ref(false)
const detailCount = ref(-1)
const detailLocked = ref(false)
const form = ref({
  studentId: null,
  oldUsername: '',
  newUsername: '',
  name: '',
  gender: '',
  newPassword: ''
})

const filteredList = computed(() => {
  const k = keyword.value.trim().toLowerCase()
  if (!k) return list.value
  return list.value.filter(
    (r) =>
      String(r.username || '')
        .toLowerCase()
        .includes(k) || String(r.name || '').includes(keyword.value.trim())
  )
})

const loadList = async () => {
  loading.value = true
  try {
    const res = await getStudentList()
    if (res.code === 1) {
      list.value = res.data || []
    } else {
      ElMessage.error(res.msg || '加载失败')
    }
  } catch {
    ElMessage.error('加载失败')
  } finally {
    loading.value = false
  }
}

const openEdit = async (row) => {
  form.value = {
    studentId: row.id ?? null,
    oldUsername: row.username,
    newUsername: row.username,
    name: row.name || '',
    gender: row.gender || '',
    newPassword: ''
  }
  detailCount.value = -1
  detailLocked.value = false
  dialogVisible.value = true
  try {
    const res = await getAdminStudentDetail(row.username)
    if (res.code === 1 && res.data?.student) {
      const s = res.data.student
      form.value.studentId = s.id ?? form.value.studentId
      form.value.name = s.name || ''
      form.value.gender = s.gender || ''
      detailCount.value = res.data.scheduleCourseCount ?? 0
      detailLocked.value = !!s.accountDisabled
    }
  } catch {
    detailCount.value = 0
  }
}

const unlockRow = async (row) => {
  try {
    const res = await adminUnlockStudent(row.username)
    if (res.code === 1) {
      ElMessage.success('已解锁')
      await loadList()
    } else {
      ElMessage.error(res.msg || '解锁失败')
    }
  } catch {
    ElMessage.error('解锁失败')
  }
}

const unlockCurrent = async () => {
  const u = form.value.oldUsername
  if (!u) return
  try {
    const res = await adminUnlockStudent(u)
    if (res.code === 1) {
      ElMessage.success('已解锁')
      detailLocked.value = false
      await loadList()
    } else {
      ElMessage.error(res.msg || '解锁失败')
    }
  } catch {
    ElMessage.error('解锁失败')
  }
}

const runDeleteLocked = async (username) => {
  try {
    const res = await adminDeleteLockedStudent(username)
    if (res.code === 1) {
      ElMessage.success(res.msg || '已删除')
      dialogVisible.value = false
      await loadList()
    } else {
      ElMessage.error(res.msg || '删除失败')
    }
  } catch {
    ElMessage.error('删除失败')
  }
}

const confirmDeleteRow = (row) => {
  const u = row.username
  if (!u) return
  ElMessageBox.confirm(
    `将永久删除学号「${u}」的注册信息及全部课表数据，且不可恢复。是否继续？`,
    '删除锁定账号',
    { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
  )
    .then(() => runDeleteLocked(u))
    .catch(() => {})
}

const confirmDeleteCurrent = () => {
  const u = form.value.oldUsername
  if (!u || !detailLocked.value) return
  ElMessageBox.confirm(
    `将永久删除学号「${u}」的注册信息及全部课表数据，且不可恢复。是否继续？`,
    '删除锁定账号',
    { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
  )
    .then(() => runDeleteLocked(u))
    .catch(() => {})
}

const resetForm = () => {
  detailCount.value = -1
  detailLocked.value = false
}

const save = async () => {
  const { oldUsername, newUsername, name, gender, newPassword } = form.value
  if (!newUsername?.trim()) {
    ElMessage.warning('学号不能为空')
    return
  }
  if (!name?.trim() || name.trim().length < 2) {
    ElMessage.warning('姓名至少 2 个字符')
    return
  }
  if (!gender?.trim()) {
    ElMessage.warning('请填写性别')
    return
  }
  saving.value = true
  try {
    const res = await adminUpdateStudent({
      oldUsername,
      newUsername: newUsername.trim(),
      name: name.trim(),
      gender: gender.trim(),
      newPassword: newPassword || undefined
    })
    if (res.code === 1) {
      ElMessage.success('保存成功')
      dialogVisible.value = false
      await loadList()
    } else {
      ElMessage.error(res.msg || '保存失败')
    }
  } catch {
    ElMessage.error('保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(() => loadList())
</script>

<style scoped>
.page {
  max-width: 960px;
}
.h1 {
  margin: 0 0 8px;
  font-size: 22px;
  color: #0f172a;
}
.desc {
  margin: 0 0 20px;
  color: #64748b;
  font-size: 14px;
}
.toolbar {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-bottom: 16px;
  flex-wrap: wrap;
}
</style>
