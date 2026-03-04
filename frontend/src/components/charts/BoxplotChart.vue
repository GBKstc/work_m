<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'

interface SeriesData {
  name: string
  data: number[][] // Boxplot data is array of arrays [min, q1, median, q3, max]
  color?: string
}

const props = defineProps<{
  title?: string
  xAxisData: string[]
  series: SeriesData[]
  height?: string
}>()

const chartRef = ref<HTMLElement>()
let chart: echarts.ECharts | null = null
let resizeObserver: ResizeObserver | null = null

const initChart = () => {
  if (!chartRef.value) return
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
    tooltip: {
      trigger: 'item',
      axisPointer: { type: 'shadow' }
    },
    grid: { left: '10%', right: '10%', bottom: '15%' },
    xAxis: {
      type: 'category',
      data: props.xAxisData,
      boundaryGap: true,
      nameGap: 30,
      splitArea: { show: false },
      axisLabel: {
        formatter: '{value}'
      },
      splitLine: { show: false }
    },
    yAxis: {
      type: 'value',
      name: '分钟 (Minutes)',
      splitArea: { show: true }
    },
    series: props.series.map(s => ({
      name: s.name,
      type: 'boxplot',
      data: s.data,
      itemStyle: { color: s.color || '#5470c6', borderColor: '#333', borderWidth: 1 }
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
