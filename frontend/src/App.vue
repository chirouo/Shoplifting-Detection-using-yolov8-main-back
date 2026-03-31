<template>
  <div id="app">
    <!-- 登录页面不显示导航栏 -->
    <template v-if="!isLoginPage">
      <!-- 顶部导航栏 -->
      <div class="header">
        <div class="logo">智能安防系统</div>
        <div class="user-info" v-if="authStore.isAuthenticated">
          <span>您好，{{ authStore.userInfo.username || '用户' }}</span>
          <button @click="handleLogout" class="logout-btn">登出</button>
        </div>
        <div class="user-info" v-else>
          <router-link to="/login" class="login-link">登录</router-link>
        </div>
      </div>

      <!-- 主体容器 -->
      <div class="container">
        <!-- 侧边栏 -->
        <div class="sidebar" v-if="authStore.isAuthenticated">
          <ul class="sidebar-menu">
            <li>
              <router-link 
                to="/submit" 
                class="sidebar-link"
                active-class="active"
              >
                提交检测任务
              </router-link>
            </li>
            <li>
              <router-link 
                to="/history" 
                class="sidebar-link"
                active-class="active"
              >
                历史检测记录
              </router-link>
            </li>
            <li>
              <router-link 
                to="/alerts" 
                class="sidebar-link"
                active-class="active"
              >
                告警管理
              </router-link>
            </li>
          </ul>
        </div>

        <!-- 主内容区域 -->
        <div class="main-content" :class="{ 'full-width': !authStore.isAuthenticated }">
          <router-view />
        </div>
      </div>
    </template>
    
    <!-- 登录页面独立显示 -->
    <template v-else>
      <router-view />
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

// 路由和状态管理
const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

// 计算属性
const isLoginPage = computed(() => {
  return route.name === 'Login'
})

// 处理登出
const handleLogout = async () => {
  try {
    await authStore.logout()
    router.push('/login')
  } catch (error) {
    console.error('登出失败:', error)
    // 即使登出失败，也要跳转到登录页
    router.push('/login')
  }
}

// 初始化
 onMounted(async () => {
  // 初始化认证状态
  if (authStore.token && !authStore.user) {
    await authStore.initAuth()
  }
})
</script>

<style>
/* 基础样式和布局 */
body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  margin: 0;
  background-color: #f0f2f5;
  color: #333;
}

#app {
  min-height: 100vh;
}

.header {
  background-color: #34495e;
  color: white;
  padding: 15px 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  box-shadow: 0 2px 4px rgba(0,0,0,0.1);
}

.header .logo {
  font-size: 1.5rem;
  font-weight: bold;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 10px;
}

.logout-link {
  color: white;
  text-decoration: none;
  opacity: 0.8;
  transition: opacity 0.3s;
}

.logout-link:hover {
  opacity: 1;
}

.logout-btn {
  background: none;
  border: none;
  color: white;
  cursor: pointer;
  opacity: 0.8;
  transition: opacity 0.3s;
  font-size: 1rem;
}

.logout-btn:hover {
  opacity: 1;
}

.login-link {
  color: white;
  text-decoration: none;
  opacity: 0.8;
  transition: opacity 0.3s;
  padding: 8px 16px;
  border: 1px solid rgba(255, 255, 255, 0.3);
  border-radius: 4px;
}

.login-link:hover {
  opacity: 1;
  background-color: rgba(255, 255, 255, 0.1);
}

.container {
  display: flex;
  min-height: calc(100vh - 60px);
}

.sidebar {
  width: 240px;
  background-color: #2c3e50;
  color: #ecf0f1;
  padding-top: 20px;
  flex-shrink: 0;
}

.sidebar-menu {
  list-style: none;
  padding: 0;
  margin: 0;
}

.sidebar-link {
  display: block;
  padding: 15px 20px;
  color: #ecf0f1;
  text-decoration: none;
  transition: background-color 0.3s;
}

.sidebar-link.active,
.sidebar-link:hover {
  background-color: #34495e;
}

.main-content {
  flex-grow: 1;
  padding: 30px;
}

.main-content.full-width {
  padding: 0;
}

/* 页面内容通用样式 */
.card {
  background-color: white;
  border-radius: 8px;
  box-shadow: 0 4px 6px rgba(0,0,0,0.1);
  padding: 20px;
  margin-bottom: 20px;
}

.btn {
  padding: 10px 20px;
  border: none;
  border-radius: 5px;
  cursor: pointer;
  font-size: 1rem;
  transition: background-color 0.3s;
  text-decoration: none;
  display: inline-block;
  text-align: center;
}

.btn-primary {
  background-color: #3498db;
  color: white;
}

.btn-primary:hover {
  background-color: #2980b9;
}

.btn-danger {
  background-color: #e74c3c;
  color: white;
}

.btn-danger:hover {
  background-color: #c0392b;
}

.btn-success {
  background-color: #2ecc71;
  color: white;
}

.btn-success:hover {
  background-color: #27ae60;
}

/* 状态标记 */
.status-badge {
  display: inline-block;
  padding: 4px 8px;
  border-radius: 12px;
  font-size: 0.8rem;
  font-weight: bold;
}

.status-pending { background-color: #f39c12; color: white; }
.status-processing { background-color: #3498db; color: white; }
.status-completed { background-color: #2ecc71; color: white; }
.status-failed { background-color: #e74c3c; color: white; }
.status-unprocessed { background-color: #f1c40f; color: #333; }
.status-confirmed { background-color: #2ecc71; color: white; }
.status-false-alarm { background-color: #bdc3c7; color: #333; }

/* 表格样式 */
.table-container {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  margin-top: 20px;
}

th, td {
  padding: 12px 15px;
  text-align: left;
  border-bottom: 1px solid #ddd;
}

thead th {
  background-color: #f5f7f9;
  font-weight: bold;
}

/* 页面头部 */
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.page-title {
  color: #34495e;
  margin: 0 0 20px 0;
  border-bottom: 2px solid #e0e0e0;
  padding-bottom: 15px;
  font-size: 1.8rem;
}

/* 筛选区域 */
.filter-section {
  display: flex;
  gap: 10px;
  align-items: center;
}

.filter-section input,
.filter-section select {
  padding: 8px;
  border-radius: 5px;
  border: 1px solid #ddd;
  font-size: 0.9rem;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .container {
    flex-direction: column;
  }
  
  .sidebar {
    width: 100%;
    padding-top: 0;
  }
  
  .sidebar-menu {
    display: flex;
    overflow-x: auto;
  }
  
  .sidebar-link {
    white-space: nowrap;
    min-width: 120px;
    text-align: center;
  }
  
  .main-content {
    padding: 15px;
  }
  
  .page-header {
    flex-direction: column;
    gap: 15px;
    align-items: stretch;
  }
  
  .filter-section {
    flex-wrap: wrap;
  }
}
</style>
