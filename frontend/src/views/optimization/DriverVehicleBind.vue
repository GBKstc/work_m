<script setup lang="ts">
import { ref, computed } from 'vue'
import OptimizationPanel from '@/components/common/OptimizationPanel.vue'
import GanttChart from '@/components/charts/GanttChart.vue'
import DataTable from '@/components/common/DataTable.vue'
import ViewToggle from '@/components/common/ViewToggle.vue'
import { Check, Close, WarningFilled, SuccessFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

// ─────────────────────────────────────────────
// State
// ─────────────────────────────────────────────
const loading = ref(false)
const result = ref<any>(null)
const viewMode = ref<'gantt' | 'table'>('gantt')
const selectedDay = ref(1)

const config = ref({
  numDrivers: 52,
  file: null as File | null
})

// Validation state
type ValidationState = 'idle' | 'ok' | 'error'
const validationState = ref<ValidationState>('idle')
const validationErrors = ref<string[]>([])
const previewRows = ref<any[]>([])

// ─────────────────────────────────────────────
// CSV Validation helpers
// ─────────────────────────────────────────────
const REQUIRED_COLS = ['q', 's0_time', 'e0_time']

/** Parse "H:MM" or "HH:MM" → total minutes. Returns -1 on bad format. */
function parseTime(val: string): number {
  if (!val) return -1
  const parts = val.trim().split(':')
  if (parts.length !== 2) return -1
  const h = parseInt(parts[0]!, 10)
  const m = parseInt(parts[1]!, 10)
  if (isNaN(h) || isNaN(m)) return -1
  if (h < 0 || h > 29) return -1   // allow up to 29:xx for overnight shifts
  if (m < 0 || m > 59) return -1
  if (parts[1]!.length !== 2) return -1   // must be exactly 2 digit minutes
  return h * 60 + m
}

function validateCsvText(text: string): { errors: string[]; rows: any[] } {
  const errors: string[] = []
  const lines = text.split(/\r?\n/).filter(l => l.trim() !== '')
  if (lines.length < 2) {
    errors.push('文件内容为空或仅有标题行，至少需要 1 行数据')
    return { errors, rows: [] }
  }

  // Parse header
  const header = lines[0]!.split(',').map(h => h.trim())
  for (const col of REQUIRED_COLS) {
    if (!header.includes(col)) {
      errors.push(`缺少必要列：「${col}」，请检查文件首行列名`)
    }
  }
  if (errors.length) return { errors, rows: [] }

  const qIdx = header.indexOf('q')
  const sIdx = header.indexOf('s0_time')
  const eIdx = header.indexOf('e0_time')

  const rows: any[] = []
  const seen = new Set<string>()

  for (let li = 1; li < lines.length; li++) {
    const rowNum = li + 1   // 1-based including header
    const cells = lines[li]!.split(',').map(c => c.trim())

    const qRaw: string = cells[qIdx] ?? ''
    const sRaw: string = cells[sIdx] ?? ''
    const eRaw: string = cells[eIdx] ?? ''

    // R2: no empty values
    if (!qRaw) { errors.push(`第 ${rowNum} 行：「q」列不得为空`) }
    if (!sRaw) { errors.push(`第 ${rowNum} 行：「s0_time」列不得为空`) }
    if (!eRaw) { errors.push(`第 ${rowNum} 行：「e0_time」列不得为空`) }
    if (!qRaw || !sRaw || !eRaw) continue

    // R3: q must be integer
    const qNum = parseInt(qRaw, 10)
    if (isNaN(qNum) || String(qNum) !== qRaw.trim()) {
      errors.push(`第 ${rowNum} 行：「q」列的值 "${qRaw}" 不是有效整数`); continue
    }

    // R4 + R5: time format
    const sMin = parseTime(sRaw)
    if (sMin === -1) { errors.push(`第 ${rowNum} 行：「s0_time」格式错误（"${sRaw}"），应为 H:MM 或 HH:MM`); continue }
    const eMin = parseTime(eRaw)
    if (eMin === -1) { errors.push(`第 ${rowNum} 行：「e0_time」格式错误（"${eRaw}"），应为 H:MM 或 HH:MM`); continue }

    // R6: end > start
    if (eMin <= sMin) {
      errors.push(`第 ${rowNum} 行：结束时间（${eRaw}）不晚于开始时间（${sRaw}），班次时长须大于 0`); continue
    }

    // R7: no duplicates
    const key = `${qRaw}|${sRaw}|${eRaw}`
    if (seen.has(key)) {
      errors.push(`第 ${rowNum} 行：数据与前面某行重复（q=${qRaw}, s0_time=${sRaw}, e0_time=${eRaw}）`); continue
    }
    seen.add(key)

    rows.push({ rowNum: li, q: qRaw, s0_time: sRaw, e0_time: eRaw, duration: `${eMin - sMin} 分钟` })
  }

  return { errors, rows }
}

// ─────────────────────────────────────────────
// File change → immediate validation
// ─────────────────────────────────────────────
const handleFileChange = (event: Event) => {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0] ?? null
  config.value.file = file
  validationState.value = 'idle'
  validationErrors.value = []
  previewRows.value = []

  if (!file) return

  const reader = new FileReader()
  reader.onload = (e) => {
    const text = e.target?.result as string
    const { errors, rows } = validateCsvText(text)
    if (errors.length) {
      validationState.value = 'error'
      validationErrors.value = errors
    } else {
      validationState.value = 'ok'
      previewRows.value = rows
      ElMessage.success(`文件校验通过，共 ${rows.length} 条班次数据`)
    }
  }
  reader.readAsText(file, 'UTF-8')
}

