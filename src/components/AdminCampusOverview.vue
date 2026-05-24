<template>
  <div class="stats-page">
    <div class="stats-container">
      <h2>校园运行总览</h2>
      <p class="lead">注册、建筑、活跃估算与报修、失物、通知等数据一览；可用下方开关控制展示项。</p>

      <div class="toolbar">
        <div class="switch-panel" aria-label="数据展示开关">
          <span class="switch-panel-title">展示开关</span>
          <div class="switch-grid">
            <label class="sw-item">
              <span>注册人数</span>
              <el-switch v-model="prefs.showRegister" size="small" />
            </label>
            <label class="sw-item">
              <span>活跃估算</span>
              <el-switch v-model="prefs.showOnline" size="small" />
            </label>
            <label class="sw-item">
              <span>建筑总数</span>
              <el-switch v-model="prefs.showBuilding" size="small" />
            </label>
            <label class="sw-item">
              <span>报修趋势</span>
              <el-switch v-model="prefs.showRepairChart" size="small" />
            </label>
            <label class="sw-item">
              <span>失物构成</span>
              <el-switch v-model="prefs.showLostChart" size="small" />
            </label>
            <label class="sw-item">
              <span>通知发布</span>
              <el-switch v-model="prefs.showNoticeChart" size="small" />
            </label>
          </div>
        </div>

        <el-button type="primary" :loading="loading" @click="() => load(false)">刷新数据</el-button>
      </div>

      <p v-if="errorMsg" class="err">{{ errorMsg }}</p>

      <div class="info-cards">
        <div v-show="prefs.showRegister" class="card card-accent">
          <h4>注册人数</h4>
          <p class="count">{{ displayRegister }}</p>
          <p class="sub">学生账号总数</p>
        </div>
        <div v-show="prefs.showOnline" class="card card-online">
          <h4>在线人数（动态）</h4>
          <p class="count">{{ displayOnline }}</p>
          <p class="sub">近 30 分钟内有登录记录的学生账号数（估算）</p>
        </div>
        <div v-show="prefs.showBuilding" class="card card-building">
          <h4>建筑总数</h4>
          <p class="count">{{ displayBuilding }}</p>
          <p class="sub">校园建筑条目</p>
        </div>
      </div>

      <div class="charts-grid">
        <div v-show="prefs.showRepairChart" class="chart-wrapper">
          <h3 class="chart-title">报修趋势（近 7 日）</h3>
          <p class="chart-sub">今日报修：<strong>{{ repairToday }}</strong> 件</p>
          <div ref="lineRef" class="chart-box"></div>
        </div>
        <div v-show="prefs.showLostChart" class="chart-wrapper">
          <h3 class="chart-title">失物数量构成</h3>
          <div ref="pieRef" class="chart-box chart-box-short"></div>
        </div>
        <div v-show="prefs.showNoticeChart" class="chart-wrapper chart-span">
          <h3 class="chart-title">通知发布量（已发布，近 7 日）</h3>
          <p class="chart-sub">累计已发布：<strong>{{ noticeTotal }}</strong> 条</p>
          <div ref="barRef" class="chart-box"></div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import * as echarts from 'echarts'
import { adminGetDashboardOverview } from '@/api'

const LS_KEY = 'cuit.admin.dashboard.prefs'

const defaultPrefs = () => ({
  showRegister: true,
  showOnline: true,
  showBuilding: true,
  showRepairChart: true,
  showLostChart: true,
  showNoticeChart: true
})

function readPrefs() {
  try {
    const raw = localStorage.getItem(LS_KEY)
    if (raw) {
      const parsed = JSON.parse(raw)
      const { viewMode: _vm, ...rest } = parsed
      return { ...defaultPrefs(), ...rest }
    }
  } catch {
    /* ignore */
  }
  return defaultPrefs()
}

const prefs = reactive(readPrefs())

