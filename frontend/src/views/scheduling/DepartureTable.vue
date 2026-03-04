<script setup lang="ts">
import { ref, onMounted } from 'vue'
import DataTable from '@/components/common/DataTable.vue'
import FilterBar from '@/components/common/FilterBar.vue'
import { getDepartureTable } from '@/api/scheduling'

const loading = ref(false)
const tableData = ref<any[]>([])
const filter = ref({
  date: new Date().toISOString().split('T')[0],
  route: '',
  direction: ''
})

const columns = [
  { prop: 'tripId', label: '班次ID', width: 100 },
  { prop: 'startTime', label: '发车时间', width: 150 },
  { prop: 'driver', label: '驾驶员', width: 150 },
  { prop: 'vehicle', label: '车辆', width: 150 },
  { prop: 'type', label: '类型', width: 100 }
]

const loadData = async () => {
  loading.value = true
  try {
    const res = await getDepartureTable(filter.value)
    tableData.value = res.data
  } finally {
    loading.value = false
  }
}

onMounted(loadData)
</script>

<template>
  <div class="departure-table page-container">
    <h2>线路发车表</h2>
    
    <FilterBar
      :model-value="filter"
      :items="[
        { key: 'route', type: 'select', placeholder: '选择线路', options: [{ label: '101路', value: '101' }] },
        { key: 'date', type: 'date', placeholder: '选择日期' },
        { key: 'direction', type: 'select', placeholder: '方向', options: [{ label: '上行', value: 'up' }, { label: '下行', value: 'down' }] }
      ]"
      @search="loadData"
    />

    <DataTable
      :data="tableData"
      :columns="columns"
      :loading="loading"
      :total="tableData.length"
    />
  </div>
</template>

<style scoped lang="scss">
.departure-table {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;
}
</style>
