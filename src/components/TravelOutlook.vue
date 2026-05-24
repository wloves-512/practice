<template>
  <div class="travel-page">
    <div class="split">
      <section class="card weather-card">
        <div class="card-head">
          <div>
            <h2>今日天气</h2>
            <p class="sub">成都信息工程大学附近（仅供参考）</p>
          </div>
          <button class="ghost-btn" type="button" :disabled="weatherLoading" @click="loadWeather">
            {{ weatherLoading ? '更新中…' : '刷新天气' }}
          </button>
        </div>

        <div v-if="weatherError" class="weather-error">{{ weatherError }}</div>

        <div v-else-if="weather" class="weather-body">
          <div class="weather-main">
            <span class="temp">{{ weather.temp }}°</span>
            <div class="weather-text">
              <div class="desc">{{ weather.desc }}</div>
              <div class="meta">
                湿度 {{ weather.humidity }}% · 降水 {{ weather.precipMm }}mm
              </div>
            </div>
          </div>
          <div class="weather-side">
            <div class="side-row">
              <span class="label">今日降水概率</span>
              <span class="value">{{ weather.rainProb }}%</span>
            </div>
            <div class="side-row">
              <span class="label">数据更新时间</span>
              <span class="value small">{{ weather.updated }}</span>
            </div>
          </div>
        </div>

        <div v-else-if="!weatherLoading" class="weather-placeholder">点击「刷新天气」获取实况</div>
      </section>

      <section class="card remind-card">
        <div class="card-head">
          <div>
            <h2>出行提醒</h2>
            <p class="sub">结合今日天气与您的课表自动生成</p>
          </div>
          <button class="ghost-btn" type="button" :disabled="scheduleLoading" @click="loadSchedule">
            {{ scheduleLoading ? '加载中…' : '刷新课表' }}
          </button>
        </div>

        <ul v-if="reminders.length" class="remind-list">
          <li v-for="(item, idx) in reminders" :key="idx" :class="['remind-item', item.type]">
            <span class="icon">{{ item.icon }}</span>
            <div class="remind-body">
              <div class="remind-title">{{ item.title }}</div>
              <div class="remind-text">{{ item.text }}</div>
            </div>
          </li>
        </ul>

        <div v-else-if="!scheduleLoading && todayCourses.length === 0" class="empty-remind">
          <p>今日暂无课表数据。</p>
          <p class="hint-line">请先在「课表导入」或「课表查看」中维护课表，以便生成体育课、实验课等提醒。</p>
        </div>

        <div v-else-if="scheduleLoading" class="empty-remind muted">正在读取课表…</div>

        <div v-else class="empty-remind muted">暂无额外提醒，祝你出行顺利。</div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { getSchedule } from '@/api'
import request from '@/utils/request'

const CAMPUS_LAT = 30.583
const CAMPUS_LON = 103.985

const weatherLoading = ref(false)
const weatherError = ref('')
const weather = ref(null)

const scheduleLoading = ref(false)
const scheduleList = ref([])

const weatherCodeDesc = (code) => {
  const c = Number(code)
  const map = {
    0: '晴朗',
    1: '大部晴朗',
    2: '多云',
    3: '阴',
    45: '雾',
    48: '冻雾',
    51: '小毛毛雨',
    53: '毛毛雨',
    55: '大毛毛雨',
    56: '冻毛毛雨',
    57: '大冻毛毛雨',
    61: '小雨',
    63: '中雨',
    65: '大雨',
    66: '冻雨',
    67: '大冻雨',
    71: '小雪',
    73: '中雪',
    75: '大雪',
    77: '雪粒',
    80: '小阵雨',
    81: '阵雨',
    82: '强阵雨',
    85: '小阵雪',
    86: '阵雪',
    95: '雷暴',
    96: '雷暴伴冰雹',
    99: '强雷暴伴冰雹'
  }
  return map[c] || '天气变化'
}

const isRainyCode = (code) => {
  const c = Number(code)
  return (c >= 51 && c <= 67) || (c >= 80 && c <= 82) || (c >= 95 && c <= 99)
}

