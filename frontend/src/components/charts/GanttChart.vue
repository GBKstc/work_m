<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'

interface GanttTask {
  id: string
  resourceId: string
  name: string
  startTime: string // 'YYYY-MM-DD HH:mm:ss'
  endTime: string
  color?: string
}

interface Resource {
  id: string
  name: string
  group?: string
}

const props = defineProps<{
  resources: Resource[]
  tasks: GanttTask[]
  date?: string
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

  console.log('[GanttChart] Updating. Resources:', props.resources.length, 'Tasks:', props.tasks.length)
  if (props.tasks.length > 0 && props.tasks[0]) {
      console.log('[GanttChart] Sample task timing:', props.tasks[0].startTime, 'Chart Axis Date:', props.date)
  }

  const resourceIds = props.resources.map(r => r.id)
  const resourceNames = props.resources.map(r => r.name)
  
  // Color Generation Helper (Predefined Palette for maximum distinction)
  const VEHICLE_COLORS = [
      '#FF6B6B', '#4ECDC4', '#45B7D1', '#FFA07A', '#98FB98', 
      '#DDA0DD', '#F0E68C', '#87CEFA', '#FFB6C1', '#20B2AA',
      '#778BEB', '#F7D794', '#E77F67', '#CF6A87', '#786FA6',
      '#F8A5C2', '#63CDDA', '#EA8685', '#596275', '#00d2d3'
  ]
  
  const getVehicleColor = (vehicleId: string) => {
     let hash = 0
     for (let i = 0; i < vehicleId.length; i++) {
        hash = vehicleId.charCodeAt(i) + ((hash << 5) - hash)
     }
     const index = Math.abs(hash) % VEHICLE_COLORS.length
     return VEHICLE_COLORS[index]
  }

  // 转换时间为具体的时间戳或小时数
  const data = props.tasks.map(task => {
    const resourceIndex = resourceIds.indexOf(task.resourceId)
    const startTime = new Date(task.startTime).getTime()
    const endTime = new Date(task.endTime).getTime()
    
    // FORCE vehicle color as requested, ignoring backend status color
    const color = getVehicleColor(task.resourceId)
    
    // Format time range for display
    const formatTime = (iso: string) => {
        const d = new Date(iso)
        return `${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}`
    }
    const timeRange = `${formatTime(task.startTime)}-${formatTime(task.endTime)}`

    return {
      name: task.name,
      value: [resourceIndex, startTime, endTime, task.endTime], // [yIndex, start, end, originalEnd]
      itemStyle: { color: color },
      // Custom data for renderItem
      taskName: task.name,
      timeRange: timeRange
    }
  })

  // 计算X轴范围 (默认全天 05:00 - 24:00)
  const baseDate = props.date || new Date().toISOString().split('T')[0]
  const minTime = new Date(`${baseDate} 05:00:00`).getTime()
  const maxTime = new Date(`${baseDate} 23:59:59`).getTime()
  
  // Set initial zoom end to 18:00
  const initialZoomEnd = new Date(`${baseDate} 18:00:00`).getTime()

  const option: EChartsOption = {
    tooltip: {
      formatter: (params: any) => {
        const { value, name } = params.data
        const start = new Date(value[1]).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        const end = new Date(value[2]).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        return `${name}<br/>${start} - ${end}`
      }
    },
    grid: {
      top: 40,
      left: 100,
      right: 20,
      bottom: 30,
      containLabel: true
    },
    xAxis: {
      type: 'time',
      min: minTime,
      max: maxTime,
      axisLabel: {
        formatter: (val: number) => {
          return new Date(val).getHours() + ':00'
        }
      }
    },
    yAxis: {
      type: 'category',
      data: resourceNames,
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { show: true, lineStyle: { type: 'dashed' } }
    },
    dataZoom: [
      {
        type: 'slider',
        xAxisIndex: 0,
        filterMode: 'weakFilter',
        height: 20,
        bottom: 0,
        startValue: minTime,
        endValue: initialZoomEnd
      },
      {
        type: 'inside',
        xAxisIndex: 0,
        filterMode: 'weakFilter'
      },
      {
        type: 'slider',
        yAxisIndex: 0,
        zoomLock: false,
        width: 10,
        right: 10,
        top: 40,
        bottom: 30
      },
      {
        type: 'inside',
        yAxisIndex: 0,
        zoomLock: false
      }
    ],
    series: [
      {
        type: 'custom',
        renderItem: (params: any, api: any) => {
          const categoryIndex = api.value(0)
          const start = api.coord([api.value(1), categoryIndex])
          const end = api.coord([api.value(2), categoryIndex])
          const height = api.size([0, 1])[1] * 0.7 // Increase height slightly
          const width = end[0] - start[0]
          
          if (width < 5) return // Too small to render

          const y = start[1] - height / 2
          // Increase header width even more
          const headerWidth = Math.min(width * 0.5, 100)
          
          // Data from the original item
          // api.style() gives us the base style with color. 
          // However, we need accessing custom properties.
          // Echats 'api' doesn't easily expose params.dataIndex's full object data in renderItem directly via api.value if it's not a dimension.
          // But params.dataIndex corresponds to data[dataIndex]
          
          // We can encode extra info in style or just ensure colors are pre-calculated
          // Let's assume style.fill is the 'base' color (dark)
          const baseColor = api.style().fill
          
          // Workaround: We prepared `itemStyle: { color: darkColor, ... }` in data.
          // We can use opacity for the light part.
          const darkColor = baseColor
          // const lightColor = baseColor // Unused

          // Access data directly from closure using dataIndex to avoid undefined params.data
          const dataItem = data[params.dataIndex]
          const taskName = (dataItem as any).taskName || ''
          const routeNo = taskName.split(' ')[0].split('-')[0] // Extract Route like "101路"
          const timeRange = (dataItem as any).timeRange || ''

          // Define LOGICAL rectangles first (before clipping)
          // 1. Header Logical (Left side)
          const headerLogical = {
            x: start[0],
            y: y,
            width: headerWidth,
            height: height
          }
          
          // 2. Body Logical (Right side)
          const bodyLogical = {
            x: start[0] + headerWidth,
            y: y, 
            width: Math.max(0, width - headerWidth),
            height: height
          }
          
          // Helper to clip a rect against the coordinate system
          const clip = (r: {x:number, y:number, width:number, height:number}) => {
             return echarts.graphic.clipRectByRect(r, {
              x: params.coordSys.x,
              y: params.coordSys.y,
              width: params.coordSys.width,
              height: params.coordSys.height
            })
          }

          const children: any[] = []
          
          // Render Header
          const headerVisible = clip(headerLogical)
          if (headerVisible) {
              children.push({
                  type: 'rect',
                  shape: headerVisible,
                  style: { fill: darkColor }
              })
              
              // Text logic: Render text if the logical header start is reasonably visible
              // We anchor text to the logical start (headerLogical.x) + padding
              // We check if this point is within the visible area
              const textX = headerLogical.x + 5
               if (textX >= params.coordSys.x && textX < params.coordSys.x + params.coordSys.width) {
                   children.push({
                        type: 'text',
                        x: textX,
                        y: headerVisible.y + headerVisible.height / 2,
                        style: {
                            text: routeNo,
                            fill: '#000',
                            font: 'bold 10px sans-serif',
                            align: 'left',
                            verticalAlign: 'middle',
                            width: headerLogical.width - 5,
                            overflow: 'truncate'
                        }
                   })
               }
          }
          
          // Render Body
          const bodyVisible = clip(bodyLogical)
          if (bodyVisible) {
              children.push({
                  type: 'rect',
                  shape: bodyVisible,
                  style: { fill: darkColor, opacity: 0.4 } 
              })
              
              // Text logic: Render text if the logical body start is visible
              const textX = bodyLogical.x + 5
              if (textX >= params.coordSys.x && textX < params.coordSys.x + params.coordSys.width) {
                   children.push({
                        type: 'text',
                        x: textX,
                        y: bodyVisible.y + bodyVisible.height / 2,
                        style: {
                            text: timeRange,
                            fill: '#000',
                            font: '10px sans-serif',
                            align: 'left',
                            verticalAlign: 'middle',
                            width: bodyLogical.width - 5,
                            overflow: 'truncate'
                        }
                   })
              }
          }

          return {
            type: 'group',
            children: children
          }
        },
        encode: {
          x: [1, 2],
          y: 0
        },
        data: data
      }
    ]
  }

  chart.setOption(option)
}

watch(() => [props.tasks, props.resources], updateChart, { deep: true })

onMounted(() => {
  initChart()
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  chart?.dispose()
})
</script>

<template>
  <div class="gantt-chart common-card">
    <div ref="chartRef" :style="{ height: height || '500px', width: '100%' }"></div>
  </div>
</template>

<style scoped lang="scss">
.gantt-chart {
  padding: $spacing-md;
}
</style>
