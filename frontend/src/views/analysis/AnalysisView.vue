<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import LineChart from '@/components/charts/LineChart.vue'
import BarChart from '@/components/charts/BarChart.vue'
import { getPunctualityAnalysis, getStandbyAnalysis, getDeadheadAnalysis, getTravelAnalysis, getDriverTimeAnalysis, getAnalysisCompanies, getAnalysisFleets, getAnalysisDataSources } from '@/api/analysis'
import FilterBar from '@/components/common/FilterBar.vue'
import BoxplotChart from '@/components/charts/BoxplotChart.vue'

// Placeholder for future implementation of general analysis
// Currently effectively handled by Dashboard and SupplyDemand views
const activeTab = ref('quality') // Default to quality
const loading = ref(false)
const punctualityData = ref<any>({
  trend: { xAxis: [], series: [] },
  ranking: { xAxis: [], series: [] }
})
const standbyData = ref<any>({
  trend: { xAxis: [], series: [] },
  ranking: { xAxis: [], series: [] }
})
const deadheadData = ref<any>({
  trend: { xAxis: [], series: [] },
  ranking: { xAxis: [], series: [] }
})
const travelData = ref<any>({
  trend: { xAxis: [], series: [] },
  ranking: { xAxis: [], series: [] }
})
const driverTimeData = ref<any>({
  date: '',
  xAxis: [],
  series: []
})

const dataDateRange = ref('')

const updateDateRangeFromTrend = (xAxis: string[]) => {
  if (xAxis && xAxis.length > 0) {
    const start = xAxis[0] || ''
    const end = xAxis[xAxis.length - 1] || ''
    if (start && end) {
      dataDateRange.value = start === end ? start : `${start} 至 ${end}`
    } else {
      dataDateRange.value = start || end || ''
    }
  } else {
    dataDateRange.value = ''
  }
}

const filter = ref({
  company: '',
  fleet: '',
  dataSource: ''
})

const companyOptions = ref<any[]>([])
const fleetOptions = ref<any[]>([])
const dataSourceOptions = ref<any[]>([])

const loadFilterOptions = async () => {
  try {
    const [companies, sources] = await Promise.all([
      getAnalysisCompanies(),
      getAnalysisDataSources()
    ]) as any[]
    if (companies.code === 200) {
      companyOptions.value = companies.data.map((c: string) => ({ label: c, value: c }))
    }
    if (sources.code === 200) {
      dataSourceOptions.value = sources.data.map((s: string) => ({ label: s, value: s }))
    }
  } catch (error) {
    console.error('Failed to load filter options:', error)
  }
}

const loadFleets = async (company?: string) => {
  try {
    const res = await getAnalysisFleets({ company }) as any
    if (res.code === 200) {
      fleetOptions.value = res.data.map((f: string) => ({ label: f, value: f }))
    }
  } catch (error) {
    console.error('Failed to load fleets:', error)
  }
}

watch(() => filter.value.company, (newVal) => {
  filter.value.fleet = ''
  loadFleets(newVal)
})

const getQueryParams = () => {
    return {
        company: filter.value.company || undefined,
        fleet: filter.value.fleet || undefined,
        data_source: filter.value.dataSource || undefined
    }
}

const loadPunctualityData = async () => {
  loading.value = true
  try {
    const res = await getPunctualityAnalysis(getQueryParams()) as any
    if (res.code === 200) {
      punctualityData.value = res.data
      updateDateRangeFromTrend(res.data.trend.xAxis)
    }
  } catch (error) {
    console.error('Failed to load punctuality analysis:', error)
  } finally {
    loading.value = false
  }
}

const loadStandbyData = async () => {
  loading.value = true
  try {
    const res = await getStandbyAnalysis(getQueryParams()) as any
    if (res.code === 200) {
      standbyData.value = res.data
      updateDateRangeFromTrend(res.data.trend.xAxis)
    }
  } catch (error) {
    console.error('Failed to load standby analysis:', error)
  } finally {
    loading.value = false
  }
}