const loadWeather = async () => {
  weatherLoading.value = true
  weatherError.value = ''
  try {
    const url =
      `https://api.open-meteo.com/v1/forecast?latitude=${CAMPUS_LAT}&longitude=${CAMPUS_LON}` +
      '&current=temperature_2m,relative_humidity_2m,weather_code,precipitation,rain' +
      '&daily=weathercode,precipitation_probability_max,precipitation_sum' +
      '&forecast_days=2&timezone=Asia%2FShanghai'

    const res = await fetch(url)
    if (!res.ok) throw new Error('天气接口请求失败')
    const data = await res.json()
    const cur = data.current
    const daily = data.daily
    if (!cur) throw new Error('天气数据不完整')

    const prob = daily?.precipitation_probability_max?.[0] ?? 0
    const dailyCode = daily?.weathercode?.[0]
    const precipDay = Number(daily?.precipitation_sum?.[0] ?? 0)
    const rainNow = Number(cur.rain ?? 0)
    const precipNow = Number(cur.precipitation ?? 0)

    weather.value = {
      temp: Math.round(cur.temperature_2m),
      humidity: cur.relative_humidity_2m,
      precipMm: precipNow + rainNow,
      rainProb: prob,
      desc: weatherCodeDesc(cur.weather_code),
      code: cur.weather_code,
      dailyCode,
      precipDay,
      updated: cur.time ? String(cur.time).replace('T', ' ') : ''
    }
  } catch (e) {
    console.error(e)
    weatherError.value = '无法获取天气，请检查网络或稍后重试。'
    weather.value = null
  } finally {
    weatherLoading.value = false
  }
}

const getTodayWeekDay = () => {
  const d = new Date()
  return d.getDay() === 0 ? 7 : d.getDay()
}

const loadSchedule = async () => {
  const userInfo = JSON.parse(sessionStorage.getItem('userInfo') || '{}')
  if (!userInfo.username) {
    ElMessage.error('请先登录')
    return
  }
  scheduleLoading.value = true
  try {
    const res = await getSchedule(userInfo.username)
    if (res.code === 1) {
      scheduleList.value = res.data || []
    } else {
      scheduleList.value = []
      ElMessage.error(res.msg || '获取课表失败')
    }
  } catch {
    scheduleList.value = []
    ElMessage.error('获取课表失败')
  } finally {
    scheduleLoading.value = false
  }
}

const todayCourses = computed(() => {
  const wd = getTodayWeekDay()
  return scheduleList.value.filter((item) => Number(item.weekDay) === wd)
})

const hasPeCourse = computed(() =>
  todayCourses.value.some((c) => String(c.courseName || '').includes('体育'))
)

const hasLabCourse = computed(() =>
  todayCourses.value.some((c) => String(c.courseName || '').includes('实验'))
)

const needUmbrella = computed(() => {
  if (!weather.value) return false
  const w = weather.value
  if (w.rainProb >= 45) return true
  if (isRainyCode(w.code) || isRainyCode(w.dailyCode)) return true
  if (w.precipMm > 0 || w.precipDay > 0.2) return true
  return false
})

const reminders = ref([])

const loadReminders = async () => {
  if (!weather.value) return
  
  try {
    const userInfo = JSON.parse(sessionStorage.getItem('userInfo') || '{}')
    const gender = userInfo.gender || '男'

    const params = {
      temp: weather.value.temp,
      weather: weather.value.desc,
      rain_prob: weather.value.rainProb,
      humidity: weather.value.humidity,
      is_rainy: isRainyCode(weather.value.code) || isRainyCode(weather.value.dailyCode),
      gender,
      // 由后端根据 course_schedule 与当天星期计算体育/实验课，避免查询串布尔被误解析
      ...(userInfo.username
        ? { username: userInfo.username, week_day: getTodayWeekDay() }
        : {})
    }
    
    const res = await request({
      url: '/api/travel/reminders',
      method: 'get',
      params
    })
    if (res.code === 1) {
      reminders.value = res.data || []
    } else {
      console.error('获取提示词失败:', res.msg)
      // 如果API失败，使用默认提示词
      useDefaultReminders()
    }
  } catch (error) {
    console.error('加载提示词失败:', error)
    // 如果API失败，使用默认提示词
    useDefaultReminders()
  }
}

