```
<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import DataTable from '@/components/common/DataTable.vue'
import { getDatasets, uploadDataset, deleteDataset, type DataSet, type DataSetListResponse } from '@/api/datasets'
import { getVehicles, updateVehicleStatus, type Vehicle } from '@/api/vehicles'
import { getDrivers, type Driver } from '@/api/drivers'
import { getStations, type Station } from '@/api/stations'
import { getDepots, type Depot } from '@/api/depots'
import { getRoutes, type Route, type RouteListResponse } from '@/api/routes'

const activeTab = ref('datasets')
const loading = ref(false)
const filter = ref({ file_type: '' })

// Generic Pagination State Helper
const usePagination = () => {
  const currentPage = ref(1)
  const pageSize = ref(10)
  const total = ref(0)
  return { currentPage, pageSize, total }
}

// Datasets State
const datasets = ref<DataSet[]>([])
const datasetsPagination = usePagination()
const uploadVisible = ref(false)
const uploadForm = ref({
  name: '',
  file_type: 'ticket_data',
  description: '',
  data_date: '',
  file: null as File | null
})
const uploadLoading = ref(false)

// Vehicles State
const vehicles = ref<Vehicle[]>([])
const vehiclesPagination = usePagination()
const vehicleFilter = ref({ vehicle_no: '', status: '' })

// Drivers State
const drivers = ref<Driver[]>([])
const driversPagination = usePagination()
const driverFilter = ref({ name: '', employee_id: '' })

// Stations State
const stations = ref<Station[]>([])
const stationsPagination = usePagination()
const stationFilter = ref({ station_name: '', route_no: '' })

// Depots State
const depots = ref<Depot[]>([])
const depotsPagination = usePagination()
const depotFilter = ref({ name: '' })

// Routes State
const routes = ref<Route[]>([])
const routesPagination = usePagination()
const routeFilter = ref({ company: '' })

const fileTypes = [
  { label: '票卡数据 (刷卡/扫码/银联)', value: 'ticket_data' },
  { label: '十五分钟上下客', value: 'pax_15min' },
  { label: '单车运营明细 (实际)', value: 'operation_detail' },
  { label: '排班明细 (计划)', value: 'schedule_plan' },
  { label: '线路台账', value: 'route_info' },
  { label: '车辆台账', value: 'vehicle_info' },
  { label: '站点台账', value: 'station_info' },
  { label: '驾驶员信息', value: 'driver_info' },
  { label: '车辆场站对应', value: 'depot_info' }
]

const vehicleStatuses = [
  { label: '可用', value: 'available' },
  { label: '运营中', value: 'operating' },
  { label: '维保', value: 'maintenance' },
  { label: '故障', value: 'fault' }
]

const columns = [
  { prop: 'name', label: '数据集名称', width: 220 },
  { prop: 'file_type', label: '数据类型', width: 140, slot: 'file_type' },
  { prop: 'data_date', label: '数据日期', width: 120 },
  { prop: 'original_filename', label: '原始文件名', width: 220 },
  { prop: 'file_size', label: '大小', width: 100, slot: 'file_size' },
  { prop: 'created_at', label: '上传时间', width: 160 },
  { prop: 'action', label: '操作', width: 120, fixed: 'right' as const, slot: 'action' }
]

const vehicleColumns = [
  { prop: 'vehicle_no', label: '自编号', width: 120 },
  { prop: 'vehicle_type', label: '车型', width: 120 },
  { prop: 'capacity', label: '核定载客', width: 100 },
  { prop: 'company', label: '所属公司', width: 200 },
  { prop: 'fleet', label: '所属车队', width: 150 },
  { prop: 'status', label: '状态', width: 100, slot: 'status' },
  { prop: 'action', label: '操作', width: 150, fixed: 'right' as const, slot: 'action' }
]

const driverColumns = [
  { prop: 'employee_id', label: '工号', width: 120 },
  { prop: 'name', label: '姓名', width: 120 },
  { prop: 'phone', label: '联系电话', width: 150 },
  { prop: 'company', label: '所属公司', width: 200 },
  { prop: 'fleet', label: '所属车队', width: 150 },
  { prop: 'status', label: '状态', width: 100, slot: 'status' }
]

const stationColumns = [
  { prop: 'station_name', label: '站点名称', width: 200 },
  { prop: 'route_no', label: '线路名称', width: 120 },
  { prop: 'station_order', label: '站序', width: 80 }
]

const depotColumns = [
  { prop: 'name', label: '场站名称', width: 200 },
  { prop: 'service_routes', label: '服务线路', minWidth: 300 }
]

const routeColumns = [
  { prop: 'route_no', label: '线路编号', width: 100 },
  { prop: 'route_name', label: '线路名称', width: 120 },
  { prop: 'company', label: '所属公司', width: 150 },
  { prop: 'fleet', label: '所属车队', width: 120 },
  { prop: 'route_type', label: '运营类型', width: 150 },
  { prop: 'line_status', label: '线路状态', width: 100 },
  { prop: 'start_station', label: '上行起点', width: 120 },
  { prop: 'end_station', label: '上行终点', width: 120 },
  { prop: 'upstream_length', label: '上行里程(km)', width: 120 },
  { prop: 'down_length', label: '下行里程(km)', width: 120 }
]

const loadDatasets = async () => {
  loading.value = true
  try {
    // Client-side pagination for datasets
    const res = (await getDatasets(filter.value.file_type ? { file_type: filter.value.file_type } : undefined)) as unknown as DataSetListResponse
    datasets.value = res.datasets
    datasetsPagination.total.value = res.datasets.length
  } catch (error) {
    ElMessage.error('加载数据集失败')
  } finally {
    loading.value = false
  }
}

const loadRoutes = async () => {
  loading.value = true
  try {
    const skip = (routesPagination.currentPage.value - 1) * routesPagination.pageSize.value
    const limit = routesPagination.pageSize.value
    const params: any = { skip, limit }
    if (routeFilter.value.company) params.company = routeFilter.value.company
    
    const res = (await getRoutes(params)) as unknown as RouteListResponse
    if (res.code === 200) {
      routes.value = res.data.items
      routesPagination.total.value = res.data.total
    }
  } catch (error) {
    ElMessage.error('加载线路列表失败')
  } finally {
    loading.value = false
  }
}

const loadVehicles = async () => {
  loading.value = true
  try {
    const skip = (vehiclesPagination.currentPage.value - 1) * vehiclesPagination.pageSize.value
    const limit = vehiclesPagination.pageSize.value
    const params: any = { skip, limit }
    if (vehicleFilter.value.vehicle_no) params.vehicle_no = vehicleFilter.value.vehicle_no
    if (vehicleFilter.value.status) params.status = vehicleFilter.value.status
    
    const res = await getVehicles(params) as unknown as Vehicle[]
    vehicles.value = res
    // Note: Backend doesn't return total count yet, setting a placeholder to allow pagination interaction
    vehiclesPagination.total.value = 1000 
  } catch (error) {
    ElMessage.error('加载车辆列表失败')
  } finally {
    loading.value = false
  }
}

const loadDrivers = async () => {
  loading.value = true
  try {
    const skip = (driversPagination.currentPage.value - 1) * driversPagination.pageSize.value
    const limit = driversPagination.pageSize.value
    const params: any = { skip, limit }
    if (driverFilter.value.name) params.name = driverFilter.value.name
    if (driverFilter.value.employee_id) params.employee_id = driverFilter.value.employee_id
    
    const res = await getDrivers(params) as unknown as Driver[]
    drivers.value = res
    driversPagination.total.value = 1000 // Placeholder
  } catch (error) {
    ElMessage.error('加载驾驶员列表失败')
  } finally {
    loading.value = false
  }
}

const loadStations = async () => {
  loading.value = true
  try {
    const skip = (stationsPagination.currentPage.value - 1) * stationsPagination.pageSize.value
    const limit = stationsPagination.pageSize.value
    const params: any = { skip, limit }
    if (stationFilter.value.station_name) params.station_name = stationFilter.value.station_name
    if (stationFilter.value.route_no) params.route_no = stationFilter.value.route_no
    
    const res = await getStations(params) as unknown as Station[]
    stations.value = res
    stationsPagination.total.value = 1000 // Placeholder
  } catch (error) {
    ElMessage.error('加载站点列表失败')
  } finally {
    loading.value = false
  }
}

const loadDepots = async () => {
  loading.value = true
  try {
    const skip = (depotsPagination.currentPage.value - 1) * depotsPagination.pageSize.value
    const limit = depotsPagination.pageSize.value
    const params: any = { skip, limit }
    if (depotFilter.value.name) params.name = depotFilter.value.name
    
    const res = await getDepots(params) as unknown as Depot[]
    depots.value = res
    depotsPagination.total.value = 1000 // Placeholder
  } catch (error) {
    ElMessage.error('加载场站列表失败')
  } finally {
    loading.value = false
  }
}

const handleFileChange = (file: any) => {
  uploadForm.value.file = file.raw
}

const handleUpload = async () => {
  if (!uploadForm.value.file || !uploadForm.value.name) {
    ElMessage.warning('请填写名称并选择文件')
    return
  }
  
  uploadLoading.value = true
  const formData = new FormData()
  formData.append('file', uploadForm.value.file)
  formData.append('name', uploadForm.value.name)
  formData.append('file_type', uploadForm.value.file_type)
  if (uploadForm.value.description) {
    formData.append('description', uploadForm.value.description)
  }
  if (uploadForm.value.data_date) {
    formData.append('data_date', uploadForm.value.data_date)
  }
  
  try {
    await uploadDataset(formData)
    ElMessage.success('上传成功')
    uploadVisible.value = false
    loadDatasets()
    uploadForm.value = { name: '', file_type: 'ticket_data', description: '', data_date: '', file: null }
  } catch (error) {
    ElMessage.error('上传失败')
  } finally {
    uploadLoading.value = false
  }
}

const handleDelete = (row: DataSet) => {
  ElMessageBox.confirm(
    `确定要删除数据集 "${row.name}" 吗？此操作不可恢复。`,
    '警告',
    { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
  ).then(async () => {
    try {
      await deleteDataset(row.id)
      ElMessage.success('删除成功')
      loadDatasets()
    } catch (error) {
      ElMessage.error('删除失败')
    }
  })
}

const handleStatusChange = async (vehicle: Vehicle, newStatus: string) => {
  try {
    await updateVehicleStatus(vehicle.id, newStatus)
    ElMessage.success('状态更新成功')
    vehicle.status = newStatus
  } catch (error) {
    ElMessage.error('状态更新失败')
    loadVehicles()
  }
}

const formatSize = (bytes?: number) => {
  if (bytes === undefined) return '-'
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(2) + ' MB'
}

const getFileTypeLabel = (type: string) => {
  const found = fileTypes.find(t => t.value === type)
  return found ? found.label : type
}

const getStatusLabel = (status: string) => {
  const found = vehicleStatuses.find(s => s.value === status)
  return found ? found.label : status
}

const getStatusType = (status: string) => {
  const typeMap: Record<string, string> = {
    'available': 'success',
    'operating': 'primary',
    'maintenance': 'warning',
    'fault': 'danger'
  }
  return typeMap[status] || 'info'
}

const onTabChange = (tab: string) => {
  if (tab === 'vehicles') {
    loadVehicles()
  } else if (tab === 'drivers') {
    loadDrivers()
  } else if (tab === 'stations') {
    loadStations()
  } else if (tab === 'depots') {
    loadDepots()
  } else if (tab === 'routes') {
    loadRoutes()
  } else {
    loadDatasets()
  }
}

// Watchers for pagination
watch([datasetsPagination.currentPage, datasetsPagination.pageSize], () => { if (activeTab.value === 'datasets') loadDatasets() })
watch([vehiclesPagination.currentPage, vehiclesPagination.pageSize], () => { if (activeTab.value === 'vehicles') loadVehicles() })
watch([driversPagination.currentPage, driversPagination.pageSize], () => { if (activeTab.value === 'drivers') loadDrivers() })
watch([stationsPagination.currentPage, stationsPagination.pageSize], () => { if (activeTab.value === 'stations') loadStations() })
watch([depotsPagination.currentPage, depotsPagination.pageSize], () => { if (activeTab.value === 'depots') loadDepots() })
watch([routesPagination.currentPage, routesPagination.pageSize], () => { if (activeTab.value === 'routes') loadRoutes() })


onMounted(() => {
  loadDatasets()
})
</script>

<template>
  <div class="data-management page-container">
    <div class="header-actions">
      <h2>基础数据管理</h2>
      <el-button v-if="activeTab === 'datasets'" type="primary" @click="uploadVisible = true">上传新版本</el-button>
    </div>
    
    <div class="common-card">
      <el-tabs v-model="activeTab" @tab-change="onTabChange">
        <el-tab-pane label="数据集列表" name="datasets" />
        <el-tab-pane label="线路管理" name="routes" />
        <el-tab-pane label="车辆状态管理" name="vehicles" />
        <el-tab-pane label="司机管理" name="drivers" />
        <el-tab-pane label="站点管理" name="stations" />
        <el-tab-pane label="场站管理" name="depots" />
      </el-tabs>

      <!-- Datasets Tab -->
      <div v-if="activeTab === 'datasets'" class="tab-content">
        <div class="filter-row">
           <el-select v-model="filter.file_type" placeholder="筛选数据类型" clearable @change="loadDatasets" style="width: 200px">
             <el-option v-for="item in fileTypes" :key="item.value" :label="item.label" :value="item.value" />
           </el-select>
           <el-button @click="loadDatasets">刷新</el-button>
        </div>

        <DataTable
          :data="datasets"
          :columns="columns"
          :loading="loading"
          :total="datasetsPagination.total.value"
          v-model:current-page="datasetsPagination.currentPage.value"
          v-model:page-size="datasetsPagination.pageSize.value"
          :show-pagination="true"
        >
          <template #file_type="{ row }">
            <el-tag>{{ getFileTypeLabel(row.file_type) }}</el-tag>
          </template>
          
          <template #file_size="{ row }">
            {{ formatSize(row.file_size) }}
          </template>
          
          <template #action="{ row }">
            <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
          </template>
        </DataTable>
      </div>

      <!-- Routes Tab -->
      <div v-if="activeTab === 'routes'" class="tab-content">
        <div class="filter-row">
           <el-input v-model="routeFilter.company" placeholder="搜索所属公司" clearable style="width: 200px" @keyup.enter="loadRoutes" />
           <el-button @click="loadRoutes">查询</el-button>
        </div>
        <DataTable
          :data="routes"
          :columns="routeColumns"
          :loading="loading"
          :total="routesPagination.total.value"
          v-model:current-page="routesPagination.currentPage.value"
          v-model:page-size="routesPagination.pageSize.value"
          :show-pagination="true"
        />
      </div>

      <!-- Vehicles Tab -->
      <div v-if="activeTab === 'vehicles'" class="tab-content">
        <div class="filter-row">
          <el-input v-model="vehicleFilter.vehicle_no" placeholder="搜索车辆编号" clearable style="width: 200px" @keyup.enter="loadVehicles" />
          <el-select v-model="vehicleFilter.status" placeholder="筛选状态" clearable @change="loadVehicles" style="width: 150px">
            <el-option v-for="item in vehicleStatuses" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
          <el-button @click="loadVehicles">查询</el-button>
        </div>

        <DataTable
          :data="vehicles"
          :columns="vehicleColumns"
          :loading="loading"
          :total="vehiclesPagination.total.value"
          v-model:current-page="vehiclesPagination.currentPage.value"
          v-model:page-size="vehiclesPagination.pageSize.value"
          :show-pagination="true"
        >
          <template #status="{ row }">
            <el-tag :type="getStatusType(row.status)">{{ getStatusLabel(row.status) }}</el-tag>
          </template>
          
          <template #action="{ row }">
            <el-select 
              :model-value="row.status" 
              @change="(val: string) => handleStatusChange(row, val)"
              size="small"
              style="width: 100px"
            >
              <el-option v-for="item in vehicleStatuses" :key="item.value" :label="item.label" :value="item.value" />
            </el-select>
          </template>
        </DataTable>
      </div>

      <!-- Drivers Tab -->
      <div v-if="activeTab === 'drivers'" class="tab-content">
        <div class="filter-row">
          <el-input v-model="driverFilter.name" placeholder="搜索姓名" clearable style="width: 200px" @keyup.enter="loadDrivers" />
          <el-input v-model="driverFilter.employee_id" placeholder="搜索工号" clearable style="width: 200px" @keyup.enter="loadDrivers" />
          <el-button @click="loadDrivers">查询</el-button>
        </div>
        <DataTable 
          :data="drivers" 
          :columns="driverColumns" 
          :loading="loading" 
          :total="driversPagination.total.value"
          v-model:current-page="driversPagination.currentPage.value"
          v-model:page-size="driversPagination.pageSize.value"
          :show-pagination="true"
        >
           <template #status="{ row }">
             <el-tag :type="row.status === 'available' ? 'success' : 'info'">{{ row.status }}</el-tag>
           </template>
        </DataTable>
      </div>

      <!-- Stations Tab -->
      <div v-if="activeTab === 'stations'" class="tab-content">
        <div class="filter-row">
           <el-input v-model="stationFilter.station_name" placeholder="搜索站点名称" clearable style="width: 200px" @keyup.enter="loadStations" />
           <el-input v-model="stationFilter.route_no" placeholder="搜索线路" clearable style="width: 200px" @keyup.enter="loadStations" />
           <el-button @click="loadStations">查询</el-button>
        </div>
        <DataTable 
          :data="stations" 
          :columns="stationColumns" 
          :loading="loading" 
          :total="stationsPagination.total.value"
          v-model:current-page="stationsPagination.currentPage.value"
          v-model:page-size="stationsPagination.pageSize.value"
          :show-pagination="true"
        >
           <template #is_terminal="{ row }">
             <el-tag v-if="row.is_terminal" type="danger">首末站</el-tag>
             <span v-else>-</span>
           </template>
        </DataTable>
      </div>

      <!-- Depots Tab -->
      <div v-if="activeTab === 'depots'" class="tab-content">
        <div class="filter-row">
           <el-input v-model="depotFilter.name" placeholder="搜索场站名称" clearable style="width: 200px" @keyup.enter="loadDepots" />
           <el-button @click="loadDepots">查询</el-button>
        </div>
        <DataTable 
          :data="depots" 
          :columns="depotColumns" 
          :loading="loading" 
          :total="depotsPagination.total.value"
          v-model:current-page="depotsPagination.currentPage.value"
          v-model:page-size="depotsPagination.pageSize.value"
          :show-pagination="true" 
        />
      </div>
    </div>
    
    <!-- Upload Dialog -->
    <el-dialog v-model="uploadVisible" title="上传数据版本" width="500px">
      <el-form label-width="100px">
        <el-form-item label="数据集名称" required>
          <el-input v-model="uploadForm.name" placeholder="例如：2026年1月排班输入" />
        </el-form-item>
        <el-form-item label="数据类型" required>
          <el-select v-model="uploadForm.file_type" style="width: 100%">
            <el-option v-for="item in fileTypes" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="选择文件" required>
          <el-upload
            action="#"
            :auto-upload="false"
            :limit="1"
            :on-change="handleFileChange"
          >
            <el-button type="primary">点击选择文件</el-button>
            <template #tip>
              <div class="el-upload__tip">支持 .xlsx, .csv 文件</div>
            </template>
          </el-upload>
        </el-form-item>
        <el-form-item label="数据日期" required>
          <el-date-picker
            v-model="uploadForm.data_date"
            type="date"
            placeholder="选择数据日期"
            value-format="YYYY-MM-DD"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="备注说明">
          <el-input v-model="uploadForm.description" type="textarea" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="uploadVisible = false">取消</el-button>
        <el-button type="primary" :loading="uploadLoading" @click="handleUpload">确定上传</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped lang="scss">
.data-management {
  .header-actions {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: $spacing-md;
    
    h2 {
      margin: 0;
    }
  }

  .tab-content {
    margin-top: $spacing-md;
    
    .filter-row {
      margin-bottom: $spacing-md;
      display: flex;
      gap: $spacing-md;
    }
  }
}
</style>
