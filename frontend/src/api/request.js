import axios from 'axios'
import router from '@/router'

// 创建axios实例
const request = axios.create({
  baseURL: '/api',  // 与Vite代理配置匹配
  timeout: 30000, // 30秒超时
  headers: {
    'Content-Type': 'application/json',
  }
})

// 请求拦截器
request.interceptors.request.use(
  config => {
    // 在发送请求之前做些什么
    console.log('Request:', config.method?.toUpperCase(), config.url)
    
    // 如果是FormData，不设置Content-Type，让浏览器自动设置
    if (config.data instanceof FormData) {
      delete config.headers['Content-Type']
    }
    
    // 添加JWT Token - 使用localStorage避免循环依赖
    const token = localStorage.getItem('access_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    
    return config
  },
  error => {
    // 对请求错误做些什么
    console.error('Request Error:', error)
    return Promise.reject(error)
  }
)

// 响应拦截器
request.interceptors.response.use(
  response => {
    // 2xx 范围内的状态码都会触发该函数
    console.log('Response:', response.status, response.config.url)
    return response
  },
  async error => {
    // 超出 2xx 范围的状态码都会触发该函数
    console.error('Response Error:', error)
    
    // 处理不同的错误状态码
    if (error.response) {
      const { status, data, config } = error.response
      
      let message = ''
      switch (status) {
        case 400:
          message = data.message || '请求参数错误'
          break
        case 401:
          message = '未授权，请重新登录'
          
          // 如果是401错误，清除token并跳转到登录页
          localStorage.removeItem('access_token')
          localStorage.removeItem('refresh_token')
          
          // 避免在登录页面重复跳转
          if (router.currentRoute.value.name !== 'Login') {
            router.push({
              name: 'Login',
              query: { redirect: router.currentRoute.value.fullPath }
            })
          }
          break
        case 403:
          message = '拒绝访问'
          break
        case 404:
          message = '请求的资源不存在'
          break
        case 500:
          message = '服务器内部错误'
          break
        default:
          message = data.message || '请求失败'
      }
      console.error(`HTTP ${status}:`, message)
    } else if (error.request) {
      // 请求已经发出，但没有收到响应
      console.error('网络错误，请检查网络连接')
    } else {
      // 发送请求时出了点问题
      console.error('请求配置错误')
    }
    
    return Promise.reject(error)
  }
)

export default request
