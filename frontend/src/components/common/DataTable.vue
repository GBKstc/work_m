<script setup lang="ts">
interface Column {
  prop: string
  label: string
  width?: string | number
  fixed?: boolean | 'left' | 'right'
  slot?: string
  align?: 'left' | 'center' | 'right'
}

withDefaults(defineProps<{
  data: any[]
  columns: Column[]
  loading?: boolean
  total?: number
  currentPage?: number
  pageSize?: number
  showPagination?: boolean
}>(), {
  loading: false,
  showPagination: true,
  currentPage: 1,
  pageSize: 10,
  total: 0
})

const emit = defineEmits<{
  (e: 'update:currentPage', page: number): void
  (e: 'update:pageSize', size: number): void
  (e: 'selection-change', selection: any[]): void
}>()

const handleSizeChange = (val: number) => emit('update:pageSize', val)
const handleCurrentChange = (val: number) => emit('update:currentPage', val)
</script>

<template>
  <div class="data-table common-card">
    <el-table
      v-loading="loading"
      :data="data"
      style="width: 100%"
      @selection-change="emit('selection-change', $event)"
      stripe
    >
      <slot name="prepend"></slot>
      
      <template v-for="col in columns" :key="col.prop">
        <el-table-column
          v-if="col.slot"
          v-bind="col"
        >
          <template #default="scope">
            <slot :name="col.slot" :row="scope.row" :index="scope.$index">
              {{ scope.row[col.prop] }}
            </slot>
          </template>
        </el-table-column>
        
        <el-table-column
          v-else
          v-bind="col"
        />
      </template>
      
      <slot name="append"></slot>
    </el-table>
    
    <div v-if="showPagination" class="pagination-container">
      <el-pagination
        :current-page="currentPage"
        :page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50, 100]"
        layout="total, sizes, prev, pager, next, jumper"
        @size-change="handleSizeChange"
        @current-change="handleCurrentChange"
      />
    </div>
  </div>
</template>

<style scoped lang="scss">
.data-table {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;
  
  :deep(.el-table) {
    --el-table-header-bg-color: #{$bg-table-header};
    --el-table-row-hover-bg-color: #{$bg-table-alt};
    
    th.el-table__cell {
      font-weight: 600;
      color: $color-text-primary;
    }
  }
  
  .pagination-container {
    display: flex;
    justify-content: flex-end;
    padding-top: $spacing-sm;
  }
}
</style>
