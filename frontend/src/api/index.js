// 导入所有API模块
import { taskApi } from './task'
import { alertApi } from './alert'
import { authApi } from './auth'

// 统一导出
export {
  taskApi,
  alertApi,
  authApi
}

// 默认导出（可选）
export default {
  task: taskApi,
  alert: alertApi,
  auth: authApi
}
