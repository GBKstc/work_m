<script setup lang="ts">
import { Search, Refresh } from '@element-plus/icons-vue'

interface FilterItem {
  key: string
  label?: string
  type: 'input' | 'select' | 'date' | 'daterange'
  placeholder?: string
  options?: { label: string; value: any }[]
  width?: string
}

const props = defineProps<{
  items: FilterItem[]
  modelValue: Record<string, any>
  loading?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: Record<string, any>): void
  (e: 'search'): void
  (e: 'reset'): void
}>()

const handleReset = () => {
  emit('reset')
}
</script>

<template>
  <div class="filter-bar">
    <div class="filter-items">
      <div v-for="item in items" :key="item.key" class="filter-item">
        <span v-if="item.label" class="label">{{ item.label }}</span>
        
        <!-- Input -->
        <el-input
          v-if="item.type === 'input'"
          v-model="modelValue[item.key]"
          :placeholder="item.placeholder"
          :style="{ width: item.width || '200px' }"
          clearable
          @keyup.enter="emit('search')"
        />
        
        <!-- Select -->
        <el-select
          v-else-if="item.type === 'select'"
          v-model="modelValue[item.key]"
          :placeholder="item.placeholder"
          :style="{ width: item.width || '160px' }"
          clearable
        >
          <el-option
            v-for="opt in item.options"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </el-select>
        
        <!-- Date Picker -->
        <el-date-picker
          v-else-if="item.type === 'date'"
          v-model="modelValue[item.key]"
          type="date"
          :placeholder="item.placeholder"
          :style="{ width: item.width || '160px' }"
          value-format="YYYY-MM-DD"
        />
      </div>
    </div>
    
    <div class="filter-actions">
      <el-button @click="handleReset" :icon="Refresh">重置</el-button>
      <el-button type="primary" @click="emit('search')" :icon="Search" :loading="loading">
        查询
      </el-button>
      <slot name="extra"></slot>
    </div>
  </div>
</template>

<style scoped lang="scss">
.filter-bar {
  background: #FFFFFF;
  padding: $spacing-md;
  border-radius: $radius-lg;
  margin-bottom: $spacing-md;
  @include flex-between;
  
  .filter-items {
    display: flex;
    flex-wrap: wrap;
    gap: $spacing-md;
    
    .filter-item {
      display: flex;
      align-items: center;
      gap: $spacing-xs;
      
      .label {
        font-size: $font-size-sm;
        color: $color-text-secondary;
      }
    }
  }
  
  .filter-actions {
    display: flex;
    gap: $spacing-sm;
  }
}
</style>
