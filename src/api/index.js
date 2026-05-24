import request from '../utils/request'

// 登录接口
export function login(data) {
  return request({
    url: '/api/login',
    method: 'post',
    data
  })
}

// 注册接口
export function register(data) {
  return request({
    url: '/api/register',
    method: 'post',
    data
  })
}

// 获取用户信息
export function getUserInfo(username) {
  return request({
    url: '/api/user/info',
    method: 'get',
    params: { username }
  })
}

// 更新用户信息
export function updateUserInfo(data) {
  return request({
    url: '/api/user/update',
    method: 'post',
    data
  })
}

// 修改密码
export function changePassword(data) {
  return request({
    url: '/api/user/change-password',
    method: 'post',
    data
  })
}

// 查询学生列表
export function getStudentList() {
  return request({
    url: '/api/student/list',
    method: 'get'
  })
}

// 新增学生
export function addStudent(data) {
  return request({
    url: '/api/student/add',
    method: 'post',
    data
  })
}

// 获取建筑列表
export function getBuildings() {
  return request({
    url: '/api/buildings',
    method: 'get'
  })
}

// 导入课表
export function importSchedule(data) {
  return request({
    url: '/api/schedule/import',
    method: 'post',
    data
  })
}

// 查看课表
export function getSchedule(username) {
  return request({
    url: '/api/schedule/list',
    method: 'get',
    params: { username }
  })
}

// 管理员注册
export function adminRegister(data) {
  return request({
    url: '/api/admin/register',
    method: 'post',
    data
  })
}

// 管理员登录
export function adminLogin(data) {
  return request({
    url: '/api/admin/login',
    method: 'post',
    data
  })
}

// 管理员：按学号查询学生
export function getAdminStudentDetail(username) {
  return request({
    url: '/api/admin/student/detail',
    method: 'get',
    params: { username }
  })
}

// 管理员：更新学号/密码
export function adminUpdateStudent(data) {
  return request({
    url: '/api/admin/student/update',
    method: 'post',
    data
  })
}

// 管理员：解锁因密码错误锁定的学生
export function adminUnlockStudent(username) {
  return request({
    url: '/api/admin/student/unlock',
    method: 'post',
    data: { username }
  })
}

// 管理员：删除已锁定学生（清除注册记录与课表）
export function adminDeleteLockedStudent(username) {
  return request({
    url: '/api/admin/student/delete',
    method: 'post',
    data: { username }
  })
}

// 管理员：更新建筑
export function adminUpdateBuilding(data) {
  return request({
    url: '/api/admin/building/update',
    method: 'post',
    data
  })
}

// 失物招领（用户端公开列表，无需 token）
export function getLostFoundList() {
  return request({
    url: '/api/lost-found/list',
    method: 'get'
  })
}

// 管理员：失物招领
export function adminGetLostFoundList() {
  return request({
    url: '/api/admin/lost-found/list',
    method: 'get'
  })
}

export function adminCreateLostFound(data) {
  return request({
    url: '/api/admin/lost-found/create',
    method: 'post',
    data
  })
}

export function adminUpdateLostFound(data) {
  return request({
    url: '/api/admin/lost-found/update',
    method: 'post',
    data
  })
}

export function adminDeleteLostFound(id) {
  return request({
    url: '/api/admin/lost-found/delete',
    method: 'post',
    data: { id }
  })
}

export function adminUploadLostFoundImage(formData) {
  return request({
    url: '/api/admin/lost-found/upload',
    method: 'post',
    data: formData
  })
}

// 校园通知（学生端公开列表，无需 token）
export function getCampusNoticeList() {
  return request({
    url: '/api/campus-notice/list',
    method: 'get'
  })
}

// 管理员：校园通知
export function adminGetCampusNoticeList() {
  return request({
    url: '/api/admin/campus-notice/list',
    method: 'get'
  })
}

export function adminCreateCampusNotice(data) {
  return request({
    url: '/api/admin/campus-notice/create',
    method: 'post',
    data
  })
}

export function adminUpdateCampusNotice(data) {
  return request({
    url: '/api/admin/campus-notice/update',
    method: 'post',
    data
  })
}

export function adminDeleteCampusNotice(id) {
  return request({
    url: '/api/admin/campus-notice/delete',
    method: 'post',
    data: { id }
  })
}

export function adminUploadCampusNoticeImage(formData) {
  return request({
    url: '/api/admin/campus-notice/upload',
    method: 'post',
    data: formData
  })
}

// 管理员：校园运行总览统计
export function adminGetDashboardOverview() {
  return request({
    url: '/api/admin/dashboard/overview',
    method: 'get'
  })
}

// 管理员：日志查看（默认 auth_event_log；表名可由 DB_OPERATION_LOG_TABLE 覆盖）
export function adminGetDbOperationLogs(params) {
  return request({
    url: '/api/admin/db-operation-logs',
    method: 'get',
    params
  })
}

// 学生：故障报修
export function repairUploadImage(formData) {
  return request({
    url: '/api/repair/upload',
    method: 'post',
    data: formData
  })
}

export function repairSubmit(data) {
  return request({
    url: '/api/repair/submit',
    method: 'post',
    data
  })
}

export function repairMyList() {
  return request({
    url: '/api/repair/my-list',
    method: 'get'
  })
}

// 管理员：报修处理
export function adminRepairList() {
  return request({
    url: '/api/admin/repair/list',
    method: 'get'
  })
}

export function adminRepairUpdateStatus(data) {
  return request({
    url: '/api/admin/repair/update-status',
    method: 'post',
    data
  })
}

export function adminRepairDelete(id) {
  return request({
    url: '/api/admin/repair/delete',
    method: 'post',
    data: { id }
  })
}