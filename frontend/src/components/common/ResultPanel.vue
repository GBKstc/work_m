<script setup lang="ts">
import { DataAnalysis } from '@element-plus/icons-vue'

defineProps<{
  title?: string
  loading?: boolean
}>()
</script>

<template>
  <div class="result-panel" v-loading="loading">
    <div v-if="title" class="panel-header column-header">
      <div class="title-row">
        <el-icon><DataAnalysis /></el-icon>
        <span>{{ title }}</span>
      </div>
      <div class="header-actions">
        <slot name="actions"></slot>
      </div>
    </div>
    
    <div class="stats-area" v-if="$slots.stats">
      <slot name="stats"></slot>
    </div>
    
    <div class="content-area">
      <slot></slot>
    </div>
  </div>
</template>

<style scoped lang="scss">
.result-panel {
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: $spacing-md;
  padding: $spacing-lg;
  overflow-y: auto;
  
  .panel-header {
    @include flex-between;
    
    .title-row {
      display: flex;
      align-items: center;
      gap: $spacing-sm;
      font-size: $font-size-lg;
      font-weight: bold;
      color: $color-text-primary;
    }
  }
  
  .stats-area {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: $spacing-md;
  }
  
  .content-area {
    flex: 1;
    background: #FFFFFF;
    border-radius: $radius-lg;
    padding: $spacing-md;
    @include card-shadow;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }
}
</style>
