<script setup lang="ts">
import { ref, onMounted } from 'vue'
import DataTable from '@/components/common/DataTable.vue'
import FilterBar from '@/components/common/FilterBar.vue'
import { getExecutionTable } from '@/api/scheduling'

const loading = ref(false)
const tableData = ref<any[]>([])
const filter = ref({
  date: new Date().toISOString().split('T')[0],
  route: '',
  planName: ''
})

const columns = [
  { prop: 'route', label: '线路', width: 100 },
  { prop: 'planName', label: '方案名称', width: 180 },
  { prop: 'date', label: '日期', width: 120 },
  { prop: 'direction', label: '开往方向', width: 100 },
  { prop: 'position', label: '部位', width: 100 },
  { prop: 'type', label: '高峰/平峰', width: 100 },
  { prop: 'shiftType', label: '白班/夜班', width: 100 },
  { prop: 'time', label: '发车时间', width: 120 }
]

const loadData = async () => {
  loading.value = true
  try {
    const res = await getExecutionTable(filter.value)
    tableData.value = res.data
  } finally {
    loading.value = false
  }
}

onMounted(loadData)
</script>

<template>
  <div class="execution-table page-container">
    <h2>排班执行表</h2>
    
    <FilterBar
      :model-value="filter"
      :items="[
        { key: 'route', type: 'select', placeholder: '选择线路', options: [{ label: '101路', value: '101' }] },
        { key: 'date', type: 'date', placeholder: '选择日期' },
        { key: 'planName', type: 'input', placeholder: '方案名称' }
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
.execution-table {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;
}
</style>
