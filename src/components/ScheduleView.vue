<template>
  <div class="schedule-view-page">
    <div class="card">
      <div class="header">
        <div class="title-wrap">
          <h2>课表查看</h2>
          <p>实时查看全周课程安排，支持一键刷新</p>
        </div>
        <button class="refresh-btn" @click="loadSchedule" :disabled="loading">
          {{ loading ? '加载中...' : '刷新课表' }}
        </button>
      </div>

      <div v-if="scheduleList.length === 0 && !loading" class="empty">
        暂无课表数据，请先在“课表导入”中导入课程。
      </div>

      <table v-else class="schedule-table">
        <thead>
          <tr>
            <th class="section-col">节次</th>
            <th v-for="day in weekdays" :key="day.value">{{ day.label }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="section in sections" :key="section">
            <td class="section-col">{{ section }}</td>
            <td v-for="day in weekdays" :key="`${section}-${day.value}`">
              <div
                v-for="course in getCellCourses(day.value, section)"
                :key="course.id"
                class="course-block"
              >
                <div class="course-name">{{ course.courseName }}</div>
                <div class="course-meta">{{ course.teacher }} | {{ course.location }}</div>
                <div class="course-meta">{{ course.startSection }}-{{ course.endSection }}节 · {{ course.weeks }}</div>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage, ElNotification } from 'element-plus'
import { getSchedule } from '@/api'

const loading = ref(false)
const scheduleList = ref([])
const weekdays = [
  { label: '周一', value: 1 },
  { label: '周二', value: 2 },
  { label: '周三', value: 3 },
  { label: '周四', value: 4 },
  { label: '周五', value: 5 },
  { label: '周六', value: 6 },
  { label: '周日', value: 7 }
]
const sections = Array.from({ length: 12 }, (_, i) => i + 1)
const SECTION_TIMES = [
  { section: 1, start: '08:00', end: '08:45' },
  { section: 2, start: '08:55', end: '09:40' },
  { section: 3, start: '10:10', end: '10:55' },
  { section: 4, start: '11:05', end: '11:50' },
  { section: 5, start: '14:00', end: '14:45' },
  { section: 6, start: '14:55', end: '15:40' },
  { section: 7, start: '16:10', end: '16:55' },
  { section: 8, start: '17:05', end: '17:50' },
  { section: 9, start: '19:00', end: '19:45' },
  { section: 10, start: '19:55', end: '20:40' },
  { section: 11, start: '20:50', end: '21:35' },
  { section: 12, start: '21:45', end: '22:30' }
]
const getReminderStorageKey = () => {
  const userInfo = JSON.parse(sessionStorage.getItem('userInfo') || '{}')
  return `scheduleReminderShown_${userInfo.username || 'guest'}`
}

const timeToMinute = (hhmm) => {
  const [hour, minute] = hhmm.split(':').map(Number)
  return hour * 60 + minute
}

const getCurrentSectionInfo = (date = new Date()) => {
  const nowMinute = date.getHours() * 60 + date.getMinutes()
  return SECTION_TIMES.find((item) => {
    return nowMinute >= timeToMinute(item.start) && nowMinute <= timeToMinute(item.end)
  })
}

const getReminderPayload = () => {
  const now = new Date()
  const weekDay = now.getDay() === 0 ? 7 : now.getDay()
  const sectionInfo = getCurrentSectionInfo(now)

  if (!sectionInfo) {
    return {
      key: `rest-${weekDay}-${now.getHours()}`,
      hasCourse: false,
      title: '课表提醒',
      message: '放松放松，现在没课。'
    }
  }

  const currentCourses = scheduleList.value.filter((item) => {
    return Number(item.weekDay) === weekDay &&
      Number(item.startSection) <= sectionInfo.section &&
      Number(item.endSection) >= sectionInfo.section
  })

  if (currentCourses.length === 0) {
    return {
      key: `rest-${weekDay}-${sectionInfo.section}`,
      hasCourse: false,
      title: '课表提醒',
      message: `第${sectionInfo.section}节（${sectionInfo.start}-${sectionInfo.end}）没课，放松放松。`
    }
  }

  const firstCourse = currentCourses[0]
  return {
    key: `course-${weekDay}-${sectionInfo.section}-${firstCourse.id || firstCourse.courseName}`,
    hasCourse: true,
    title: '上课提醒',
    message: `现在是第${sectionInfo.section}节，请前往${firstCourse.location || '对应教室'}上《${firstCourse.courseName}》。`
  }
}

