<script setup lang="ts">
import { ref, computed } from 'vue'
import DataTable from '@/components/common/DataTable.vue'
import GanttChart from '@/components/charts/GanttChart.vue'
import ViewToggle from '@/components/common/ViewToggle.vue'
import { ElMessage } from 'element-plus'

const loading = ref(false)
const resultData = ref<any>(null)
const resultSummary = ref<any>(null)

// Files
const scheduleFile = ref<File | null>(null)
const deadheadFile = ref<File | null>(null)

// Validation state
const scheduleErrors = ref<string[]>([])
const deadheadErrors = ref<string[]>([])
const schedulePreview = ref<any[]>([])
const deadheadPreview = ref<any[]>([])
const scheduleValid = ref<boolean | null>(null)
const deadheadValid = ref<boolean | null>(null)

const canRun = computed(() => scheduleValid.value === true && deadheadValid.value === true)

// View mode toggle
const viewMode = ref<'gantt' | 'table'>('gantt')

// Result display columns (List view)
const columns = [
  { prop: 'resourceId', label: '车辆ID', width: 100 },
  { prop: 'name', label: '任务名称', width: 250 },
  { prop: 'start', label: '开始(分钟数)', width: 120 },
  { prop: 'end', label: '结束(分钟数)', width: 120 },
  { prop: 'run', label: '运行时长', width: 100 }
]

// Preview columns for sc3.CSV
const schedulePreviewColumns = [
  { prop: '_row', label: '行号', width: 60 },
  { prop: 'o', label: 'o (起点)', width: 90 },
  { prop: 'd', label: 'd (终点)', width: 90 },
  { prop: 'start', label: 'start (开始)', width: 110 },
  { prop: 'end', label: 'end (结束)', width: 110 },
  { prop: 'run', label: 'run (时长)', width: 90 },
]

// Preview columns for empty.CSV
const deadheadPreviewColumns = [
  { prop: '_row', label: '行号', width: 60 },
  { prop: 'o', label: 'o (起点)', width: 90 },
  { prop: 'd', label: 'd (终点)', width: 90 },
  { prop: 'run', label: 'run (空驶时长)', width: 120 },
]

// Parse time string "H:MM" or "HH:MM" into total minutes. Returns null on error.
function parseTime(timeStr: string): number | null {
  const match = timeStr.trim().match(/^(\d{1,2}):(\d{2})$/)
  if (!match) {
    // try to parse as raw integer minutes
    const val = parseInt(timeStr, 10)
    if (!isNaN(val) && val >= 0) return val
    return null
  }
  const h = parseInt(match[1]!, 10)
  const m = parseInt(match[2]!, 10)
  if (h < 0 || h > 29 || m < 0 || m > 59) return null
  return h * 60 + m
}

// Parse CSV text into array of objects
function parseCsv(text: string): { headers: string[], rows: Record<string, string>[] } {
  const lines = text.replace(/\r\n/g, '\n').replace(/\r/g, '\n').split('\n')
  const headerLine = lines[0] || ''
  const headers = headerLine.split(',').map(h => h.trim())
  const rows: Record<string, string>[] = []
  for (let i = 1; i < lines.length; i++) {
    const line = lines[i] ?? ''
    if (!line.trim()) continue // skip empty lines
    const values = line.split(',').map(v => v.trim())
    if (values.every(v => v === '')) continue
    const row: Record<string, string> = {}
    headers.forEach((h, idx) => { row[h] = values[idx] ?? '' })
    rows.push(row)
  }
  return { headers, rows }
}

