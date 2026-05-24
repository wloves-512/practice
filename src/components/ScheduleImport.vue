<template>
  <div class="schedule-import-page">
    <div class="card">
      <h2>课表导入</h2>
      <p class="desc">支持 <strong>Excel 文件</strong>与<strong>教务系统 HTML 源码</strong>两种导入方式。</p>

      <div class="upload-box">
        <label class="upload-label">Excel 文件导入（.xlsx/.xls）</label>
        <input class="file-input" type="file" accept=".xlsx,.xls" @change="handleFileChange" />
        <p class="mapping-tip">
          支持两类 Excel：7 列清单（课程名、教师、地点、星期、开始节、结束节、周次；星期可为 1–7 或「周一」等）与学校网格课表（星期列 + 节次行）。
        </p>
      </div>

      <div class="divider">或</div>

      <label class="upload-label">教务系统 HTML 源码导入</label>
      <p class="desc">把课表查询页面的完整 HTML 源码粘贴到下面，再点击“解析HTML导入”。</p>
      <textarea
        v-model="htmlSource"
        class="input-area html-area"
        placeholder="粘贴教务系统课表页面源码（非 error 页面）"
      />
      <div class="actions">
        <button class="btn secondary" @click="parseHtmlSource">解析HTML导入</button>
      </div>

      <label class="auto-save-checkbox">
        <input v-model="autoSaveAfterParse" type="checkbox" />
        解析后自动保存到数据库（默认开启）
      </label>

      <div v-if="parsedCourses.length > 0" class="preview">
        <h3>预览（{{ parsedCourses.length }} 条）</h3>
        <table>
          <thead>
            <tr>
              <th>课程名</th>
              <th>教师</th>
              <th>地点</th>
              <th>星期</th>
              <th>节次</th>
              <th>周次</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(item, idx) in parsedCourses" :key="idx">
              <td>{{ item.courseName }}</td>
              <td>{{ item.teacher }}</td>
              <td>{{ item.location }}</td>
              <td>{{ weekdayLabel(item.weekDay) }}</td>
              <td>{{ item.startSection }}-{{ item.endSection }}</td>
              <td>{{ item.weeks }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { importSchedule } from '@/api'
import * as XLSX from 'xlsx'
import * as cptable from 'xlsx/dist/cpexcel.full.mjs'

XLSX.set_cptable(cptable)

const htmlSource = ref('')
const parsedCourses = ref([])
const submitting = ref(false)
const autoSaveAfterParse = ref(true)

const weekdayLabel = (day) => `星期${['一', '二', '三', '四', '五', '六', '日'][Number(day) - 1] || ''}`
const weekdays = ['星期一', '星期二', '星期三', '星期四', '星期五', '星期六', '星期日']

const normalizeCellText = (text) => `${text ?? ''}`.replace(/\r/g, '').trim()

/** 星期列：1–7 或 周一 / 星期一 等 */
const parseWeekDayCell = (v) => {
  const s = `${v ?? ''}`.trim()
  const n = Number(s)
  if (!Number.isNaN(n) && n >= 1 && n <= 7) return n
  const map = { 一: 1, 二: 2, 三: 3, 四: 4, 五: 5, 六: 6, 日: 7, 天: 7 }
  const m1 = s.match(/周\s*([一二三四五六日天])/)
  if (m1 && map[m1[1]] != null) return map[m1[1]]
  const m2 = s.match(/星期\s*([一二三四五六日天])/)
  if (m2 && map[m2[1]] != null) return map[m2[1]]
  return NaN
}

const rowFromCells = (cols) => {
  if (!cols || cols.length < 7) return null
  const weekDay = parseWeekDayCell(cols[3])
  const startSection = Number(cols[4])
  const endSection = Number(cols[5])
  if (
    Number.isNaN(weekDay) ||
    Number.isNaN(startSection) ||
    Number.isNaN(endSection) ||
    weekDay < 1 ||
    weekDay > 7 ||
    startSection < 1 ||
    endSection < startSection
  ) {
    return null
  }
  return {
    courseName: cols[0],
    teacher: cols[1] || '待补充',
    location: cols[2] || '待补充',
    weekDay,
    startSection,
    endSection,
    weeks: cols[6] || '待补充'
  }
}

const parseSimpleRows = (rows) => {
  const result = []
  for (let i = 0; i < rows.length; i += 1) {
    const cols = rows[i].map((item) => `${item ?? ''}`.trim())
    const item = rowFromCells(cols)
    if (item) result.push(item)
  }
  return result
}

const getMergedEndRow = (rowIndex, colIndex, merges) => {
  const hit = merges.find((item) => {
    return rowIndex >= item.s.r && rowIndex <= item.e.r && colIndex >= item.s.c && colIndex <= item.e.c
  })
  return hit ? hit.e.r : rowIndex
}

const extractCoursesFromGridCell = (rawText) => {
  const text = normalizeCellText(rawText)
  if (!text) return []

  const coarseSegments = text
    .split(/\n{2,}|(?=[A-Za-z]{2,}\d{2,})/g)
    .map((item) => item.trim())
    .filter(Boolean)
  const segments = coarseSegments.length > 0 ? coarseSegments : [text]

  const result = []
  for (const segment of segments) {
    const lines = segment.split(/\n+/).map((item) => item.trim()).filter(Boolean)
    const lineText = lines.join(' ')
    const matched = lineText.match(/(.*?)老师[：:]?(.*?)周次[：:]?(.*?)教室[：:]?(.*)/)
    const weekMatched = lineText.match(/(\d+\s*-\s*\d+\s*周|\d+\s*周)/)
    const locationMatched = lineText.match(/([A-Za-z]{1,3}\d{2,4}|[A-Za-z]\d{2,4}|[东西南北]?区?[A-Za-z]?\d{2,4})/)

    if (matched && matched[1]) {
      result.push({
        courseName: matched[1]?.trim() || '未识别课程',
        teacher: matched[2]?.trim() || '待补充',
        weeks: matched[3]?.trim() || '待补充',
        location: matched[4]?.trim() || '待补充'
      })
    } else {
      const first = lines[0] || segment
      const second = lines[1] || first
      const courseName = /^[A-Za-z]{2,}\d{2,}/.test(first) && second ? second : first
      const maybeTeacher = lines.find((item) => /老师|教授|讲师/.test(item)) || '待补充'
      result.push({
        courseName: courseName || '未识别课程',
        teacher: maybeTeacher.replace(/.*?(老师|教授|讲师)/, '').trim() || maybeTeacher,
        weeks: weekMatched?.[1]?.trim() || '待补充',
        location: locationMatched?.[1]?.trim() || '待补充'
      })
    }
  }
  return result
}

const pickGridRowRange = (rows) => {
  const candidates = []
  for (let i = 1; i < rows.length; i += 1) {
    const firstCol = normalizeCellText(rows[i]?.[0])
    let contentCount = 0
    for (let c = 1; c <= 7; c += 1) {
      if (normalizeCellText(rows[i]?.[c])) contentCount += 1
    }
    if (firstCol || contentCount > 0) {
      candidates.push({ row: i, contentCount })
    }
  }

  if (candidates.length === 0) return { start: 1, end: rows.length - 1 }

  const blocks = []
  let current = [candidates[0]]
  for (let i = 1; i < candidates.length; i += 1) {
    if (candidates[i].row === candidates[i - 1].row + 1) {
      current.push(candidates[i])
    } else {
      blocks.push(current)
      current = [candidates[i]]
    }
  }
  blocks.push(current)

  let best = blocks[0]
  let bestScore = -1
  blocks.forEach((block) => {
    const length = block.length
    const score = block.reduce((sum, item) => sum + item.contentCount, 0)
    const prefer = length >= 6 && length <= 20 ? score + 20 : score
    if (prefer > bestScore) {
      best = block
      bestScore = prefer
    }
  })

  return { start: best[0].row, end: best[best.length - 1].row }
}

const parseHtmlTableToRows = (htmlText) => {
  const parser = new DOMParser()
  const doc = parser.parseFromString(htmlText, 'text/html')
  const tables = Array.from(doc.querySelectorAll('table'))
  if (tables.length === 0) return null

  const table = tables.find((tb) => {
    const txt = normalizeCellText(tb.textContent || '')
    const hasWeekLabel = /星期一|星期二|星期三|星期四|星期五|星期六|星期日|周一|周二|周三|周四|周五|周六|周日/.test(txt)
    const rowCount = tb.querySelectorAll('tr').length
    return hasWeekLabel && rowCount >= 8
  })

  if (!table) return null

  const rowElems = Array.from(table.querySelectorAll('tr'))
  const grid = []
  const merges = []
  const occupied = new Set()
  let maxCol = 0

  const markOccupied = (r, c) => occupied.add(`${r}-${c}`)
  const isOccupied = (r, c) => occupied.has(`${r}-${c}`)

  rowElems.forEach((tr, r) => {
    if (!grid[r]) grid[r] = []
    let c = 0
    const cells = Array.from(tr.querySelectorAll('th,td'))
    cells.forEach((cell) => {
      while (isOccupied(r, c)) c += 1

      const rowspan = Number(cell.getAttribute('rowspan') || 1)
      const colspan = Number(cell.getAttribute('colspan') || 1)
      const text = normalizeCellText(cell.textContent || '')
      grid[r][c] = text

      if (rowspan > 1 || colspan > 1) {
        merges.push({
          s: { r, c },
          e: { r: r + rowspan - 1, c: c + colspan - 1 }
        })
      }

      for (let rr = 0; rr < rowspan; rr += 1) {
        for (let cc = 0; cc < colspan; cc += 1) {
          const trr = r + rr
          const tcc = c + cc
          if (!grid[trr]) grid[trr] = []
          if (!(rr === 0 && cc === 0)) {
            grid[trr][tcc] = ''
          }
          markOccupied(trr, tcc)
        }
      }
      c += colspan
      maxCol = Math.max(maxCol, c)
    })
  })

  const rows = grid.map((row) => {
    const arr = new Array(maxCol).fill('')
    row.forEach((val, idx) => {
      arr[idx] = val ?? ''
    })
    return arr
  }).filter((row) => row.some((cell) => normalizeCellText(cell)))

  return { rows, merges }
}

const parseGridRows = (rows, merges = []) => {
  const result = []
  const range = pickGridRowRange(rows)
  for (let r = range.start; r <= range.end; r += 1) {
    const relativeSection = r - range.start + 1
    for (let c = 1; c <= 7; c += 1) {
      const cellValue = normalizeCellText(rows[r]?.[c])
      if (!cellValue) continue

      const courses = extractCoursesFromGridCell(cellValue)
      const mergedEnd = getMergedEndRow(r, c, merges)
      const endSection = relativeSection + Math.max(0, mergedEnd - r)
      const startSection = relativeSection

      courses.forEach((course) => {
        result.push({
          courseName: course.courseName,
          teacher: course.teacher,
          location: course.location,
          weekDay: c,
          startSection,
          endSection,
          weeks: course.weeks
        })
      })
    }
  }
  return result
}

const detectGridFormat = (rows) => {
  if (!Array.isArray(rows) || rows.length < 3) return false

  const header = rows[0] || []
  const firstCell = `${header[0] ?? ''}`
  const dayMatchCount = weekdays.filter((day) => header.some((item) => `${item ?? ''}`.includes(day))).length
  if (/节|时间|大节/.test(firstCell) || dayMatchCount >= 3) return true

  // 兼容 .xls 中文编码异常：按结构判断是否“节次 x 周一至周日”网格
  // 典型特征：首行至少 8 列；后续多行在第0列有节次标签，且第1-7列存在课程文本
  const wideHeader = header.length >= 8
  if (!wideHeader) return false

  let labelLikeRows = 0
  let courseCellCount = 0
  const inspectRows = rows.slice(1, Math.min(rows.length, 25))
  inspectRows.forEach((row) => {
    const firstCol = normalizeCellText(row?.[0])
    if (firstCol) labelLikeRows += 1
    for (let c = 1; c <= 7; c += 1) {
      const val = normalizeCellText(row?.[c])
      if (val) courseCellCount += 1
    }
  })

  return labelLikeRows >= 4 && courseCellCount >= 3
}

const saveCoursesToDb = async (courses) => {
  const userInfo = JSON.parse(sessionStorage.getItem('userInfo') || '{}')
  if (!userInfo.username) {
    ElMessage.error('用户信息无效，请重新登录')
    return false
  }

  submitting.value = true
  try {
    const res = await importSchedule({
      username: userInfo.username,
      courses
    })
    if (res.code === 1) {
      return true
    } else {
      ElMessage.error(res.msg || '导入失败')
      return false
    }
  } catch (error) {
    console.error('导入课表失败:', error)
    ElMessage.error('导入失败，请稍后再试')
    return false
  } finally {
    submitting.value = false
  }
}

const finishParsedCourses = async (result, formatLabel, sheetName = '') => {
  parsedCourses.value = result
  const sheetInfo = sheetName ? `（${sheetName}）` : ''
  ElMessage.success(`解析成功${sheetInfo}，共 ${result.length} 条课程（${formatLabel}）`)

  if (autoSaveAfterParse.value) {
    const ok = await saveCoursesToDb(result)
    if (ok) {
      ElMessage.success('已自动保存到数据库')
    }
  }
}

const handleFileChange = (event) => {
  const file = event.target.files?.[0]
  if (!file) return

  const reader = new FileReader()
  reader.onload = (e) => {
    try {
      const data = e.target?.result
      const workbook = XLSX.read(data, { type: 'array', codepage: 936 })
      const sheetCandidates = workbook.SheetNames.map((sheetName) => {
        const sheet = workbook.Sheets[sheetName]
        const rows = XLSX.utils.sheet_to_json(sheet, { header: 1, raw: false, defval: '' })
          .map((row) => (Array.isArray(row) ? row : []))
          .filter((row) => row.some((cell) => `${cell ?? ''}`.trim() !== ''))
        return {
          sheetName,
          rows,
          merges: sheet['!merges'] || []
        }
      }).filter((item) => item.rows.length > 0)

      if (sheetCandidates.length === 0) {
        ElMessage.warning('Excel 中没有可识别内容')
        return
      }

      let bestResult = []
      let bestSheetName = sheetCandidates[0].sheetName
      let bestType = ''

      for (const candidate of sheetCandidates) {
        const isGrid = detectGridFormat(candidate.rows)
        const rows = isGrid
          ? parseGridRows(candidate.rows, candidate.merges)
          : parseSimpleRows(candidate.rows)
        if (rows.length > bestResult.length) {
          bestResult = rows
          bestSheetName = candidate.sheetName
          bestType = isGrid ? '网格课表格式' : '7列表格式'
        }
      }

      if (bestResult.length === 0) {
        ElMessage.error('未识别到可导入课程，请确认文件格式')
        parsedCourses.value = []
        return
      }

      finishParsedCourses(bestResult, bestType, bestSheetName)
    } catch (error) {
      console.error('解析 Excel 失败:', error)
      ElMessage.error('解析 Excel 失败，请检查文件格式')
    }
  }
  reader.readAsArrayBuffer(file)
  event.target.value = ''
}

const parseHtmlSource = async () => {
  const source = htmlSource.value.trim()
  if (!source) {
    ElMessage.warning('请先粘贴教务页面 HTML 源码')
    return
  }

  if (/error\.courseTable\.unknown/i.test(source)) {
    ElMessage.error('你粘贴的是教务错误页，请打开“正常课表页”后再复制源码')
    return
  }

  const parsed = parseHtmlTableToRows(source)
  if (!parsed) {
    ElMessage.error('HTML 中未找到可识别课表表格')
    return
  }

  const { rows, merges } = parsed
  const isGrid = detectGridFormat(rows)
  if (!isGrid) {
    ElMessage.error('识别到表格，但不是课表网格结构')
    return
  }

  const result = parseGridRows(rows, merges)
  if (result.length === 0) {
    ElMessage.error('未从 HTML 课表中解析到课程')
    return
  }

  await finishParsedCourses(result, '教务HTML课表格式')
}
</script>

<style scoped>
.schedule-import-page {
  min-height: 100vh;
  background: #f5f7fa;
  padding: 24px;
}

.card {
  max-width: 1000px;
  margin: 0 auto;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
  padding: 24px;
}

.upload-box {
  background: #f8fafc;
  border: 1px dashed #cbd5e1;
  border-radius: 8px;
  padding: 14px;
  margin-bottom: 12px;
}

.upload-label {
  display: block;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}

.file-input {
  margin-bottom: 8px;
}

.mapping-tip {
  margin: 0;
  color: #909399;
  font-size: 13px;
}

.divider {
  text-align: center;
  color: #909399;
  margin: 12px 0;
}

.desc {
  color: #666;
  margin-bottom: 12px;
}

.input-area {
  width: 100%;
  min-height: 180px;
  border: 1px solid #dcdfe6;
  border-radius: 8px;
  padding: 12px;
  box-sizing: border-box;
  resize: vertical;
}

.html-area {
  min-height: 140px;
}

.input-area:focus {
  outline: none;
  border-color: #409eff;
}

.actions {
  display: flex;
  gap: 12px;
  margin-top: 16px;
}

.auto-save-checkbox {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: #606266;
  margin-top: 10px;
  user-select: none;
}

.btn {
  border: none;
  border-radius: 6px;
  padding: 10px 18px;
  cursor: pointer;
  color: #fff;
}

.btn.primary {
  background: #409eff;
}

.btn.secondary {
  background: #67c23a;
}

.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.preview {
  margin-top: 20px;
}

table {
  width: 100%;
  border-collapse: collapse;
}

th,
td {
  border: 1px solid #ebeef5;
  padding: 10px;
  text-align: left;
}

th {
  background: #f5f7fa;
}
</style>