const notifyCourseReminder = () => {
  if (loading.value || scheduleList.value.length === 0) return
  if (sessionStorage.getItem(getReminderStorageKey()) === '1') return

  const payload = getReminderPayload()
  ElNotification({
    title: payload.title,
    message: payload.message,
    type: payload.hasCourse ? 'success' : 'info',
    duration: 0,
    onClose: () => {
      sessionStorage.setItem(getReminderStorageKey(), '1')
    }
  })
  sessionStorage.setItem(getReminderStorageKey(), '1')
}

const loadSchedule = async () => {
  const userInfo = JSON.parse(sessionStorage.getItem('userInfo') || '{}')
  if (!userInfo.username) {
    ElMessage.error('用户信息无效，请重新登录')
    return
  }

  loading.value = true
  try {
    const res = await getSchedule(userInfo.username)
    if (res.code === 1) {
      scheduleList.value = res.data || []
    } else {
      scheduleList.value = []
      ElMessage.error(res.msg || '获取课表失败')
    }
  } catch (error) {
    console.error('获取课表失败:', error)
    ElMessage.error('获取课表失败，请稍后重试')
  } finally {
    loading.value = false
    if (scheduleList.value.length > 0) {
      notifyCourseReminder()
    }
  }
}

const getCellCourses = (day, section) => {
  return scheduleList.value.filter((item) => {
    return Number(item.weekDay) === day &&
      Number(item.startSection) <= section &&
      Number(item.endSection) >= section
  })
}

onMounted(() => {
  loadSchedule()
})
</script>

<style scoped>
.schedule-view-page {
  min-height: 100%;
  padding: 20px;
}

.card {
  max-width: 1120px;
  margin: 0 auto;
  background: rgba(255, 255, 255, 0.92);
  border-radius: 16px;
  border: 1px solid rgba(226, 232, 240, 0.9);
  box-shadow: 0 10px 28px rgba(15, 23, 42, 0.08);
  padding: 24px;
  animation: fadeRise 0.45s ease;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  gap: 20px;
}

.title-wrap h2 {
  margin: 0 0 4px 0;
}

.title-wrap p {
  margin: 0;
  color: #64748b;
  font-size: 13px;
}

.refresh-btn {
  border: none;
  border-radius: 10px;
  padding: 10px 16px;
  cursor: pointer;
  background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%);
  color: #fff;
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.refresh-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 8px 16px rgba(37, 99, 235, 0.28);
}

.refresh-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.empty {
  color: #666;
  text-align: center;
  padding: 40px 0;
}

.schedule-table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
  overflow: hidden;
  border-radius: 12px;
}

th,
td {
  border: 1px solid #ebeef5;
  padding: 10px;
  text-align: left;
}

th {
  background: #eff6ff;
  color: #1e3a8a;
}

.section-col {
  width: 70px;
  text-align: center;
  font-weight: 600;
}

.course-block {
  background: linear-gradient(135deg, #ecf5ff 0%, #e0ecff 100%);
  border: 1px solid #bfdbfe;
  border-radius: 8px;
  padding: 8px;
  margin-bottom: 6px;
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.course-block:hover {
  transform: translateY(-1px);
  box-shadow: 0 8px 14px rgba(59, 130, 246, 0.18);
}

.course-block:last-child {
  margin-bottom: 0;
}

.course-name {
  font-weight: 600;
  color: #303133;
  margin-bottom: 4px;
}

.course-meta {
  color: #606266;
  font-size: 12px;
  line-height: 1.4;
}

@keyframes fadeRise {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
