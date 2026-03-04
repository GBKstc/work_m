import request from '@/utils/request'

export interface Route {
    id: string
    route_no: string
    route_name?: string
    company?: string
    fleet?: string
    route_type?: string
    line_status?: string
    start_station?: string
    end_station?: string
    upstream_length?: number
    down_length?: number
    total_stations?: number
    total_vehicles?: number
    total_departures?: number
}

export interface RouteListResponse {
    code: number
    data: {
        items: Route[]
        total: number
    }
}

export const getRoutes = (params?: { company?: string; skip?: number; limit?: number }) => {
    return request.get('/routes', { params })
}
