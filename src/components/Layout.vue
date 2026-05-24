<template>
  <div class="layout-container">
    <aside
      class="sidebar"
      :class="{ collapsed: sidebarCollapsed }"
      :aria-expanded="String(!sidebarCollapsed)"
    >
      <div class="sidebar-top">
        <div v-if="sidebarCollapsed" class="brand-mini" title="成信大数字校园系统">数</div>
        <div v-show="!sidebarCollapsed" class="brand-block">
          <div class="sidebar-header">成信大数字校园系统</div>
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
        <div
          class="menu-item"
          :class="{ active: route.path === '/text' }"
          title="校园建筑信息"
          @click="goTo('/text')"
        >
          <span class="ni-icon"><BusinessOutline /></span>
          <span class="ni-label">校园建筑信息</span>
        </div>

        <div
          class="menu-item"
          :class="{ active: route.path === '/map' }"
          title="校园立体地图"
          @click="goTo('/map')"
        >
          <span class="ni-icon"><MapOutline /></span>
          <span class="ni-label">校园立体地图</span>
        </div>

        <div 
        class="menu-item"
        :class="{ active: route.path === '/gaodemap' }"
        @click="goTo('/gaodemap')"
      >
        <span class="ni-icon"><LocationOutline /></span>
          <span class="ni-label">校园地图导航</span>
      </div>

        <div
          class="menu-item"
          :class="{ active: route.path === '/building-stats' }"
          title="建筑数据分析"
          @click="goTo('/building-stats')"
        >
          <span class="ni-icon"><BarChartOutline /></span>
          <span class="ni-label">建筑数据分析</span>
        </div>

        <div
          class="menu-item"
          :class="{ active: isCampusShowcase }"
          title="校园展示"
          @click="goTo('/campus-showcase/models')"
        >
          <span class="ni-icon"><ImagesOutline /></span>
          <span class="ni-label">校园展示</span>
        </div>

        <div
          class="menu-item"
          :class="{ active: isCampusAffairs }"
          title="校园事务"
          @click="goTo('/campus-affairs/notice')"
        >
          <span class="ni-icon"><DocumentTextOutline /></span>
          <span class="ni-label">校园事务</span>
        </div>

        <div
          class="menu-item"
          :class="{ active: isCampusSchedule }"
          title="校园课表"
          @click="goTo('/campus-schedule/import')"
        >
          <span class="ni-icon"><CalendarOutline /></span>
          <span class="ni-label">校园课表</span>
        </div>

        <div
          class="menu-item"
          :class="{ active: route.path === '/profile' }"
          title="个人信息"
          @click="goTo('/profile')"
        >
          <span class="ni-icon"><PersonOutline /></span>
          <span class="ni-label">个人信息</span>
        </div>

        <div
          class="menu-item"
          :class="{ active: route.path === '/change-password' }"
          title="修改密码"
          @click="goTo('/change-password')"
        >
          <span class="ni-icon"><KeyOutline /></span>
          <span class="ni-label">修改密码</span>
        </div>

        <div
          class="menu-item"
          :class="{ active: route.path === '/travel-outlook' }"
          title="出行查看"
          @click="goTo('/travel-outlook')"
        >
          <span class="ni-icon"><NavigateOutline /></span>
          <span class="ni-label">出行查看</span>
        </div>
      </nav>

      <div class="side-footer">
        <div class="user-info" title="当前用户">
          <span class="user-icon">👤</span>
          <span class="user-name ni-label">{{ userName }}</span>
        </div>
        <button type="button" class="logout-btn" title="退出登录" @click="logout">
          <span class="ni-icon"><LogOutOutline /></span>
          <span class="ni-label">退出登录</span>
        </button>
      </div>
    </aside>

    <main class="content">
      <router-view />
    </main>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import axios from 'axios'
import { API_BASE_URL } from '@/utils/request'
import {
  BusinessOutline,
  MapOutline,
  BarChartOutline,
  PersonOutline,
  KeyOutline,
  CalendarOutline,
  NavigateOutline,
  LogOutOutline,
  ImagesOutline,
  LocationOutline,
  DocumentTextOutline
} from '@vicons/ionicons5'

const router = useRouter()
const route = useRoute()

const SIDEBAR_KEY = 'cuit.student.sidebarCollapsed'
const sidebarCollapsed = ref(typeof localStorage !== 'undefined' && localStorage.getItem(SIDEBAR_KEY) === '1')

watch(sidebarCollapsed, (v) => {
  try {
    localStorage.setItem(SIDEBAR_KEY, v ? '1' : '0')
  } catch {
    /* ignore */
  }
})

const userInfo = ref({})

const isCampusShowcase = computed(() => route.path.startsWith('/campus-showcase'))
const isCampusAffairs = computed(() => route.path.startsWith('/campus-affairs'))
const isCampusSchedule = computed(() => route.path.startsWith('/campus-schedule'))

