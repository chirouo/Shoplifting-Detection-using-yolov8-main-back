import request from './request'

// 认证相关API
export const authApi = {
  // 用户注册
  register(data) {
    return request.post('/auth/register/', data)
  },

  // 用户登录
  login(data) {
    return request.post('/auth/login/', data)
  },

  // 用户登出
  logout(data) {
    return request.post('/auth/logout/', data)
  },

  // 获取用户资料
  getProfile() {
    return request.get('/auth/profile/')
  },

  // 更新用户资料
  updateProfile(data) {
    return request.put('/auth/profile/', data)
  },

  // 修改密码
  changePassword(data) {
    return request.post('/auth/change-password/', data)
  },

  // 刷新Token
  refreshToken(data) {
    return request.post('/auth/token/refresh/', data)
  },

  // 验证Token
  verifyToken() {
    return request.get('/auth/token/verify/')
  },

  // 获取认证状态
  getAuthStatus() {
    return request.get('/auth/status/')
  }
}
