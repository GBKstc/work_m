<script setup lang="ts">
import { useRoute } from 'vue-router'
import {
  DataBoard,
  Calendar,
  TrendCharts,
  Timer,
  Odometer,
  Document
} from '@element-plus/icons-vue'

const route = useRoute()
</script>

<template>
  <el-aside width="240px" class="app-sidebar">
    <div class="logo-container">
      <img src="/vite.svg" alt="Logo" class="logo-icon" />
      <span class="logo-text">公交排班系统</span>
    </div>

    <el-menu
      :default-active="route.path"
      class="sidebar-menu"
      background-color="#1F2937"
      text-color="#D1D5DB"
      active-text-color="#FFFFFF"
      router
    >
      <el-menu-item index="/dashboard">
        <el-icon><DataBoard /></el-icon>
        <span>数据看板</span>
      </el-menu-item>

      <el-sub-menu index="/scheduling">
        <template #title>
          <el-icon><Calendar /></el-icon>
          <span>排班工作台</span>
        </template>
        <el-menu-item index="/scheduling/gantt">排班甘特图</el-menu-item>
        <el-menu-item index="/scheduling/plans">排班方案管理</el-menu-item>
        <el-menu-item index="/scheduling/execution">执行表管理</el-menu-item>
        <el-menu-item index="/scheduling/departure">线路发车表</el-menu-item>
      </el-sub-menu>

      <el-menu-item index="/analysis">
        <el-icon><TrendCharts /></el-icon>
        <span>运营分析</span>
      </el-menu-item>
      
      <el-menu-item index="/supply-demand">
        <el-icon><Odometer /></el-icon>
        <span>供需分析</span>
      </el-menu-item>

      <el-sub-menu index="/optimization">
        <template #title>
          <el-icon><Timer /></el-icon>
          <span>智能优化</span>
        </template>
        <el-menu-item index="/optimization/vehicle-allocation">线路配车优化</el-menu-item>
        <el-menu-item index="/optimization/new-timetable">新线时刻表优化</el-menu-item>
        <el-menu-item index="/optimization/existing-timetable">现有时刻表调整</el-menu-item>
        <el-menu-item index="/optimization/circular-timetable">已有环线时刻表调整</el-menu-item>
        <el-menu-item index="/optimization/no-shift-change-timetable">已有线路不改班序时刻表调整</el-menu-item>
        <el-menu-item index="/optimization/shift-sequence">单条线路班序优化</el-menu-item>
        <el-menu-item index="/optimization/driver-vehicle">人车绑定排班优化</el-menu-item>
        <el-menu-item index="/optimization/multi-driver">多人多车排班优化</el-menu-item>
        <el-menu-item index="/optimization/multi-route">多车多线排班优化</el-menu-item>
        <el-menu-item index="/optimization/ai-scheduling">人工智能排班优化</el-menu-item>
      </el-sub-menu>

      <el-menu-item index="/data">
        <el-icon><Document /></el-icon>
        <span>基础数据</span>
      </el-menu-item>
    </el-menu>
  </el-aside>
</template>

<style scoped lang="scss">
.app-sidebar {
  background-color: $bg-sidebar;
  height: 100vh;
  display: flex;
  flex-direction: column;
  border-right: 1px solid #374151;

  .logo-container {
    height: $header-height;
    display: flex;
    align-items: center;
    padding: 0 $spacing-lg;
    border-bottom: 1px solid #374151;
    
    .logo-icon {
      width: 32px;
      height: 32px;
      margin-right: $spacing-sm;
    }
    
    .logo-text {
      color: #FFFFFF;
      font-size: $font-size-lg;
      font-weight: bold;
    }
  }

  .sidebar-menu {
    border-right: none;
    flex: 1;
    overflow-y: auto;
    
    :deep(.el-menu-item) {
      &.is-active {
        background-color: $bg-sidebar-active !important;
        border-right: 3px solid $color-primary;
      }
      
      &:hover {
        background-color: rgba(255, 255, 255, 0.05) !important;
      }
    }
  }
}
</style>
