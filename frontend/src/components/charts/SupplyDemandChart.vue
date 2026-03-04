<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'

const props = defineProps<{
  xAxisData: string[]
  supplyData: number[] // Bar
  demandData: number[] // Line/Area
  height?: string
}>()

const chartRef = ref<HTMLElement>()
let chart: echarts.ECharts | null = null

const initChart = () => {
  if (!chartRef.value) return
  chart = echarts.init(chartRef.value)
  updateChart()
  window.addEventListener('resize', handleResize)
}

const handleResize = () => {
  chart?.resize()
}

const updateChart = () => {
  if (!chart) return

  const option: EChartsOption = {
    tooltip: { trigger: 'axis' },
    legend: { data: ['客流', '运力'] },
    grid: { left: '3%', right: '4%', bottom: '10%', containLabel: true },
    xAxis: { type: 'category', data: props.xAxisData },
    yAxis: [
      { type: 'value', name: '客流', position: 'left' },
      { type: 'value', name: '运力', position: 'right' }
    ],
    series: [
      {
        name: '客流',
        type: 'line',
        yAxisIndex: 0,
        data: props.demandData,
        areaStyle: { opacity: 0.1 },
        smooth: true,
        itemStyle: { color: '#EF4444' }
      },
      {
        name: '运力',
        type: 'bar',
        yAxisIndex: 1,
        data: props.supplyData,
        itemStyle: { color: '#3B82F6', borderRadius: [4, 4, 0, 0] },
        barMaxWidth: 30
      }
    ]
  }

  chart.setOption(option)
}

watch(() => [props.supplyData, props.demandData], updateChart, { deep: true })

onMounted(initChart)
onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  chart?.dispose()
})
</script>

<template>
  <div ref="chartRef" :style="{ height: height || '400px', width: '100%' }"></div>
</template>
