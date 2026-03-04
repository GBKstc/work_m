import request from '@/utils/request'

// 获取可用算法列表
export const getAlgorithms = () => {
    return request.get('/optimization/algorithms')
}

// 运行优化算法
export const runOptimization = (params: { algo_id: string; params?: object; data_set_id?: string }) => {
    return request.post('/optimization/run', params)
}

// 查询任务状态
export const getTaskStatus = (taskId: string) => {
    return request.get(`/optimization/tasks/${taskId}`)
}

export const getOptimizationResult = (_id: string) => {
    return Promise.resolve({
        code: 200,
        data: {
            stats: [
                { label: '总班次', value: 142, unit: '班' },
                { label: '需车辆', value: 18, unit: '辆' },
                { label: '驾驶员', value: 20, unit: '人' },
                { label: '平均工时', value: 7.5, unit: '小时' }
            ],
            timetable: Array.from({ length: 10 }).map((_, i) => ({
                id: i + 1,
                startTime: `${6 + i}:00`,
                endTime: `${7 + i}:30`,
                vehicle: `V${1001 + i}`,
                driver: `D${2001 + i}`
            })),
            gantt: [] // Mock empty for now
        }
    })
}

export const getVehicleAllocationAnalysis = (_params: any) => {
    return request.get('/optimization/analysis/vehicle-allocation')
}

export const processScheduleData = (formData: FormData) => {
    return request.post('/optimization/existing-timetable/process-schedule', formData, {
        headers: {
            'Content-Type': 'multipart/form-data'
        }
    })
}

export const runExistingTimetableOptimization = (formData: FormData) => {
    return request.post('/optimization/existing-timetable/run', formData, {
        headers: {
            'Content-Type': 'multipart/form-data'
        }
    })
}

export const runShiftSequenceOptimization = (formData: FormData) => {
    return request.post('/optimization/shift-sequence/run', formData)
}

export const getShiftSequenceTaskStatus = (taskId: string) => {
    return request.get(`/optimization/shift-sequence/status/${taskId}`)
}

// Upload Supply Demand Data
export const uploadSupplyDemandData = (formData: FormData) => {
    return request.post('/optimization/existing-timetable/upload-supply-demand', formData, {
        headers: {
            'Content-Type': 'multipart/form-data'
        }
    })
}


export const runNewTimetableOptimization = (params: { single_trip_duration: number; vehicle_count: number; start_time: string; end_time: string }) => {
    return request.post('/optimization/new-timetable/run', params)
}

export const runAISchedulingOptimization = (formData: FormData) => {
    return request.post('/optimization/ai-scheduling/analyze', formData, {
        headers: {
            'Content-Type': 'multipart/form-data'
        }
    })
}

export const getAISchedulingStatus = (taskId: string) => {
    return request.get(`/optimization/ai-scheduling/status/${taskId}`)
}

export const downloadAISchedulingResult = (taskId: string) => {
    return `/api/v1/optimization/ai-scheduling/download/${taskId}`
}

