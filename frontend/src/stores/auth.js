import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi } from '@/api'

export const useAuthStore = defineStore('auth', () => {
  // 状态数据
  const user = ref(null)
  const token = ref(localStorage.getItem('access_token') || null)
  const refreshToken = ref(localStorage.getItem('refresh_token') || null)
  const loading = ref(false)

  // 计算属性
  const isAuthenticated = computed(() => {
    return !!(token.value && user.value)
  })

  const userInfo = computed(() => {
    return user.value || {}
  })

  // Token管理
  const setTokens = (accessToken, refreshTokenValue) => {
    token.value = accessToken
    refreshToken.value = refreshTokenValue
    
    if (accessToken) {
      localStorage.setItem('access_token', accessToken)
    } else {
      localStorage.removeItem('access_token')
    }
    
    if (refreshTokenValue) {
      localStorage.setItem('refresh_token', refreshTokenValue)
    } else {
      localStorage.removeItem('refresh_token')
    }
  }

  const clearTokens = () => {
    token.value = null
    refreshToken.value = null
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
  }

  // 设置用户信息
  const setUser = (userInfo) => {
    user.value = userInfo
  }

  const clearUser = () => {
    user.value = null
  }

  // 用户注册
  const register = async (userData) => {
    loading.value = true
    try {
      console.log('发送注册请求，数据:', userData)
      const response = await authApi.register(userData)
      console.log('注册响应:', response)
      
      if (response.data && response.data.data) {
        const { access, refresh, user: userInfo } = response.data.data
        
        // 保存认证信息
        setTokens(access, refresh)
        setUser(userInfo)
        
        console.log('注册成功:', userInfo)
        return { success: true, user: userInfo }
      } else {
        throw new Error('注册响应数据格式错误')
      }
    } catch (error) {
      console.error('注册失败，完整错误信息:', error)
      console.error('错误响应:', error.response)
      clearTokens()
      clearUser()
      throw error
    } finally {
      loading.value = false
    }
  }

  // 用户登录
  const login = async (credentials) => {
    loading.value = true
    try {
      const response = await authApi.login(credentials)
      
      if (response.data && response.data.data) {
        const { access, refresh, user: userInfo } = response.data.data
        
        // 保存认证信息
        setTokens(access, refresh)
        setUser(userInfo)
        
        console.log('登录成功:', userInfo)
        return { success: true, user: userInfo }
      } else {
        throw new Error('登录响应数据格式错误')
      }
    } catch (error) {
      console.error('登录失败:', error)
      clearTokens()
      clearUser()
      throw error
    } finally {
      loading.value = false
    }
  }

  // 用户登出
  const logout = async () => {
    loading.value = true
    try {
      if (refreshToken.value) {
        await authApi.logout({ refresh: refreshToken.value })
      }
    } catch (error) {
      console.error('登出API调用失败:', error)
      // 即使API调用失败，也要清除本地数据
    } finally {
      // 清除本地认证信息
      clearTokens()
      clearUser()
      loading.value = false
      console.log('用户已登出')
    }
  }

  // 获取用户资料
  const fetchProfile = async () => {
    if (!token.value) {
      return false
    }

    try {
      const response = await authApi.getProfile()
      
      if (response.data && response.data.data) {
        setUser(response.data.data)
        return true
      }
      return false
    } catch (error) {
      console.error('获取用户资料失败:', error)
      
      // 如果是401错误，清除认证信息
      if (error.response?.status === 401) {
        clearTokens()
        clearUser()
      }
      
      return false
    }
  }

  // 更新用户资料
  const updateProfile = async (userData) => {
    loading.value = true
    try {
      const response = await authApi.updateProfile(userData)
      
      if (response.data && response.data.data) {
        setUser(response.data.data)
        return { success: true, user: response.data.data }
      }
      
      throw new Error('更新资料响应数据格式错误')
    } catch (error) {
      console.error('更新用户资料失败:', error)
      throw error
    } finally {
      loading.value = false
    }
  }

  // 修改密码
  const changePassword = async (passwordData) => {
    loading.value = true
    try {
      await authApi.changePassword(passwordData)
      return { success: true }
    } catch (error) {
      console.error('修改密码失败:', error)
      throw error
    } finally {
      loading.value = false
    }
  }

  // 刷新Token
  const refreshAccessToken = async () => {
    if (!refreshToken.value) {
      clearTokens()
      clearUser()
      return false
    }

    try {
      const response = await authApi.refreshToken({
        refresh: refreshToken.value
      })
      
      if (response.data && response.data.access) {
        setTokens(response.data.access, refreshToken.value)
        return true
      }
      
      return false
    } catch (error) {
      console.error('刷新Token失败:', error)
      clearTokens()
      clearUser()
      return false
    }
  }

  // 验证Token有效性
  const verifyToken = async () => {
    if (!token.value) {
      return false
    }

    try {
      const response = await authApi.verifyToken()
      
      if (response.data && response.data.user) {
        setUser(response.data.user)
        return true
      }
      
      return false
    } catch (error) {
      console.error('Token验证失败:', error)
      
      // 尝试刷新Token
      const refreshSuccess = await refreshAccessToken()
      if (refreshSuccess) {
        // 刷新成功后重新验证
        return await verifyToken()
      }
      
      // 刷新失败，清除认证信息
      clearTokens()
      clearUser()
      return false
    }
  }

  // 初始化认证状态
  const initAuth = async () => {
    if (token.value) {
      // 验证现有Token
      const isValid = await verifyToken()
      if (!isValid) {
        // Token无效，尝试获取用户资料
        const profileSuccess = await fetchProfile()
        if (!profileSuccess) {
          // 完全失败，清除认证信息
          clearTokens()
          clearUser()
        }
      }
    }
  }

  return {
    // 状态
    user,
    token,
    refreshToken,
    loading,
    
    // 计算属性
    isAuthenticated,
    userInfo,
    
    // 方法
    register,
    login,
    logout,
    fetchProfile,
    updateProfile,
    changePassword,
    refreshAccessToken,
    verifyToken,
    initAuth,
    setTokens,
    clearTokens,
    setUser,
    clearUser
  }
}, {
  // 移除persist配置，因为没有安装pinia-plugin-persistedstate
  // persist: {
  //   key: 'auth-store',
  //   storage: localStorage,
  //   paths: ['user'] // 只持久化用户信息，token通过localStorage单独管理
  // }
})
