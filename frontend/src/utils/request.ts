import axios from 'axios'

const service = axios.create({
    baseURL: '/api/v1',
    timeout: 5000
})

service.interceptors.request.use(
    (config) => {
        // Add token if needed
        return config
    },
    (error) => {
        return Promise.reject(error)
    }
)

service.interceptors.response.use(
    (response) => {
        return response.data
    },
    (error) => {
        return Promise.reject(error)
    }
)

export default service
