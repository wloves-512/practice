<script setup>
import { onMounted, ref } from 'vue'
import AMapLoader from '@amap/amap-jsapi-loader'

const navType = ref('walking')
const startPoint = ref(null)
const endPoint = ref(null)
const routeInfo = ref(null)
const selectingMode = ref(null)

// const campusPoints = {
//   gate: { name: '学校正门', lnglat: [103.9865, 30.5805] },
//   library: { name: '图书馆', lnglat: [103.989200, 30.581700] },
//   dorm: { name: '学生宿舍', lnglat: [103.9895, 30.5825] },
//   stadium: { name: '体育场', lnglat: [103.988780, 30.583460] },
//   teaching: { name: '教学楼', lnglat: [103.988, 30.5815] },
// }

const campusPoints = {
  // 学生公寓（宿舍）
  dorm1: { name: '学生公寓1', lnglat: [103.9857, 30.5790] },
  dorm2: { name: '学生公寓2', lnglat: [103.9850, 30.5788] },
  dorm3: { name: '学生公寓3', lnglat: [103.9845, 30.5796] },
  dorm4: { name: '学生公寓4', lnglat: [103.9855, 30.5796] },
  dorm5: { name: '学生公寓5', lnglat: [103.9845, 30.5800] },
  dorm6: { name: '学生公寓6', lnglat: [103.9855, 30.5800] },
  dorm7: { name: '学生公寓7', lnglat: [103.9845, 30.5803] },
  dorm8: { name: '学生公寓8', lnglat: [103.9855, 30.5803] },
  dorm9: { name: '学生公寓9', lnglat: [103.9845, 30.5807] },
  dorm10: { name: '学生公寓10', lnglat: [103.9853, 30.5811] },
  dorm11: { name: '学生公寓11', lnglat: [103.9845, 30.5811] },
  dorm12: { name: '学生公寓12', lnglat: [103.9855, 30.5807] },
  dorm13: { name: '学生公寓13', lnglat: [103.9845, 30.5821] },
  dorm14: { name: '学生公寓14', lnglat: [103.9845, 30.5824] },
  dorm15: { name: '学生公寓15', lnglat: [103.9845, 30.5829] },
  dorm16: { name: '学生公寓16', lnglat: [103.9845, 30.5833] },
  dorm17: { name: '学生公寓17', lnglat: [103.9845, 30.5838] },
  dorm18: { name: '学生公寓18', lnglat: [103.9846, 30.5788] },
  dorm19: { name: '学生公寓19', lnglat: [103.9860, 30.5792] },
  dorm20: { name: '学生公寓20', lnglat: [103.9869, 30.5792] },
  dorm21: { name: '学生公寓21', lnglat: [103.9836, 30.5829] },

  // 教学楼
  teaching1: { name: '教学楼1', lnglat: [103.9887, 30.5800] },
  teaching2: { name: '教学楼2', lnglat: [103.9877, 30.5800] },
  teaching3: { name: '教学楼3', lnglat: [103.9877, 30.5806] },
  teaching4: { name: '教学楼4', lnglat: [103.9887, 30.5806] },

  // 专业教学楼
  zihuan: { name: '资环楼', lnglat: [103.9925, 30.5845] },
  jingong: { name: '金工楼', lnglat: [103.9925, 30.5840] },
  tance: { name: '探测楼', lnglat: [103.9925, 30.5836] },
  qixiang: { name: '气象楼', lnglat: [103.9926, 30.5827] },
  duxue: { name: '笃学楼', lnglat: [103.9900, 30.5808] },
  shiyan: { name: '实验楼', lnglat: [103.9904, 30.5802] },
  xinxi: { name: '信息楼', lnglat: [103.9910, 30.5813] },
  newQixiang: { name: '新气象楼', lnglat: [103.9915, 30.5798] },
  shuangzhongxin: { name: '双中心', lnglat: [103.9930, 30.5807] },

  // 食堂
  canteen1: { name: '第一食堂', lnglat: [103.9850, 30.5792] },
  canteen2: { name: '第二食堂', lnglat: [103.9845, 30.5815] },
  teacherCanteen: { name: '教师食堂', lnglat: [103.9902, 30.5838] },

  // 体育场馆
  sportField: { name: '运动场', lnglat: [103.9855, 30.5829] },
  trackField1: { name: '第一田径场', lnglat: [103.9863, 30.5808] },
  trackField2: { name: '第二田径场', lnglat: [103.9875, 30.5830] },
  gym: { name: '体育馆', lnglat: [103.9890, 30.5835] },
  basketball: { name: '篮球场', lnglat: [103.9860, 30.5815] },

  // 图书馆 & 行政
  library: { name: '图书馆', lnglat: [103.9892, 30.5817] },
  admin: { name: '行政办公楼', lnglat: [103.9915, 30.5805] },
}


let map = null
let markers = []
let routePolylines = []

