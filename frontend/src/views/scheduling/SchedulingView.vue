<script setup lang="ts">
import { ref, onMounted, computed, watch } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import FilterBar from '@/components/common/FilterBar.vue'
import ViewToggle from '@/components/common/ViewToggle.vue'
import GanttChart from '@/components/charts/GanttChart.vue'
import DataTable from '@/components/common/DataTable.vue'
import ImportDialog from '@/components/business/ImportDialog.vue'
import { getGanttData, getSchedulePlans, getRoutes, type GanttTask, type Resource } from '@/api/scheduling'

const loading = ref(false)
const viewMode = ref<'gantt' | 'table'>('gantt')
const filter = ref({
  planId: '',
  route: ''
})

const importVisible = ref(false)

const resources = ref<Resource[]>([])
const tasks = ref<GanttTask[]>([])

// Pagination state
const currentPage = ref(1)
const pageSize = ref(20)
const rawRoutes = ref<any[]>([])
const planOptions = ref<{label: string, value: string}[]>([])
const allPlans = ref<any[]>([])


const loadData = async () => {
  loading.value = true
  try {
    // 0. Get Routes for filter
    if (rawRoutes.value.length === 0) {
      try {
          const routesRes = await getRoutes() as any
          if (routesRes.data?.items) {
             rawRoutes.value = routesRes.data.items
          }
      } catch (e) {
          console.warn("Failed to load routes", e)
      }
    }

    // 1. Get available plans
    const plansRes = await getSchedulePlans() as any
    const plans = Array.isArray(plansRes) ? plansRes : (plansRes.data || [])
    allPlans.value = plans
    planOptions.value = plans.map((p: any) => ({
      label: p.name.replace(/^Operation /i, ''),
      value: p.id
    }))
    
    // Set default plan if not set
    if (!filter.value.planId && plans.length > 0) {
      filter.value.planId = plans[0].id
    }

    if (filter.value.planId) {
        const res = await getGanttData(filter.value.planId) as any
        // Backend returns { resources: [], tasks: [] } directly
        // And request.ts interceptor returns response.data
        // So res IS the { resources, tasks } object
        resources.value = res.resources || []
        tasks.value = res.tasks || []
    } else {
        resources.value = []
        tasks.value = []
    }
  } catch (error) {
    console.error("Failed to load data", error)
  } finally {
    loading.value = false
  }
}

// Get the date string for the currently selected plan
const selectedPlanDate = computed(() => {
  if (!filter.value.planId || allPlans.value.length === 0) return ''
  
  const plan = allPlans.value.find(p => p.id === filter.value.planId)
  if (!plan) return ''
  
  // 1. Dataset date
  if (plan.data_date) return plan.data_date
  
  // 2. Extract from name (e.g. "Operation 2025-12-08 (Imported)")
  const nameMatch = plan.name.match(/\d{4}-\d{2}-\d{2}/)
  if (nameMatch) return nameMatch[0]
  
  // 3. Fallback to created_at
  return plan.created_at ? plan.created_at.split('T')[0] : ''
})

// Log for debugging
watch(selectedPlanDate, (newDate) => {
    console.log('Selected Plan Date Changed:', newDate, 'for plan:', filter.value.planId)
})

// Dynamic route options based on loaded resources
const routeOptions = computed(() => {
  if (resources.value.length === 0) return []
  
  // Extract unique group values from resources (groups represent routes)
  const uniqueGroups = new Set(
    resources.value
      .map(r => r.group?.toString().trim())
      .filter(Boolean)
  )
  
  return Array.from(uniqueGroups).sort((a, b) => a!.localeCompare(b!, undefined, {numeric: true})).map(group => {
    // Attempt to map to original route name if available in rawRoutes
    const targetRoute = group!.toLowerCase()
    
    // Fallback: If no match found, just display the group string (e.g., "1", "101")
    // Sometimes route_no is "1路", sometimes just "1". Let's handle generic matching.
    const matchingRoute = rawRoutes.value.find(r => {
      if (!r.route_no) return false
      const rNo = r.route_no.toString().toLowerCase()
      // e.g. target="1", rNo="1" | target="1", rNo="1路" | target="1路", rNo="1"
      return rNo === targetRoute || 
             rNo === `${targetRoute}路` || 
             rNo.replace(/路/g, '') === targetRoute.replace(/路/g, '')
    })
    
    return {
      label: matchingRoute ? (matchingRoute.route_name || matchingRoute.route_no) : (group && group.includes('路') ? group : `${group}路`),
      value: group || ''
    }
  })
})

