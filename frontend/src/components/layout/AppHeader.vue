<script setup lang="ts">
import { Bell, User } from '@element-plus/icons-vue'
</script>

<template>
  <el-header height="80px" class="app-header">
    <div class="header-content">
      <div class="breadcrumb">
        <!-- 可以在这里添加面包屑 -->
      </div>
      
      <div class="user-actions">
        <el-badge :value="3" class="notification-badge">
          <el-icon class="action-icon"><Bell /></el-icon>
        </el-badge>
        
        <div class="user-profile">
          <el-avatar :size="32" :icon="User" />
          <span class="user-name">调度管理员</span>
        </div>
      </div>
    </div>
  </el-header>
</template>

<style scoped lang="scss">
.app-header {
  background-color: #FFFFFF;
  border-bottom: 1px solid $color-border;
  padding: 0;

  .header-content {
    height: 100%;
    @include flex-between;
    padding: 0 $spacing-lg;
  }

  .user-actions {
    @include flex-center;
    gap: $spacing-lg;

    .notification-badge {
      cursor: pointer;
    }

    .action-icon {
      font-size: 20px;
      color: $color-text-secondary;
      
      &:hover {
        color: $color-primary;
      }
    }

    .user-profile {
      @include flex-center;
      gap: $spacing-sm;
      cursor: pointer;
      
      .user-name {
        font-size: $font-size-sm;
        color: $color-text-secondary;
      }
    }
  }
}
</style>
