import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:5000/api',
})

api.interceptors.request.use((request) => {
  const token = localStorage.getItem('trekToken')
  if (token) request.headers.Authorization = `Bearer ${token}`
  return request
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('trekToken')
      localStorage.removeItem('trekRole')
      localStorage.removeItem('trekUser')
    }
    return Promise.reject(error)
  },
)

export default api
