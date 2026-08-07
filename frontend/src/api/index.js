import http from './http'

// 认证
export const login = (data) => http.post('/api/auth/login', data, {
  headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
})
export const getMe = () => http.get('/api/auth/me')

// 部门 & 员工
export const getDepartments = () => http.get('/api/departments')
export const getEmployees = (params) => http.get('/api/employees', { params })
export const createEmployee = (data) => http.post('/api/employees', data)
export const updateEmployee = (id, data) => http.put(`/api/employees/${id}`, data)
export const deleteEmployee = (id) => http.delete(`/api/employees/${id}`)

// 排班
export const getShifts = (params) => http.get('/api/shifts', { params })
export const createShift = (data) => http.post('/api/shifts', data)
export const updateShift = (id, data) => http.put(`/api/shifts/${id}`, data)
export const deleteShift = (id) => http.delete(`/api/shifts/${id}`)

// 加班
export const getOvertime = (params) => http.get('/api/overtime', { params })
export const createOvertime = (data) => http.post('/api/overtime', data)
export const updateOvertime = (id, data) => http.put(`/api/overtime/${id}`, data)
export const deleteOvertime = (id) => http.delete(`/api/overtime/${id}`)
export const approveOvertime = (id, data) => http.post(`/api/overtime/${id}/approve`, data)
export const getLimits = (name, params) => http.get(`/api/overtime/limits/${name}`, { params })

// 生产管理部
export const publish = (data) => http.post('/api/publish', data)
export const listPublishes = () => http.get('/api/publish')
export const unpublish = (date) => http.delete(`/api/publish/${date}`)
export const exportOvertime = (params) => http.get('/api/export/overtime', { params, responseType: 'blob' })
export const exportShift = (params) => http.get('/api/export/shift', { params, responseType: 'blob' })
export const monthlySummary = (params) => http.get('/api/summary/monthly', { params })
export const exportMonthlySummary = (params) => http.get('/api/summary/monthly/export', { params, responseType: 'blob' })
export const getDashboard = () => http.get('/api/dashboard')
export const getBalance = (params) => http.get('/api/balance', { params })
export const getTeams = () => http.get('/api/teams')

// 部门人数额度
export const getQuotas = () => http.get('/api/quotas')
export const upsertQuota = (data) => http.post('/api/quotas', data)
export const deleteQuota = (id) => http.delete(`/api/quotas/${id}`)

// 跨部门联动
export const getLinkageRules = () => http.get('/api/linkage/rules')
export const createLinkageRule = (data) => http.post('/api/linkage/rules', data)
export const deleteLinkageRule = (id) => http.delete(`/api/linkage/rules/${id}`)
export const getLinkageRequests = (params) => http.get('/api/linkage/requests', { params })
export const createLinkageRequest = (data) => http.post('/api/linkage/requests', data)
export const respondLinkageRequest = (id, data) => http.post(`/api/linkage/requests/${id}/respond`, data)

// 系统设置
export const getSettings = () => http.get('/api/settings')
export const setSetting = (key, value) => http.put(`/api/settings/${key}`, { key, value })
export const getDeadlines = () => http.get('/api/settings/deadline')

// 历史回顾
export const getHistoryOvertime = (params) => http.get('/api/history/overtime', { params })
export const getHistoryShifts = (params) => http.get('/api/history/shifts', { params })
export const getHistorySummary = (params) => http.get('/api/history/summary', { params })
