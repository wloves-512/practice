import axios from 'axios'
import { ElMessage } from 'element-plus'

/** 开发环境走 Vite 代理（同源），避免 CORS；生产可设 VITE_API_BASE_URL */
function resolveApiBaseUrl() {
  const fromEnv = (import.meta.env.VITE_API_BASE_URL || '').trim()
  if (fromEnv) return fromEnv.replace(/\/$/, '')
  if (import.meta.env.DEV) return ''
  return 'http://localhost:5000'
}

export const API_BASE_URL = resolveApiBaseUrl()

const service = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000
})

function attachAuthHeaders(config) {
  const url = config.url || ''
  const adminPaths = [
    '/api/student/list',
    '/api/student/add',
    '/api/admin/student/detail',
    '/api/admin/student/update',
    '/api/admin/student/unlock',
    '/api/admin/student/delete',
    '/api/admin/building/update',
    '/api/admin/lost-found/list',
    '/api/admin/lost-found/upload',
    '/api/admin/lost-found/create',
    '/api/admin/lost-found/update',
    '/api/admin/lost-found/delete',
    '/api/admin/campus-notice/list',
    '/api/admin/campus-notice/upload',
    '/api/admin/campus-notice/create',
    '/api/admin/campus-notice/update',
    '/api/admin/campus-notice/delete',
    '/api/admin/dashboard/overview',
    '/api/admin/db-operation-logs',
    '/api/admin/repair/list',
    '/api/admin/repair/update-status',
    '/api/admin/repair/delete'
  ]
  const userPaths = ['/api/user/', '/api/schedule/', '/api/travel/', '/api/repair/']
  const needsAdmin = adminPaths.some((p) => url.includes(p))
  const needsUser = userPaths.some((p) => url.includes(p))
  if (needsAdmin) {
    const t = sessionStorage.getItem('adminToken')
    if (t) config.headers.Authorization = `Bearer ${t}`
  } else if (needsUser) {
    const t = sessionStorage.getItem('userToken')
    if (t) config.headers.Authorization = `Bearer ${t}`
  }
}

service.interceptors.request.use(
  config => {
    if (config.data instanceof FormData) {
      delete config.headers['Content-Type']
    }
    attachAuthHeaders(config)
    return config
  },
  error => {
    return Promise.reject(error)
  }
)

service.interceptors.response.use(
  response => {
    return response.data
  },
  error => {
    console.error('请求错误:', error)
    if (error.response) {
      console.error('响应数据:', error.response.data)
      console.error('响应状态:', error.response.status)
    }
    ElMessage.error('网络异常，请稍后重试')
    return Promise.reject(error)
  }
)

export default service