<script setup lang="ts">
import { Operation, List } from '@element-plus/icons-vue'

defineProps<{
  modelValue: 'gantt' | 'table'
}>()

defineEmits<{
  (e: 'update:modelValue', value: 'gantt' | 'table'): void
}>()
</script>

<template>
  <div class="view-toggle">
    <div 
      class="toggle-item" 
      :class="{ active: modelValue === 'gantt' }"
      @click="$emit('update:modelValue', 'gantt')"
    >
      <el-icon><Operation /></el-icon>
      <span>甘特图</span>
    </div>
    <div 
      class="toggle-item" 
      :class="{ active: modelValue === 'table' }"
      @click="$emit('update:modelValue', 'table')"
    >
      <el-icon><List /></el-icon>
      <span>列表</span>
    </div>
  </div>
</template>

<style scoped lang="scss">
.view-toggle {
  display: flex;
  background: $bg-page;
  padding: 4px;
  border-radius: $radius-md;
  border: 1px solid $color-border;
  
  .toggle-item {
    padding: 6px 12px;
    border-radius: $radius-sm;
    cursor: pointer;
    font-size: $font-size-sm;
    color: $color-text-secondary;
    @include flex-center;
    gap: 6px;
    transition: $transition-base;
    
    &:hover {
      color: $color-primary;
    }
    
    &.active {
      background: #FFFFFF;
      color: $color-primary;
      box-shadow: 0 1px 2px rgba(0,0,0,0.05);
      font-weight: 500;
    }
  }
}
</style>
