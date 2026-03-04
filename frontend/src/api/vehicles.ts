import request from '@/utils/request'

export interface Vehicle {
    id: string
    vehicle_no: string
    plate_no?: string
    company?: string
    fleet?: string
    depot?: string
    vehicle_type?: string
    brand?: string
    model?: string
    fuel_type?: string
    seat_count?: number
    capacity?: number
    purchase_date?: string
    status: string
}

export interface VehicleListResponse {
    code: number
    data: Vehicle[]
}

// 获取车辆列表
export const getVehicles = (params?: { vehicle_no?: string; status?: string; skip?: number; limit?: number }) => {
    return request.get('/vehicles', { params })
}

// 更新车辆状态
export const updateVehicleStatus = (id: string, status: string) => {
    return request.patch(`/vehicles/${id}`, { status })
}
