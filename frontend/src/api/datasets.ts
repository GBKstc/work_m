import request from '@/utils/request'

export interface DataSet {
    id: string
    name: string
    description?: string
    file_type: string
    file_path: string
    original_filename: string
    file_size?: number
    version: number
    is_active: boolean
    created_at: string
    uploaded_by?: string
}

export interface DataSetListResponse {
    datasets: DataSet[]
    total: number
}

export const getDatasets = (params?: { file_type?: string }) => {
    return request.get<DataSetListResponse>('/datasets', { params })
}

export const getDataset = (id: string) => {
    return request.get<DataSet>(`/datasets/${id}`)
}

export const deleteDataset = (id: string) => {
    return request.delete(`/datasets/${id}`)
}

export const uploadDataset = (formData: FormData) => {
    return request.post<DataSet>('/datasets/upload', formData, {
        headers: {
            'Content-Type': 'multipart/form-data'
        }
    })
}