onMounted(() => {
  window._AMapSecurityConfig = {
    securityJsCode: 'd2e132d038a614c5cd22c27eabc833f2',
  }

  AMapLoader.load({
    key: '08493b9bc59580a1dd49806e909a6610',
    version: '2.0',
    plugins: ['AMap.Walking', 'AMap.Driving', 'AMap.ToolBar'],
  }).then((AMap) => {
    map = new AMap.Map('container', {
      viewMode: '3D',
      pitch: 40,
      zoom: 18,
      center: [103.988471, 30.581856],
    })

    map.addControl(new AMap.ToolBar())

    Object.values(campusPoints).forEach((point) => {
      const marker = new AMap.Marker({
        position: point.lnglat,
        title: point.name,
        label: {
          content: point.name,
          direction: 'top',
          offset: new AMap.Pixel(0, -30),
        },
      })
      marker.on('click', () => handlePointClick(point))
      map.add(marker)
      markers.push(marker)
    })

    map.on('click', (e) => {
      if (selectingMode.value) {
        const point = {
          name: '自定义点',
          lnglat: [e.lnglat.getLng(), e.lnglat.getLat()],
        }
        handlePointClick(point)
      }
    })
  }).catch((e) => {
    console.error(e)
  })
})

function handlePointClick(point) {
  if (selectingMode.value === 'start') {
    startPoint.value = point
    selectingMode.value = null
  } else if (selectingMode.value === 'end') {
    endPoint.value = point
    selectingMode.value = null
  }
}

function startSelect(mode) {
  selectingMode.value = mode
  alert(`请在地图上点击选择${mode === 'start' ? '起点' : '终点'}`)
}

function selectPresetPoint(mode, pointKey) {
  if (mode === 'start') {
    startPoint.value = campusPoints[pointKey]
  } else {
    endPoint.value = campusPoints[pointKey]
  }
}

function clearRoute() {
  routePolylines.forEach((line) => map.remove(line))
  routePolylines = []
  routeInfo.value = null
}

function planRoute() {
  if (!startPoint.value || !endPoint.value) {
    alert('请先选择起点和终点')
    return
  }

  clearRoute()

  const RoutePlugin = navType.value === 'driving' ? AMap.Driving : AMap.Walking

  const route = new RoutePlugin({
    map: map,
    panel: false,
    autoFitView: true,
  })

  route.search(startPoint.value.lnglat, endPoint.value.lnglat, (status, result) => {
    if (status === 'complete') {
      const path = result.routes[0]
      routeInfo.value = {
        distance: (path.distance / 1000).toFixed(2),
        time: Math.round(path.time / 60),
        steps: path.steps,
      }

      path.steps.forEach((step) => {
        const polyline = new AMap.Polyline({
          path: step.path,
          strokeColor: navType.value === 'driving' ? '#0066FF' : '#00C853',
          strokeWeight: 6,
          strokeOpacity: 0.8,
          lineJoin: 'round',
        })
        map.add(polyline)
        routePolylines.push(polyline)
      })
    } else {
      alert('路线规划失败')
    }
  })
}
</script>

<template>
  <div id="container"></div>

  <div class="nav-panel">
    <h3>🗺️ 校园导航</h3>

    <div class="nav-type">
      <button
        :class="{ active: navType === 'walking' }"
        @click="navType = 'walking'"
      >
        🚶 步行
      </button>
      <button
        :class="{ active: navType === 'driving' }"
        @click="navType = 'driving'"
      >
        🚗 驾车
      </button>
    </div>

    <div class="point-section">
      <div class="point-row">
        <span class="point-label green">起</span>
        <input
          type="text"
          readonly
          :placeholder="startPoint?.name || '点击选择起点'"
          @click="startSelect('start')"
        />
        <button class="btn-small" @click="startSelect('start')">选点</button>
      </div>

      <div class="preset-points">
        <span class="preset-label">快捷:</span>
        <button v-for="(point, key) in campusPoints" :key="key" class="btn-tiny" @click="selectPresetPoint('start', key)">
          {{ point.name }}
        </button>
      </div>

      <div class="point-row">
        <span class="point-label red">终</span>
        <input
          type="text"
          readonly
          :placeholder="endPoint?.name || '点击选择终点'"
          @click="startSelect('end')"
        />
        <button class="btn-small" @click="startSelect('end')">选点</button>
      </div>

      <div class="preset-points">
        <span class="preset-label">快捷:</span>
        <button v-for="(point, key) in campusPoints" :key="key" class="btn-tiny" @click="selectPresetPoint('end', key)">
          {{ point.name }}
        </button>
      </div>
    </div>

    <div class="action-buttons">
      <button class="btn-primary" @click="planRoute">开始导航</button>
      <button class="btn-secondary" @click="clearRoute">清除路线</button>
    </div>

    <div v-if="routeInfo" class="route-result">
      <div class="result-header">
        <h4>✅ 路线规划成功</h4>
      </div>
      <div class="result-stats">
        <div class="stat">
          <span class="stat-value">{{ routeInfo.distance }}</span>
          <span class="stat-label">公里</span>
        </div>
        <div class="stat">
          <span class="stat-value">{{ routeInfo.time }}</span>
          <span class="stat-label">分钟</span>
        </div>
      </div>
      <div class="steps-list">
        <div v-for="(step, index) in routeInfo.steps" :key="index" class="step-item">
          <span class="step-num">{{ index + 1 }}</span>
          <span class="step-instruction" v-html="step.instruction"></span>
        </div>
      </div>
    </div>
  </div>

  <div v-if="selectingMode" class="selecting-hint">
    正在选择{{ selectingMode === 'start' ? '起点' : '终点' }}，点击地图任意位置
  </div>
