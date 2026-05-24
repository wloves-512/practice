import { createRouter, createWebHistory } from 'vue-router'
import LoginPage from '../components/LoginPage.vue'
import Layout from '../components/Layout.vue'
import TextShow from '../components/TextShow.vue'
import CesiumCUIT from '../components/CesiumCUIT.vue'
import BuildingStats from '../components/BuildingStats.vue'
import ProfilePage from '../components/ProfilePage.vue'
import ChangePassword from '../components/ChangePassword.vue'
import ScheduleImport from '../components/ScheduleImport.vue'
import ScheduleView from '../components/ScheduleView.vue'
import TravelOutlook from '../components/TravelOutlook.vue'
import CampusShowcaseShell from '../components/CampusShowcaseShell.vue'
import CampusModelsShowcase from '../components/CampusModelsShowcase.vue'
import CampusSceneryShowcase from '../components/CampusSceneryShowcase.vue'
import CampusAffairsShell from '../components/CampusAffairsShell.vue'
import CampusScheduleShell from '../components/CampusScheduleShell.vue'
import AdminLoginPage from '../components/AdminLoginPage.vue'
import AdminLayout from '../components/AdminLayout.vue'
import AdminUserManage from '../components/AdminUserManage.vue'
import AdminBuildingManage from '../components/AdminBuildingManage.vue'
import AdminLostFoundManage from '../components/AdminLostFoundManage.vue'
import GaodeMapNav from '../components/GaodeMapNav.vue'
import LostFoundView from '../components/LostFoundView.vue'
import SchoolRepairReport from '../components/SchoolRepairReport.vue'
import AdminRepairManage from '../components/AdminRepairManage.vue'
import AdminCampusNoticeManage from '../components/AdminCampusNoticeManage.vue'
import AdminCampusOverview from '../components/AdminCampusOverview.vue'
import AdminDbOperationLogs from '../components/AdminDbOperationLogs.vue'
import CampusNoticeView from '../components/CampusNoticeView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'Login',
      component: LoginPage
    },
    {
      path: '/admin-login',
      name: 'AdminLogin',
      component: AdminLoginPage
    },
    {
      path: '/admin',
      component: AdminLayout,
      children: [
        { path: '', redirect: '/admin/overview' },
        { path: 'overview', name: 'AdminOverview', component: AdminCampusOverview },
        { path: 'users', name: 'AdminUsers', component: AdminUserManage },
        { path: 'buildings', name: 'AdminBuildings', component: AdminBuildingManage },
        { path: 'lost-found', name: 'AdminLostFound', component: AdminLostFoundManage },
        { path: 'repair', name: 'AdminRepair', component: AdminRepairManage },
        { path: 'campus-notice', name: 'AdminCampusNotice', component: AdminCampusNoticeManage },
        { path: 'db-operation-logs', name: 'AdminDbLogs', component: AdminDbOperationLogs }
      ]
    },
    {
      path: '/layout',
      component: Layout,
      children: [
        { path: '/text', component: TextShow },
        { path: '/map', component: CesiumCUIT },
        { path: '/building-stats', component: BuildingStats },
        { path: '/profile', component: ProfilePage },
        { path: '/change-password', component: ChangePassword },
        { path: '/schedule-import', component: ScheduleImport },
        { path: '/schedule-view', component: ScheduleView },
        { path: '/travel-outlook', component: TravelOutlook },
        { path: '/lost-found', name: 'LostFound', component: LostFoundView },
        { path: '/campus-notice', name: 'CampusNotice', component: CampusNoticeView },
        { path: '/repair-report', name: 'RepairReport', component: SchoolRepairReport },
        { path: '/gaodemap', component:GaodeMapNav},
        {
          path: '/campus-showcase',
          component: CampusShowcaseShell,
          redirect: '/campus-showcase/models',
          children: [
            { path: 'models', name: 'CampusModels', component: CampusModelsShowcase },
            { path: 'scenery', name: 'CampusScenery', component: CampusSceneryShowcase }
          ]
        },
        {
          path: '/campus-affairs',
          component: CampusAffairsShell,
          redirect: '/campus-affairs/notice',
          children: [
            { path: 'notice', name: 'CampusAffairsNotice', component: CampusNoticeView },
            { path: 'lost-found', name: 'CampusAffairsLostFound', component: LostFoundView },
            { path: 'repair', name: 'CampusAffairsRepair', component: SchoolRepairReport }
          ]
        },
        {
          path: '/campus-schedule',
          component: CampusScheduleShell,
          redirect: '/campus-schedule/import',
          children: [
            { path: 'import', name: 'CampusScheduleImport', component: ScheduleImport },
            { path: 'view', name: 'CampusScheduleView', component: ScheduleView }
          ]
        }
      ]
    }
  ]
})

router.beforeEach((to) => {
  if (to.path.includes('hybridaction') || to.path.includes('zybTrackerStatistics')) {
    return false
  }

  const isLogin = sessionStorage.getItem('isLogin') === 'true'
  const adminIsLogin = sessionStorage.getItem('adminIsLogin') === 'true'

  if (to.path === '/admin-login') {
    return adminIsLogin ? '/admin/overview' : true
  }

  if (to.path.startsWith('/admin')) {
    return adminIsLogin ? true : '/admin-login'
  }

  if (to.path === '/') {
    return isLogin ? '/text' : true
  }

  return isLogin ? true : '/'
})

export default router