watch(
  prefs,
  () => {
    try {
      const { showRegister, showOnline, showBuilding, showRepairChart, showLostChart, showNoticeChart } = prefs
      localStorage.setItem(
        LS_KEY,
        JSON.stringify({
          showRegister,
          showOnline,
          showBuilding,
          showRepairChart,
          showLostChart,
          showNoticeChart
        })
      )
    } catch {
      /* ignore */
    }
  },
  { deep: true }
)

const loading = ref(false)
const errorMsg = ref('')
const overview = ref(null)

const displayRegister = ref(0)
const displayOnline = ref(0)
const displayBuilding = ref(0)

const repairToday = computed(() => overview.value?.repairToday ?? 0)
const noticeTotal = computed(() => overview.value?.noticePublishedTotal ?? 0)

let lineChart = null
let pieChart = null
let barChart = null
const lineRef = ref(null)
const pieRef = ref(null)
const barRef = ref(null)

let pollTimer = null
let resizeHandler = null

const CHART_COLORS = ['#409EFF', '#67C23A', '#E6A23C', '#F56C6C', '#909399', '#C678DD']

function tweenRef(r, to, duration = 700) {
  const from = r.value
  if (from === to) return
  const t0 = performance.now()
  const step = (now) => {
    const u = Math.min(1, (now - t0) / duration)
    const eased = 1 - (1 - u) ** 2
    r.value = Math.round(from + (to - from) * eased)
    if (u < 1) requestAnimationFrame(step)
  }
  requestAnimationFrame(step)
}

function applyNumbers() {
  const d = overview.value
  if (!d) return
  tweenRef(displayRegister, d.registerCount ?? 0)
  tweenRef(displayOnline, d.onlineEstimate ?? 0)
  tweenRef(displayBuilding, d.buildingCount ?? 0)
}

function ensureLine() {
  if (!lineRef.value) return
  if (!lineChart) lineChart = echarts.init(lineRef.value)
}

function ensurePie() {
  if (!pieRef.value) return
  if (!pieChart) pieChart = echarts.init(pieRef.value)
}

function ensureBar() {
  if (!barRef.value) return
  if (!barChart) barChart = echarts.init(barRef.value)
}

function applyCharts() {
  const d = overview.value
  if (!d) return

  const repairSeries = d.repairSeries || []
  const dates = repairSeries.map((x) => x.date)
  const repairCounts = repairSeries.map((x) => x.count)

  if (prefs.showRepairChart && lineRef.value) {
    ensureLine()
    lineChart?.setOption({
      color: CHART_COLORS,
      tooltip: { trigger: 'axis' },
      grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
      xAxis: { type: 'category', data: dates, boundaryGap: false },
      yAxis: { type: 'value', minInterval: 1 },
      series: [
        {
          name: '报修',
          type: 'line',
          smooth: true,
          data: repairCounts,
          areaStyle: { opacity: 0.12 }
        }
      ]
    })
  }

  const pieData = d.lostFoundPie || [
    { name: '已发布', value: 0 },
    { name: '未发布', value: 0 }
  ]

  if (prefs.showLostChart && pieRef.value) {
    ensurePie()
    pieChart?.setOption({
      color: CHART_COLORS,
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: { bottom: 0, textStyle: { fontSize: 12 } },
      series: [
        {
          name: '失物',
          type: 'pie',
          radius: ['38%', '62%'],
          center: ['50%', '44%'],
          data: pieData,
          label: { formatter: '{b}\n{d}%', fontSize: 12 }
        }
      ]
    })
  }

  const noticeSeries = d.noticeSeries || []
  const nDates = noticeSeries.map((x) => x.date)
  const nCounts = noticeSeries.map((x) => x.count)

  if (prefs.showNoticeChart && barRef.value) {
    ensureBar()
    barChart?.setOption({
      color: [CHART_COLORS[1]],
      tooltip: { trigger: 'axis' },
      grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
      xAxis: { type: 'category', data: nDates },
      yAxis: { type: 'value', minInterval: 1 },
      series: [{ name: '已发布通知', type: 'bar', data: nCounts, barMaxWidth: 36 }]
    })
  }
}