const loadDeadheadData = async () => {
  loading.value = true
  try {
    const res = await getDeadheadAnalysis(getQueryParams()) as any
    if (res.code === 200) {
        deadheadData.value = res.data
        updateDateRangeFromTrend(res.data.trend.xAxis)
    }
  } catch (error) {
    console.error('Failed to load deadhead analysis:', error)
  } finally {
    loading.value = false
  }
}

const loadTravelData = async () => {
  loading.value = true
  try {
    const res = await getTravelAnalysis(getQueryParams()) as any
    if (res.code === 200) {
        travelData.value = res.data
        updateDateRangeFromTrend(res.data.trend.xAxis)
    }
  } catch (error) {
    console.error('Failed to load travel analysis:', error)
  } finally {
    loading.value = false
  }
}

const loadDriverTimeData = async () => {
  loading.value = true
  try {
    const res = await getDriverTimeAnalysis(getQueryParams()) as any
    if (res.code === 200) {
        const rawSeries = res.data.series
        driverTimeData.value = {
            date: res.data.date,
            xAxis: res.data.xAxis,
            series: [{
                name: '扶轮时间分布',
                data: rawSeries,
                color: '#8b5cf6'
            }]
        }
        dataDateRange.value = res.data.date
    } else {
        driverTimeData.value = { date: '', xAxis: [], series: [] }
    }
  } catch (error) {
    console.error('Failed to load driver time analysis:', error)
  } finally {
    loading.value = false
  }
}

const handleReset = () => {
  filter.value = {
    company: '',
    fleet: '',
    dataSource: ''
  }
  handleSearch()
}

const handleSearch = () => {
  if (activeTab.value === 'quality') loadPunctualityData()
  else if (activeTab.value === 'efficiency') loadStandbyData()
  else if (activeTab.value === 'deadhead') loadDeadheadData()
  else if (activeTab.value === 'travel') loadTravelData()
  else if (activeTab.value === 'driver') loadDriverTimeData()
}

watch(activeTab, (val) => {
  if (val === 'quality') {
    loadPunctualityData()
  } else if (val === 'efficiency') {
    loadStandbyData()
  } else if (val === 'deadhead') {
    loadDeadheadData()
  } else if (val === 'travel') {
    loadTravelData()
  } else if (val === 'driver') {
    loadDriverTimeData()
  }
})

onMounted(async () => {
  await loadFilterOptions()
  await loadFleets()
  if (activeTab.value === 'quality') {
    loadPunctualityData()
  } else if (activeTab.value === 'efficiency') {
    loadStandbyData()
  }
})
</script>