const isValid = computed(() => validationState.value === 'ok')

const handleOptimization = async () => {
  if (!config.value.file || !isValid.value) {
    ElMessage.warning('请先上传并通过校验的文件')
    return
  }

  loading.value = true
  try {
    const formData = new FormData()
    formData.append('file', config.value.file)
    formData.append('num_drivers', config.value.numDrivers.toString())

    const response = await fetch('/api/v1/optimization/driver-vehicle/run', {
      method: 'POST',
      body: formData
    })

    if (!response.ok) throw new Error('Optimization failed')

    const data = await response.json()
    result.value = data
    selectedDay.value = 1
    ElMessage.success('优化完成')
  } catch (e) {
    ElMessage.error('优化失败: ' + e)
  } finally {
    loading.value = false
  }
}

const handleExport = () => {
  if (!result.value?.result_id) return
  window.location.href = `/api/v1/optimization/driver-vehicle/download/${result.value.result_id}?format=xlsx`
}

const handleExportCsv = () => {
  if (!result.value?.result_id) return
  window.location.href = `/api/v1/optimization/driver-vehicle/download/${result.value.result_id}?format=csv`
}

// --- Day options for selector ---
const dayOptions = computed(() => {
  if (!result.value?.schedule?.length) return []
  const days = Array.from(new Set<number>(result.value.schedule.map((s: any) => Number(s.day))))
    .sort((a, b) => a - b)
  return days.map(d => ({ label: `第 ${d} 天`, value: d }))
})

// --- Gantt data for selected day ---
const ganttResources = computed(() => {
  if (!result.value?.schedule?.length) return []
  const daySchedule: any[] = result.value.schedule.filter(
    (s: any) => Number(s.day) === Number(selectedDay.value)
  )
  const driverIds = [...new Set(daySchedule.map((s: any) => Number(s.driver)))]
    .sort((a, b) => a - b)
  return driverIds.map(id => ({
    id: `driver-${id}`,
    name: `司机 ${id}`,
    group: `driver-${id}`
  }))
})

const toISO = (date: string, time: string) => {
  // Ensure HH:MM -> HH:MM:00, pass HH:MM:SS as-is
  const t = time.split(':').length === 2 ? `${time}:00` : time
  return `${date}T${t}`
}

