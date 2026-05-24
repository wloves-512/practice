<template>
  <div class="log-shell">
    <header class="shell-header">
      <h1 class="title">数据库操作日志</h1>
    </header>

    <div class="category-bar" role="tablist" aria-label="事件分类">
      <button
        v-for="item in categories"
        :key="item.value"
        type="button"
        class="cat-btn"
        :class="{ active: category === item.value }"
        role="tab"
        :aria-selected="category === item.value"
        @click="setCategory(item.value)"
      >
        {{ item.label }}
      </button>
    </div>

    <div class="toolbar">
      <el-button type="primary" :loading="loading" @click="load">刷新</el-button>
    </div>

    <p v-if="errorMsg" class="err">{{ errorMsg }}</p>

    <div v-if="!errorMsg || rows.length" class="table-wrap">
      <el-table
        v-loading="loading"
        :data="rows"
        stripe
        border
        style="width: 100%"
        table-layout="auto"
        empty-text="暂无日志数据"
      >
        <el-table-column
          v-for="col in columns"
          :key="col"
          :prop="col"
          :label="columnLabel(col)"
          min-width="140"
          show-overflow-tooltip
        />
      </el-table>
      <div v-if="total > 0" class="pager">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next"
          @current-change="load"
          @size-change="onSizeChange"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { adminGetDbOperationLogs } from '@/api'

const CATEGORY_LS = 'cuit.admin.logs.category'

const categories = [
  { value: 'all', label: '全部' },
  { value: 'student_login', label: '学生登录' },
  { value: 'admin_login', label: '管理员登录' },
  { value: 'repair', label: '报修理' },
  { value: 'lost_found', label: '失物招领' },
  { value: 'campus_notice', label: '校园通知' },
  { value: 'account', label: '注册与账号' }
]

const COL_LABELS = {
  id: 'ID',
  log_id: '日志ID',
  event_type: '事件类型',
  actor_type: '角色类型',
  username: '用户名',
  success: '成功',
  client_ip: '客户端 IP',
  user_agent: 'User-Agent',
  detail_cipher: '详情（密文）',
  created_at: '记录时间',
  operator: '操作人',
  operator_name: '操作人',
  operation: '操作类型',
  op_type: '操作类型',
  table_name: '数据表',
  target_table: '数据表',
  sql_text: 'SQL',
  sql_statement: 'SQL',
  detail: '详情',
  remark: '备注',
  ip: 'IP',
  duration_ms: '耗时(ms)'
}

const columnLabel = (c) => COL_LABELS[c] || c

function readSavedCategory() {
  try {
    const v = localStorage.getItem(CATEGORY_LS)
    if (v && categories.some((x) => x.value === v)) return v
  } catch {
    /* ignore */
  }
  return 'all'
}

const category = ref(readSavedCategory())
const loading = ref(false)
const errorMsg = ref('')
const rows = ref([])
const columns = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const meta = reactive({
  table: '',
  orderBy: ''
})

const setCategory = (val) => {
  if (category.value === val) return
  category.value = val
  try {
    localStorage.setItem(CATEGORY_LS, val)
  } catch {
    /* ignore */
  }
  page.value = 1
  load()
}

const load = async () => {
  errorMsg.value = ''
  loading.value = true
  try {
    const res = await adminGetDbOperationLogs({
      page: page.value,
      pageSize: pageSize.value,
      category: category.value
    })
    if (res.code === 1 && res.data) {
      rows.value = Array.isArray(res.data.list) ? res.data.list : []
      columns.value = Array.isArray(res.data.columns) ? res.data.columns : []
      total.value = Number(res.data.total) || 0
      meta.table = res.data.table || ''
      meta.orderBy = res.data.orderBy || ''
    } else {
      rows.value = []
      columns.value = Array.isArray(res.data?.columns) ? res.data.columns : []
      total.value = Number(res.data?.total) || 0
      meta.table = res.data?.table || ''
      meta.orderBy = res.data?.orderBy || ''
      errorMsg.value = res.msg || '加载失败'
    }
  } catch {
    errorMsg.value = '无法连接服务器'
    ElMessage.error('无法连接服务器')
  } finally {
    loading.value = false
  }
}

const onSizeChange = () => {
  page.value = 1
  load()
}

onMounted(() => load())
</script>

<style scoped>
.log-shell {
  max-width: 1200px;
  margin: 0 auto;
  padding: 0 8px 32px;
}

.shell-header {
  margin-bottom: 16px;
}

.title {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
  color: #0f172a;
}

.hint {
  margin: 10px 0 0;
  font-size: 14px;
  color: #64748b;
  line-height: 1.6;
}

.hint code {
  font-size: 12px;
  background: #f1f5f9;
  padding: 2px 6px;
  border-radius: 4px;
  color: #0f766e;
}

.category-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 4px;
  margin-bottom: 16px;
  background: #f1f5f9;
  border-radius: 10px;
  justify-content: center;
}

.cat-btn {
  padding: 10px 16px;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
  color: #64748b;
  border: none;
  background: transparent;
  cursor: pointer;
  transition: background 0.2s, color 0.2s;
}

.cat-btn:hover {
  color: #0f172a;
  background: rgba(255, 255, 255, 0.7);
}

.cat-btn.active {
  background: #fff;
  color: #0f766e;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.08);
}

.toolbar {
  margin-bottom: 12px;
  display: flex;
  justify-content: center;
}

.err {
  color: #b91c1c;
  font-size: 14px;
  margin-bottom: 12px;
}

.table-wrap {
  background: #fff;
  border-radius: 12px;
  padding: 12px;
  border: 1px solid #e2e8f0;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
}

.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
