import request from '@/utils/request'

export interface Driver {
    id: string
    name: string
    employee_id: string
    phone?: string
    license_number?: string
    company?: string
    fleet?: string
    status: string
}

export const getDrivers = (params?: { name?: string; employee_id?: string; status?: string; skip?: number; limit?: number }) => {
    return request.get('/drivers', { params })
}

export const updateDriver = (id: string, data: Partial<Driver>) => {
    return request.patch(`/drivers/${id}`, data)
}
