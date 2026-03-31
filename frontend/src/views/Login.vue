<template>
  <div class="login-page">
    <div class="login-container">
      <div class="login-card">
        <div class="login-header">
          <h2>{{ isRegister ? '用户注册' : '用户登录' }}</h2>
          <p>{{ isRegister ? '创建新账户' : '智能安防盗窃检测系统' }}</p>
        </div>
        
        <form @submit.prevent="handleSubmit" class="login-form">
          <div class="form-group">
            <label for="username">用户名</label>
            <input 
              id="username"
              type="text" 
              v-model="form.username" 
              placeholder="请输入用户名"
              :disabled="loading"
              required
              class="form-input"
            />
          </div>
          
          <div class="form-group" v-if="isRegister">
            <label for="email">邮箱</label>
            <input 
              id="email"
              type="email" 
              v-model="form.email" 
              placeholder="请输入邮箱地址"
              :disabled="loading"
              required
              class="form-input"
            />
          </div>
          
          <div class="form-group" v-if="isRegister">
            <label for="firstName">姓</label>
            <input 
              id="firstName"
              type="text" 
              v-model="form.first_name" 
              placeholder="请输入姓"
              :disabled="loading"
              class="form-input"
            />
          </div>
          
          <div class="form-group" v-if="isRegister">
            <label for="lastName">名</label>
            <input 
              id="lastName"
              type="text" 
              v-model="form.last_name" 
              placeholder="请输入名"
              :disabled="loading"
              class="form-input"
            />
          </div>
          
          <div class="form-group">
            <label for="password">密码</label>
            <input 
              id="password"
              type="password" 
              v-model="form.password" 
              placeholder="请输入密码"
              :disabled="loading"
              required
              class="form-input"
            />
          </div>
          
          <div class="form-group" v-if="isRegister">
            <label for="passwordConfirm">确认密码</label>
            <input 
              id="passwordConfirm"
              type="password" 
              v-model="form.password_confirm" 
              placeholder="请再次输入密码"
              :disabled="loading"
              required
              class="form-input"
            />
          </div>
          
          <div class="form-group">
            <button 
              type="submit" 
              :disabled="loading" 
              class="btn btn-primary btn-full"
            >
              {{ loading ? '处理中...' : (isRegister ? '注册' : '登录') }}
            </button>
          </div>
          
          <div class="form-group">
            <p class="switch-mode">
              {{ isRegister ? '已有账户？' : '还没有账户？' }}
              <a href="#" @click.prevent="toggleMode" class="switch-link">
                {{ isRegister ? '立即登录' : '立即注册' }}
              </a>
            </p>
          </div>
        </form>
        
        <div v-if="message" class="message" :class="messageType">
          <pre v-if="messageType === 'error' && message.includes(':')" class="error-details">{{ message }}</pre>
          <span v-else>{{ message }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

// 路由和状态管理
const router = useRouter()
const authStore = useAuthStore()

// 响应式数据
const isRegister = ref(false)
const loading = ref(false)
const message = ref('')
const messageType = ref('')

const form = reactive({
  username: '',
  email: '',
  first_name: '',
  last_name: '',
  password: '',
  password_confirm: ''
})

// 切换登录/注册模式
const toggleMode = () => {
  isRegister.value = !isRegister.value
  clearForm()
  clearMessage()
}

// 清空表单
const clearForm = () => {
  Object.keys(form).forEach(key => {
    form[key] = ''
  })
}

// 清空消息
const clearMessage = () => {
  message.value = ''
  messageType.value = ''
}

// 显示消息
const showMessage = (msg, type = 'info') => {
  message.value = msg
  messageType.value = type
  setTimeout(() => {
    clearMessage()
  }, 5000)
}

// 表单验证
const validateForm = () => {
  if (!form.username.trim()) {
    showMessage('请输入用户名', 'error')
    return false
  }
  
  if (!form.password.trim()) {
    showMessage('请输入密码', 'error')
    return false
  }
  
  if (isRegister.value) {
    if (!form.email.trim()) {
      showMessage('请输入邮箱地址', 'error')
      return false
    }
    
    if (form.password !== form.password_confirm) {
      showMessage('两次输入的密码不一致', 'error')
      return false
    }
    
    if (form.password.length < 6) {
      showMessage('密码长度至少6位', 'error')
      return false
    }
  }
  
  return true
}

// 处理表单提交
const handleSubmit = async () => {
  clearMessage()
  
  if (!validateForm()) {
    return
  }
  
  loading.value = true
  
  try {
    if (isRegister.value) {
      // 注册 - 只传递需要的字段
      const registerData = {
        username: form.username,
        email: form.email,
        password: form.password,
        password_confirm: form.password_confirm,
        first_name: form.first_name || '',
        last_name: form.last_name || ''
      }
      console.log('发送注册数据:', registerData)
      await authStore.register(registerData)
      showMessage('注册成功！', 'success')
      // 注册成功后跳转到主页
      setTimeout(() => {
        router.push('/')
      }, 1000)
    } else {
      // 登录
      await authStore.login({
        username: form.username,
        password: form.password
      })
      showMessage('登录成功！', 'success')
      // 登录成功后跳转到主页
      setTimeout(() => {
        router.push('/')
      }, 1000)
    }
  } catch (error) {
    console.error('认证失败:', error)
    console.error('错误响应详情:', error.response)
    
    let errorMessage = '操作失败'
    
    if (error.response?.data) {
      const errorData = error.response.data
      console.log('后端错误数据:', errorData)
      
      // 优先使用error字段
      if (errorData.error) {
        errorMessage = errorData.error
      }
      
      // 如果有details字段，解析具体的验证错误
      if (errorData.details) {
        const details = errorData.details
        const errorMessages = []
        
        // 处理字段级别的错误
        Object.keys(details).forEach(field => {
          const fieldErrors = details[field]
          
          // 字段名翻译
          const fieldNameMap = {
            'username': '用户名',
            'email': '邮箱',
            'password': '密码',
            'password_confirm': '确认密码',
            'first_name': '姓',
            'last_name': '名'
          }
          
          const fieldDisplayName = fieldNameMap[field] || field
          
          if (Array.isArray(fieldErrors)) {
            fieldErrors.forEach(err => {
              errorMessages.push(`${fieldDisplayName}: ${err}`)
            })
          } else if (typeof fieldErrors === 'string') {
            errorMessages.push(`${fieldDisplayName}: ${fieldErrors}`)
          } else {
            errorMessages.push(`${fieldDisplayName}: ${JSON.stringify(fieldErrors)}`)
          }
        })
        
        if (errorMessages.length > 0) {
          errorMessage = errorMessages.join('\n')
        }
      }
      
      // 如果有detail字段（单数形式）
      if (errorData.detail && !errorData.details) {
        errorMessage = errorData.detail
      }
      
    } else if (error.message) {
      errorMessage = error.message
    }
    
    // 确保错误信息不为空
    if (!errorMessage || errorMessage === '操作失败') {
      errorMessage = isRegister.value ? '注册失败，请检查输入信息' : '登录失败，请检查用户名和密码'
    }
    
    showMessage(errorMessage, 'error')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  padding: 20px;
}

.login-container {
  width: 100%;
  max-width: 400px;
}

.login-card {
  background: white;
  border-radius: 10px;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
  padding: 40px;
  text-align: center;
}

.login-header h2 {
  color: #333;
  margin-bottom: 10px;
  font-size: 24px;
  font-weight: 600;
}

.login-header p {
  color: #666;
  margin-bottom: 30px;
  font-size: 14px;
}

.login-form {
  text-align: left;
}

.form-group {
  margin-bottom: 20px;
}

.form-group label {
  display: block;
  margin-bottom: 8px;
  color: #333;
  font-weight: 500;
  font-size: 14px;
}

.form-input {
  width: 100%;
  padding: 12px 16px;
  border: 2px solid #e1e5e9;
  border-radius: 6px;
  font-size: 14px;
  transition: border-color 0.3s ease;
  box-sizing: border-box;
}

.form-input:focus {
  outline: none;
  border-color: #667eea;
}

.form-input:disabled {
  background-color: #f5f5f5;
  cursor: not-allowed;
}

.btn {
  padding: 12px 24px;
  border: none;
  border-radius: 6px;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.3s ease;
  text-decoration: none;
  display: inline-block;
  text-align: center;
}

.btn-primary {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
}

.btn-primary:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 5px 15px rgba(102, 126, 234, 0.4);
}

.btn-primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

.btn-full {
  width: 100%;
}

.switch-mode {
  text-align: center;
  margin: 0;
  color: #666;
  font-size: 14px;
}

.switch-link {
  color: #667eea;
  text-decoration: none;
  font-weight: 500;
}

.switch-link:hover {
  text-decoration: underline;
}

.message {
  margin-top: 20px;
  padding: 12px;
  border-radius: 6px;
  font-size: 14px;
  text-align: left;
}

.message .error-details {
  margin: 0;
  padding: 0;
  background: transparent;
  border: none;
  font-family: inherit;
  font-size: inherit;
  color: inherit;
  white-space: pre-wrap;
  text-align: left;
}

.message.success {
  background-color: #d4edda;
  color: #155724;
  border: 1px solid #c3e6cb;
}

.message.error {
  background-color: #f8d7da;
  color: #721c24;
  border: 1px solid #f5c6cb;
}

.message.info {
  background-color: #d1ecf1;
  color: #0c5460;
  border: 1px solid #bee5eb;
}

/* 响应式设计 */
@media (max-width: 480px) {
  .login-card {
    padding: 30px 20px;
  }
  
  .login-header h2 {
    font-size: 20px;
  }
}
</style>
