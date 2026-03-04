<script setup lang="ts">
import { Setting } from '@element-plus/icons-vue'

defineProps<{
  title: string
  confirmText?: string
  loading?: boolean
  disabled?: boolean
}>()

const emit = defineEmits<{
  (e: 'confirm'): void
  (e: 'reset'): void
}>()
</script>

<template>
  <div class="optimization-panel">
    <div class="panel-header">
      <div class="title-row">
        <el-icon class="icon"><Setting /></el-icon>
        <span class="title">{{ title }}</span>
      </div>
    </div>
    
    <div class="panel-content">
      <slot></slot>
    </div>
    
    <div class="panel-footer">
      <el-button @click="emit('reset')">重置</el-button>
      <el-button 
        type="primary" 
        :loading="loading" 
        :disabled="disabled"
        @click="emit('confirm')"
      >
        {{ confirmText || '开始优化' }}
      </el-button>
    </div>
  </div>
</template>

<style scoped lang="scss">
.optimization-panel {
  background: #FFFFFF;
  border-radius: $radius-lg;
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-right: 1px solid $color-border;
  
  .panel-header {
    padding: $spacing-lg;
    border-bottom: 1px solid $color-border;
    
    .title-row {
      @include flex-center;
      justify-content: flex-start;
      gap: $spacing-sm;
      
      .icon {
        font-size: 20px;
        color: $color-primary;
      }
      
      .title {
        font-size: $font-size-lg;
        font-weight: bold;
        color: $color-text-primary;
      }
    }
  }
  
  .panel-content {
    flex: 1;
    overflow-y: auto;
    padding: $spacing-lg;
    
    // 统一表单样式优化
    :deep(.el-form-item) {
      margin-bottom: $spacing-lg;
    }
  }
  
  .panel-footer {
    padding: $spacing-lg;
    border-top: 1px solid $color-border;
    display: flex;
    justify-content: flex-end;
    gap: $spacing-md;
    background: $bg-table-header;
  }
}
</style>