const ganttTasks = computed(() => {
  if (!result.value?.schedule?.length) return []
  const daySchedule: any[] = result.value.schedule.filter(
    (s: any) => Number(s.day) === Number(selectedDay.value)
  )
  const refDate = '2000-01-01'
  return daySchedule.map((s: any) => ({
    id: `task-d${s.driver}-day${s.day}-s${s.shift_id}`,
    resourceId: `driver-${s.driver}`,
    name: `班次 ${s.shift_id}`,
    startTime: toISO(refDate, s.start_time),
    endTime: toISO(refDate, s.end_time)
  }))
})

// --- Table data (all entries, paginated) ---
const tableData = computed(() => {
  if (!result.value?.schedule?.length) return []
  return result.value.schedule.map((s: any) => ({
    driver: `司机 ${s.driver}`,
    day: `第 ${s.day} 天`,
    shift_id: `班次 ${s.shift_id}`,
    start_time: s.start_time,
    end_time: s.end_time
  }))
})

const tableColumns = [
  { prop: 'driver',     label: '司机',   width: 100 },
  { prop: 'day',        label: '天数',   width: 100 },
  { prop: 'shift_id',   label: '班次',   width: 100 },
  { prop: 'start_time', label: '开始时间', width: 120 },
  { prop: 'end_time',   label: '结束时间', width: 120 }
]

const currentPage = ref(1)
const pageSize = ref(20)
</script>

<template>
  <div class="dv-view page-container horizontal-layout">
    <!-- Left config panel -->
    <div class="left-panel">
      <OptimizationPanel
        title="人车绑定排班优化"
        :loading="loading"
        :disabled="!isValid"
        @confirm="handleOptimization"
      >
        <el-form label-position="top">
          <el-form-item label="司机数量">
            <el-input-number v-model="config.numDrivers" :min="1" />
          </el-form-item>

          <el-form-item label="上传数据文件 (.csv)">
            <div class="file-input-wrapper" :class="{
              'is-ok': validationState === 'ok',
              'is-error': validationState === 'error'
            }">
              <input type="file" accept=".csv" @change="handleFileChange" />
              <span class="file-name" v-if="config.file">{{ config.file.name }}</span>
              <span class="placeholder" v-else>点击选择文件...</span>
              <el-icon v-if="validationState === 'ok'" class="status-icon ok"><Check /></el-icon>
              <el-icon v-else-if="validationState === 'error'" class="status-icon err"><Close /></el-icon>
            </div>
          </el-form-item>

          <!-- Validation error list -->
          <div v-if="validationState === 'error'" class="validation-errors">
            <div class="error-header">
              <el-icon><WarningFilled /></el-icon>
              校验失败，共 {{ validationErrors.length }} 个错误
            </div>
            <ul>
              <li v-for="(err, i) in validationErrors" :key="i">{{ err }}</li>
            </ul>
          </div>

          <!-- Data preview on success -->
          <div v-if="validationState === 'ok'" class="preview-section">
            <div class="preview-header">
              <el-icon><SuccessFilled /></el-icon>
              校验通过，共 {{ previewRows.length }} 条班次
            </div>
            <el-table
              :data="previewRows"
              size="small"
              stripe
              max-height="280"
              class="preview-table"
            >
              <el-table-column prop="q"        label="q"        width="55" />
              <el-table-column prop="s0_time"  label="开始"      width="70" />
              <el-table-column prop="e0_time"  label="结束"      width="70" />
              <el-table-column prop="duration" label="时长"      min-width="70" />
            </el-table>
          </div>
        </el-form>
      </OptimizationPanel>
    </div>

    <!-- Right result panel -->
    <div class="right-panel" v-loading="loading">
      <!-- Empty state before running -->
      <div v-if="!result" class="empty-placeholder common-card">
        <el-empty :description="isValid ? '文件校验通过，可点击开始优化' : '请上传并校验文件后运行优化'" />
      </div>

      <template v-else>
        <!-- Stats bar -->
        <div class="stats-bar common-card">
          <el-statistic title="总班次"     :value="result.stats.total_shifts" />
          <el-statistic title="已分配班次" :value="result.stats.assigned_shifts" />
          <el-statistic title="司机数"     :value="result.stats.num_drivers" />
        </div>

        <!-- View control bar -->
        <div class="view-control-bar">
          <!-- Day selector (only shown in gantt mode) -->
          <el-select
            v-if="viewMode === 'gantt'"
            v-model="selectedDay"
            placeholder="选择天数"
            style="width: 140px"
          >
            <el-option
              v-for="opt in dayOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>
          <div v-else />

          <div class="control-right">
            <el-button-group>
              <el-button type="success" size="small" @click="handleExport">导出 Excel</el-button>
              <el-button type="primary" size="small" @click="handleExportCsv">导出 CSV</el-button>
            </el-button-group>
            <ViewToggle v-model="viewMode" />
          </div>
        </div>

        <!-- Gantt view -->
        <template v-if="viewMode === 'gantt'">
          <GanttChart
            v-if="ganttTasks.length > 0"
            height="560px"
            :resources="ganttResources"
            :tasks="ganttTasks"
            date="2000-01-01"
          />
          <div v-else class="empty-placeholder common-card" style="height: 300px">
            <el-empty description="该天暂无排班数据" />
          </div>
        </template>

        <!-- Table view -->
        <DataTable
          v-else
          :data="tableData.slice((currentPage - 1) * pageSize, currentPage * pageSize)"
          :columns="tableColumns"
          :show-pagination="true"
          :total="tableData.length"
          :current-page="currentPage"
          :page-size="pageSize"
          @update:current-page="currentPage = $event"
          @update:page-size="pageSize = $event"
        />
      </template>
    </div>
  </div>
