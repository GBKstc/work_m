<script setup lang="ts">
import { computed } from 'vue'
import { CaretTop, CaretBottom } from '@element-plus/icons-vue'

interface Props {
  title: string
  value: string | number
  icon?: any
  color?: 'primary' | 'success' | 'warning' | 'danger'
  trend?: {
    value: number
    direction: 'up' | 'down'
  }
}

const props = withDefaults(defineProps<Props>(), {
  color: 'primary'
})


const iconClass = computed(() => {
  return `kpi-icon ${props.color}`
})
</script>

<template>
  <div class="kpi-card common-card">
    <div class="card-header">
      <span class="title">{{ title }}</span>
      <div v-if="icon" :class="iconClass">
        <el-icon><component :is="icon" /></el-icon>
      </div>
    </div>
    
    <div class="card-body">
      <div class="value">{{ value }}</div>
      <div v-if="trend" class="trend" :class="trend.direction">
        <el-icon>
          <CaretTop v-if="trend.direction === 'up'" />
          <CaretBottom v-else />
        </el-icon>
        <span>{{ trend.value }}%</span>
        <span class="trend-label">较昨日</span>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.kpi-card {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;
  
  .card-header {
    @include flex-between;
    
    .title {
      font-size: $font-size-sm;
      color: $color-text-secondary;
      font-weight: 500;
    }
    
    .kpi-icon {
      width: 32px;
      height: 32px;
      border-radius: $radius-md;
      @include flex-center;
      
      &.primary { color: $color-primary; background: $color-primary-light; }
      &.success { color: $color-success; background: $color-success-light; }
      &.warning { color: $color-warning; background: $color-warning-light; }
      &.danger { color: $color-danger; background: $color-danger-light; }
    }
  }
  
  .card-body {
    display: flex;
    align-items: baseline;
    gap: $spacing-sm;
    
    .value {
      font-size: 24px;
      font-weight: bold;
      color: $color-text-primary;
    }
    
    .trend {
      font-size: $font-size-xs;
      @include flex-center;
      gap: 2px;
      
      &.up { color: $color-success; }
      &.down { color: $color-danger; }
      
      .trend-label {
        color: $color-text-tertiary;
        margin-left: 4px;
      }
    }
  }
}
</style>
