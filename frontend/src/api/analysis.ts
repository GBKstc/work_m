import request from '@/utils/request'

// 获取线路列表
export const getRoutes = (params?: { company?: string }) => {
    return request.get('/routes', { params })
}

// 获取线路发车表
export const getRouteDepartures = (routeId: string, params?: { day_type?: string }) => {
    return request.get(`/routes/${routeId}/departures`, { params })
}

// 供需分析数据 - 调用真实 API
export const getSupplyDemandData = (params?: any) => {
    return request.get('/analysis/supply-demand', { params })
}

// 效益分析数据
export const getAnalysisData = async (_params: any) => {
    try {
        const routesRes = await getRoutes()
        const routeCount = routesRes.data?.total || 0

        return {
            code: 200,
            data: {
                kpi: {
                    efficiency: 92,
                    cost: 12500,
                    satisfaction: 4.8,
                    routeCount
                }
            }
        }
    } catch (error) {
        return {
            code: 500,
            data: { kpi: { efficiency: 0, cost: 0, satisfaction: 0 } }
        }
    }
}

// 获取准点率分析数据 (趋势 + 排名)
export const getPunctualityAnalysis = (params?: any) => {
    return request.get('/analysis/punctuality', { params })
}
// 获取待班分析数据
export const getStandbyAnalysis = (params?: any) => {
    return request.get('/analysis/standby', { params })
}

// 批量导入待班数据
export const importStandbyData = () => {
    return request.post('/analysis/standby/import')
}

// 获取空驶分析数据
export const getDeadheadAnalysis = (params?: any) => {
    return request.get('/analysis/deadhead', { params })
}

// 批量导入空驶数据
export const importDeadheadData = () => {
    return request.post('/analysis/deadhead/import')
}

// 获取行程分析数据
export const getTravelAnalysis = (params?: any) => {
    return request.get('/analysis/travel', { params })
}

// 批量导入行程数据
export const importTravelData = () => {
    return request.post('/analysis/travel/import')
}

// 获取驾驶员扶轮时间分析数据 (箱线图)
export const getDriverTimeAnalysis = (params?: any) => {
    return request.get('/analysis/driver-time', { params })
}

// 批量导入驾驶员时间数据
export const importDriverTimeData = () => {
    return request.post('/analysis/driver-time/import')
}

// 获取分公司列表
export const getAnalysisCompanies = () => {
    return request.get('/analysis/companies')
}

// 获取车队列表
export const getAnalysisFleets = (params?: { company?: string }) => {
    return request.get('/analysis/fleets', { params })
}

// 获取数据来源列表
export const getAnalysisDataSources = () => {
    return request.get('/analysis/data-sources')
}

// 获取配车优化建议
export const getOptimizationResult = (params?: any) => {
    return request.get('/analysis/optimization', { params })
}

// 获取线路供需匹配分析 (时刻表用)
export const getSupplyDemandMatching = (params?: any) => {
    return request.get('/analysis/supply-demand-matching', { params })
}

// 获取线路列表
export const getAnalysisRoutes = () => {
    return request.get('/analysis/routes')
}

// 计算线路供需匹配分析
export const calculateSupplyDemandMatching = () => {
    return request.post('/analysis/supply-demand-matching/calculate')
}

// 计算线路运营指标（配车用）
export const calculateOptimizationResult = () => {
    return request.post('/analysis/optimization/calculate')
}