function validateScheduleFile(file: File): Promise<void> {
  return new Promise((resolve) => {
    scheduleErrors.value = []
    schedulePreview.value = []
    scheduleValid.value = null

    if (!file.name.toLowerCase().endsWith('.csv')) {
      scheduleErrors.value = ['文件格式不正确，请上传 .csv 文件']
      scheduleValid.value = false
      return resolve()
    }

    const reader = new FileReader()
    reader.onload = (e) => {
      const text = e.target?.result as string
      if (!text || !text.trim()) {
        scheduleErrors.value = ['文件内容为空，请检查文件']
        scheduleValid.value = false
        return resolve()
      }

      const { headers, rows } = parseCsv(text)
      const errors: string[] = []

      // R1: required columns
      const required = ['o', 'd', 'start', 'end', 'run']
      for (const col of required) {
        if (!headers.includes(col)) {
          errors.push(`缺少必要列：\`${col}\`，请检查文件标题行`)
        }
      }
      if (errors.length > 0) {
        scheduleErrors.value = errors
        scheduleValid.value = false
        return resolve()
      }

      if (rows.length === 0) {
        scheduleErrors.value = ['文件没有数据行（仅有标题行）']
        scheduleValid.value = false
        return resolve()
      }

      // Row-level validation
      for (const [i, row] of rows.entries()) {
        const rowNum = i + 2 

        // R2: no empty required fields
        for (const col of required) {
          if (row[col] === undefined || row[col] === '') {
            errors.push(`第 ${rowNum} 行：\`${col}\` 列不能为空`)
          }
        }
        if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }

        // Time logic: start < end
        if (row['start'] !== undefined && row['start'] !== '') {
          const startMin = parseTime(row['start'])
          if (startMin === null) {
            errors.push(`第 ${rowNum} 行：\`start\` 格式错误 "${row['start']}"`)
            if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
          } else if (row['end'] !== undefined && row['end'] !== '') {
            const endMin = parseTime(row['end'])
            if (endMin === null) {
              errors.push(`第 ${rowNum} 行：\`end\` 格式错误 "${row['end']}"`)
              if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
            } else if (endMin <= startMin) {
              errors.push(`第 ${rowNum} 行：\`end\` 不晚于 \`start\``)
              if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
            }
          }
        }

        // Run must be > 0
        if (row['run'] !== undefined && row['run'] !== '') {
          const runVal = parseFloat(row['run'])
          if (isNaN(runVal) || runVal <= 0) {
            errors.push(`第 ${rowNum} 行：\`run\` 必须为大于 0 的数字`)
            if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
          }
        }
      }

      if (errors.length > 0) {
        scheduleErrors.value = errors
        scheduleValid.value = false
        return resolve()
      }

      // Valid
      schedulePreview.value = rows.slice(0, 10).map((row, idx) => ({
        _row: idx + 2,
        o: row['o'],
        d: row['d'],
        start: row['start'],
        end: row['end'],
        run: row['run'],
      }))
      scheduleValid.value = true
      resolve()
    }
    reader.readAsText(file, 'utf-8')
  })
}

function validateDeadheadFile(file: File): Promise<void> {
  return new Promise((resolve) => {
    deadheadErrors.value = []
    deadheadPreview.value = []
    deadheadValid.value = null

    if (!file.name.toLowerCase().endsWith('.csv')) {
      deadheadErrors.value = ['文件格式不正确，请上传 .csv 文件']
      deadheadValid.value = false
      return resolve()
    }

    const reader = new FileReader()
    reader.onload = (e) => {
      const text = e.target?.result as string
      if (!text || !text.trim()) {
        deadheadErrors.value = ['文件内容为空，请检查文件']
        deadheadValid.value = false
        return resolve()
      }

      const { headers, rows } = parseCsv(text)
      const errors: string[] = []

      for (const col of ['o', 'd', 'run']) {
        if (!headers.includes(col)) {
          errors.push(`缺少必要列：\`${col}\`，请检查文件标题行`)
        }
      }
      if (errors.length > 0) {
        deadheadErrors.value = errors
        deadheadValid.value = false
        return resolve()
      }

      if (rows.length === 0) {
        deadheadErrors.value = ['文件没有数据行（仅有标题行）']
        deadheadValid.value = false
        return resolve()
      }

      for (const [i, row] of rows.entries()) {
        const rowNum = i + 2

        for (const col of ['o', 'd', 'run']) {
          if (row[col] === undefined || row[col] === '') {
            errors.push(`第 ${rowNum} 行：\`${col}\` 列不能为空`)
          }
        }
        if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
          
        if (row['run'] !== undefined && row['run'] !== '') {
          const runVal = parseFloat(row['run'])
          if (isNaN(runVal) || runVal < 0) {
            errors.push(`第 ${rowNum} 行：\`run\` 不能为负数`)
            if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
          }
        }
      }

      if (errors.length > 0) {
        deadheadErrors.value = errors
        deadheadValid.value = false
        return resolve()
      }

      deadheadPreview.value = rows.slice(0, 10).map((row, idx) => ({
        _row: idx + 2,
        o: row['o'],
        d: row['d'],
        run: row['run']
      }))
      deadheadValid.value = true
      resolve()
    }
    reader.readAsText(file, 'utf-8')
  })
}

