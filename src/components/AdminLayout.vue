<template>
  <div class="admin-layout">
    <aside
      class="side"
      :class="{ collapsed: sidebarCollapsed }"
      :aria-expanded="String(!sidebarCollapsed)"
    >
      <div class="side-top">
        <div v-if="sidebarCollapsed" class="brand-mini" title="管理后台">管</div>
        <div v-show="!sidebarCollapsed" class="brand-block">
          <div class="brand">管理后台</div>
          <p class="brand-hint">管理员专用入口</p>
          <div v-if="adminLabel" class="brand-sub">{{ adminLabel }}</div>
        </div>
        <button
          type="button"
          class="collapse-btn"
          :title="sidebarCollapsed ? '展开侧栏' : '收起侧栏'"
          @click="sidebarCollapsed = !sidebarCollapsed"
        >
          <span v-if="!sidebarCollapsed" class="dbl-chev" aria-hidden="true">«</span>
          <span v-else class="dbl-chev" aria-hidden="true">»</span>
        </button>
      </div>

      <nav class="nav">
        <router-link
          to="/admin/overview"
          class="nav-item"
          active-class="active"
          title="校园运行总览"
        >
          <span class="ni-icon"><BarChartOutline /></span>
          <span class="ni-label">运行总览</span>
        </router-link>
        <router-link
          to="/admin/users"
          class="nav-item"
          active-class="active"
          title="已注册用户"
        >
          <span class="ni-icon"><PeopleOutline /></span>
          <span class="ni-label">已注册用户</span>
        </router-link>
        <router-link
          to="/admin/buildings"
          class="nav-item"
          active-class="active"
          title="建筑信息"
        >
          <span class="ni-icon"><BusinessOutline /></span>
          <span class="ni-label">建筑信息</span>
        </router-link>
        <router-link
          to="/admin/lost-found"
          class="nav-item"
          active-class="active"
          title="失物招领"
        >
          <span class="ni-icon"><SearchOutline /></span>
          <span class="ni-label">失物招领</span>
        </router-link>
        <router-link
          to="/admin/campus-notice"
          class="nav-item"
          active-class="active"
          title="校园通知"
        >
          <span class="ni-icon"><MegaphoneOutline /></span>
          <span class="ni-label">校园通知</span>
        </router-link>
        <router-link
          to="/admin/repair"
          class="nav-item"
          active-class="active"
          title="损坏维修"
        >
          <span class="ni-icon"><BuildOutline /></span>
          <span class="ni-label">损坏维修</span>
        </router-link>
        <router-link
          to="/admin/db-operation-logs"
          class="nav-item"
          active-class="active"
          title="数据库操作日志"
        >
          <span class="ni-icon"><DocumentTextOutline /></span>
          <span class="ni-label">日志查看</span>
        </router-link>
      </nav>

      <div class="side-footer">
        <button type="button" class="logout-btn" title="退出登录" @click="logout">
          <span class="ni-icon"><LogOutOutline /></span>
          <span class="ni-label">退出登录</span>
        </button>
      </div>
    </aside>
    <main class="main">
      <router-view />
    </main>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  PeopleOutline,
  BusinessOutline,
  LogOutOutline,
  SearchOutline,
  BuildOutline,
  MegaphoneOutline,
  BarChartOutline,
  DocumentTextOutline
} from '@vicons/ionicons5'

const router = useRouter()

const SIDEBAR_KEY = 'cuit.admin.sidebarCollapsed'
const sidebarCollapsed = ref(typeof localStorage !== 'undefined' && localStorage.getItem(SIDEBAR_KEY) === '1')

watch(sidebarCollapsed, (v) => {
  try {
    localStorage.setItem(SIDEBAR_KEY, v ? '1' : '0')
  } catch {
    /* ignore */
  }
})

const adminLabel = computed(() => {
  try {
    const raw = sessionStorage.getItem('adminInfo')
    if (!raw) return ''
    const o = JSON.parse(raw)
    const name = String(o.displayName || '').trim()
    if (name) return name
    return o.username ? `账号 ${o.username}` : ''
  } catch {
    return ''
  }
})

