<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch } from 'vue'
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
  stack?: boolean
  horizontal?: boolean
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
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { bottom: 0 },
    grid: { left: '3%', right: '4%', bottom: '10%', containLabel: true },
    xAxis: { 
      type: props.horizontal ? 'value' : 'category',
      data: props.horizontal ? undefined : props.xAxisData 
    },
    yAxis: { 
      type: props.horizontal ? 'category' : 'value',
      data: props.horizontal ? props.xAxisData : undefined
    },
    series: props.series.map(s => ({
      name: s.name,
      type: 'bar',
      stack: props.stack ? 'total' : undefined,
      data: s.data,
      itemStyle: { color: s.color, borderRadius: [4, 4, 0, 0] }
    }))
  }

  chart.setOption(option)
}

watch(() => [props.series, props.xAxisData], () => {
    if (!chart && chartRef.value && chartRef.value.clientWidth > 0) {
        initChart()
    } else {
        updateChart()
    }
}, { deep: true })

onMounted(() => {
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
