<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import * as XLSX from 'xlsx'
import DataTable from '@/components/common/DataTable.vue'
import { runExistingTimetableOptimization, processScheduleData, uploadSupplyDemandData } from '@/api/optimization'
import { listDataFiles, type FileItem } from '@/api/files'

const loading = ref(false)
const processing = ref(false)
const resultData = ref<any>(null)
const downloadUrl = ref<string>('')

// Data Source Selection
const scheduleSource = ref<'system' | 'upload'>('system')
const supplyDemandSource = ref<'system' | 'upload'>('system')
const vehicleSource = ref<'system' | 'upload'>('system')

// System Files
const systemFiles = ref<FileItem[]>([])
const selectedSchedulePath = ref('')
const selectedSupplyDemandPath = ref('')
const selectedVehiclePath = ref('')

// Upload Files
const scheduleFile = ref<File | null>(null)
const supplyDemandFile = ref<File | null>(null)
const vehicleFile = ref<File | null>(null)

// Processor Input
const rawOperationFile = ref<File | null>(null)
const rawSupplyDemandFile = ref<File | null>(null)
const importingSD = ref(false)

// =================== Validation State ===================
// Schedule file (processed)
const scheduleErrors = ref<string[]>([])
const scheduleValid = ref<boolean | null>(null)
const schedulePreview = ref<any[]>([])
const scheduleRowCount = ref(0)

// Supply-demand file
const sdErrors = ref<string[]>([])
const sdValid = ref<boolean | null>(null)
const sdPreview = ref<any[]>([])
const sdRowCount = ref(0)

// Vehicle ledger (optional)
const vehicleErrors = ref<string[]>([])
const vehicleValid = ref<boolean | null>(null)
const vehiclePreview = ref<any[]>([])

// Raw operation file (preprocessing tool)
const rawOpErrors = ref<string[]>([])
const rawOpValid = ref<boolean | null>(null)

// Raw SD import file (preprocessing tool)
const rawSdErrors = ref<string[]>([])
const rawSdValid = ref<boolean | null>(null)

// canRun: required upload files must both pass
const canRun = computed(() => {
  const scheduleOk = scheduleSource.value === 'system' ? !!selectedSchedulePath.value : scheduleValid.value === true
  const sdOk = supplyDemandSource.value === 'system' ? !!selectedSupplyDemandPath.value : sdValid.value === true
  return scheduleOk && sdOk
})

// =================== Excel Parsing ===================
function readExcelFirstSheet(file: File): Promise<{ headers: string[], rows: Record<string, any>[] }> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = (e) => {
      try {
        const data = e.target?.result
        const wb = XLSX.read(data, { type: 'binary', cellDates: true })
        const sheetName = wb.SheetNames[0]
        const ws = wb.Sheets[sheetName]
        const jsonRows: any[] = XLSX.utils.sheet_to_json(ws, { header: 1, defval: '' })
        if (!jsonRows || jsonRows.length === 0) {
          resolve({ headers: [], rows: [] })
          return
        }
        const headers = (jsonRows[0] as any[]).map(h => String(h ?? '').trim())
        const rows: Record<string, any>[] = []
        for (let i = 1; i < jsonRows.length; i++) {
          const rowArr = jsonRows[i] as any[]
          // Skip entirely empty rows
          if (rowArr.every(v => v === '' || v === null || v === undefined)) continue
          const row: Record<string, any> = {}
          headers.forEach((h, idx) => { row[h] = rowArr[idx] ?? '' })
          rows.push(row)
        }
        resolve({ headers, rows })
      } catch (err) {
        reject(err)
      }
    }
    reader.onerror = reject
    reader.readAsBinaryString(file)
  })
}

function isExcelFile(file: File): boolean {
  const name = file.name.toLowerCase()
  return name.endsWith('.xlsx') || name.endsWith('.xls')
}

function cellToString(val: any): string {
  if (val === null || val === undefined) return ''
  if (val instanceof Date) return val.toISOString().split('T')[0]
  return String(val).trim()
}

// =================== Validation Functions ===================

