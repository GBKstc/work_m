<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Plus, Edit, Delete, View } from '@element-plus/icons-vue'
import DataTable from '@/components/common/DataTable.vue'
import FilterBar from '@/components/common/FilterBar.vue'
import { getSchedulePlans } from '@/api/scheduling'

const loading = ref(false)
const plans = ref<any[]>([])
const filter = ref({
  keyword: '',
  status: ''
})

const columns = [
  { prop: 'name', label: '方案名称', width: 200 },
  { prop: 'company', label: '分公司', width: 120 },
  { prop: 'fleet', label: '车队', width: 120 },
  { prop: 'route', label: '线路', width: 100 },
  { prop: 'version', label: '版本号', width: 100 },
  { prop: 'updatedAt', label: '更新时间', width: 180 },
  { prop: 'status', label: '状态', width: 100, slot: 'status' },
  { prop: 'action', label: '操作', width: 200, fixed: 'right' as const, slot: 'action' }
]

const loadData = async () => {
  loading.value = true
  try {
    const res = await getSchedulePlans()
    plans.value = res.data
  } finally {
    loading.value = false
  }
}

const handleStatusType = (status: string) => {
  return status === 'published' ? 'success' : 'info'
}

const handleStatusLabel = (status: string) => {
  return status === 'published' ? '已发布' : '草稿'
}

onMounted(loadData)
</script>

<template>
  <div class="schedule-plans page-container">
    <div class="header-actions">
      <h2>排班方案管理</h2>
      <el-button type="primary" :icon="Plus">新建方案</el-button>
    </div>

    <FilterBar
      :model-value="filter"
      :items="[
        { key: 'keyword', type: 'input', placeholder: '搜索方案名称/线路' },
        { key: 'status', type: 'select', placeholder: '状态', options: [{ label: '已发布', value: 'published' }, { label: '草稿', value: 'draft' }] }
      ]"
      @search="loadData"
    />

    <DataTable
      :data="plans || []"
      :columns="columns"
      :loading="loading"
      :total="plans?.length || 0"
    >
      <template #status="{ row }">
        <el-tag :type="handleStatusType(row.status)">
          {{ handleStatusLabel(row.status) }}
        </el-tag>
      </template>
      
      <template #action>
        <el-button link type="primary" :icon="View">详情</el-button>
        <el-button link type="primary" :icon="Edit">编辑</el-button>
        <el-button link type="danger" :icon="Delete">删除</el-button>
      </template>
    </DataTable>
  </div>
</template>

<style scoped lang="scss">
.schedule-plans {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;
  
  .header-actions {
    @include flex-between;
    margin-bottom: $spacing-sm;
  }
}
</style>
