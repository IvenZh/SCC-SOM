// Axios 封装：统一鉴权头、错误提示
import axios from 'axios'
import { createDiscreteApi } from 'naive-ui'

const { message } = createDiscreteApi(['message'])

const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || '',
  timeout: 20000
})

// 请求拦截：附加 JWT
http.interceptors.request.use((config) => {
  const token = localStorage.getItem('som_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// 响应拦截：401 跳登录，统一错误提示
http.interceptors.response.use(
  (res) => {
    // blob 下载需保留完整 response（含 headers 里的文件名）
    if (res.config.responseType === 'blob') {
      return res
    }
    return res.data
  },
  (err) => {
    const status = err.response?.status
    const detail = err.response?.data?.detail
    const isLoginRequest = err.config?.url?.includes('/login')
    // L-3 修复：登录接口本身的 401 不跳转（已在登录页），避免丢失错误提示
    if (status === 401 && !isLoginRequest) {
      localStorage.removeItem('som_token')
      localStorage.removeItem('som_user')
      window.location.href = '/login'
    }
    message.error(typeof detail === 'string' ? detail : (err.message || '请求失败'))
    return Promise.reject(err)
  }
)

export default http
