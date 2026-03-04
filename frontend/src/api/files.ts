import request from '@/utils/request'

export interface FileItem {
    name: string
    path: string
    type: string
    size: number
}

// List files in data directory
export const listDataFiles = () => {
    return request.get<any, FileItem[]>('/files?directory=data')
}

// List files in output directory
export const listOutputFiles = () => {
    return request.get<any, FileItem[]>('/files?directory=output')
}
