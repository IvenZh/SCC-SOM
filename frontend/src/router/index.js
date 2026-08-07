import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  { path: '/login', name: 'login', component: () => import('../views/Login.vue'), meta: { public: true } },
  {
    path: '/',
    component: () => import('../layouts/MainLayout.vue'),
    children: [
      { path: '', redirect: '/dashboard' },
      { path: 'dashboard', name: 'dashboard', component: () => import('../views/Dashboard.vue') },
      { path: 'employees', name: 'employees', component: () => import('../views/Employees.vue') },
      { path: 'shifts', name: 'shifts', component: () => import('../views/Shifts.vue') },
      { path: 'overtime', name: 'overtime', component: () => import('../views/Overtime.vue') },
      { path: 'approvals', name: 'approvals', component: () => import('../views/Approvals.vue') },
      { path: 'publish', name: 'publish', component: () => import('../views/Publish.vue') },
      { path: 'quotas', name: 'quotas', component: () => import('../views/Quotas.vue') },
      { path: 'linkage', name: 'linkage', component: () => import('../views/Linkage.vue') },
      { path: 'history', name: 'history', component: () => import('../views/History.vue') }
    ]
  },
  { path: '/:pathMatch(.*)*', redirect: '/dashboard' }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// 路由守卫：未登录跳登录页
router.beforeEach((to) => {
  const token = localStorage.getItem('som_token')
  if (!to.meta.public && !token) {
    return { name: 'login' }
  }
  return true
})

export default router
