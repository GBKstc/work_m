
<script setup lang="ts">
import { ref, computed } from 'vue'
import DataTable from '@/components/common/DataTable.vue'
import GanttChart from '@/components/charts/GanttChart.vue'
import ViewToggle from '@/components/common/ViewToggle.vue'
import { runShiftSequenceOptimization, getShiftSequenceTaskStatus } from '@/api/optimization'

const loading = ref(false)
const resultData = ref<any>(null)
const resultSummary = ref<any>(null)
const taskId = ref<string>('')

// Files
const scheduleFile = ref<File | null>(null)
const sepointFile = ref<File | null>(null)

// Validation state
const scheduleErrors = ref<string[]>([])
const sepointErrors = ref<string[]>([])
const schedulePreview = ref<any[]>([])
const sepointPreview = ref<any[]>([])
const scheduleValid = ref<boolean | null>(null)
const sepointValid = ref<boolean | null>(null)

const canRun = computed(() => scheduleValid.value === true && sepointValid.value === true)

// View mode toggle
const viewMode = ref<'gantt' | 'table'>('gantt')

// Result display columns
const columns = [
  { prop: 'route_id', label: '班序ID', width: 80 },
  { prop: 'vehicle_id', label: '车辆ID', width: 80 },
  { prop: 'start_time', label: '开始时间', width: 100, formatter: (row: any) => formatTime(row.start_time) },
  { prop: 'end_time', label: '结束时间', width: 100, formatter: (row: any) => formatTime(row.end_time) },
  { prop: 'duration', label: '时长(分)', width: 100 },
  { prop: 'start_loc', label: '出发地', width: 80 },
  { prop: 'end_loc', label: '到达地', width: 80 },
  { prop: 'empty_cost', label: '空驶成本', width: 100 },
  { prop: 'spans_lunch', label: '跨午休', width: 80, formatter: (row: any) => row.spans_lunch ? '是' : '否' }
]

// Preview columns for sc.CSV
const schedulePreviewColumns = [
  { prop: '_row', label: '行号', width: 60 },
  { prop: 'o', label: 'o（方向）', width: 90 },
  { prop: 'start', label: 'start（开始）', width: 110 },
  { prop: 'end', label: 'end（结束）', width: 110 },
  { prop: 'run', label: 'run（时长分）', width: 110 },
]

// Preview columns for sepoint.CSV
const sepointPreviewColumns = [
  { prop: '_row', label: '行号', width: 60 },
  { prop: 'sp', label: 'sp（起点）', width: 90 },
  { prop: 'ep', label: 'ep（终点）', width: 90 },
]

const formatTime = (minutes: number) => {
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  return `${h.toString().padStart(2, '0')}:${m.toString().padStart(2, '0')}`
}

