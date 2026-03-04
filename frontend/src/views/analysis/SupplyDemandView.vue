<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import FilterBar from '@/components/common/FilterBar.vue'
import SupplyDemandChart from '@/components/charts/SupplyDemandChart.vue'
import DataTable from '@/components/common/DataTable.vue'
import { getSupplyDemandData, getOptimizationResult, getAnalysisRoutes, getSupplyDemandMatching, calculateSupplyDemandMatching, calculateOptimizationResult } from '@/api/analysis'
import { ElButton, ElMessage, ElMessageBox } from 'element-plus'
import { Download, Refresh } from '@element-plus/icons-vue'

const loading = ref(false)
const chartData = ref<any>({ xAxis: [], supply: [], demand: [] })
const tableData = ref<any[]>([])
const optimizationData = ref<any[]>([])
const matchingData = ref<any[]>([])
const routeOptions = ref<any[]>([])
const filter = ref({
  route: '',
  dateRange: []
})

// Pagination State
const optimPage = ref(1)
const optimPageSize = ref(10)

const matchingPage = ref(1)
const matchingPageSize = ref(10)

// Merged Data: combine optimizationData with tableData
const mergedData = computed(() => {
    // Create a map from tableData by route number
    const detailMap: Record<string, any> = {}
    for (const item of tableData.value) {
        detailMap[item.route] = item
    }
    
    // Merge into optimizationData
    return optimizationData.value.map(opt => {
        const detail = detailMap[opt.route_no] || {}
        return {
            ...opt,
            totalPax: detail.totalPax ?? 0,
            avgLoad: detail.avgLoad ?? 0
        }
    })
})

// Paginated merged data
const paginatedMergedData = computed(() => {
    const start = (optimPage.value - 1) * optimPageSize.value
    const end = start + optimPageSize.value
    return mergedData.value.slice(start, end)
})

// Paginated matching data
const paginatedMatchingData = computed(() => {
    const start = (matchingPage.value - 1) * matchingPageSize.value
    const end = start + matchingPageSize.value
    return matchingData.value.slice(start, end)
})

// Merged columns definition
const mergedColumns = [
    { prop: 'route_name', label: '线路', width: 150 },
    { prop: 'current_vehicle_count', label: '当前配车', width: 100 },
    { prop: 'current_headway', label: '发车间隔(分)', width: 110 },
    { prop: 'peak_load_factor', label: '高峰满载率', width: 110 },
    { prop: 'totalPax', label: '总客流', width: 100 },
    { prop: 'avgLoad', label: '平均满载率', width: 100 },
    { prop: 'elasticity_coef', label: '弹性系数', width: 100 },
    { prop: 'marginal_benefit', label: '边际收益', width: 100 },
    { prop: 'suggestion', label: '优化建议', width: 120 },
]

// Matching columns definition
const matchingColumns = [
    { prop: 'route_name', label: '线路', width: 150 },
    { prop: 'direction', label: '方向', width: 80 },
    { prop: 'day_type', label: '日期类型', width: 100 },
    { prop: 'peak_start_time', label: '高峰开始', width: 100 },
    { prop: 'peak_end_time', label: '高峰结束', width: 100 },
    { prop: 'peak_load_factor', label: '高峰满载率', width: 110 },
    { prop: 'supply_demand_gap', label: '供需缺口', width: 110 },
    { prop: 'pax_volume', label: '高峰客流', width: 100 },
    { prop: 'supply_volume', label: '高峰供给', width: 100 },
]

// Export to CSV
const exportToCSV = () => {
    if (mergedData.value.length === 0) {
        ElMessage.warning('没有数据可导出')
        return
    }
    
    const headers = mergedColumns.map(c => c.label)
    const rows = mergedData.value.map(row => 
        mergedColumns.map(c => row[c.prop] ?? '')
    )
    
    let csvContent = '\uFEFF' // BOM for Excel
    csvContent += headers.join(',') + '\n'
    rows.forEach(r => {
        csvContent += r.join(',') + '\n'
    })
    
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = '线路配车优化分析.csv'
    link.click()
    URL.revokeObjectURL(link.href)
    ElMessage.success('导出成功')
}

// Export Matching Table to CSV
const exportMatchingToCSV = () => {
    if (matchingData.value.length === 0) {
        ElMessage.warning('没有数据可导出')
        return
    }
    
    const headers = matchingColumns.map(c => c.label)
    const rows = matchingData.value.map(row => 
        matchingColumns.map(c => row[c.prop] ?? '')
    )
    
    let csvContent = '\uFEFF' // BOM for Excel
    csvContent += headers.join(',') + '\n'
    rows.forEach(r => {
        csvContent += r.join(',') + '\n'
    })
    
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = '线路供需匹配分析(时刻表).csv'
    link.click()
    URL.revokeObjectURL(link.href)
    ElMessage.success('导出成功')
}

const handleCalculate = async () => {
    try {
        await ElMessageBox.confirm('这将会重新计算所有线路的供需匹配指标（基于后端配置的数据源），耗时可能较长，是否继续？', '确认计算', {
            confirmButtonText: '开始计算',
            cancelButtonText: '取消',
            type: 'warning'
        })
        
        loading.value = true
        const res = await calculateSupplyDemandMatching() as any
        if (res.code === 200) {
            ElMessage.success(res.data.message || '计算成功')
            loadData()
        } else {
            ElMessage.error(res.message || '计算失败')
        }
    } catch (e) {
        if (e !== 'cancel') {
             console.error("Calculation failed", e)
             ElMessage.error("计算请求失败")
        }
    } finally {
        if (loading.value) loading.value = false
    }
}