</template>

<style scoped>
.nav-panel {
  position: absolute;
  top: 20px;
  left:auto;
  right: 20px;
  width: 360px;
  max-height: 90vh;
  overflow-y: auto;
  background: white;
  border-radius: 12px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
  padding: 20px;
  z-index: 100;
}

.nav-panel h3 {
  margin: 0 0 16px 0;
  font-size: 18px;
  color: #333;
  text-align: center;
}

.nav-type {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}

.nav-type button {
  flex: 1;
  padding: 10px;
  border: 2px solid #e0e0e0;
  border-radius: 8px;
  background: white;
  cursor: pointer;
  font-size: 14px;
  transition: all 0.3s;
}

.nav-type button.active {
  border-color: #1890ff;
  background: #e6f7ff;
  color: #1890ff;
  font-weight: bold;
}

.point-section {
  margin-bottom: 16px;
}

.point-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.point-label {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  font-weight: bold;
  font-size: 14px;
  flex-shrink: 0;
}

.point-label.green {
  background: #52c41a;
}

.point-label.red {
  background: #ff4d4f;
}

.point-row input {
  flex: 1;
  padding: 10px 12px;
  border: 1px solid #d9d9d9;
  border-radius: 6px;
  font-size: 14px;
  cursor: pointer;
}

.point-row input:focus {
  outline: none;
  border-color: #1890ff;
}

.btn-small {
  padding: 10px 12px;
  background: #f0f0f0;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
}

.btn-small:hover {
  background: #e0e0e0;
}

.preset-points {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 4px 0 12px 36px;
}

.preset-label {
  font-size: 12px;
  color: #666;
  margin-right: 4px;
}

.btn-tiny {
  padding: 4px 8px;
  background: #f5f5f5;
  border: 1px solid #e0e0e0;
  border-radius: 4px;
  cursor: pointer;
  font-size: 12px;
}

.btn-tiny:hover {
  background: #e6f7ff;
  border-color: #1890ff;
}

.action-buttons {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}

.btn-primary {
  flex: 1;
  padding: 12px;
  background: linear-gradient(135deg, #1890ff, #096dd9);
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 15px;
  font-weight: bold;
  cursor: pointer;
  transition: transform 0.2s;
}

.btn-primary:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(24, 144, 255, 0.4);
}

.btn-secondary {
  padding: 12px 20px;
  background: white;
  color: #666;
  border: 1px solid #d9d9d9;
  border-radius: 8px;
  font-size: 15px;
  cursor: pointer;
}

.btn-secondary:hover {
  border-color: #1890ff;
  color: #1890ff;
}

.route-result {
  border-top: 1px solid #f0f0f0;
  padding-top: 16px;
}

.result-header h4 {
  margin: 0 0 12px 0;
  color: #52c41a;
  font-size: 15px;
}

.result-stats {
  display: flex;
  gap: 20px;
  margin-bottom: 16px;
  padding: 12px;
  background: #f8f9fa;
  border-radius: 8px;
}

.stat {
  text-align: center;
}

.stat-value {
  display: block;
  font-size: 24px;
  font-weight: bold;
  color: #1890ff;
}

.stat-label {
  font-size: 12px;
  color: #666;
}

.steps-list {
  max-height: 200px;
  overflow-y: auto;
}

.step-item {
  display: flex;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid #f0f0f0;
  font-size: 13px;
  line-height: 1.5;
}

.step-num {
  width: 22px;
  height: 22px;
  background: #1890ff;
  color: white;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  flex-shrink: 0;
}

.step-instruction {
  flex: 1;
  color: #444;
}

.selecting-hint {
  position: absolute;
  top: 20px;
  left: 50%;
  transform: translateX(-50%);
  background: #1890ff;
  color: white;
  padding: 12px 24px;
  border-radius: 24px;
  font-size: 14px;
  z-index: 200;
  box-shadow: 0 4px 12px rgba(24, 144, 255, 0.4);
}
</style>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

html, body {
  width: 100%;
  height: 100%;
  overflow: hidden;
}

#container {
  width: 100vw;
  height: 100vh;
}
</style>