async function validateScheduleFile(file: File): Promise<void> {
  scheduleErrors.value = []
  schedulePreview.value = []
  scheduleValid.value = null
  scheduleRowCount.value = 0

  if (!isExcelFile(file)) {
    scheduleErrors.value = ['文件格式不正确，请上传 .xlsx 或 .xls 文件']
    scheduleValid.value = false
    return
  }

  const required = ['线路', '方向', '日期', '开始时刻', '运行时间']
  let headers: string[], rows: Record<string, any>[]

  try {
    ;({ headers, rows } = await readExcelFirstSheet(file))
  } catch {
    scheduleErrors.value = ['文件读取失败，请确认文件未损坏']
    scheduleValid.value = false
    return
  }

  const errors: string[] = []

  // R1: required columns
  for (const col of required) {
    if (!headers.includes(col)) {
      errors.push(`缺少必要列：\`${col}\`，请检查文件标题行`)
    }
  }
  if (errors.length > 0) {
    scheduleErrors.value = errors
    scheduleValid.value = false
    return
  }

  // R2: at least 1 row
  if (rows.length === 0) {
    scheduleErrors.value = ['文件内容为空，没有数据行']
    scheduleValid.value = false
    return
  }

  // R3/R4: row-level
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i]
    const rowNum = i + 2
    for (const col of required) {
      const v = cellToString(row[col])
      if (v === '') {
        errors.push(`第 ${rowNum} 行：\`${col}\` 列不能为空`)
        if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
      }
    }
    if (errors.length > 10) break

    const runVal = parseFloat(cellToString(row['运行时间']))
    if (!isNaN(parseFloat(cellToString(row['运行时间']))) && runVal <= 0) {
      errors.push(`第 ${rowNum} 行：\`运行时间\` 的值 "${cellToString(row['运行时间'])}" 必须为大于 0 的数字`)
      if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
    } else if (isNaN(parseFloat(cellToString(row['运行时间']))) && cellToString(row['运行时间']) !== '') {
      errors.push(`第 ${rowNum} 行：\`运行时间\` 的值 "${cellToString(row['运行时间'])}" 不是有效数字`)
      if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
    }
  }

  if (errors.length > 0) {
    scheduleErrors.value = errors
    scheduleValid.value = false
    return
  }

  // Success
  scheduleRowCount.value = rows.length
  schedulePreview.value = rows.slice(0, 10).map((row, idx) => ({
    _row: idx + 2,
    线路: cellToString(row['线路']),
    方向: cellToString(row['方向']),
    日期: cellToString(row['日期']),
    开始时刻: cellToString(row['开始时刻']),
    运行时间: cellToString(row['运行时间']),
  }))
  scheduleValid.value = true
}

async function validateSupplyDemandFile(file: File): Promise<void> {
  sdErrors.value = []
  sdPreview.value = []
  sdValid.value = null
  sdRowCount.value = 0

  if (!isExcelFile(file)) {
    sdErrors.value = ['文件格式不正确，请上传 .xlsx 或 .xls 文件']
    sdValid.value = false
    return
  }

  const required = ['线路', '方向', '日期类型', '开始', '结束', 'D_sum']
  let headers: string[], rows: Record<string, any>[]

  try {
    ;({ headers, rows } = await readExcelFirstSheet(file))
  } catch {
    sdErrors.value = ['文件读取失败，请确认文件未损坏']
    sdValid.value = false
    return
  }

  const errors: string[] = []

  // R1: required columns
  for (const col of required) {
    if (!headers.includes(col)) {
      errors.push(`缺少必要列：\`${col}\`，请检查文件标题行`)
    }
  }
  if (errors.length > 0) {
    sdErrors.value = errors
    sdValid.value = false
    return
  }

  // R2: at least 1 row
  if (rows.length === 0) {
    sdErrors.value = ['文件内容为空，没有数据行']
    sdValid.value = false
    return
  }

  // R3/R4: row-level
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i]
    const rowNum = i + 2
    for (const col of required) {
      const v = cellToString(row[col])
      if (v === '') {
        errors.push(`第 ${rowNum} 行：\`${col}\` 列不能为空`)
        if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
      }
    }
    if (errors.length > 10) break

    const dSumStr = cellToString(row['D_sum'])
    if (dSumStr !== '') {
      const dVal = parseFloat(dSumStr)
      if (isNaN(dVal) || dVal < 0) {
        errors.push(`第 ${rowNum} 行：\`D_sum\` 的值 "${dSumStr}" 不是有效的非负数`)
        if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
      }
    }
  }

  if (errors.length > 0) {
    sdErrors.value = errors
    sdValid.value = false
    return
  }

  sdRowCount.value = rows.length
  sdPreview.value = rows.slice(0, 10).map((row, idx) => ({
    _row: idx + 2,
    线路: cellToString(row['线路']),
    方向: cellToString(row['方向']),
    日期类型: cellToString(row['日期类型']),
    开始: cellToString(row['开始']),
    结束: cellToString(row['结束']),
    D_sum: cellToString(row['D_sum']),
  }))
  sdValid.value = true
}