async function handleFileChange(event: Event, type: 'schedule' | 'deadhead') {
  const target = event.target as HTMLInputElement
  if (!target.files || target.files.length === 0) return

  const file = target.files[0]!
  if (type === 'schedule') {
    scheduleFile.value = file
    await validateScheduleFile(file)
  } else {
    deadheadFile.value = file
    await validateDeadheadFile(file)
  }
}

const runOptimization = async () => {
  if (!canRun.value) return

  loading.value = true
  resultData.value = null
  resultSummary.value = null

  try {
    const formData = new FormData()
    formData.append('schedule_file', scheduleFile.value!)
    formData.append('deadhead_file', deadheadFile.value!)

    const response = await fetch('/api/v1/optimization/multi-route/run', {
      method: 'POST',
      body: formData
    })
    
    if (!response.ok) {
        const errorData = await response.json().catch(() => null);
        throw new Error(errorData?.detail?.errors?.[0] || 'Optimization failed')
    }

    const data = await response.json()
    resultSummary.value = data.stats
    resultData.value = data
    ElMessage.success('优化完成')
  } catch (error: any) {
    ElMessage.error('优化失败: ' + error.message)
    console.error(error)
  } finally {
    loading.value = false
  }
}

const downloadResult = () => {
  if (!resultData.value?.result_id) return
  window.location.href = `/api/v1/optimization/multi-route/download/${resultData.value.result_id}`
}

</script>

