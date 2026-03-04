<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { Van, Timer, Odometer, DataAnalysis, Download, Refresh } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import KpiCard from '@/components/common/KpiCard.vue'
import LineChart from '@/components/charts/LineChart.vue'
import BarChart from '@/components/charts/BarChart.vue'
import PieChart from '@/components/charts/PieChart.vue'
import { getDashboardData, getPunctualityDetail, importPunctualityData } from '@/api/dashboard'

// 导入更新
const importing = ref(false)
const handleImportPunctuality = async () => {
  importing.value = true
  try {
    const res = await importPunctualityData() as any
    if (res.code === 200) {
      ElMessage.success(res.data.message)
      // 重新加载详情
      await openPunctualityDetail()
      // 重新加载 Dashboard 数据（更新准点率 KPI）
      await loadData()
    } else {
      ElMessage.error(res.message || '导入失败')
    }
  } catch (error) {
    ElMessage.error('导入请求失败')
    console.error(error)
  } finally {
    importing.value = false
  }
}

// ... existing script ...

const router = useRouter()
const loading = ref(true)
const dashboardData = ref<any>(null)

// 三类数据日期
const dataDates = computed(() => dashboardData.value?.data_dates || {
  vehicle_ledger: '未导入',
  operation_detail: '未导入',
  schedule: '未导入',
  passenger_flow: '未导入'
})

// 准点率详情弹窗
const showPunctualityDialog = ref(false)
const punctualityLoading = ref(false)
const punctualityDetail = ref<any>({ list: [], summary: {} })

const loadData = async () => {
  loading.value = true
  try {
    const res = await getDashboardData()
    dashboardData.value = res.data
  } finally {
    loading.value = false
  }
}

const goToVehicleManagement = () => {
  router.push('/data')
}

// 打开准点率详情弹窗
const openPunctualityDetail = async () => {
  showPunctualityDialog.value = true
  punctualityLoading.value = true
  try {
    const res = await getPunctualityDetail()
    punctualityDetail.value = res.data || { list: [], summary: {} }
  } catch (error) {
    console.error('Failed to load punctuality detail:', error)
  } finally {
    punctualityLoading.value = false
  }
}