async function validateVehicleFile(file: File): Promise<void> {
  vehicleErrors.value = []
  vehiclePreview.value = []
  vehicleValid.value = null

  if (!isExcelFile(file)) {
    vehicleErrors.value = ['文件格式不正确，请上传 .xlsx 或 .xls 文件']
    vehicleValid.value = false
    return
  }

  let headers: string[], rows: Record<string, any>[]
  try {
    ;({ headers, rows } = await readExcelFirstSheet(file))
  } catch {
    vehicleErrors.value = ['文件读取失败，请确认文件未损坏']
    vehicleValid.value = false
    return
  }

  const errors: string[] = []

  const hasLineCol = headers.includes('所属线路') || headers.includes('线路')
  const hasCapacity = headers.includes('核定载人数')

  if (!hasLineCol) {
    errors.push('缺少线路列，需包含 `所属线路` 或 `线路` 列')
  }
  if (!hasCapacity) {
    errors.push('缺少 `核定载人数` 列，将无法正确匹配线路容量')
  }

  if (errors.length > 0) {
    vehicleErrors.value = errors
    vehicleValid.value = false
    return
  }

  const lineCol = headers.includes('所属线路') ? '所属线路' : '线路'
  vehiclePreview.value = rows.slice(0, 5).map((row, idx) => ({
    _row: idx + 2,
    线路: cellToString(row[lineCol]),
    核定载人数: cellToString(row['核定载人数']),
  }))
  vehicleValid.value = true
}

async function validateRawOpFile(file: File): Promise<void> {
  rawOpErrors.value = []
  rawOpValid.value = null

  if (!isExcelFile(file)) {
    rawOpErrors.value = ['文件格式不正确，请上传 .xlsx 或 .xls 文件']
    rawOpValid.value = false
    return
  }

  let allRows: any[][]
  try {
    const data = await file.arrayBuffer()
    const wb = XLSX.read(data, { type: 'array' })
    const ws = wb.Sheets[wb.SheetNames[0]]
    allRows = XLSX.utils.sheet_to_json(ws, { header: 1, defval: '' }) as any[][]
  } catch {
    rawOpErrors.value = ['文件读取失败，请确认文件未损坏']
    rawOpValid.value = false
    return
  }

  // Find header row containing '线路' and ('趟次' or '车牌号')
  let found = false
  for (let i = 0; i < Math.min(20, allRows.length); i++) {
    const rowVals = allRows[i].map(v => String(v ?? '').trim())
    if (rowVals.includes('线路') && (rowVals.includes('趟次') || rowVals.includes('车牌号'))) {
      found = true
      break
    }
  }

  if (!found) {
    rawOpErrors.value = ['在文件前 20 行中未找到有效的标题行（需包含"线路"及"趟次"或"车牌号"列）']
    rawOpValid.value = false
    return
  }

  rawOpValid.value = true
}

async function validateRawSdFile(file: File): Promise<void> {
  rawSdErrors.value = []
  rawSdValid.value = null

  if (!isExcelFile(file)) {
    rawSdErrors.value = ['文件格式不正确，请上传 .xlsx 或 .xls 文件']
    rawSdValid.value = false
    return
  }

  if (file.size === 0) {
    rawSdErrors.value = ['文件大小为 0，请检查文件']
    rawSdValid.value = false
    return
  }

  rawSdValid.value = true
}

// =================== Column Definitions ===================
const columns = [
  { prop: '线路', label: '线路', width: 80 },
  { prop: '方向', label: '方向', width: 80 },
  { prop: '日期类型', label: '日期类型', width: 90 },
  { prop: 'bin_min', label: 'Bin', width: 70 },
  { prop: '类型', label: '类型', width: 70 },
  { prop: '开始_调整', label: '时段开始', width: 90 },
  { prop: '结束_调整', label: '时段结束', width: 90 },
  { prop: '时间区间', label: '时间区间', width: 100 },
  { prop: '时长min', label: '时长', width: 70 },
  { prop: '原供需比', label: '原供需比', width: 90 },
  { prop: '目标供需比', label: '目标供需比', width: 90 },
  { prop: '优化后供需比', label: '优化供需比', width: 90 },
  { prop: '供需比偏差', label: '偏差', width: 80 },
  { prop: '原有班次数', label: '原班次', width: 80 },
  { prop: '优化后班次数', label: '新班次', width: 80 },
  { prop: '调整班次数', label: '调整', width: 70 },
  { prop: 'S_sum_原', label: '原供给', width: 90 },
  { prop: '优化后供给(人次)', label: '新供给', width: 90 },
  { prop: 'D_sum', label: '总需求', width: 90 },
  { prop: '车载容量', label: '容量', width: 70 },
  { prop: '阈值', label: '阈值', width: 70 },
  { prop: '桥接系数', label: '桥接', width: 70 }
]

const schedulePreviewColumns = [
  { prop: '_row', label: '行号', width: 55 },
  { prop: '线路', label: '线路', width: 80 },
  { prop: '方向', label: '方向', width: 70 },
  { prop: '日期', label: '日期', width: 100 },
  { prop: '开始时刻', label: '开始时刻', width: 90 },
  { prop: '运行时间', label: '运行时间', width: 80 },
]