<template>
  <div class="multi-route-optimization page-container">
    <div class="header-section">
      <h2>多车多线排班优化</h2>
      <p class="subtitle">通过输入多条线路的班次记录与任意两点间的空驶时长，进行跨线车辆排班优化。</p>
    </div>

    <!-- Controls -->
    <div class="control-panel common-card">
      <h3>🚀 数据配置</h3>
      <div class="upload-group">
        <!-- sc3.CSV -->
        <div class="upload-item">
          <label>
            1. 班序时刻表 (sc3.CSV)
            <span class="status-badge" :class="{ valid: scheduleValid === true, invalid: scheduleValid === false }" v-if="scheduleValid !== null">
              {{ scheduleValid ? '✅ 校验通过' : '❌ 校验失败' }}
            </span>
          </label>
          <div class="file-input-wrapper" :class="{ 'is-valid': scheduleValid === true, 'is-invalid': scheduleValid === false }">
            <input type="file" @change="(e) => handleFileChange(e, 'schedule')" accept=".csv" />
            <span class="file-name" v-if="scheduleFile">{{ scheduleFile.name }}</span>
            <span class="placeholder" v-else>点击选择文件 (需包含: o, d, start, end, run)...</span>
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
              <span class="preview-title">数据预览（前 {{ schedulePreview.length }} 行）</span>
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

        <!-- empty.CSV -->
        <div class="upload-item">
          <label>
            2. 空驶时间表 (empty.CSV)
            <span class="status-badge" :class="{ valid: deadheadValid === true, invalid: deadheadValid === false }" v-if="deadheadValid !== null">
              {{ deadheadValid ? '✅ 校验通过' : '❌ 校验失败' }}
            </span>
          </label>
          <div class="file-input-wrapper" :class="{ 'is-valid': deadheadValid === true, 'is-invalid': deadheadValid === false }">
            <input type="file" @change="(e) => handleFileChange(e, 'deadhead')" accept=".csv" />
            <span class="file-name" v-if="deadheadFile">{{ deadheadFile.name }}</span>
            <span class="placeholder" v-else>点击选择文件 (需包含: o, d, run)...</span>
          </div>
          <!-- Errors -->
          <div class="error-list" v-if="deadheadErrors.length > 0">
            <ul>
              <li v-for="(err, i) in deadheadErrors" :key="i">{{ err }}</li>
            </ul>
          </div>
          <!-- Preview -->
          <div class="preview-section" v-if="deadheadValid === true && deadheadPreview.length > 0">
            <div class="preview-header">
              <span class="preview-title">数据预览（前 {{ deadheadPreview.length }} 行）</span>
            </div>
            <div class="preview-table-wrapper">
              <table class="preview-table">
                <thead>
                  <tr>
                    <th v-for="col in deadheadPreviewColumns" :key="col.prop" :style="{ width: col.width + 'px' }">{{ col.label }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="row in deadheadPreview" :key="row._row">
                    <td v-for="col in deadheadPreviewColumns" :key="col.prop">{{ row[col.prop] }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

      <div class="action-bar">
        <span class="hint-text" v-if="!canRun && (scheduleFile || deadheadFile)">
          请上传两个文件并通过校验后，才可开始优化。
        </span>
        <button class="primary-btn" @click="runOptimization" :disabled="loading || !canRun">
          {{ loading ? '计算中...' : '开始优化' }}
        </button>
      </div>
    </div>

    <!-- Results -->
    <div class="result-section common-card" v-if="resultData">
      <!-- Header: stats + export buttons + view toggle -->
      <div class="result-header">
        <h3>优化结果</h3>
        <div class="stats" v-if="resultSummary">
          <span>投入车辆数: {{ resultSummary.vehicles_used }}</span>
          <span>总班次: {{ resultSummary.total_shifts }}</span>
          <span>已排班次: {{ resultSummary.assigned_shifts }}</span>
        </div>
        <div class="result-actions">
          <div class="export-btns">
            <button class="secondary-btn" @click="downloadResult">导出 Excel</button>
          </div>
          <ViewToggle v-model="viewMode" />
        </div>
      </div>

      <!-- Gantt view -->
      <div v-show="viewMode === 'gantt'" style="margin-top:20px;">
        <GanttChart
          height="550px"
          :resources="resultData.gantt_data.resources"
          :tasks="resultData.gantt_data.tasks"
        />
      </div>

      <!-- Table view -->
      <div v-show="viewMode === 'table'" style="margin-top:20px;">
         <DataTable
           :data="resultData.gantt_data.tasks"
           :columns="columns"
           :show-pagination="true"
         />
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.multi-route-optimization {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;

  .header-section {
    margin-bottom: $spacing-sm;
    h2 { font-size: 24px; margin-bottom: 8px; }
    .subtitle { color: $color-text-secondary; }
  }

  .control-panel {
    padding: $spacing-lg;

    h3 { margin-bottom: $spacing-md; font-size: 16px; border-left: 4px solid $color-primary; padding-left: 10px; }

    .upload-group {
      display: flex;
      gap: $spacing-lg;
      margin-bottom: $spacing-lg;
      flex-wrap: wrap;

      .upload-item {
        flex: 1;
        min-width: 300px;
        display: flex;
        flex-direction: column;
        gap: 8px;

        label {
          display: flex;
          align-items: center;
          gap: 10px;
          font-weight: 500;
          flex-wrap: wrap;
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

          .file-name { color: $color-primary; font-weight: 500; }
          .placeholder { color: $color-text-placeholder; }
        }

        .error-list {
          background: rgba(#ef4444, 0.06);
          border: 1px solid rgba(#ef4444, 0.25);
          border-radius: 6px;
          padding: 10px 14px;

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
      }
    }

    .action-bar {
      display: flex;
      justify-content: flex-end;
      align-items: center;
      gap: $spacing-md;
      border-top: 1px solid $color-border;
      padding-top: $spacing-md;

      .hint-text {
        font-size: 13px;
        color: $color-text-secondary;
      }
    }
  }

  .result-section {
    padding: $spacing-md;

    .result-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: $spacing-md;
      flex-wrap: wrap;
      gap: $spacing-sm;

      h3 { font-size: 18px; margin: 0; }

      .stats {
        display: flex;
        gap: 20px;
        font-size: 14px;
        font-weight: 500;
        color: $color-text-primary;
        flex-wrap: wrap;

        span {
          background: #f0f2f5;
          padding: 4px 12px;
          border-radius: 4px;
        }
      }

      .result-actions {
        display: flex;
        align-items: center;
        gap: $spacing-sm;

        .export-btns {
          display: flex;
          gap: 8px;
        }
      }
    }
  }

  .primary-btn {
    background: linear-gradient(135deg, $color-primary 0%, mix(black, $color-primary, 10%) 100%);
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
  }
}
</style>
