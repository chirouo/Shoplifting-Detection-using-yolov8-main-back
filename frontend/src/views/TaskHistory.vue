<template>
  <div class="task-history">
    <h1>历史检测记录</h1>
    
    <div class="card">
      <div class="page-header">
        <div class="filter-section">
          <input 
            type="text" 
            v-model="searchForm.search"
            placeholder="按任务ID或任务名称搜索..."
            @keyup.enter="handleSearch"
          />
          <select v-model="searchForm.status" @change="handleSearch">
            <option value="">所有状态</option>
            <option value="pending">待处理</option>
            <option value="processing">处理中</option>
            <option value="completed">已完成</option>
            <option value="failed">失败</option>
          </select>
          <button class="btn btn-primary" @click="handleSearch">搜索</button>
        </div>
      </div>
      
      <div class="table-container">
        <table v-if="!loading">
          <thead>
            <tr>
              <th>任务ID</th>
              <th>任务名称</th>
              <th>文件类型</th>
              <th>上传时间</th>
              <th>处理状态</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="task in tasks" :key="task.id">
              <td>{{ formatTaskId(task.id) }}</td>
              <td>{{ getTaskName(task) }}</td>
              <td>{{ task.file_type === 'image' ? '图片' : '视频' }}</td>
              <td>{{ formatDateTime(task.created_at) }}</td>
              <td>
                <span class="status-badge" :class="getStatusClass(task.status)">
                  {{ getStatusText(task.status) }}
                </span>
              </td>
              <td>
                <button 
                  v-if="task.status === 'completed'"
                  class="btn btn-primary" 
                  @click="viewTaskDetail(task)"
                >
                  查看告警
                </button>
                <button 
                  v-else-if="task.status === 'failed'"
                  class="btn btn-danger" 
                  @click="viewTaskDetail(task)"
                >
                  查看详情
                </button>
                <span v-else>--</span>
              </td>
            </tr>
          </tbody>
        </table>
        
        <div v-if="loading" class="loading-container">
          <p>加载中...</p>
        </div>
        
        <div v-if="!loading && tasks.length === 0" class="empty-container">
          <p>暂无数据</p>
        </div>
      </div>
      
      <!-- 分页 -->
      <div v-if="pagination.total > 0" class="pagination-container">
        <div class="pagination-info">
          共 {{ pagination.total }} 条记录，第 {{ pagination.current_page }} / {{ pagination.total_pages }} 页
        </div>
        <div class="pagination-controls">
          <button 
            class="btn" 
            :disabled="pagination.current_page === 1"
            @click="changePage(pagination.current_page - 1)"
          >
            上一页
          </button>
          <button 
            class="btn" 
            :disabled="pagination.current_page === pagination.total_pages"
            @click="changePage(pagination.current_page + 1)"
          >
            下一页
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { taskApi } from '@/api'

// 路由相关
const router = useRouter()

// 响应式数据
const loading = ref(false)
const tasks = ref([])
const searchForm = ref({
  search: '',
  status: ''
})

const pagination = ref({
  current_page: 1,
  total_pages: 1,
  total: 0,
  page_size: 10
})

// 获取任务列表
const fetchTasks = async () => {
  loading.value = true
  try {
    const params = {
      page: pagination.value.current_page,
      page_size: pagination.value.page_size,
      ...searchForm.value
    }
    
    // 移除空值
    Object.keys(params).forEach(key => {
      if (params[key] === '' || params[key] === null || params[key] === undefined) {
        delete params[key]
      }
    })
    
    console.log('获取任务列表参数:', params)
    const response = await taskApi.getTasks(params)
    
    if (response.data) {
      tasks.value = response.data.results || response.data
      
      // 处理分页信息
      if (response.data.count !== undefined) {
        pagination.value.total = response.data.count
        pagination.value.total_pages = Math.ceil(response.data.count / pagination.value.page_size)
      }
      
      console.log('任务列表加载成功:', tasks.value)
    }
  } catch (error) {
    console.error('获取任务列表失败:', error)
    
    // 检查错误类型并显示相应提示
    if (error.response) {
      console.error('API错误响应:', error.response.data)
      alert(`获取任务列表失败: ${error.response.data.error || error.response.statusText}`)
    } else if (error.request) {
      console.error('网络请求失败:', error.request)
      alert('网络连接失败，请检查后端服务是否启动')
    } else {
      console.error('请求配置错误:', error.message)
      alert(`请求失败: ${error.message}`)
    }
    
    // 清空任务列表而不是使用模拟数据
    tasks.value = []
  } finally {
    loading.value = false
  }
}

// 搜索处理
const handleSearch = () => {
  console.log('执行搜索，searchForm.value:', searchForm.value)
  pagination.value.current_page = 1
  fetchTasks()
}

// 分页处理
const changePage = (page) => {
  if (page >= 1 && page <= pagination.value.total_pages) {
    pagination.value.current_page = page
    fetchTasks()
  }
}