// Parse time string "H:MM" or "HH:MM" into total minutes. Returns null on error.
function parseTime(timeStr: string): number | null {
  const match = timeStr.trim().match(/^(\d{1,2}):(\d{2})$/)
  if (!match) return null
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
    // Skip fully empty rows (all values are empty)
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
      const required = ['o', 'start', 'end', 'run']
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
        const rowNum = i + 2 // 1-indexed, +1 for header

        // R2: no empty required fields
        for (const col of required) {
          if (row[col] === undefined || row[col] === '') {
            errors.push(`第 ${rowNum} 行：\`${col}\` 列不能为空`)
          }
        }
        if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }

        // R3: o must be 0 or 1
        if (row['o'] !== '' && row['o'] !== '0' && row['o'] !== '1') {
          errors.push(`第 ${rowNum} 行：\`o\` 列的值 "${row['o']}" 必须为 0 或 1`)
          if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
        }

        // R4 & R5: time format and range
        if (row['start'] !== undefined && row['start'] !== '') {
          const startMin = parseTime(row['start'])
          if (startMin === null) {
            errors.push(`第 ${rowNum} 行：\`start\` 格式错误 "${row['start']}"，应为 H:MM 或 HH:MM（小时 0–29，分钟 0–59）`)
            if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
          } else if (row['end'] !== undefined && row['end'] !== '') {
            const endMin = parseTime(row['end'])
            if (endMin === null) {
              errors.push(`第 ${rowNum} 行：\`end\` 格式错误 "${row['end']}"，应为 H:MM 或 HH:MM（小时 0–29，分钟 0–59）`)
              if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
            } else if (endMin <= startMin) {
              // R6: end > start
              errors.push(`第 ${rowNum} 行：\`end\`（${row['end']}）不晚于 \`start\`（${row['start']}），班次时长须大于 0`)
              if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
            }
          }
        }

        // R7: run must be positive number
        if (row['run'] !== undefined && row['run'] !== '') {
          const runVal = parseFloat(row['run'])
          if (isNaN(runVal) || runVal <= 0) {
            errors.push(`第 ${rowNum} 行：\`run\` 列的值 "${row['run']}" 必须为大于 0 的数字`)
            if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
          }
        }
      }

      if (errors.length > 0) {
        scheduleErrors.value = errors
        scheduleValid.value = false
        return resolve()
      }

      // All valid — save preview (first 10 rows)
      schedulePreview.value = rows.slice(0, 10).map((row, idx) => ({
        _row: idx + 2,
        o: row['o'],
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

function validateSepointFile(file: File): Promise<void> {
  return new Promise((resolve) => {
    sepointErrors.value = []
    sepointPreview.value = []
    sepointValid.value = null

    if (!file.name.toLowerCase().endsWith('.csv')) {
      sepointErrors.value = ['文件格式不正确，请上传 .csv 文件']
      sepointValid.value = false
      return resolve()
    }

    const reader = new FileReader()
    reader.onload = (e) => {
      const text = e.target?.result as string
      if (!text || !text.trim()) {
        sepointErrors.value = ['文件内容为空，请检查文件']
        sepointValid.value = false
        return resolve()
      }

      const { headers, rows } = parseCsv(text)
      const errors: string[] = []

      // R1: required columns
      for (const col of ['sp', 'ep']) {
        if (!headers.includes(col)) {
          errors.push(`缺少必要列：\`${col}\`，请检查文件标题行`)
        }
      }
      if (errors.length > 0) {
        sepointErrors.value = errors
        sepointValid.value = false
        return resolve()
      }

      if (rows.length === 0) {
        sepointErrors.value = ['文件没有数据行（仅有标题行）']
        sepointValid.value = false
        return resolve()
      }


      // Row-level validation
      for (const [i, row] of rows.entries()) {
        const rowNum = i + 2

        for (const col of ['sp', 'ep']) {
          if (row[col] === undefined || row[col] === '') {
            errors.push(`第 ${rowNum} 行：\`${col}\` 列不能为空`)
          } else if (row[col] !== '0' && row[col] !== '1') {
            errors.push(`第 ${rowNum} 行：\`${col}\` 列的值 "${row[col]}" 必须为 0 或 1`)
          }
        }
        if (errors.length > 10) { errors.push('...（错误过多，已截断）'); break }
      }

      if (errors.length > 0) {
        sepointErrors.value = errors
        sepointValid.value = false
        return resolve()
      }

      // All valid
      sepointPreview.value = rows.slice(0, 10).map((row, idx) => ({
        _row: idx + 2,
        sp: row['sp'],
        ep: row['ep'],
      }))
      sepointValid.value = true
      resolve()
    }
    reader.readAsText(file, 'utf-8')
  })
}

async function handleFileChange(event: Event, type: 'schedule' | 'sepoint') {
  const target = event.target as HTMLInputElement
  if (!target.files || target.files.length === 0) return

  const file = target.files[0]!
  if (type === 'schedule') {
    scheduleFile.value = file
    // Reset sepoint validation if sc row count might change
    sepointValid.value = null
    sepointErrors.value = []
    sepointPreview.value = []
    await validateScheduleFile(file)
    // Re-validate sepoint if already selected
    if (sepointFile.value) {
      await validateSepointFile(sepointFile.value)
    }
  } else {
    sepointFile.value = file
    await validateSepointFile(file)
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
    formData.append('sepoint_file', sepointFile.value!)

    const res: any = await runShiftSequenceOptimization(formData)
    taskId.value = res.task_id
    await pollStatus(taskId.value)

  } catch (error: any) {
    console.error(error)
    loading.value = false
  }
}

const pollStatus = async (id: string) => {
  const interval = setInterval(async () => {
    try {
      const statusRes: any = await getShiftSequenceTaskStatus(id)
      if (statusRes.status === 'COMPLETED') {
        clearInterval(interval)
        resultSummary.value = statusRes.summary
        resultData.value = statusRes.routes
        loading.value = false
      } else if (statusRes.status === 'FAILED') {
        clearInterval(interval)
        loading.value = false
      } else {
        console.log('Optimization running...')
      }
    } catch (e) {
      clearInterval(interval)
      console.error(e)
      loading.value = false
    }
  }, 2000)
}

const downloadResult = (format: 'xlsx' | 'csv' = 'xlsx') => {
  if (!taskId.value) return
  window.location.href = `/api/v1/optimization/shift-sequence/export/${taskId.value}?format=${format}`
}

// ── Gantt helpers ────────────────────────────────────────
const REF_DATE = '2000-01-01'

function minsToISO(mins: number): string {
  const h = Math.floor(mins / 60).toString().padStart(2, '0')
  const m = (mins % 60).toString().padStart(2, '0')
  return `${REF_DATE}T${h}:${m}:00`
}

/** One Gantt row per vehicle that has tasks */
const ganttResources = computed(() => {
  if (!resultData.value?.length) return []
  return resultData.value.map((route: any) => ({
    id: `v-${route.vehicle_id}`,
    name: `车辆 ${route.vehicle_id}`,
    group: `v-${route.vehicle_id}`
  }))
})

/** One bar per班次 task inside each route */
const ganttTasks = computed(() => {
  if (!resultData.value?.length) return []
  const bars: any[] = []
  for (const route of resultData.value) {
    for (const t of (route.tasks ?? [])) {
      bars.push({
        id: `task-${route.vehicle_id}-${t.task_id}`,
        resourceId: `v-${route.vehicle_id}`,
        name: `班次 ${t.task_id}`,
        startTime: minsToISO(t.start),
        endTime:   minsToISO(t.end)
      })
    }
  }
  return bars
})
</script>

<template>
  <div class="shift-sequence-optimization page-container">
    <div class="header-section">
      <h2>单条线路班序优化</h2>
      <p class="subtitle">上传排班数据与起讫点数据，优化车辆班序安排。</p>
    </div>

    <!-- Controls -->
    <div class="control-panel common-card">
      <h3>🚀 数据配置</h3>
      <div class="upload-group">
        <!-- sc.CSV -->
        <div class="upload-item">
          <label>
            1. 班次数据 (sc.CSV)
            <span class="status-badge" :class="{ valid: scheduleValid === true, invalid: scheduleValid === false }" v-if="scheduleValid !== null">
              {{ scheduleValid ? '✅ 校验通过' : '❌ 校验失败' }}
            </span>
          </label>
          <div class="file-input-wrapper" :class="{ 'is-valid': scheduleValid === true, 'is-invalid': scheduleValid === false }">
            <input type="file" @change="(e) => handleFileChange(e, 'schedule')" accept=".csv" />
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

        <!-- sepoint.CSV -->
        <div class="upload-item">
          <label>
            2. 起讫点数据 (sepoint.CSV)
            <span class="status-badge" :class="{ valid: sepointValid === true, invalid: sepointValid === false }" v-if="sepointValid !== null">
              {{ sepointValid ? '✅ 校验通过' : '❌ 校验失败' }}
            </span>
          </label>
          <div class="file-input-wrapper" :class="{ 'is-valid': sepointValid === true, 'is-invalid': sepointValid === false }">
            <input type="file" @change="(e) => handleFileChange(e, 'sepoint')" accept=".csv" />
            <span class="file-name" v-if="sepointFile">{{ sepointFile.name }}</span>
            <span class="placeholder" v-else>点击选择文件...</span>
          </div>
          <!-- Errors -->
          <div class="error-list" v-if="sepointErrors.length > 0">
            <ul>
              <li v-for="(err, i) in sepointErrors" :key="i">{{ err }}</li>
            </ul>
          </div>
          <!-- Preview -->
          <div class="preview-section" v-if="sepointValid === true && sepointPreview.length > 0">
            <div class="preview-header">
              <span class="preview-title">数据预览（前 {{ sepointPreview.length }} 行）</span>
            </div>
            <div class="preview-table-wrapper">
              <table class="preview-table">
                <thead>
                  <tr>
                    <th v-for="col in sepointPreviewColumns" :key="col.prop" :style="{ width: col.width + 'px' }">{{ col.label }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="row in sepointPreview" :key="row._row">
                    <td v-for="col in sepointPreviewColumns" :key="col.prop">{{ row[col.prop] }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

      <div class="action-bar">
        <span class="hint-text" v-if="!canRun && (scheduleFile || sepointFile)">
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
          <span>总成本: {{ resultSummary.total_cost.toFixed(2) }}</span>
          <span>使用车辆: {{ resultSummary.routes_count }}</span>
          <span>未分配任务: {{ resultSummary.unassigned_tasks }}</span>
        </div>
        <div class="result-actions">
          <div class="export-btns">
            <button class="secondary-btn" @click="downloadResult('xlsx')">导出 Excel</button>
            <button class="secondary-btn" @click="downloadResult('csv')">导出 CSV</button>
          </div>
          <ViewToggle v-model="viewMode" />
        </div>
      </div>

      <!-- Gantt view -->
      <template v-if="viewMode === 'gantt'">
        <GanttChart
          v-if="ganttTasks.length > 0"
          height="480px"
          :resources="ganttResources"
          :tasks="ganttTasks"
          :date="REF_DATE"
        />
        <div v-else class="empty-placeholder" style="height:200px;display:flex;align-items:center;justify-content:center">
          <span style="color:#999">暂无甘特图数据</span>
        </div>
      </template>

      <!-- Table view -->
      <DataTable
        v-else
        :data="resultData"
        :columns="columns"
        :show-pagination="true"
      />
    </div>
  </div>
</template>

<style scoped lang="scss">
.shift-sequence-optimization {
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
