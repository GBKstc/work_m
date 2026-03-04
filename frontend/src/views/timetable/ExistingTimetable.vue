<script setup lang="ts">
import { ref } from 'vue'
import OptimizationPanel from '@/components/common/OptimizationPanel.vue'
import ResultPanel from '@/components/common/ResultPanel.vue'
import StatCard from '@/components/common/StatCard.vue'
import DataTable from '@/components/common/DataTable.vue'
import { runOptimization, getOptimizationResult } from '@/api/optimization'

const loading = ref(false)
const result = ref<any>(null)
const config = ref({
  route: '',
  timetableFile: null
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
  { prop: 'id', label: '序号', width: 80 },
  { prop: 'startTime', label: '原时刻', width: 120 },
  { prop: 'endTime', label: '优化时刻', width: 120 }, // Mock diff
  { prop: 'vehicle', label: '车辆', width: 100 }
]
</script>

<template>
  <div class="optimization-view page-container horizontal-layout">
    <div class="left-panel">
      <OptimizationPanel
        title="现有时刻表优化"
        confirm-text="开始调整"
        :loading="loading"
        @confirm="handleOptimization"
      >
        <el-form label-position="top">
          <el-form-item label="选择线路">
            <el-select v-model="config.route" placeholder="请选择线路" style="width: 100%">
              <el-option label="101路" value="101" />
            </el-select>
          </el-form-item>
          
          <el-form-item label="导入现有时刻表">
            <el-upload
              class="upload-demo"
              drag
              action="#"
              :auto-upload="false"
            >
              <div class="el-upload__text">
                Drop file here or <em>click to upload</em>
              </div>
            </el-upload>
          </el-form-item>
        </el-form>
      </OptimizationPanel>
    </div>

    <div class="right-panel">
      <ResultPanel title="调整结果展示" :loading="loading">
        <template #stats v-if="result">
          <StatCard
            v-for="(item, index) in result.stats"
            :key="index"
            :label="item.label"
            :value="item.value"
            :unit="item.unit"
          />
        </template>
        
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
  
  .result-content {
    margin-top: $spacing-md;
    height: 100%;
    overflow: hidden;
  }
}
</style>
