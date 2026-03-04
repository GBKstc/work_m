import request from '@/utils/request'

export interface Station {
    id: string
    station_name: string
    station_order: number
    direction?: string
    route_id: string
    route_no?: string
    longitude?: number
    latitude?: number
    is_terminal: boolean
}

export const getStations = (params?: { station_name?: string; route_no?: string; skip?: number; limit?: number }) => {
    return request.get('/stations', { params })
}