// 查看任务详情
const viewTaskDetail = (task) => {
  if (task.status === 'completed') {
    // 对于已完成的任务，跳转到告警管理页面并传入任务ID进行筛选
    console.log('跳转到告警管理页面，任务ID:', task.id)
    router.push({
      name: 'AlertManagement',
      query: {
        task_id: task.id
      }
    })
  } else {
    // 对于失败的任务，显示详情信息
    console.log('查看任务详情:', task)
    alert(`任务详情\n任务ID: ${task.id}\n任务名称: ${task.task_name}\n状态: ${getStatusText(task.status)}`)
  }
}

// 工具函数
const formatTaskId = (id) => {
  // 如果id已经是格式化的，直接返回
  if (typeof id === 'string' && id.startsWith('TS-')) {
    return id
  }
  // 否则格式化为TS-日期-序号格式
  return `TS-${new Date().toISOString().slice(0, 10).replace(/-/g, '')}-${String(id).padStart(3, '0')}`
}

const getTaskName = (task) => {
  // 直接返回任务名称，如果为空则显示默认值
  return task.task_name || '未命名任务'
}

const getStatusClass = (status) => {
  const classes = {
    pending: 'status-pending',
    processing: 'status-processing',
    completed: 'status-completed',
    failed: 'status-failed'
  }
  return classes[status] || 'status-pending'
}

const getStatusText = (status) => {
  const texts = {
    pending: '待处理',
    processing: '处理中',
    completed: '已完成',
    failed: '失败'
  }
  return texts[status] || status
}

const formatDateTime = (dateString) => {
  if (!dateString) return '-'
  const date = new Date(dateString)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  })
}

// 组件挂载时获取数据
onMounted(() => {
  fetchTasks()
})
</script>

<style scoped>
/* 继承全局样式 */
h1 {
  color: #34495e;
  margin-top: 0;
  border-bottom: 2px solid #e0e0e0;
  padding-bottom: 15px;
  margin-bottom: 20px;
}

.card {
  background-color: white;
  border-radius: 8px;
  box-shadow: 0 4px 6px rgba(0,0,0,0.1);
  padding: 20px;
  margin-bottom: 20px;
}

/* 页面头部样式 */
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.filter-section {
  display: flex;
  gap: 10px;
  align-items: center;
}

.filter-section input, .filter-section select {
  padding: 8px 12px;
  border-radius: 5px;
  border: 1px solid #ddd;
  font-size: 14px;
}

.filter-section input {
  min-width: 200px;
}

.filter-section select {
  min-width: 120px;
}

/* 按钮样式 */
.btn {
  padding: 8px 16px;
  border: none;
  border-radius: 5px;
  cursor: pointer;
  font-size: 14px;
  transition: background-color 0.3s;
  text-decoration: none;
  display: inline-block;
}

.btn-primary {
  background-color: #3498db;
  color: white;
}

.btn-primary:hover {
  background-color: #2980b9;
}

.btn-primary:disabled {
  background-color: #bdc3c7;
  cursor: not-allowed;
}

.btn-danger {
  background-color: #e74c3c;
  color: white;
}

.btn-danger:hover {
  background-color: #c0392b;
}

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
  color: #34495e;
}

tbody tr:hover {
  background-color: #f8f9fa;
}

/* 状态标签样式 */
.status-badge {
  display: inline-block;
  padding: 4px 8px;
  border-radius: 12px;
  font-size: 0.8rem;
  font-weight: bold;
  text-align: center;
  min-width: 60px;
}

.status-pending { 
  background-color: #f39c12; 
  color: white; 
}

.status-processing { 
  background-color: #3498db; 
  color: white; 
}

.status-completed { 
  background-color: #2ecc71; 
  color: white; 
}

.status-failed { 
  background-color: #e74c3c; 
  color: white; 
}

/* 加载和空状态样式 */
.loading-container, .empty-container {
  text-align: center;
  padding: 40px 20px;
  color: #7f8c8d;
}

.loading-container p, .empty-container p {
  font-size: 16px;
  margin: 0;
}

/* 分页样式 */
.pagination-container {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid #e0e0e0;
}

.pagination-info {
  color: #666;
  font-size: 14px;
}

.pagination-controls {
  display: flex;
  gap: 10px;
}

.pagination-controls .btn {
  padding: 6px 12px;
  font-size: 14px;
}

.pagination-controls .btn:disabled {
  background-color: #f8f9fa;
  color: #6c757d;
  border: 1px solid #ddd;
  cursor: not-allowed;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .page-header {
    flex-direction: column;
    align-items: stretch;
  }
  
  .filter-section {
    flex-direction: column;
    gap: 15px;
  }
  
  .filter-section input, .filter-section select {
    width: 100%;
  }
  
  .pagination-container {
    flex-direction: column;
    gap: 15px;
    text-align: center;
  }
  
  /* 表格响应式 */
  table {
    font-size: 12px;
  }
  
  th, td {
    padding: 8px;
  }
  
  .btn {
    padding: 6px 10px;
    font-size: 12px;
  }
}

@media (max-width: 480px) {
  .filter-section {
    gap: 10px;
  }
  
  th, td {
    padding: 6px;
  }
  
  .status-badge {
    font-size: 0.7rem;
    padding: 2px 6px;
  }
}
</style>