const sdPreviewColumns = [
  { prop: '_row', label: '行号', width: 55 },
  { prop: '线路', label: '线路', width: 80 },
  { prop: '方向', label: '方向', width: 70 },
  { prop: '日期类型', label: '日期类型', width: 80 },
  { prop: '开始', label: '开始', width: 80 },
  { prop: '结束', label: '结束', width: 80 },
  { prop: 'D_sum', label: 'D_sum', width: 80 },
]

const vehiclePreviewColumns = [
  { prop: '_row', label: '行号', width: 55 },
  { prop: '线路', label: '线路', width: 100 },
  { prop: '核定载人数', label: '核定载人数', width: 100 },
]

// =================== System files ===================
const scheduleFiles = computed(() => {
  return systemFiles.value.filter(f =>
    f.name.includes('processed') ||
    f.name.includes('schedule') ||
    f.path.includes('processed_schedules')
  )
})

const supplyDemandFiles = computed(() => {
  return systemFiles.value.filter(f =>
    f.name.includes('供需') ||
    f.name.includes('demand')
  )
})

const vehicleFiles = computed(() => {
  return systemFiles.value.filter(f =>
    (f.name.includes('台账') ||
    f.name.includes('vehicle') ||
    f.name.includes('ledger')) &&
    !f.name.includes('线路台账')
  )
})

onMounted(() => {
  loadSystemFiles()
})

const loadSystemFiles = async () => {
  try {
    const files = await listDataFiles()
    systemFiles.value = files
    const defaultSD = files.find(f => f.name.includes('供需匹配评估'))
    if (defaultSD) selectedSupplyDemandPath.value = defaultSD.path

    const defaultSched = files.find(f => f.name.includes('处理后') || f.name.includes('schedule'))
    if (defaultSched) selectedSchedulePath.value = defaultSched.path

    const defaultVehicle = files.find(f => f.name.includes('车辆台账'))
    if (defaultVehicle) selectedVehiclePath.value = defaultVehicle.path

  } catch (e) {
    console.error('Failed to list files', e)
  }
}

const handleFileChange = async (event: Event, type: 'schedule' | 'sd' | 'vehicle' | 'raw' | 'raw-sd') => {
  const target = event.target as HTMLInputElement
  if (!target.files || target.files.length === 0) return
  const file = target.files[0]

  if (type === 'schedule') {
    scheduleFile.value = file
    await validateScheduleFile(file)
  } else if (type === 'sd') {
    supplyDemandFile.value = file
    await validateSupplyDemandFile(file)
  } else if (type === 'vehicle') {
    vehicleFile.value = file
    await validateVehicleFile(file)
  } else if (type === 'raw') {
    rawOperationFile.value = file
    await validateRawOpFile(file)
  } else if (type === 'raw-sd') {
    rawSupplyDemandFile.value = file
    await validateRawSdFile(file)
  }
}

const runUploadSupplyDemand = async () => {
  if (!rawSupplyDemandFile.value) return alert('请先选择供需数据文件')

  importingSD.value = true
  try {
    const formData = new FormData()
    formData.append('file', rawSupplyDemandFile.value)
    const res: any = await uploadSupplyDemandData(formData)

    if (res.status === 'success') {
      alert('导入完成，已加入供需数据列表。')
      await loadSystemFiles()
      selectedSupplyDemandPath.value = res.path
      supplyDemandSource.value = 'system'
    }
  } catch (e) {
    console.error(e)
    alert('导入失败')
  } finally {
    importingSD.value = false
  }
}

const runProcessing = async () => {
  if (!rawOperationFile.value) return alert('请先上传单车运营明细文件')

  processing.value = true
  try {
    const formData = new FormData()
    formData.append('file', rawOperationFile.value)
    const res: any = await processScheduleData(formData)

    if (res.status === 'success') {
      alert('处理完成，已加入班次数据列表。')
      await loadSystemFiles()
      selectedSchedulePath.value = res.path
      scheduleSource.value = 'system'
    }
  } catch (e) {
    console.error(e)
    alert('处理失败')
  } finally {
    processing.value = false
  }
}

