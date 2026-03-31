import { createRouter, createWebHistory } from 'vue-router'
import SubmitTask from '@/views/SubmitTask.vue'
import TaskHistory from '@/views/TaskHistory.vue'
import AlertManagement from '@/views/AlertManagement.vue'
import Login from '@/views/Login.vue'

const routes = [
  {
    path: '/',
    redirect: '/submit'
  },
  {
    path: '/login',
    name: 'Login',
    component: Login,
    meta: {
      title: '用户登录',
      requiresGuest: true // 只允许未登录用户访问
    }
  },
  {
    path: '/submit',
    name: 'SubmitTask',
    component: SubmitTask,
    meta: {
      title: '提交检测任务',
      requiresAuth: true
    }
  },
  {
    path: '/history',
    name: 'TaskHistory',
    component: TaskHistory,
    meta: {
      title: '历史检测记录',
      requiresAuth: true
    }
  },
  {
    path: '/alerts',
    name: 'AlertManagement',
    component: AlertManagement,
    meta: {
      title: '告警管理',
      requiresAuth: true
    }
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach(async (to, from, next) => {
  // 设置页面标题
  if (to.meta.title) {
    document.title = `${to.meta.title} - 智能安防系统`
  }
  
  // 检查是否需要认证 - 使用localStorage直接检查避免循环依赖
  const token = localStorage.getItem('access_token')
  const isAuthenticated = !!token
  
  // 检查是否需要认证
  if (to.meta.requiresAuth) {
    if (!isAuthenticated) {
      // 未登录，跳转到登录页面
      console.log('未登录，跳转到登录页面')
      next({
        name: 'Login',
        query: { redirect: to.fullPath } // 保存原始路径用于登录后跳转
      })
      return
    }
  }
  
  // 检查是否需要访客状态（仅对未登录用户）
  if (to.meta.requiresGuest) {
    if (isAuthenticated) {
      // 已登录，跳转到主页
      console.log('已登录，跳转到主页')
      next({ path: '/' })
      return
    }
  }
  
  next()
})

export default router