const handleCalculateOptimization = async () => {
    try {
        await ElMessageBox.confirm('这将会重新计算线路运营指标（配车用），耗时可能较长，是否继续？', '确认计算', {
            confirmButtonText: '开始计算',
            cancelButtonText: '取消',
            type: 'warning'
        })
        
        loading.value = true
        const res = await calculateOptimizationResult() as any
        if (res.code === 200) {
            ElMessage.success(res.data.message || '计算成功')
            loadData()
        } else {
            ElMessage.error(res.message || '计算失败')
        }
    } catch (e) {
        if (e !== 'cancel') {
             console.error("Calculation failed", e)
             ElMessage.error("计算请求失败")
        }
    } finally {
        if (loading.value) loading.value = false
    }
}

const loadRoutes = async () => {
    try {
        const res = await getAnalysisRoutes() as any
        if (res.code === 200) {
            const routes = res.data.map((r: any) => ({
                label: r.route_name ? `${r.route_name} (${r.route_no})` : r.route_no,
                value: r.route_no
            }))
            routeOptions.value = [{ label: '全部线路', value: '' }, ...routes]
        }
    } catch (e) {
        console.error("Failed to load routes", e)
    }
}

const loadData = async () => {
  loading.value = true
  try {
    const params: any = { route: filter.value.route }
    if (filter.value.dateRange && filter.value.dateRange.length === 2) {
        const [start, end] = filter.value.dateRange
        if (start && end) {
            params.start_date = typeof start === 'string' ? start : (start as any).toISOString().split('T')[0]
            params.end_date = typeof end === 'string' ? end : (end as any).toISOString().split('T')[0]
        }
    }

    const res = await getSupplyDemandData(params) as any
    if (res.code === 200) {
        chartData.value = res.data.chart
        tableData.value = res.data.items
    }
    
    const optRes = await getOptimizationResult(params) as any
    if (optRes.code === 200) {
        optimizationData.value = optRes.data
    }

    const matchingRes = await getSupplyDemandMatching(params) as any
    if (matchingRes.code === 200) {
        matchingData.value = matchingRes.data
    }
  } catch (e) {
    console.error("Failed to load data", e)
    ElMessage.error("获取数据失败")
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
    await loadRoutes()
    loadData()
})
</script>

<template>
  <div class="supply-demand-view page-container">
    <h2>客流供需分析</h2>
    
    <FilterBar
      :model-value="filter"
      :items="[
        { key: 'route', type: 'select', placeholder: '选择线路', options: routeOptions },
        { key: 'dateRange', type: 'daterange', placeholder: '选择日期范围' }
      ]"
      @search="loadData"
    />

    <div class="content-wrapper">
      <div class="common-card chart-section">
        <div style="display: flex; justify-content: space-between; align-items: center;">
            <h3>时段供需对比 (供给=总运力, 需求=总客流)</h3>
            <span style="font-size: 0.9em; color: #666;">数据日期: 2026-01-08 至 2026-01-22</span>
        </div>
        <SupplyDemandChart
          height="400px"
          :x-axis-data="chartData.xAxis"
          :supply-data="chartData.supply"
          :demand-data="chartData.demand"
        />
      </div>

      <div class="table-section">
        <div style="display: flex; justify-content: space-between; align-items: center;">
            <div style="display: flex; align-items: center; gap: 12px;">
                <h3>线路运营指标（配车用）</h3>
                <span style="font-size: 0.85em; color: #888;">客流: 2026.01.08-22 | 供给: 排班计划/运营(2025.12) | 台账: 2025.12.10</span>
            </div>
            <div>
                <ElButton type="primary" :icon="Download" @click="exportToCSV" style="margin-right: 10px;">导出CSV</ElButton>
                <ElButton type="primary" :icon="Refresh" @click="handleCalculateOptimization" :loading="loading">计算指标</ElButton>
            </div>
        </div>
        <DataTable
            :data="paginatedMergedData"
            :columns="mergedColumns"
            :loading="loading"
            :total="mergedData.length"
            v-model:current-page="optimPage"
            v-model:page-size="optimPageSize"
        />
      </div>

      <div class="table-section">
        <div style="display: flex; justify-content: space-between; align-items: center;">
            <div style="display: flex; align-items: center; gap: 12px;">
                <h3>线路供需匹配分析表（时刻表用）</h3>
                <span style="font-size: 0.85em; color: #888;">客流: 2025.08.08-14 | 台账: 2025.10.15 | 运营: 2025.08</span>
            </div>
            <div>
                <ElButton type="primary" :icon="Download" @click="exportMatchingToCSV" style="margin-right: 10px;">导出CSV</ElButton>
                <ElButton type="primary" :icon="Refresh" @click="handleCalculate" :loading="loading">计算指标</ElButton>
            </div>
        </div>
        <DataTable
            :data="paginatedMatchingData"
            :columns="matchingColumns"
            :loading="loading"
            :total="matchingData.length"
            v-model:current-page="matchingPage"
            v-model:page-size="matchingPageSize"
        />
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.supply-demand-view {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;
  
  .content-wrapper {
    display: flex;
    flex-direction: column;
    gap: $spacing-lg;
    
    .chart-section {
      padding: $spacing-md;
    }
    
    .table-section {
      display: flex;
      flex-direction: column;
      gap: $spacing-sm;
    }
  }
}
</style>