const runOptimization = async () => {
  if (!canRun.value) return

  if (scheduleSource.value === 'upload' && !scheduleFile.value) {
    return alert('请上传班次数据')
  }
  if (scheduleSource.value === 'system' && !selectedSchedulePath.value) {
    return alert('请选择系统中的班次数据')
  }
  if (supplyDemandSource.value === 'upload' && !supplyDemandFile.value) {
    return alert('请上传供需数据')
  }
  if (supplyDemandSource.value === 'system' && !selectedSupplyDemandPath.value) {
    return alert('请选择系统中的供需数据')
  }

  loading.value = true
  try {
    const formData = new FormData()

    if (scheduleSource.value === 'upload' && scheduleFile.value) {
      formData.append('schedule_file', scheduleFile.value)
    } else {
      formData.append('schedule_path', selectedSchedulePath.value)
    }

    if (supplyDemandSource.value === 'upload' && supplyDemandFile.value) {
      formData.append('supply_demand_file', supplyDemandFile.value)
    } else {
      formData.append('supply_demand_path', selectedSupplyDemandPath.value)
    }

    if (vehicleSource.value === 'upload' && vehicleFile.value) {
      formData.append('vehicle_file', vehicleFile.value)
    } else if (vehicleSource.value === 'system' && selectedVehiclePath.value) {
      formData.append('vehicle_path', selectedVehiclePath.value)
    }

    const res: any = await runExistingTimetableOptimization(formData)
    resultData.value = res.details || res.stats
    downloadUrl.value = res.download_url

    if (res.message) {
      alert(res.message)
    } else if (!resultData.value || resultData.value.length === 0) {
      alert('未生成优化结果，请检查数据。')
    }
  } catch (error) {
    console.error(error)
    alert('优化失败，请检查文件格式或重试')
  } finally {
    loading.value = false
  }
}

const downloadResult = () => {
  if (downloadUrl.value) {
    window.open(downloadUrl.value, '_blank')
  }
}
</script>