const useDefaultReminders = () => {
  const list = []

  // 默认穿衣建议
  const clothingSuggestion = getClothingSuggestion()
  if (clothingSuggestion) {
    list.push(clothingSuggestion)
  }

  if (needUmbrella.value) {
    list.push({
      type: 'rain',
      icon: '☂️',
      title: '降雨提示',
      text: '今日预报可能有雨或降水概率较高，出门记得带伞，路面湿滑请注意安全。'
    })
  }

  if (todayCourses.value.length && hasPeCourse.value) {
    list.push({
      type: 'sport',
      icon: '🍳',
      title: '体育课',
      text: '今日有体育课，建议吃好早饭再出发，注意补充体力与热身。'
    })
  }

  if (todayCourses.value.length && hasLabCourse.value) {
    list.push({
      type: 'lab',
      icon: '💻',
      title: '实验课 · 带电脑',
      text: '今日课表中有实验课，请记得带上笔记本电脑（及电源、数据线等），按老师要求上实验课。'
    })
  }

  reminders.value = list
}

const getClothingSuggestion = () => {
  if (!weather.value) return null
  
  const userInfo = JSON.parse(sessionStorage.getItem('userInfo') || '{}')
  const gender = userInfo.gender || '男' // 默认男性，使用中文值
  const temp = weather.value.temp
  const desc = weather.value.desc
  
  let suggestion = {
    type: 'clothing',
    icon: gender === '男' ? '👔' : '👗',
    title: '穿衣建议',
    text: ''
  }
  
  if (gender === '男') {
    // 男性穿衣建议
    if (temp >= 30) {
      suggestion.text = `今日气温高达${temp}°，天气${desc}，建议穿浅色的短袖短裤，注意防晒和多喝水。`
    } else if (temp >= 25) {
      suggestion.text = `今日气温${temp}°，天气${desc}，建议穿短袖T恤配休闲裤，阳光强烈时注意防晒。`
    } else if (temp >= 20) {
      suggestion.text = `今日气温${temp}°，天气${desc}，建议穿薄款长袖或短袖配薄外套，早晚温差较大。`
    } else if (temp >= 15) {
      suggestion.text = `今日气温${temp}°，天气${desc}，建议穿长袖衬衫配长裤，可带一件薄外套备用。`
    } else if (temp >= 10) {
      suggestion.text = `今日气温${temp}°，天气${desc}，建议穿厚长袖或毛衣配长裤，外出时记得加外套。`
    } else if (temp >= 5) {
      suggestion.text = `今日气温${temp}°，天气${desc}，建议穿厚毛衣或卫衣配厚外套，注意保暖。`
    } else {
      suggestion.text = `今日气温${temp}°，天气${desc}，建议穿羽绒服或厚棉服，注意防寒保暖。`
    }
  } else {
    // 女性穿衣建议
    if (temp >= 30) {
      suggestion.text = `今日气温高达${temp}°，天气${desc}，建议穿浅色连衣裙或短袖配短裤，注意防晒和补水。`
    } else if (temp >= 25) {
      suggestion.text = `今日气温${temp}°，天气${desc}，建议穿短袖上衣配裙子或薄裤，可带遮阳伞。`
    } else if (temp >= 20) {
      suggestion.text = `今日气温${temp}°，天气${desc}，建议穿薄款长袖或短袖配薄外套，早晚温差较大。`
    } else if (temp >= 15) {
      suggestion.text = `今日气温${temp}°，天气${desc}，建议穿长袖上衣配长裤，可带一件薄外套以免着凉。`
    } else if (temp >= 10) {
      suggestion.text = `今日气温${temp}°，天气${desc}，建议穿厚长袖或毛衣配长裤，外出时记得加外套。`
    } else if (temp >= 5) {
      suggestion.text = `今日气温${temp}°，天气${desc}，建议穿厚毛衣或卫衣配厚外套，注意保暖。`
    } else {
      suggestion.text = `今日气温${temp}°，天气${desc}，建议穿羽绒服或厚棉服，注意防寒保暖。`
    }
  }
  
  // 特殊天气情况的补充建议
  if (isRainyCode(weather.value.code) || weather.value.rainProb >= 45) {
    suggestion.text += ' 有降雨可能，建议穿防水鞋或带雨具。'
  }
  
  if (weather.value.humidity >= 80) {
    suggestion.text += ' 湿度较高，建议选择透气性好的衣物。'
  }
  
  return suggestion
}