// 导出Excel
const exportToExcel = () => {
  const list = punctualityDetail.value.list || []
  if (list.length === 0) return
  
  // 构建CSV内容
  const headers = ['线路', '总趟次', '准点趟次', '准点率(%)', '统计天数', '日期范围']
  const rows = list.map((item: any) => [
    item.route_no,
    item.total_trips,
    item.on_time_trips,
    item.punctuality_rate,
    item.days,
    item.date_range
  ])
  
  // 添加汇总行
  const summary = punctualityDetail.value.summary
  rows.push(['合计', summary.total_trips, summary.on_time_trips, summary.avg_punctuality, '-', summary.date_range])
  
  const csvContent = [headers.join(','), ...rows.map((r: any) => r.join(','))].join('\n')
  
  // 添加BOM以支持中文
  const BOM = '\uFEFF'
  const blob = new Blob([BOM + csvContent], { type: 'text/csv;charset=utf-8;' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = `准点率详情_${new Date().toISOString().split('T')[0]}.csv`
  link.click()
}

onMounted(loadData)
</script>

<template>
  <div class="dashboard-view page-container" v-loading="loading">
    <!-- Header -->
    <div class="view-header">
      <h2 class="page-title">运营数据看板</h2>
      <div class="actions">
        <el-button type="primary" @click="loadData">刷新数据</el-button>
      </div>
    </div>

    <template v-if="dashboardData">
      <!-- Data Date Info -->
      <div class="data-date-info">
        <el-tag type="info">车辆台账: {{ dataDates.vehicle_ledger }}</el-tag>
        <el-tag type="info">单车运营明细: {{ dataDates.operation_detail }}</el-tag>
        <el-tag type="info">排班明细: {{ dataDates.schedule }}</el-tag>
        <el-tag type="info">客流数据: {{ dataDates.passenger_flow }}</el-tag>
      </div>
      
      <!-- KPI Cards -->
      <div class="kpi-row">
        <KpiCard
          title="可用车辆"
          :value="dashboardData.kpi.available"
          :icon="Van"
          color="success"
          @click="goToVehicleManagement"
          style="cursor: pointer"
        />
        <KpiCard
          title="运营车辆"
          :value="dashboardData.kpi.operating"
          :icon="Odometer"
          color="primary"
          @click="goToVehicleManagement"
          style="cursor: pointer"
        />
        <KpiCard
          title="维保车辆"
          :value="dashboardData.kpi.maintenance"
          :icon="Van"
          color="warning"
          @click="goToVehicleManagement"
          style="cursor: pointer"
        />
        <KpiCard
          :title="`班次总量`"
          :value="dashboardData.kpi.shifts"
          :icon="Timer"
          color="primary"
        />
        <KpiCard
          title="准点率"
          :value="dashboardData.kpi.punctuality + '%'"
          :icon="DataAnalysis"
          color="success"
          @click="openPunctualityDetail"
          style="cursor: pointer"
        />
      </div>

      <!-- Main Charts Row -->
      <div class="charts-row">
        <!-- Trend Chart -->
        <div class="chart-col main">
          <div class="common-card">
            <h3 class="card-title">日均客流趋势分析</h3>
            <template v-if="dashboardData.trends_status === 'has_data'">
              <LineChart
                height="350px"
                :x-axis-data="dashboardData.trends.xAxis"
                :series="dashboardData.trends.series"
              />
            </template>
            <div v-else class="no-data-message">
              <el-empty :description="dashboardData.trends_status" />
            </div>
          </div>
        </div>
        
        <!-- Pie Chart -->
        <div class="chart-col side">
          <div class="common-card">
            <h3 class="card-title">车辆状态分布</h3>
            <PieChart
              height="350px"
              :data="dashboardData.status"
              doughnut
            />
          </div>
        </div>
      </div>

      <!-- Bottom Charts Row -->
      <div class="charts-row">
        <div class="chart-col full">
          <div class="common-card">
            <h3 class="card-title">线路客流排行 (Top 10)</h3>
            <template v-if="dashboardData.rank_status === 'has_data'">
              <BarChart
                height="300px"
                :x-axis-data="dashboardData.rank.xAxis"
                :series="dashboardData.rank.series"
              />
            </template>
            <div v-else class="no-data-message">
              <el-empty :description="dashboardData.rank_status" />
            </div>
          </div>
        </div>
      </div>
    </template>
    <!-- 准点率详情弹窗 -->
    <el-dialog
      v-model="showPunctualityDialog"
      title="各线路准点率详情"
      width="800px"
      :close-on-click-modal="false"
    >
      <div v-loading="punctualityLoading">
        <!-- 汇总信息 -->
        <div class="punctuality-summary" v-if="punctualityDetail.summary">
          <el-tag type="info">
            统计日期: {{ punctualityDetail.summary.date_range }}
          </el-tag>
          <el-tag type="success">
            平均准点率: {{ punctualityDetail.summary.avg_punctuality }}%
          </el-tag>
          <el-tag>
            总趟次: {{ punctualityDetail.summary.total_trips }}
          </el-tag>
        </div>
        
        <!-- 详情表格 -->
        <el-table :data="punctualityDetail.list" style="width: 100%; margin-top: 16px" max-height="400">
          <el-table-column prop="route_no" label="线路" width="100" />
          <el-table-column prop="total_trips" label="总趟次" width="100" />
          <el-table-column prop="on_time_trips" label="准点趟次" width="100" />
          <el-table-column prop="punctuality_rate" label="准点率(%)" width="120">
            <template #default="{ row }">
              <el-tag :type="row.punctuality_rate >= 95 ? 'success' : row.punctuality_rate >= 90 ? 'warning' : 'danger'">
                {{ row.punctuality_rate }}%
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="days" label="统计天数" width="100" />
          <el-table-column prop="date_range" label="日期范围" min-width="150" />
        </el-table>
      </div>
      
      <template #footer>
        <el-button @click="showPunctualityDialog = false">关闭</el-button>
        <el-button type="warning" :icon="Refresh" @click="handleImportPunctuality" :loading="importing">
          更新全部
        </el-button>
        <el-button type="primary" :icon="Download" @click="exportToExcel" :disabled="punctualityDetail.list.length === 0">
          导出Excel
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped lang="scss">
.dashboard-view {
  display: flex;
  flex-direction: column;
  gap: $spacing-lg;

  .view-header {
    @include flex-between;
    
    .page-title {
      font-size: $font-size-2xl;
      font-weight: bold;
      color: $color-text-primary;
    }
  }
  
  .data-date-info {
    display: flex;
    gap: $spacing-md;
  }

  .kpi-row {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: $spacing-lg;
  }

  .charts-row {
    display: flex;
    gap: $spacing-lg;
    
    .chart-col {
      &.main { flex: 2; }
      &.side { flex: 1; }
      &.full { flex: 1; }
    }
  }
  
  .card-title {
    font-size: $font-size-lg;
    font-weight: 600;
    margin-bottom: $spacing-md;
    color: $color-text-secondary;
  }
}
</style>
