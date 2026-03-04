<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { getVehicleAllocationAnalysis } from '@/api/optimization'
import { Download } from '@element-plus/icons-vue'

const loading = ref(false)
const highGainData = ref([])
const lowLossData = ref([])
const dates = ref({
    passenger_flow_date: '-',
    vehicle_ledger_date: '-'
})
// Use env var or fallback
const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1'

const fetchData = async () => {
    loading.value = true
    try {
        const res: any = await getVehicleAllocationAnalysis({})
        // Expecting structure: { highGain: [], lowLoss: [], dates: { ... } }
        // Adjust based on if axios interceptor unwraps 'data' or not.
        // Usually res.data if not unwrapped.
        // Let's assume unwrapped or verify. Api wrapper usually returns response.
        
        // If res has 'highGain', fine. If res.data has it, use that.
        const data = res.data || res
        
        if (data) {
            highGainData.value = data.highGain || []
            lowLossData.value = data.lowLoss || []
            if (data.dates) {
                dates.value = data.dates
            }
        }
    } catch (e) {
        console.error(e)
    } finally {
        loading.value = false
    }
}

const handleExport = () => {
    // Direct link trigger
    // Make sure API_URL is correct relative to the backend
    // Since we are likely proxying in dev, or using full url.
    // The previous implementation used window.location.href with specific path.
    // Let's rely on the relative path /api/v1/... if proxy is set up, or full URL.
    // Given previous steps, I used full URL constructed.
    window.location.href = `${API_URL}/optimization/analysis/vehicle-allocation/export`
}

onMounted(() => {
    fetchData()
})
</script>

<template>
  <div class="vehicle-allocation page-container">
    <div class="header-section">
      <div class="title-group">
          <h2>线路配车优化分析</h2>
          <div class="date-info">
             <el-tag effect="plain" type="info">客流数据: {{ dates.passenger_flow_date }}</el-tag>
             <el-tag effect="plain" type="info">车辆台账: {{ dates.vehicle_ledger_date }}</el-tag>
          </div>
      </div>
      <div class="actions">
         <el-button type="primary" :icon="Download" @click="handleExport">导出结果</el-button>
      </div>
    </div>

    <div class="analysis-container" v-loading="loading">
      <div class="panel high-gain">
        <div class="panel-header">
           <h3>📈边际收益高 (建议增加车辆)</h3>
        </div>
         <el-table :data="highGainData" style="width: 100%" stripe border>
            <el-table-column prop="route" label="线路" width="100" />
            <el-table-column prop="gain" label="预计收益增加" sortable>
                <template #default="{ row }">
                    <span class="gain">+{{ row.gain }}</span>
                </template>
            </el-table-column>
            <el-table-column prop="current" label="当前配车" align="center" />
            <el-table-column label="建议调整" align="center">
                <template #default>
                    <el-tag type="success">+1</el-tag>
                </template>
            </el-table-column>
         </el-table>
      </div>

      <div class="panel low-loss">
        <div class="panel-header">
           <h3>📉边际收益低 (建议减少车辆)</h3>
        </div>
         <el-table :data="lowLossData" style="width: 100%" stripe border>
            <el-table-column prop="route" label="线路" width="100" />
            <el-table-column prop="loss" label="预计收益损失" sortable>
                 <template #default="{ row }">
                    <span class="loss">{{ row.loss }}</span>
                </template>
            </el-table-column>
            <el-table-column prop="current" label="当前配车" align="center" />
             <el-table-column label="建议调整" align="center">
                <template #default>
                    <el-tag type="warning">-1</el-tag>
                </template>
            </el-table-column>
         </el-table>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.vehicle-allocation {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;

  .header-section {
    @include flex-between;
    background: #FFFFFF;
    padding: $spacing-md $spacing-lg;
    border-radius: $radius-md;
    @include card-shadow;

    .title-group {
        display: flex;
        align-items: center;
        gap: $spacing-lg;

        h2 {
            margin: 0;
            font-size: 20px;
        }

        .date-info {
            display: flex;
            gap: $spacing-sm;
        }
    }
  }

  .analysis-container {
    display: flex;
    gap: $spacing-lg;
    flex: 1;
    min-height: 0;

    .panel {
       flex: 1;
       background: #FFFFFF;
       border-radius: $radius-md;
       display: flex;
       flex-direction: column;
       @include card-shadow;
       overflow: hidden;

       .panel-header {
           padding: $spacing-md;
           border-bottom: 1px solid $color-border;
           
           h3 {
               margin: 0;
               font-size: 16px;
           }
       }
       
       &.high-gain h3 { color: $color-success; }
       &.low-loss h3 { color: $color-warning; }
    }
  }
}

.gain { color: $color-success; font-weight: bold; }
.loss { color: $color-text-secondary; }
</style>