// Filtered data for the chart
const filteredResources = computed(() => {
  if (!filter.value.route) return resources.value
  
  const targetRoute = filter.value.route.toString().toLowerCase().replace(/路/g, '')
  return resources.value.filter(r => {
    if (!r.group) return false
    const group = r.group.toString().toLowerCase().replace(/路/g, '')
    // Match "1" with "1" securely
    return group === targetRoute
  })
})

const filteredTasks = computed(() => {
  const resourceIds = new Set(filteredResources.value.map(r => r.id))
  return tasks.value.filter(t => resourceIds.has(t.resourceId))
})

// Reset to page 1 when filter changes
watch(filteredTasks, () => {
  currentPage.value = 1
})

const pagedTasks = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return filteredTasks.value.slice(start, start + pageSize.value)
})

watch(() => filter.value.planId, (newId, oldId) => {
  // When the source data changes, clear selected dependent filters
  if (oldId && newId !== oldId) {
    filter.value.route = ''
    // Force a data reload when plan changes
    loadData()
  }
})

const filterItems = computed(() => [
  { key: 'planId', type: 'select' as const, placeholder: '来源数据', options: planOptions.value, width: '240px' },
  { key: 'route', type: 'select' as const, placeholder: '选择线路', options: routeOptions.value }
])

const handleSearch = () => {
  loadData()
}

// Table columns for list view
const tableColumns = [
  { prop: 'resourceId', label: '车辆编号', width: 120 },
  { prop: 'name', label: '任务名称', width: 180 },
  { prop: 'startTime', label: '开始时间', width: 180 },
  { prop: 'endTime', label: '结束时间', width: 180 }
]

onMounted(loadData)
</script>

<template>
  <div class="scheduling-view page-container">
    <div class="view-header">
      <div class="title-section">
        <h2 class="page-title">排班甘特图</h2>
        <span v-if="filter.planId" class="data-date-badge">
          数据日期: {{ selectedPlanDate }}
        </span>
      </div>
      <div class="actions">
        <el-button-group>
          <el-button type="primary" :icon="Plus" @click="importVisible = true">导入数据</el-button>
          <el-button type="primary" :icon="Plus">新建排班</el-button>
          <el-button>导出方案</el-button>
        </el-button-group>
      </div>
    </div>

    <div class="control-bar">
      <FilterBar
        :model-value="filter"
        :items="filterItems"
        @search="handleSearch"
      >
        <template #extra>
          <ViewToggle v-model="viewMode" />
        </template>
      </FilterBar>
    </div>

    <div class="view-content" v-loading="loading">
      <template v-if="viewMode === 'gantt'">
        <GanttChart
          v-if="filteredTasks.length > 0"
          height="650px"
          :resources="filteredResources"
          :tasks="filteredTasks"
          :date="selectedPlanDate"
        />
        <div v-else class="empty-chart-placeholder">
          <el-empty :description="filter.planId ? '该线路暂无排班数据' : '请选择来源数据'" />
        </div>
      </template>

      <template v-else>
        <DataTable
          :data="pagedTasks"
          :columns="tableColumns"
          :show-pagination="true"
          :total="filteredTasks.length"
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
        />
      </template>
    </div>
    <ImportDialog 
      v-model="importVisible"
      @success="loadData"
    />
  </div>
</template>

<style scoped lang="scss">
.scheduling-view {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;

  .empty-chart-placeholder {
    height: 650px;
    background: #FFFFFF;
    border-radius: $radius-lg;
    @include flex-center;
  }

  .view-header {
    @include flex-between;
    margin-bottom: $spacing-sm;
    
    .title-section {
      display: flex;
      align-items: baseline;
      gap: $spacing-md;

      .page-title {
        font-size: $font-size-2xl;
        font-weight: bold;
      }

      .data-date-badge {
        font-size: $font-size-sm;
        color: $color-text-secondary;
        background: $bg-page;
        padding: 4px 12px;
        border-radius: 999px;
        border: 1px solid $color-border;
      }
    }
  }

  .view-content {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: $spacing-md;
    min-height: 0;
  }
}
</style>
