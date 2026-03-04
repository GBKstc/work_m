<script setup lang="ts">
defineProps<{
  label: string
  value: string | number
  unit?: string
  layout?: 'vertical' | 'horizontal'
}>()
</script>

<template>
  <div class="stat-card" :class="layout || 'vertical'">
    <div class="label">{{ label }}</div>
    <div class="value-container">
      <span class="value">{{ value }}</span>
      <span v-if="unit" class="unit">{{ unit }}</span>
    </div>
  </div>
</template>

<style scoped lang="scss">
.stat-card {
  background: $bg-table-alt;
  border-radius: $radius-md;
  padding: $spacing-md;
  
  &.vertical {
    display: flex;
    flex-direction: column;
    gap: $spacing-xs;
    align-items: center;
    text-align: center;
  }
  
  &.horizontal {
    @include flex-between;
  }
  
  .label {
    font-size: $font-size-xs;
    color: $color-text-secondary;
  }
  
  .value-container {
    display: flex;
    align-items: baseline;
    gap: 4px;
    
    .value {
      font-size: $font-size-xl;
      font-weight: bold;
      color: $color-text-primary;
    }
    
    .unit {
      font-size: $font-size-xs;
      color: $color-text-tertiary;
    }
  }
}
</style>
