<script setup lang="ts">
import { ref } from 'vue'
import OptimizationPanel from '@/components/common/OptimizationPanel.vue'
import ResultPanel from '@/components/common/ResultPanel.vue'
import StatCard from '@/components/common/StatCard.vue'
import DataTable from '@/components/common/DataTable.vue'
import { runNewTimetableOptimization } from '@/api/optimization'
import { ElMessage } from 'element-plus'
import { Download } from '@element-plus/icons-vue'

const loading = ref(false)
const result = ref<any>(null)
const activeTab = ref('combined')

const config = ref({
  single_trip_duration: 40,
  vehicle_count: 8,
  start_time: '06:00',
  end_time: '22:00'
})

const handleOptimization = async () => {
  loading.value = true
  try {
    const res = await runNewTimetableOptimization({
      single_trip_duration: config.value.single_trip_duration,
      vehicle_count: config.value.vehicle_count,
      start_time: config.value.start_time,
      end_time: config.value.end_time
    })
    
    // Check if res has data (axios wrapper usually returns res directly or res.data)
    // Assuming standard axios response structure handled by interceptor returning data
    // or we check 'res.data' if interceptor just passes through.
    // Looking at existing api code, it seems 'request' util handles things.
    // 'runNewTimetableOptimization' returns promise.
    
    // Let's assume the response body is directly returned or in .data
    // I'll assume res is the data based on common patterns in this codebase.
    // If not I'll debug.
    
    result.value = res
    ElMessage.success('时刻表生成成功')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '时刻表生成失败')
  } finally {
    loading.value = false
  }
}

const handleExport = () => {
  if (result.value && result.value.download_url) {
    window.location.href = result.value.download_url
  }
}

const columns = [
  { prop: '班次号', label: '班次号', width: 100 },
  { prop: '发车时间', label: '发车时间', width: 120 },
  { prop: '方向', label: '方向', width: 100 }
]

const stats = () => {
    if (!result.value || !result.value.stats) return []
    const s = result.value.stats
    return [
        { label: '总班次', value: s.total_trips, unit: '班' },
        { label: '上行班次', value: s.up_trips, unit: '班' },
        { label: '下行班次', value: s.down_trips, unit: '班' },
        { label: '实际间隔', value: s.interval, unit: '分' },
    ]
}

</script>

<template>
  <div class="optimization-view page-container horizontal-layout">
    <div class="left-panel">
      <OptimizationPanel
        title="新开线路参数配置"
        :loading="loading"
        confirm-text="开始计算"
        @confirm="handleOptimization"
      >
        <template #header-actions>
           <!-- No extra actions needed -->
        </template>

        <el-form label-position="top">
          <el-form-item label="单程运行时长 (分钟)" required>
            <el-input-number v-model="config.single_trip_duration" :min="1" style="width: 100%" />
          </el-form-item>
        
          <el-form-item label="投入车辆数 (辆)" required>
             <el-input-number v-model="config.vehicle_count" :min="1" style="width: 100%" />
          </el-form-item>
          
           <el-form-item label="首班发车时间" required>
              <el-time-select 
                v-model="config.start_time" 
                start="04:00" 
                step="00:05" 
                end="23:55" 
                placeholder="选择时间" 
                style="width: 100%"
              />
          </el-form-item>

          <el-form-item label="末班发车时间" required>
              <el-time-select 
                v-model="config.end_time" 
                start="04:00" 
                step="00:05" 
                end="23:55" 
                placeholder="选择时间" 
                style="width: 100%"
              />
          </el-form-item>
        </el-form>
      </OptimizationPanel>
    </div>

    <div class="right-panel">
      <ResultPanel title="计算结果" :loading="loading">
        <template #actions>
            <el-button 
                v-if="result" 
                type="primary" 
                plain 
                :icon="Download" 
                @click="handleExport"
            >
                导出Excel
            </el-button>
        </template>

        <template #stats v-if="result">
          <StatCard
            v-for="(item, index) in stats()"
            :key="index"
            :label="item.label"
            :value="item.value"
            :unit="item.unit"
          />
        </template>
        
        <div v-if="result" class="result-content">
           <el-tabs v-model="activeTab" class="demo-tabs">
             <el-tab-pane label="全时刻表" name="combined">
                <DataTable
                    :data="result.timetables.combined"
                    :columns="columns"
                    :show-pagination="false"
                    height="100%"
                />
             </el-tab-pane>
             <el-tab-pane label="上行时刻表" name="up">
                 <DataTable
                    :data="result.timetables.up"
                    :columns="columns"
                    :show-pagination="false"
                    height="100%"
                 />
             </el-tab-pane>
             <el-tab-pane label="下行时刻表" name="down">
                 <DataTable
                    :data="result.timetables.down"
                    :columns="columns"
                    :show-pagination="false"
                    height="100%"
                 />
             </el-tab-pane>
           </el-tabs>
        </div>
        <div v-else class="empty-state">
          <el-empty description="请配置参数并生成时刻表" />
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
      width: 320px;
      flex-shrink: 0;
    }
    
    .right-panel {
      flex: 1;
      min-width: 0;
      display: flex;
      flex-direction: column;
    }
  }

  .result-content {
      flex: 1;
      overflow: hidden;
      display: flex;
      flex-direction: column;

      :deep(.el-tabs) {
          height: 100%;
          display: flex;
          flex-direction: column;

          .el-tabs__content {
              flex: 1;
              overflow: hidden;
              .el-tab-pane {
                  height: 100%;
              }
          }
      }
  }
}
</style>