const logout = () => {
  sessionStorage.removeItem('adminInfo')
  sessionStorage.removeItem('adminIsLogin')
  sessionStorage.removeItem('adminToken')
  router.push('/admin-login')
}
</script>

<style scoped>
.admin-layout {
  display: flex;
  height: 100vh;
  min-height: 0;
  overflow: hidden;
  background: #f1f5f9;
}

.side {
  width: 240px;
  flex-shrink: 0;
  background: #ffffff;
  color: #374151;
  border-right: 1px solid #e5e7eb;
  display: flex;
  flex-direction: column;
  padding: 0;
  min-height: 0;
  transition: width 0.3s ease;
  box-shadow: 1px 0 0 rgba(15, 23, 42, 0.04);
}

.side.collapsed {
  width: 68px;
}

.side-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
  padding: 20px 14px 16px;
  border-bottom: 1px solid #e5e7eb;
  flex-shrink: 0;
}

.side.collapsed .side-top {
  flex-direction: column;
  align-items: center;
  padding: 16px 8px 14px;
}

.brand-mini {
  width: 36px;
  height: 36px;
  border-radius: 8px;
  background: #0f766e;
  color: #fff;
  font-size: 15px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-bottom: 2px;
}

.brand-block {
  min-width: 0;
  flex: 1;
}

.brand {
  font-size: 17px;
  font-weight: 700;
  color: #111827;
  letter-spacing: -0.02em;
}

.brand-hint {
  margin: 6px 0 0;
  font-size: 12px;
  color: #6b7280;
  line-height: 1.4;
}

.brand-sub {
  margin-top: 8px;
  font-size: 12px;
  color: #6b7280;
  word-break: break-all;
}

.collapse-btn {
  flex-shrink: 0;
  width: 34px;
  height: 34px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: #6b7280;
  cursor: pointer;
  transition: background 0.2s, color 0.2s;
}

.collapse-btn:hover {
  background: #f3f4f6;
  color: #111827;
}

.dbl-chev {
  font-size: 18px;
  line-height: 1;
  font-weight: 600;
  letter-spacing: -0.12em;
}

.nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 12px 10px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 8px;
  color: #4b5563;
  text-decoration: none;
  font-size: 14px;
  transition: background 0.2s, color 0.2s;
}

.side.collapsed .nav-item {
  justify-content: center;
  padding: 12px 10px;
}

.nav-item:hover {
  background: #f9fafb;
  color: #111827;
}

.nav-item.active {
  background: #f3f4f6;
  color: #111827;
  font-weight: 500;
}

.ni-icon {
  display: flex;
  width: 22px;
  height: 22px;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  color: #6b7280;
}

.nav-item.active .ni-icon {
  color: #0f766e;
}

.ni-icon :deep(svg) {
  width: 22px;
  height: 22px;
}

.ni-label {
  white-space: nowrap;
  overflow: hidden;
  opacity: 1;
  max-width: 200px;
  transition: opacity 0.2s ease, max-width 0.3s ease;
}

.side.collapsed .ni-label {
  opacity: 0;
  max-width: 0;
  pointer-events: none;
}

.side-footer {
  flex-shrink: 0;
  margin-top: auto;
  padding: 12px 10px 16px;
  border-top: 1px solid #e5e7eb;
}

.logout-btn {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid #e5e7eb;
  background: #fff;
  color: #374151;
  cursor: pointer;
  font-size: 14px;
  font-weight: 500;
  transition: background 0.2s, border-color 0.2s, color 0.2s;
}

.side.collapsed .logout-btn {
  justify-content: center;
  padding: 10px 8px;
}

.logout-btn:hover {
  background: #f9fafb;
  border-color: #fecaca;
  color: #b91c1c;
}

.logout-btn:hover .ni-icon {
  color: #b91c1c;
}

.main {
  flex: 1;
  min-width: 0;
  min-height: 0;
  padding: 28px 32px;
  overflow-y: auto;
}
</style>