function resizeCharts() {
  lineChart?.resize()
  pieChart?.resize()
  barChart?.resize()
}

async function load(silent) {
  if (!silent) {
    errorMsg.value = ''
    loading.value = true
  }
  try {
    const res = await adminGetDashboardOverview()
    if (res.code === 1 && res.data) {
      overview.value = res.data
      await nextTick()
      applyNumbers()
      await nextTick()
      applyCharts()
      requestAnimationFrame(() => resizeCharts())
    } else {
      if (!silent) errorMsg.value = res.msg || '加载失败'
    }
  } catch {
    if (!silent) errorMsg.value = '无法连接服务器'
  } finally {
    if (!silent) loading.value = false
  }
}

watch(
  () => [
    prefs.showRepairChart,
    prefs.showLostChart,
    prefs.showNoticeChart
  ],
  async () => {
    await nextTick()
    applyCharts()
    requestAnimationFrame(() => resizeCharts())
  }
)

onMounted(async () => {
  await load(false)
  pollTimer = window.setInterval(() => load(true), 30000)
  resizeHandler = () => resizeCharts()
  window.addEventListener('resize', resizeHandler)
})

onUnmounted(() => {
  if (pollTimer) window.clearInterval(pollTimer)
  if (resizeHandler) window.removeEventListener('resize', resizeHandler)
  lineChart?.dispose()
  pieChart?.dispose()
  barChart?.dispose()
  lineChart = null
  pieChart = null
  barChart = null
})
</script>

<style scoped>
.stats-page {
  width: 100%;
  min-height: 100vh;
  background: #f5f7fa;
  padding: 30px 20px;
  box-sizing: border-box;
}

.stats-container {
  max-width: 1100px;
  margin: 0 auto;
}

.stats-container h2 {
  text-align: center;
  font-size: 24px;
  color: #333;
  margin: 0 0 10px;
}

.lead {
  text-align: center;
  color: #666;
  font-size: 14px;
  margin: 0 0 22px;
  line-height: 1.5;
}

.toolbar {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  margin-bottom: 22px;
}

.switch-panel {
  width: 100%;
  max-width: 720px;
  background: #fff;
  border-radius: 12px;
  padding: 14px 18px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
  box-sizing: border-box;
}

.switch-panel-title {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: #64748b;
  margin-bottom: 10px;
}

.switch-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
  gap: 10px 16px;
}

.sw-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 13px;
  color: #334155;
  cursor: pointer;
}

.err {
  text-align: center;
  color: #c0392b;
  margin-bottom: 12px;
}

.info-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 16px;
  margin-bottom: 24px;
}

.card {
  background: #fff;
  padding: 20px 18px;
  border-radius: 10px;
  text-align: center;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}

.card h4 {
  margin: 0 0 8px;
  font-size: 15px;
  color: #666;
}

.count {
  font-size: 28px;
  font-weight: bold;
  color: #409eff;
  margin: 0;
  font-variant-numeric: tabular-nums;
}

.card-online .count {
  color: #67c23a;
}

.card-building .count {
  color: #e6a23c;
}

.sub {
  margin: 8px 0 0;
  font-size: 12px;
  color: #94a3b8;
  line-height: 1.4;
}

.charts-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 20px;
}

@media (max-width: 900px) {
  .charts-grid {
    grid-template-columns: 1fr;
  }
}

.chart-span {
  grid-column: 1 / -1;
}

.chart-wrapper {
  background: #fff;
  border-radius: 12px;
  padding: 16px 18px 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
}

.chart-title {
  margin: 0 0 6px;
  font-size: 16px;
  color: #333;
  font-weight: 600;
}

.chart-sub {
  margin: 0 0 8px;
  font-size: 13px;
  color: #888;
}

.chart-box {
  width: 100%;
  height: 300px;
}

.chart-box-short {
  height: 280px;
}
</style>
