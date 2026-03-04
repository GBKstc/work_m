<script setup lang="ts">
defineProps<{
  title?: string
}>()
</script>

<template>
  <div class="form-panel common-card">
    <div v-if="title" class="panel-header">
      <span class="title">{{ title }}</span>
      <slot name="extra"></slot>
    </div>
    <div class="panel-body">
      <slot></slot>
    </div>
    <div v-if="$slots.footer" class="panel-footer">
      <slot name="footer"></slot>
    </div>
  </div>
</template>

<style scoped lang="scss">
.form-panel {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;

  .panel-header {
    @include flex-between;
    padding-bottom: $spacing-md;
    border-bottom: 1px solid $color-border;
    
    .title {
      font-size: $font-size-lg;
      font-weight: 600;
      color: $color-text-primary;
    }
  }

  .panel-body {
    flex: 1;
    overflow-y: auto;
  }

  .panel-footer {
    display: flex;
    justify-content: flex-end;
    gap: $spacing-sm;
    padding-top: $spacing-md;
    border-top: 1px solid $color-border;
  }
}
</style>
