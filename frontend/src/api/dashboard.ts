import request from '@/utils/request'

// 获取仪表盘 KPI 数据 (Real API)
export const getDashboardKpi = () => {
    return request.get('/dashboard/kpi')
}

// 获取客流趋势数据 (Real API)
export const getDashboardTrends = () => {
    return request.get('/dashboard/trends')
}

// 获取车辆状态分布 (Real API)
export const getDashboardStatus = () => {
    return request.get('/dashboard/status')
}

// 获取线路排名 (Real API)
export const getDashboardRank = () => {
    return request.get('/dashboard/rank')
}

// 获取准点率详情 (Real API)
export const getPunctualityDetail = () => {
    return request.get('/dashboard/punctuality-detail')
}

// 批量导入准点率数据
export const importPunctualityData = () => {
    return request.post('/dashboard/punctuality/import')
}

// 聚合接口: 获取所有仪表盘数据
export const getDashboardData = async () => {
    try {
        const [kpiRes, trendsRes, statusRes, rankRes] = await Promise.all([
            getDashboardKpi(),
            getDashboardTrends(),
            getDashboardStatus(),
            getDashboardRank()
        ])



        // 提取客流数据日期
        const passengerFlowDate = trendsRes.data?.passenger_flow_date_range || '未导入'

        return {
            code: 200,
            data: {
                kpi: kpiRes.data?.kpi || {},
                trends: trendsRes.data?.trends || {},
                trends_status: trendsRes.data?.data_status || '缺少数据',
                status: statusRes.data?.status || [],
                rank: rankRes.data?.rank || {},
                rank_status: rankRes.data?.data_status || '缺少数据',
                data_dates: {
                    ...(kpiRes.data?.data_dates || {
                        vehicle_ledger: '未导入',
                        operation_detail: '未导入',
                        schedule: '未导入'
                    }),
                    passenger_flow: passengerFlowDate
                }
            }
        }
    } catch (error) {
        console.error('Failed to fetch dashboard data:', error)
        // 返回默认值避免页面崩溃
        return {
            code: 500,
            data: {
                kpi: { available: 0, operating: 0, maintenance: 0, shifts: 0, punctuality: 0 },
                trends: { xAxis: [], series: [] },
                status: [],
                rank: { xAxis: [], series: [] }
            }
        }
    }
}