const userName = computed(() => {
  const stored = sessionStorage.getItem('userInfo')
  if (stored) {
    const parsed = JSON.parse(stored)
    return parsed.name || '用户'
  }
  return '用户'
})

let storageListener = null

const syncUserInfo = () => {
  const stored = sessionStorage.getItem('userInfo')
  if (stored) {
    try {
      userInfo.value = JSON.parse(stored)
    } catch (e) {
      console.error('解析用户信息失败:', e)
    }
  }
}

onMounted(() => {
  syncUserInfo()

  storageListener = (e) => {
    if (e.key === 'userInfo') {
      syncUserInfo()
    }
  }
  window.addEventListener('storage', storageListener)
})

onUnmounted(() => {
  if (storageListener) {
    window.removeEventListener('storage', storageListener)
  }
})

const goTo = (path) => {
  router.push(path)
}

const logout = () => {
  ElMessageBox.confirm('确定要退出登录吗？', '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  })
    .then(() => {
      sessionStorage.removeItem('userInfo')
      sessionStorage.removeItem('isLogin')
      sessionStorage.removeItem('userToken')
      router.push('/')
    })
    .catch(() => {})
}
</script>

<style scoped>
.layout-container {
  width: 100vw;
  height: 100vh;
  display: flex;
  margin: 0;
  padding: 0;
  overflow: hidden;
  min-height: 0;
}

.sidebar {
  width: 240px;
  flex-shrink: 0;
  background: #1f2937;
  color: #e5e7eb;
  box-shadow: 2px 0 10px rgba(0, 0, 0, 0.1);
  display: flex;
  flex-direction: column;
  min-height: 0;
  transition: width 0.3s ease;
}

.sidebar.collapsed {
  width: 68px;
}

.sidebar-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
  padding: 14px 12px 12px;
  border-bottom: 1px solid #374151;
  flex-shrink: 0;
}

.sidebar.collapsed .sidebar-top {
  flex-direction: column;
  align-items: center;
  padding: 12px 8px 10px;
}

.brand-mini {
  width: 36px;
  height: 36px;
  border-radius: 8px;
  background: #3b82f6;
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

.sidebar-header {
  font-size: 15px;
  font-weight: bold;
  color: #ffffff;
  line-height: 1.35;
  padding: 4px 0 0 4px;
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
  color: #9ca3af;
  cursor: pointer;
  transition: background 0.2s, color 0.2s;
}

.collapse-btn:hover {
  background: #374151;
  color: #fff;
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
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 8px 10px;
  gap: 2px;
}

.menu-item {
  min-height: 48px;
  padding: 10px 14px;
  cursor: pointer;
  font-size: 15px;
  transition: background 0.2s, color 0.2s;
  display: flex;
  align-items: center;
  gap: 12px;
  border-radius: 8px;
  color: #e5e7eb;
}

.sidebar.collapsed .menu-item {
  justify-content: center;
  padding: 10px 8px;
}

.menu-item:hover {
  background: #374151;
  color: #ffffff;
}

.menu-item.active {
  background: #3b82f6;
  color: #ffffff;
}

.ni-icon {
  display: flex;
  width: 22px;
  height: 22px;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  color: #9ca3af;
}

.menu-item.active .ni-icon {
  color: #fff;
}

.ni-icon :deep(svg) {
  width: 22px;
  height: 22px;
}

.menu-item:hover .ni-icon {
  color: #e5e7eb;
}

.menu-item.active:hover .ni-icon {
  color: #fff;
}

.ni-label {
  white-space: nowrap;
  overflow: hidden;
  opacity: 1;
  max-width: 200px;
  transition: opacity 0.2s ease, max-width 0.3s ease;
}

.sidebar.collapsed .ni-label {
  opacity: 0;
  max-width: 0;
  pointer-events: none;
}

.side-footer {
  flex-shrink: 0;
  margin-top: auto;
  padding: 12px 10px 16px;
  border-top: 1px solid #374151;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
  padding: 10px 12px;
  background: #374151;
  border-radius: 8px;
}

.sidebar.collapsed .user-info {
  justify-content: center;
  padding: 10px 8px;
}

.user-icon {
  font-size: 20px;
  flex-shrink: 0;
}

.user-name {
  font-size: 14px;
  color: #ffffff;
}

.logout-btn {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  font-size: 14px;
  font-weight: 500;
  transition: background 0.2s, color 0.2s;
  margin-bottom: 8px;
}

.sidebar.collapsed .logout-btn {
  justify-content: center;
  padding: 10px 8px;
}

.logout-btn {
  background: #ef4444;
  color: white;
  margin-bottom: 0;
}

.logout-btn:hover {
  background: #dc2626;
}

.logout-btn .ni-icon :deep(svg) {
  color: #fff;
}

.content {
  flex: 1;
  min-width: 0;
  min-height: 0;
  overflow: auto;
}
</style>