onMounted(() => {
  loadWeather()
  loadSchedule()
})

// 监听天气数据变化，重新加载提示词
watch([weather, todayCourses], () => {
  if (weather.value && (todayCourses.value || todayCourses.value.length === 0)) {
    loadReminders()
  }
}, { deep: true })
</script>

<style scoped>
.travel-page {
  min-height: 100%;
  padding: 20px;
}

.split {
  max-width: 880px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.card {
  background: rgba(255, 255, 255, 0.94);
  border-radius: 16px;
  border: 1px solid rgba(226, 232, 240, 0.95);
  box-shadow: 0 10px 28px rgba(15, 23, 42, 0.08);
  padding: 22px 24px;
}

.weather-card {
  flex: 0 0 auto;
}

.remind-card {
  flex: 1;
  min-height: 220px;
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 18px;
}

.card-head h2 {
  margin: 0 0 4px;
  font-size: 20px;
  color: #0f172a;
}

.sub {
  margin: 0;
  font-size: 13px;
  color: #64748b;
}

.ghost-btn {
  flex-shrink: 0;
  border: 1px solid rgba(37, 99, 235, 0.35);
  background: rgba(255, 255, 255, 0.9);
  color: #2563eb;
  border-radius: 10px;
  padding: 8px 14px;
  font-size: 13px;
  cursor: pointer;
  transition: background 0.2s, border-color 0.2s;
}

.ghost-btn:hover:not(:disabled) {
  background: rgba(239, 246, 255, 0.95);
  border-color: #2563eb;
}

.ghost-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.weather-error {
  color: #dc2626;
  font-size: 14px;
}

.weather-body {
  display: flex;
  flex-wrap: wrap;
  gap: 24px;
  align-items: center;
}

.weather-main {
  display: flex;
  align-items: center;
  gap: 16px;
}

.temp {
  font-size: 48px;
  font-weight: 700;
  color: #1e40af;
  line-height: 1;
}

.desc {
  font-size: 18px;
  font-weight: 600;
  color: #0f172a;
}

.meta {
  margin-top: 4px;
  font-size: 13px;
  color: #64748b;
}

.weather-side {
  flex: 1;
  min-width: 200px;
  padding: 12px 16px;
  background: linear-gradient(135deg, #f0f9ff 0%, #eff6ff 100%);
  border-radius: 12px;
  border: 1px solid rgba(191, 219, 254, 0.8);
}

.side-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 14px;
  padding: 6px 0;
}

.side-row .label {
  color: #64748b;
}

.side-row .value {
  font-weight: 600;
  color: #1e3a8a;
}

.side-row .value.small {
  font-weight: 400;
  font-size: 12px;
  color: #475569;
}

.weather-placeholder {
  color: #94a3b8;
  font-size: 14px;
}

.remind-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.remind-item {
  display: flex;
  gap: 14px;
  padding: 14px 16px;
  border-radius: 12px;
  border: 1px solid rgba(226, 232, 240, 0.9);
  background: #fafafa;
}

.remind-item.rain {
  border-color: rgba(59, 130, 246, 0.35);
  background: linear-gradient(120deg, #eff6ff 0%, #f8fafc 100%);
}

.remind-item.sport {
  border-color: rgba(245, 158, 11, 0.35);
  background: linear-gradient(120deg, #fffbeb 0%, #f8fafc 100%);
}

.remind-item.lab {
  border-color: rgba(139, 92, 246, 0.3);
  background: linear-gradient(120deg, #f5f3ff 0%, #f8fafc 100%);
}

.remind-item.clothing {
  border-color: rgba(236, 72, 153, 0.35);
  background: linear-gradient(120deg, #fdf2f8 0%, #f8fafc 100%);
}

.remind-item .icon {
  font-size: 26px;
  line-height: 1;
}

.remind-title {
  font-weight: 600;
  color: #0f172a;
  margin-bottom: 4px;
}

.remind-text {
  font-size: 14px;
  color: #475569;
  line-height: 1.55;
}

.empty-remind {
  font-size: 14px;
  color: #64748b;
  line-height: 1.6;
}

.empty-remind.muted {
  color: #94a3b8;
}

.hint-line {
  margin-top: 8px;
  font-size: 13px;
  color: #94a3b8;
}
</style>
