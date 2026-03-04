<script setup lang="ts">
import { ref } from 'vue'
import OptimizationPanel from '@/components/common/OptimizationPanel.vue'
import ResultPanel from '@/components/common/ResultPanel.vue'

const loading = ref(false)
const result = ref<any>(null)

const config = ref({
  route: '',
  dayType: 'workday',
  adjustMode: 'auto',
})

const handleOptimization = async () => {
  loading.value = true
  try {
    // TODO: call backend API for circular route timetable adjustment
    await new Promise(resolve => setTimeout(resolve, 1000))
    result.value = { message: '优化完成（功能开发中）' }
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="optimization-view page-container horizontal-layout">
    <div class="left-panel">
      <OptimizationPanel
        title="已有环线时刻表调整"
        :loading="loading"
        @confirm="handleOptimization"
      >
        <el-form label-position="top">
          <el-form-item label="选择线路">
            <el-select v-model="config.route" placeholder="请选择环线线路" style="width: 100%">
              <el-option label="请选择" value="" disabled />
            </el-select>
          </el-form-item>

          <el-form-item label="日期类型">
            <el-select v-model="config.dayType" style="width: 100%">
              <el-option label="工作日" value="workday" />
              <el-option label="双休日" value="weekend" />
              <el-option label="节假日" value="holiday" />
            </el-select>
          </el-form-item>

          <el-form-item label="调整模式">
            <el-select v-model="config.adjustMode" style="width: 100%">
              <el-option label="自动调整" value="auto" />
              <el-option label="手动指定" value="manual" />
            </el-select>
          </el-form-item>
        </el-form>
      </OptimizationPanel>
    </div>

    <div class="right-panel">
      <ResultPanel title="调整结果" :loading="loading">
        <div v-if="result" class="result-content">
          <el-alert type="success" :title="result.message" show-icon :closable="false" />
        </div>
        <div v-else class="empty-tip">
          <el-empty description="请配置参数并运行调整" />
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

.empty-tip {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 200px;
}
</style>
