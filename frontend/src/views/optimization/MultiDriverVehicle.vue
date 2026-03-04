<script setup lang="ts">
import { ref } from 'vue'
import OptimizationPanel from '@/components/common/OptimizationPanel.vue'
import ResultPanel from '@/components/common/ResultPanel.vue'
import DataTable from '@/components/common/DataTable.vue'
import { runOptimization, getOptimizationResult } from '@/api/optimization'

const loading = ref(false)
const result = ref<any>(null)
const config = ref({
  route: '',
  vehicleCount: 10,
  driverCount: 12
})

const handleOptimization = async () => {
  loading.value = true
  try {
    await runOptimization(config.value)
    const res = await getOptimizationResult('mock-id')
    result.value = res.data
  } finally {
    loading.value = false
  }
}

const columns = [
  { prop: 'id', label: '班次ID', width: 80 },
  { prop: 'startTime', label: '发车时间', width: 120 },
  { prop: 'vehicle', label: '车辆', width: 100 },
  { prop: 'driver', label: '驾驶员', width: 100 }
]
</script>

<template>
  <div class="optimization-view page-container horizontal-layout">
    <div class="left-panel">
      <OptimizationPanel
        title="多人多车排班优化"
        :loading="loading"
        @confirm="handleOptimization"
      >
        <el-form label-position="top">
          <el-form-item label="选择线路">
            <el-select v-model="config.route" placeholder="请选择线路" style="width: 100%">
              <el-option label="101路" value="101" />
            </el-select>
          </el-form-item>
          
          <el-form-item label="车辆数">
            <el-input-number v-model="config.vehicleCount" :min="1" />
          </el-form-item>

          <el-form-item label="驾驶员数">
            <el-input-number v-model="config.driverCount" :min="1" />
          </el-form-item>
        </el-form>
      </OptimizationPanel>
    </div>

    <div class="right-panel">
      <ResultPanel title="优化结果" :loading="loading">
        <div v-if="result" class="result-content">
          <DataTable
            :data="result.timetable"
            :columns="columns"
            :show-pagination="false"
          />
        </div>
      </ResultPanel>
    </div>
  </div>
</template>

<style scoped lang="scss">
.optimization-view {
  height: calc(100vh - #{$header-height} - 40px);
  
  &.horizontal-layout {
    display: flex;
    gap: $spacing-md;
    
    .left-panel {
      width: 350px;
      flex-shrink: 0;
    }
    
    .right-panel {
      flex: 1;
      min-width: 0;
    }
  }
}
</style>