<template>
  <div class="existing-timetable-optimization page-container">
    <div class="header-section">
      <h2>现有时刻表优化</h2>
      <p class="subtitle">上传排班数据与供需分析数据，自动调整班次比例以匹配需求。</p>
    </div>

    <!-- Data Tools Section -->
    <div class="tool-panel common-card">
      <h3>🛠️ 数据预处理工具</h3>
      <div class="tool-content">
        <!-- Tool 1: Schedule Conversion -->
        <div class="tool-item">
          <label>
            1. 单车运营明细转换
            <span class="status-badge" :class="{ valid: rawOpValid === true, invalid: rawOpValid === false }" v-if="rawOpValid !== null">
              {{ rawOpValid ? '✅ 格式正常' : '❌ 格式错误' }}
            </span>
          </label>
          <p class="desc">将原始的单车运营明细(Excel)转换为标准班次数据。</p>
          <div class="action-row">
            <div class="file-input-wrapper" style="flex: 1;" :class="{ 'is-valid': rawOpValid === true, 'is-invalid': rawOpValid === false }">
              <input type="file" @change="(e) => handleFileChange(e, 'raw')" accept=".xlsx, .xls" />
              <span class="file-name" v-if="rawOperationFile">{{ rawOperationFile.name }}</span>
              <span class="placeholder" v-else>点击选择文件...</span>
            </div>
            <button class="primary-btn" @click="runProcessing" :disabled="processing || !rawOperationFile || rawOpValid === false">
              {{ processing ? '处理中...' : '开始转换' }}
            </button>
          </div>
          <div class="error-list" v-if="rawOpErrors.length > 0">
            <ul>
              <li v-for="(err, i) in rawOpErrors" :key="i">{{ err }}</li>
            </ul>
          </div>
        </div>

        <!-- Tool 2: Supply Demand Import -->
        <div class="tool-item">
          <label>
            2. 供需数据导入
            <span class="status-badge" :class="{ valid: rawSdValid === true, invalid: rawSdValid === false }" v-if="rawSdValid !== null">
              {{ rawSdValid ? '✅ 格式正常' : '❌ 格式错误' }}
            </span>
          </label>
          <p class="desc">将已生成的供需分析表格导入系统，以便后续优化使用。</p>
          <div class="action-row">
            <div class="file-input-wrapper" style="flex: 1;" :class="{ 'is-valid': rawSdValid === true, 'is-invalid': rawSdValid === false }">
              <input type="file" @change="(e) => handleFileChange(e, 'raw-sd')" accept=".xlsx, .xls" />
              <span class="file-name" v-if="rawSupplyDemandFile">{{ rawSupplyDemandFile.name }}</span>
              <span class="placeholder" v-else>点击选择文件...</span>
            </div>
            <button class="primary-btn" @click="runUploadSupplyDemand" :disabled="importingSD || !rawSupplyDemandFile || rawSdValid === false">
              {{ importingSD ? '导入中...' : '确认导入' }}
            </button>
          </div>
          <div class="error-list" v-if="rawSdErrors.length > 0">
            <ul>
              <li v-for="(err, i) in rawSdErrors" :key="i">{{ err }}</li>
            </ul>
          </div>
        </div>
      </div>
    </div>

    <!-- Optimization Inputs -->
    <div class="control-panel common-card">
      <h3>🚀 优化参数配置</h3>

      <div class="upload-group">
        <!-- Input 1: Schedule -->
        <div class="upload-item">
          <label>
            1. 班次数据
            <span class="status-badge" :class="{ valid: scheduleValid === true, invalid: scheduleValid === false }"
              v-if="scheduleSource === 'upload' && scheduleValid !== null">
              {{ scheduleValid ? '✅ 校验通过' : '❌ 校验失败' }}
            </span>
          </label>
          <div class="source-toggle">
            <label><input type="radio" v-model="scheduleSource" value="system"> 系统文件</label>
            <label><input type="radio" v-model="scheduleSource" value="upload"> 上传新文件</label>
          </div>

          <div v-if="scheduleSource === 'system'" class="select-wrapper">
            <select v-model="selectedSchedulePath">
              <option value="" disabled>请选择文件...</option>
              <option v-for="f in scheduleFiles" :key="f.path" :value="f.path">{{ f.name }}</option>
            </select>
          </div>
          <div v-else>
            <div class="file-input-wrapper" :class="{ 'is-valid': scheduleValid === true, 'is-invalid': scheduleValid === false }">
              <input type="file" @change="(e) => handleFileChange(e, 'schedule')" accept=".xlsx, .xls" />
              <span class="file-name" v-if="scheduleFile">{{ scheduleFile.name }}</span>
              <span class="placeholder" v-else>点击选择文件...</span>
            </div>
            <!-- Errors -->
            <div class="error-list" v-if="scheduleErrors.length > 0">
              <ul>
                <li v-for="(err, i) in scheduleErrors" :key="i">{{ err }}</li>
              </ul>
            </div>
            <!-- Preview -->
            <div class="preview-section" v-if="scheduleValid === true && schedulePreview.length > 0">
              <div class="preview-header">
                <span class="preview-title">数据预览（前 {{ schedulePreview.length }} 行，共 {{ scheduleRowCount }} 行）</span>
              </div>
              <div class="preview-table-wrapper">
                <table class="preview-table">
                  <thead>
                    <tr>
                      <th v-for="col in schedulePreviewColumns" :key="col.prop" :style="{ width: col.width + 'px' }">{{ col.label }}</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="row in schedulePreview" :key="row._row">
                      <td v-for="col in schedulePreviewColumns" :key="col.prop">{{ row[col.prop] }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>

        <!-- Input 2: Supply Demand -->
        <div class="upload-item">
          <label>
            2. 供需数据
            <span class="status-badge" :class="{ valid: sdValid === true, invalid: sdValid === false }"
              v-if="supplyDemandSource === 'upload' && sdValid !== null">
              {{ sdValid ? '✅ 校验通过' : '❌ 校验失败' }}
            </span>
          </label>
          <div class="source-toggle">
            <label><input type="radio" v-model="supplyDemandSource" value="system"> 系统文件</label>
            <label><input type="radio" v-model="supplyDemandSource" value="upload"> 上传新文件</label>
          </div>

          <div v-if="supplyDemandSource === 'system'" class="select-wrapper">
            <select v-model="selectedSupplyDemandPath">
              <option value="" disabled>请选择文件...</option>
              <option v-for="f in supplyDemandFiles" :key="f.path" :value="f.path">{{ f.name }}</option>
            </select>
          </div>
          <div v-else>
            <div class="file-input-wrapper" :class="{ 'is-valid': sdValid === true, 'is-invalid': sdValid === false }">
              <input type="file" @change="(e) => handleFileChange(e, 'sd')" accept=".xlsx, .xls" />
              <span class="file-name" v-if="supplyDemandFile">{{ supplyDemandFile.name }}</span>
              <span class="placeholder" v-else>点击选择文件...</span>
            </div>
            <!-- Errors -->
            <div class="error-list" v-if="sdErrors.length > 0">
              <ul>
                <li v-for="(err, i) in sdErrors" :key="i">{{ err }}</li>
              </ul>
            </div>
            <!-- Preview -->
            <div class="preview-section" v-if="sdValid === true && sdPreview.length > 0">
              <div class="preview-header">
                <span class="preview-title">数据预览（前 {{ sdPreview.length }} 行，共 {{ sdRowCount }} 行）</span>
              </div>
              <div class="preview-table-wrapper">
                <table class="preview-table">
                  <thead>
                    <tr>
                      <th v-for="col in sdPreviewColumns" :key="col.prop" :style="{ width: col.width + 'px' }">{{ col.label }}</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="row in sdPreview" :key="row._row">
                      <td v-for="col in sdPreviewColumns" :key="col.prop">{{ row[col.prop] }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>

        <!-- Input 3: Vehicle Ledger -->
        <div class="upload-item">
          <label>
            3. 车辆台账 (可选)
            <span class="status-badge" :class="{ valid: vehicleValid === true, invalid: vehicleValid === false }"
              v-if="vehicleSource === 'upload' && vehicleValid !== null">
              {{ vehicleValid ? '✅ 校验通过' : '⚠️ 列缺失' }}
            </span>
          </label>
          <div class="source-toggle">
            <label><input type="radio" v-model="vehicleSource" value="system"> 系统文件</label>
            <label><input type="radio" v-model="vehicleSource" value="upload"> 上传新文件</label>
          </div>

          <div v-if="vehicleSource === 'system'" class="select-wrapper">
            <select v-model="selectedVehiclePath">
              <option value="" disabled>未选择 (将使用默认台账)</option>
              <option v-for="f in vehicleFiles" :key="f.path" :value="f.path">{{ f.name }}</option>
            </select>
          </div>
          <div v-else>
            <div class="file-input-wrapper" :class="{ 'is-valid': vehicleValid === true, 'is-invalid': vehicleValid === false }">
              <input type="file" @change="(e) => handleFileChange(e, 'vehicle')" accept=".xlsx, .xls" />
              <span class="file-name" v-if="vehicleFile">{{ vehicleFile.name }}</span>
              <span class="placeholder" v-else>点击选择文件...</span>
            </div>
            <!-- Errors (warning level for optional file) -->
            <div class="error-list warning" v-if="vehicleErrors.length > 0">
              <ul>
                <li v-for="(err, i) in vehicleErrors" :key="i">{{ err }}</li>
              </ul>
            </div>
            <!-- Preview -->
            <div class="preview-section" v-if="vehicleValid === true && vehiclePreview.length > 0">
              <div class="preview-header">
                <span class="preview-title">数据预览（前 {{ vehiclePreview.length }} 行）</span>
              </div>
              <div class="preview-table-wrapper">
                <table class="preview-table">
                  <thead>
                    <tr>
                      <th v-for="col in vehiclePreviewColumns" :key="col.prop" :style="{ width: col.width + 'px' }">{{ col.label }}</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="row in vehiclePreview" :key="row._row">
                      <td v-for="col in vehiclePreviewColumns" :key="col.prop">{{ row[col.prop] }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          <small v-if="vehicleSource === 'system' && !selectedVehiclePath">未选择时，将自动搜索系统默认台账</small>
        </div>
      </div>

      <div class="action-bar">
        <span class="hint-text" v-if="!canRun && (scheduleFile || supplyDemandFile || scheduleSource === 'upload' || supplyDemandSource === 'upload')">
          请上传必要文件并通过校验后，才可开始优化。
        </span>
        <button class="primary-btn" @click="runOptimization" :disabled="loading || !canRun">
          <span v-if="loading">正在计算...</span>
          <span v-else>开始优化</span>
        </button>
      </div>
    </div>

    <div class="result-section common-card" v-if="resultData">
      <div class="result-header">
        <h3>优化结果统计</h3>
        <button class="secondary-btn" @click="downloadResult" v-if="downloadUrl">
          导出 Excel 结果
        </button>
      </div>

      <DataTable
        :data="resultData"
        :columns="columns"
        :show-pagination="true"
      />
    </div>
  </div>
</template>

<style scoped lang="scss">
.existing-timetable-optimization {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;

  .header-section {
    margin-bottom: $spacing-sm;
    h2 { font-size: 24px; margin-bottom: 8px; }
    .subtitle { color: $color-text-secondary; }
  }

  .tool-panel, .control-panel {
    padding: $spacing-lg;
    display: flex;
    flex-direction: column;
    gap: $spacing-lg;

    h3 {
      font-size: 16px;
      font-weight: 600;
      color: $color-text-primary;
      border-left: 4px solid $color-primary;
      padding-left: 10px;
      margin-bottom: $spacing-sm;
    }
  }

  .tool-content {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    gap: $spacing-lg;
  }

  .file-input-wrapper {
    position: relative;
    background: $bg-table-alt;
    border: 1px dashed $color-border;
    border-radius: 8px;
    padding: 12px;
    height: 50px;
    display: flex;
    align-items: center;
    cursor: pointer;
    transition: all 0.3s;

    &:hover { border-color: $color-primary; background: rgba($color-primary, 0.05); }

    &.is-valid {
      border-color: #22c55e;
      background: rgba(#22c55e, 0.04);
    }
    &.is-invalid {
      border-color: #ef4444;
      background: rgba(#ef4444, 0.04);
    }

    input[type="file"] {
      position: absolute;
      width: 100%;
      height: 100%;
      top: 0;
      left: 0;
      opacity: 0;
      cursor: pointer;
    }

    .file-name {
      color: $color-primary;
      font-weight: 500;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .placeholder { color: $color-text-placeholder; }
  }

  .tool-item {
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding: 16px;
    background: $bg-table-alt;
    border-radius: 8px;
    border: 1px solid $color-border;

    > label {
      display: flex;
      align-items: center;
      gap: 10px;
      font-weight: 500;
      font-size: 15px;
      flex-wrap: wrap;
    }
    .desc { font-size: 13px; color: $color-text-secondary; min-height: 40px; }

    .action-row {
      display: flex;
      gap: 12px;
      align-items: center;
    }

    // Override background for nested wrapper in tool item
    .file-input-wrapper {
      background: #fff;
    }
  }

  .status-badge {
    font-size: 12px;
    font-weight: 500;
    padding: 2px 8px;
    border-radius: 10px;
    &.valid {
      background: rgba(#22c55e, 0.12);
      color: #16a34a;
    }
    &.invalid {
      background: rgba(#ef4444, 0.12);
      color: #dc2626;
    }
  }

  .error-list {
    background: rgba(#ef4444, 0.06);
    border: 1px solid rgba(#ef4444, 0.25);
    border-radius: 6px;
    padding: 10px 14px;
    margin-top: 4px;

    &.warning {
      background: rgba(#f59e0b, 0.06);
      border-color: rgba(#f59e0b, 0.35);
      ul li { color: #b45309; }
    }

    ul {
      margin: 0;
      padding-left: 16px;
      list-style: disc;

      li {
        font-size: 12.5px;
        color: #dc2626;
        line-height: 1.7;
        font-family: 'SFMono-Regular', Consolas, monospace;
      }
    }
  }

  .preview-section {
    border: 1px solid rgba(#22c55e, 0.3);
    border-radius: 6px;
    overflow: hidden;
    margin-top: 6px;

    .preview-header {
      background: rgba(#22c55e, 0.08);
      padding: 6px 12px;
      .preview-title {
        font-size: 12px;
        font-weight: 500;
        color: #15803d;
      }
    }

    .preview-table-wrapper {
      overflow-x: auto;
    }

    .preview-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 12.5px;

      th {
        background: rgba(#22c55e, 0.06);
        padding: 6px 10px;
        text-align: left;
        font-weight: 600;
        color: $color-text-primary;
        border-bottom: 1px solid rgba(#22c55e, 0.2);
        white-space: nowrap;
      }

      td {
        padding: 5px 10px;
        border-bottom: 1px solid $color-border;
        color: $color-text-primary;
        white-space: nowrap;

        &:first-child {
          color: $color-text-secondary;
          font-variant-numeric: tabular-nums;
        }
      }

      tr:last-child td { border-bottom: none; }
      tr:hover td { background: rgba($color-primary, 0.03); }
    }
  }

  .upload-group {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    gap: $spacing-lg;
  }

  .upload-item {
    display: flex;
    flex-direction: column;
    gap: 8px;

    > label {
      display: flex;
      align-items: center;
      gap: 10px;
      font-weight: 500;
      color: $color-text-primary;
      flex-wrap: wrap;
    }
    small { color: $color-text-secondary; font-size: 12px; }

    .source-toggle {
      display: flex;
      gap: 15px;
      font-size: 13px;
      margin-bottom: 4px;
      label { font-weight: normal; cursor: pointer; }
    }

    .select-wrapper select {
      width: 100%;
      padding: 10px;
      border: 1px solid $color-border;
      border-radius: 6px;
      background: white;
      height: 50px;
    }
  }

  .action-bar {
    display: flex;
    justify-content: flex-end;
    align-items: center;
    gap: $spacing-md;
    padding-top: $spacing-md;
    border-top: 1px solid $color-border;

    .hint-text {
      font-size: 13px;
      color: $color-text-secondary;
    }
  }

  .result-section {
    padding: $spacing-md;
    .result-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: $spacing-md;
      h3 { font-size: 18px; font-weight: 600; }
    }
  }

  .primary-btn {
    background: linear-gradient(135deg, $color-primary 0%, darken($color-primary, 10%) 100%);
    color: white;
    border: none;
    padding: 12px 32px;
    border-radius: 8px;
    font-weight: 600;
    cursor: pointer;
    transition: transform 0.2s, box-shadow 0.2s;
    box-shadow: 0 4px 12px rgba($color-primary, 0.3);

    &:hover:not(:disabled) { transform: translateY(-2px); box-shadow: 0 6px 16px rgba($color-primary, 0.4); }
    &:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }
  }

  .secondary-btn {
    background: white;
    color: $color-primary;
    border: 1px solid $color-primary;
    padding: 8px 20px;
    border-radius: 6px;
    font-weight: 500;
    cursor: pointer;
    transition: all 0.2s;
    &:hover { background: rgba($color-primary, 0.05); }
    &:disabled { opacity: 0.6; cursor: not-allowed; }
  }
}
</style>
