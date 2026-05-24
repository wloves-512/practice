<template>
  <div class="page">
    <h1 class="h1">建筑信息</h1>
    <p class="desc">修改名称、坐标、模型路径与缩放等；保存后立即影响校园地图展示。</p>
    <div class="toolbar">
      <el-input
        v-model="nameKeyword"
        clearable
        placeholder="按建筑名称搜索"
        style="max-width: 280px"
      />
      <el-button type="primary" @click="load">刷新</el-button>
    </div>

    <el-table v-loading="loading" :data="filteredBuildings" stripe border style="width: 100%">
      <el-table-column prop="id" label="ID" width="70" />
      <el-table-column prop="name" label="名称" min-width="120" />
      <el-table-column label="经纬度" min-width="160">
        <template #default="{ row }">{{ row.longitude }}, {{ row.latitude }}</template>
      </el-table-column>
      <el-table-column prop="height" label="高度" width="80" />
      <el-table-column prop="classroomCount" label="教室数" width="90" />
      <el-table-column prop="floor" label="楼层" width="70" />
      <el-table-column label="操作" width="100">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="visible" title="管理建筑" width="560px" destroy-on-close>
      <el-form label-width="120px">
        <el-form-item label="建筑 ID">
          <span>{{ edit.id ?? '—' }}</span>
        </el-form-item>
        <el-form-item label="创建时间">
          <span class="muted">{{ edit.createdAt || '—' }}</span>
        </el-form-item>
        <el-form-item label="最近更新">
          <span class="muted">{{ edit.updatedAt || '—' }}</span>
        </el-form-item>
        <el-form-item label="名称" required>
          <el-input v-model="edit.name" placeholder="建筑名称" />
        </el-form-item>
        <el-form-item label="经度" required>
          <el-input v-model.number="edit.longitude" type="number" step="0.0001" />
        </el-form-item>
        <el-form-item label="纬度" required>
          <el-input v-model.number="edit.latitude" type="number" step="0.0001" />
        </el-form-item>
        <el-form-item label="建筑高度" required>
          <el-input v-model.number="edit.height" type="number" placeholder="米" />
        </el-form-item>
        <el-form-item label="楼层数" required>
          <el-input v-model.number="edit.floor" type="number" />
        </el-form-item>
        <el-form-item label="教室数量" required>
          <el-input v-model.number="edit.classroomCount" type="number" />
        </el-form-item>
        <el-form-item label="用途描述">
          <el-input v-model="edit.usage" type="textarea" rows="3" placeholder="建筑用途说明" />
        </el-form-item>
        <el-form-item label="三维模型 URL">
          <el-input v-model="edit.modelUrl" placeholder="/asia_building.glb" />
        </el-form-item>
        <el-form-item label="模型缩放 scale">
          <el-input v-model.number="edit.scale" type="number" step="0.01" />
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
import { ElMessage } from 'element-plus'
import { getBuildings, adminUpdateBuilding } from '@/api'

const loading = ref(false)
const buildings = ref([])
const nameKeyword = ref('')

const filteredBuildings = computed(() => {
  const k = nameKeyword.value.trim().toLowerCase()
  if (!k) return buildings.value
  return buildings.value.filter((b) =>
    String(b.name || '')
      .toLowerCase()
      .includes(k)
  )
})
const visible = ref(false)
const saving = ref(false)
const edit = ref({})

const load = async () => {
  loading.value = true
  try {
    const res = await getBuildings()
    if (res.code === 1) {
      buildings.value = res.data || []
    } else {
      ElMessage.error(res.msg || '加载失败')
    }
  } catch {
    ElMessage.error('加载失败')
  } finally {
    loading.value = false
  }
}

const openEdit = (row) => {
  edit.value = { ...row }
  visible.value = true
}

const save = async () => {
  const p = edit.value
  if (!p.name?.trim()) {
    ElMessage.warning('请填写建筑名称')
    return
  }
  if (p.longitude == null || p.latitude == null) {
    ElMessage.warning('请填写经纬度')
    return
  }
  saving.value = true
  try {
    const res = await adminUpdateBuilding({
      id: p.id,
      name: p.name,
      longitude: p.longitude,
      latitude: p.latitude,
      height: p.height,
      floor: p.floor,
      classroomCount: p.classroomCount,
      usage: p.usage,
      modelUrl: p.modelUrl,
      scale: p.scale
    })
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

onMounted(() => load())
</script>

<style scoped>
.page {
  max-width: 1000px;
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
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.muted {
  color: #64748b;
  font-size: 13px;
}
</style>