<template>
  <div class="analysis-view page-container" v-loading="loading">
    <div class="view-header">
      <div class="header-left">
        <h2 class="page-title">运营指标综合分析</h2>
        <el-tag v-if="dataDateRange" type="info" effect="plain" class="data-date-tag">
          数据日期: {{ dataDateRange }}
        </el-tag>
      </div>
    </div>

    <FilterBar
      :model-value="filter"
      :items="[
        { key: 'company', type: 'select', placeholder: '选择分公司', options: companyOptions },
        { key: 'fleet', type: 'select', placeholder: '选择车队', options: fleetOptions },
        { key: 'dataSource', type: 'select', placeholder: '数据版本', options: dataSourceOptions }
      ]"
      @search="handleSearch"
      @reset="handleReset"
    />
    
    <div class="common-card">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="效率分析 (车辆待班)" name="efficiency">
          <div class="charts-grid" v-if="activeTab === 'efficiency'">
            <div class="chart-item">
              <h3 class="chart-title">待班时长占比每日趋势</h3>
              <LineChart
                height="350px"
                :x-axis-data="standbyData.trend.xAxis"
                :series="standbyData.trend.series"
              />
            </div>
            <div class="chart-item">
              <h3 class="chart-title">线路待班时长占比排名 (Top 10)</h3>
              <BarChart
                height="350px"
                :x-axis-data="standbyData.ranking.xAxis"
                :series="standbyData.ranking.series"
              />
            </div>
          </div>
        </el-tab-pane>
        
        <el-tab-pane label="行车分析 (时间/距离)" name="travel">
            <div class="charts-grid" v-if="activeTab === 'travel'">
                <div class="chart-item">
                    <h3 class="chart-title">行程指标每日趋势 (距离 & 时间)</h3>
                    <LineChart
                        height="350px"
                        :x-axis-data="travelData.trend.xAxis"
                        :series="travelData.trend.series"
                    />
                </div>
                <div class="chart-item">
                    <h3 class="chart-title">线路平均行程距离排名 (Top 10)</h3>
                    <BarChart
                        height="350px"
                        :x-axis-data="travelData.ranking.xAxis"
                        :series="travelData.ranking.series"
                    />
                </div>
            </div>
        </el-tab-pane>

        <el-tab-pane label="空驶分析 (时间/距离)" name="deadhead">
            <div class="charts-grid" v-if="activeTab === 'deadhead'">
                <div class="chart-item">
                    <h3 class="chart-title">空驶指标每日趋势 (距离 & 时间)</h3>
                    <LineChart
                        height="350px"
                        :x-axis-data="deadheadData.trend.xAxis"
                        :series="deadheadData.trend.series"
                    />
                </div>
                <div class="chart-item">
                    <h3 class="chart-title">线路平均空驶距离排名 (Top 10)</h3>
                    <BarChart
                        height="350px"
                        :x-axis-data="deadheadData.ranking.xAxis"
                        :series="deadheadData.ranking.series"
                    />
                </div>
            </div>
        </el-tab-pane>

        <el-tab-pane label="驾驶员分析 (扶轮时长)" name="driver">
            <div class="charts-grid" v-if="activeTab === 'driver'" style="grid-template-columns: 1fr;">
                <div class="chart-item">
                    <h3 class="chart-title">各线路驾驶员扶轮时长分布 (K线箱体图)</h3>
                    <BoxplotChart
                        height="450px"
                        :x-axis-data="driverTimeData.xAxis"
                        :series="driverTimeData.series"
                    />
                </div>
            </div>
        </el-tab-pane>

        <el-tab-pane label="服务质量 (准点率)" name="quality">
          <div class="charts-grid" v-if="activeTab === 'quality'">
            <div class="chart-item">
              <h3 class="chart-title">准点率每日趋势</h3>
              <LineChart
                height="350px"
                :x-axis-data="punctualityData.trend.xAxis"
                :series="punctualityData.trend.series"
              />
            </div>
            <div class="chart-item">
              <h3 class="chart-title">线路准点率排名 (Top 10)</h3>
              <BarChart
                height="350px"
                :x-axis-data="punctualityData.ranking.xAxis"
                :series="punctualityData.ranking.series"
              />
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>

<style scoped lang="scss">
.analysis-view {
  .view-header {
    margin-bottom: $spacing-md;
    
    .header-left {
      display: flex;
      align-items: center;
      gap: $spacing-md;
      
      .page-title {
        font-size: $font-size-2xl;
        font-weight: bold;
        margin: 0;
      }
      
      .data-date-tag {
        font-size: $font-size-sm;
      }
    }
  }

  .empty-placeholder {
    padding: 40px;
    text-align: center;
    color: $color-text-tertiary;
  }
  
  .charts-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: $spacing-lg;
    margin-top: $spacing-md;
    
    .chart-item {
      background: $bg-card;
      border-radius: $radius-md;
      padding: $spacing-md;
      
      .chart-title {
        font-size: $font-size-lg;
        font-weight: 500;
        margin-bottom: $spacing-md;
        color: $color-text-primary;
        padding-left: $spacing-xs;
        border-left: 4px solid $color-success;
      }
    }
  }
}
</style>
