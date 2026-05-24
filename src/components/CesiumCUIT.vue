<template>

  <div class="cesium-container">

    <div v-if="loading" class="loading">正在加载建筑数据...</div>

    <div class="search-box">

      <input v-model="searchName" @keyup.enter="flyToBuilding" placeholder="搜索图书馆/信息楼/一田" />

      <button @click="flyToBuilding">搜索</button>

    </div>

    <div id="cesium-container" class="cesium-view"></div>

    <div v-if="showInfo" class="info-panel">

      <h3>{{ currentInfo.name }}</h3>

      <p>楼层：{{ currentInfo.floor }}</p>

      <p>教室数量：{{ currentInfo.classroomCount }}</p>

      <p>用途：{{ currentInfo.usage }}</p>

      <button @click="showInfo = false">关闭</button>

    </div>



  </div>

</template>



<script setup>

import * as Cesium from 'cesium'

import { ref, onMounted, onUnmounted } from 'vue'

import { ElMessage } from 'element-plus'

import { getBuildings } from '@/api'



let viewer = null
let selectedEntity = null

const searchName = ref('')
const showInfo = ref(false)
const currentInfo = ref({})
const buildings = ref([])
const loading = ref(true)



onMounted(async () => {
  await loadBuildings()
  initCesium()
})



onUnmounted(() => {
  if (viewer) viewer.destroy()
})



async function loadBuildings() {

  try {

    const res = await getBuildings()

    if (res.code === 1) {

      buildings.value = res.data

      console.log('建筑数据加载成功:', buildings.value.length, '条')

    } else {

      ElMessage.error('加载建筑数据失败: ' + res.msg)

    }

  } catch (error) {

    console.error('加载建筑数据错误:', error)

    ElMessage.error('加载建筑数据失败，请检查后端服务')

  } finally {

    loading.value = false

  }

}



function initCesium() {

  viewer = new Cesium.Viewer('cesium-container', {

    timeline: false,

    animation: false,

    baseLayerPicker: false,

    homeButton: false,

    geocoder: false,

    sceneModePicker: false,

    navigationHelpButton: false,

    fullscreenButton: false,

    requestRenderMode: true,

    maximumScreenError: 0.5,

    infoBox: false,

    selectionIndicator: true,

  })



  const GAODE_KEY = '8db0af2b051302e84339c5213aa169ac'

  viewer.imageryLayers.removeAll()

  const gaodeSat = new Cesium.UrlTemplateImageryProvider({

    url: `https://webst0{s}.is.autonavi.com/appmaptile?style=6&x={x}&y={y}&z={z}&key=${GAODE_KEY}`,

    subdomains: ['1', '2', '3', '4'],

    maximumLevel: 18

  })

  viewer.imageryLayers.addImageryProvider(gaodeSat)



  viewer.clock.shouldAnimate = false

  viewer.scene.screenSpaceCameraController.minimumZoomDistance = 100

  viewer.scene.screenSpaceCameraController.maximumZoomDistance = 2000

  viewer.cesiumWidget.creditContainer.style.display = 'none'



  viewer.camera.flyTo({

    destination: Cesium.Cartesian3.fromDegrees(103.9885, 30.5819, 600),

    duration: 1.5

  })



  buildings.value.forEach(item => {

    const entity = viewer.entities.add({

      name: item.name,

      position: Cesium.Cartesian3.fromDegrees(item.longitude, item.latitude),

      orientation: Cesium.Transforms.headingPitchRollQuaternion(

        Cesium.Cartesian3.fromDegrees(item.longitude, item.latitude),

        new Cesium.HeadingPitchRoll(Cesium.Math.toRadians(90))

      ),

      model: { 

        uri: item.modelUrl || '/asia_building.glb', 

        scale: item.scale || 0.2,

        color: Cesium.Color.WHITE,

        colorBlendMode: Cesium.ColorBlendMode.HIGHLIGHT,

        colorBlendAmount: 0.0

      },

      label: {

        text: item.name,

        font: '16px Microsoft YaHei',

        fillColor: Cesium.Color.WHITE,

        outlineColor: Cesium.Color.BLACK,

        outlineWidth: 2,

        pixelOffset: new Cesium.Cartesian2(0, -40),

        disableDepthTestDistance: Number.POSITIVE_INFINITY,

      },

    })

  })



  const handler = new Cesium.ScreenSpaceEventHandler(viewer.scene.canvas)

  handler.setInputAction((e) => {

    const res = viewer.scene.pick(e.position)

    if (Cesium.defined(res)) {

      const name = res.id.name

      const tar = buildings.value.find(b => b.name === name)

      if (tar) {

        if (selectedEntity && selectedEntity !== res.id) {

          selectedEntity.model.colorBlendAmount = 0.0

          selectedEntity.model.color = Cesium.Color.WHITE

        }

        

        selectedEntity = res.id

        res.id.model.color = Cesium.Color.fromCssColorString('#409eff')

        res.id.model.colorBlendAmount = 0.8

        

        viewer.selectedEntity = res.id

        currentInfo.value = tar

        showInfo.value = true

      }

    } else {

      closeAndDeselect()

    }

  }, Cesium.ScreenSpaceEventType.LEFT_CLICK)

}