</template>

<style scoped lang="scss">
.dv-view {
  height: calc(100vh - #{$header-height} - 40px);

  &.horizontal-layout {
    display: flex;
    gap: $spacing-md;

    .left-panel {
      width: 350px;
      flex-shrink: 0;
    }

    .right-panel {
      flex: 1;
      min-width: 0;
      display: flex;
      flex-direction: column;
      gap: $spacing-md;
      overflow-y: auto;
    }
  }
}

.empty-placeholder {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 200px;
}

.stats-bar {
  display: flex;
  gap: 32px;
  padding: 16px 24px;
  flex-shrink: 0;
}

.view-control-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-shrink: 0;

  .control-right {
    display: flex;
    align-items: center;
    gap: $spacing-sm;
  }
}

// --- File upload widget (matches ExistingTimetableOptimization) ---
.file-input-wrapper {
  position: relative;
  background: $bg-table-alt;
  border: 1px dashed $color-border;
  border-radius: 8px;
  padding: 12px;
  height: 50px;
  width: 100%;
  display: flex;
  align-items: center;
  cursor: pointer;
  transition: all 0.3s;
  box-sizing: border-box;

  &:hover {
    border-color: $color-primary;
    background: rgba($color-primary, 0.05);
  }

  &.is-ok   { border-color: #67c23a; background: rgba(#67c23a, 0.05); }
  &.is-error { border-color: #f56c6c; background: rgba(#f56c6c, 0.05); }

  input[type='file'] {
    position: absolute;
    inset: 0;
    opacity: 0;
    cursor: pointer;
    width: 100%;
    height: 100%;
  }

  .file-name  { color: $color-primary; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; flex: 1; }
  .placeholder { color: $color-text-placeholder; flex: 1; }

  .status-icon {
    font-size: 16px;
    flex-shrink: 0;
    &.ok  { color: #67c23a; }
    &.err { color: #f56c6c; }
  }
}

.validation-errors {
  background: #fff5f5;
  border: 1px solid #fbc4c4;
  border-radius: 6px;
  padding: 10px 12px;
  font-size: 13px;
  margin-top: -8px;

  .error-header {
    display: flex;
    align-items: center;
    gap: 6px;
    font-weight: 600;
    color: #f56c6c;
    margin-bottom: 6px;
  }

  ul {
    margin: 0;
    padding-left: 18px;
    color: #c0392b;
    line-height: 1.7;
  }
}

.preview-section {
  margin-top: -8px;

  .preview-header {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 13px;
    font-weight: 600;
    color: #67c23a;
    margin-bottom: 8px;
  }

  .preview-table {
    border-radius: 6px;
    overflow: hidden;
    font-size: 12px;
  }
}
</style>
