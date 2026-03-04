import request from '@/utils/request'

export interface Depot {
    id: string
    name: string
    address?: string
    capacity?: number
    company?: string
    longitude?: number
    latitude?: number
    service_routes?: string
}

export const getDepots = (params?: { name?: string; company?: string; skip?: number; limit?: number }) => {
    return request.get('/depots', { params })
}