const flyToBuilding = () => {
  const tar = buildings.value.find(b => b.name.includes(searchName.value))
  if (tar) {
    viewer.camera.flyTo({
      destination: Cesium.Cartesian3.fromDegrees(tar.longitude, tar.latitude, 300),
      duration: 1.2
    })
  } else {
    ElMessage.warning('未找到')
  }
}



const closeAndDeselect = () => {
  showInfo.value = false
  viewer.selectedEntity = null
  if (selectedEntity) {
    selectedEntity.model.colorBlendAmount = 0.0
    selectedEntity.model.color = Cesium.Color.WHITE
    selectedEntity = null
  }
}

</script>



<style scoped>

.cesium-container { width: 100%; height: 100%; position: relative; overflow: hidden; }

.cesium-view { width: 100%; height: 100%; }

.loading {

  position: absolute;

  top: 50%;

  left: 50%;

  transform: translate(-50%, -50%);

  z-index: 1000;

  background: rgba(0, 0, 0, 0.8);

  color: white;

  padding: 20px 40px;

  border-radius: 8px;

  font-size: 16px;

}

.search-box {

  width: 500px;

  position: absolute;

  top: 60px;

  left: 44%;

  transform: translateX(-50%);

  z-index: 999;

  display: flex;

  gap: 10px;

  background: white;

  padding: 10px;

  border-radius: 8px;

  box-shadow: 0 2px 10px rgba(0,0,0,0.1);

}

.search-box input {

  flex:1;

  padding: 8px 12px;

  border: 1px solid #ddd;

  border-radius: 4px;

  font-size: 14px;

  width: 200px;

}

.search-box input:focus{

  outline: none;

}

.search-box button {

  padding: 8px 16px;

  background: #3b82f6;

  color: white;

  border: none;

  border-radius: 4px;

  cursor: pointer;

  font-size: 14px;

}

.search-box button:hover {

  background: #2563eb;

}

.info-panel {

  position: absolute;

  top: 120px;

  right: 20px;

  z-index: 999;

  background: white;

  padding: 20px;

  border-radius: 8px;

  box-shadow: 0 2px 10px rgba(0,0,0,0.1);

  min-width: 300px;

}

.info-panel h3 {

  margin-top: 0;

  color: #333;

  border-bottom: 2px solid #3b82f6;

  padding-bottom: 10px;

}

.info-panel p {

  margin: 10px 0;

  color: #666;

  line-height: 1.6;

}

.info-panel button {

  margin-top: 15px;

  padding: 8px 16px;

  background: #ef4444;

  color: white;

  border: none;

  border-radius: 4px;

  cursor: pointer;

  font-size: 14px;

}

.info-panel button:hover {
  background: #dc2626;
}

</style>

