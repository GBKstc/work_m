<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'

interface SeriesData {
  name: string
  data: number[]
  color?: string
}

const props = defineProps<{
  title?: string
  xAxisData: string[]
  series: SeriesData[]
  height?: string
  smooth?: boolean
}>()

const chartRef = ref<HTMLElement>()
let chart: echarts.ECharts | null = null
let resizeObserver: ResizeObserver | null = null

const initChart = () => {
  if (!chartRef.value) return
  
  // Prevent init if container is hidden/zero-sized
  if (chartRef.value.clientWidth === 0 || chartRef.value.clientHeight === 0) return

  if (!chart) {
      chart = echarts.init(chartRef.value)
  }
  updateChart()
}

const updateChart = () => {
  if (!chart) return

  const option: EChartsOption = {
    title: { text: props.title, left: 'center' },
    tooltip: { trigger: 'axis' },
    legend: { bottom: 0 },
    grid: { left: '3%', right: '4%', bottom: '10%', containLabel: true },
    xAxis: { type: 'category', boundaryGap: false, data: props.xAxisData },
    yAxis: { type: 'value' },
    series: props.series.map(s => ({
      name: s.name,
      type: 'line',
      smooth: props.smooth ?? true,
      data: s.data,
      itemStyle: { color: s.color },
      lineStyle: { width: 3 }
    }))
  }

  chart.setOption(option)
}

watch(() => [props.series, props.xAxisData], () => {
    // Attempt init if data changes (maybe container became visible)
    if (!chart && chartRef.value && chartRef.value.clientWidth > 0) {
        initChart()
    } else {
        updateChart()
    }
}, { deep: true })

onMounted(() => {
    // Setup ResizeObserver to handle tab switching/resizing
    resizeObserver = new ResizeObserver((entries) => {
        for (const entry of entries) {
            const { width, height } = entry.contentRect
            if (width > 0 && height > 0) {
                if (!chart) {
                    initChart()
                } else {
                    chart.resize()
                }
            }
        }
    })
    
    if (chartRef.value) {
        resizeObserver.observe(chartRef.value)
    }
})

onUnmounted(() => {
  resizeObserver?.disconnect()
  chart?.dispose()
  chart = null
})
</script>

<template>
  <div ref="chartRef" :style="{ height: height || '300px', width: '100%' }"></div>
</template>
