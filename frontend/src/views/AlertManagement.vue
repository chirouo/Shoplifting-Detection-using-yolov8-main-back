<template>
  <div class="alert-management">
    <h1>告警管理</h1>
    
    <div class="card">
      <div class="page-header">
        <div class="filter-section">
          <input 
            type="text" 
            v-model="searchForm.search"
            placeholder="按任务ID或任务名称搜索..."
            @keyup.enter="handleSearch"
            class="search-input"
          />
          <select v-model="searchForm.status" @change="handleSearch">
            <option value="">所有状态</option>
            <option value="unprocessed">待处理</option>
            <option value="confirmed">已确认</option>
            <option value="false_alarm">误报</option>
          </select>
          <input 
            type="date" 
            v-model="searchForm.date"
            @change="handleSearch"
          />
          <button class="btn btn-primary" @click="handleSearch">筛选</button>
          <button class="btn btn-secondary" @click="clearFilters">清空筛选</button>
        </div>
      </div>
      
      <div class="table-container">
        <table v-if="!loading">
          <thead>
            <tr>
              <th>告警ID</th>
              <th>关联任务ID</th>
              <th>告警时间</th>
              <th>识别置信度</th>
              <th>告警状态</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="alert in alerts" :key="alert.id">
              <td>{{ formatAlertId(alert.id) }}</td>
              <td>{{ formatTaskId(alert.task_id) }}</td>
              <td>{{ formatDateTime(alert.created_at) }}</td>
              <td>{{ Math.round(alert.confidence_score * 100) }}%</td>
              <td>
                <span class="status-badge" :class="getAlertStatusClass(alert.status)">
                  {{ getAlertStatusText(alert.status) }}
                </span>
              </td>
              <td>
                <button class="btn btn-primary" @click="viewAlertDetail(alert)">
                  查看详情
                </button>
              </td>
            </tr>
          </tbody>
        </table>
        
        <div v-if="loading" class="loading-container">
          <p>加载中...</p>
        </div>
        
        <div v-if="!loading && alerts.length === 0" class="empty-container">
          <p>暂无告警数据</p>
        </div>
      </div>
      
      <!-- 查看详情模态框 -->
      <div v-if="showDetailModal" class="modal-overlay" @click="closeDetailModal">
        <div class="modal-content" @click.stop>
          <div class="modal-header">
            <h3>告警详情</h3>
            <button class="close-btn" @click="closeDetailModal">×</button>
          </div>
          
          <div class="modal-body" v-if="selectedAlert">
            <div class="alert-info">
              <p><strong>告警ID:</strong> {{ formatAlertId(selectedAlert.id) }}</p>
              <p><strong>关联任务:</strong> {{ formatTaskId(selectedAlert.task_id) }}</p>
              <p><strong>告警时间:</strong> {{ formatDateTime(selectedAlert.created_at) }}</p>
              <p><strong>识别置信度:</strong> {{ Math.round(selectedAlert.confidence_score * 100) }}%</p>
              <p><strong>当前状态:</strong> 
                <span class="status-badge" :class="getAlertStatusClass(selectedAlert.status)">
                  {{ getAlertStatusText(selectedAlert.status) }}
                </span>
              </p>
            </div>
            
            <div class="image-section">
              <h4>检测画面</h4>
              <div class="image-container">
                <!-- 显示图片加载状态 -->
                <div v-if="imageLoading" class="loading-state">
                  <p>🔄 正在加载检测图片...</p>
                  <small>告警ID: {{ selectedAlert?.id }}</small>
                </div>
                
                <!-- 显示图片 -->
                <div v-else-if="alertImageUrl && !imageError" class="image-wrapper">
                  <img 
                    :src="alertImageUrl" 
                    alt="检测画面"
                    class="detection-image"
                    @load="onImageLoad"
                    @error="onImageError"
                  />
                  <div class="image-info">
                    <small>图片URL: {{ alertImageUrl }}</small>
                  </div>
                </div>
                
                <!-- 显示错误信息 -->
                <div v-else-if="imageError" class="error-state">
                  <p>⚠️ 图片加载失败</p>
                  <div class="error-details">
                    <small><strong>告警ID:</strong> {{ selectedAlert?.id }}</small><br>
                    <small><strong>任务ID:</strong> {{ selectedAlert?.task_id }}</small><br>
                    <small><strong>帧号:</strong> {{ selectedAlert?.frame_number }}</small><br>
                    <small v-if="alertImageUrl"><strong>图片URL:</strong> {{ alertImageUrl }}</small>
                  </div>
                  <div class="error-actions">
                    <button class="btn btn-sm btn-primary" @click="retryLoadImage">🔄 重试加载</button>
                    <button class="btn btn-sm btn-secondary" @click="openImageInNewTab">🔗 新窗口打开</button>
                    <button class="btn btn-sm btn-info" @click="debugImageUrl">🔍 调试信息</button>
                  </div>
                </div>
                
                <!-- 默认状态 -->
                <div v-else class="no-image">
                  <p>暂无检测画面</p>
                  <small>请稍候...</small>
                </div>
              </div>
            </div>
            
            <div class="judgment-section" v-if="selectedAlert.status === 'unprocessed'">
              <h4>人工判断</h4>
              <div class="judgment-buttons">
                <button 
                  class="btn btn-confirm" 
                  @click="confirmShoplifting"
                  :disabled="processing"
                >
                  确认盗窃
                </button>
                <button 
                  class="btn btn-false-alarm" 
                  @click="markFalseAlarm"
                  :disabled="processing"
                >
                  标记误报
                </button>
              </div>
            </div>
            
            <div v-else class="judgment-result">
              <h4>处理结果</h4>
              <p>该告警已被标记为: 
                <span class="status-badge" :class="getAlertStatusClass(selectedAlert.status)">
                  {{ getAlertStatusText(selectedAlert.status) }}
                </span>
              </p>
            </div>
          </div>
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
import { ref, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { alertApi } from '@/api'

// 路由相关
const route = useRoute()
const router = useRouter()

// 响应式数据
const loading = ref(false)
const alerts = ref([])
const searchForm = ref({
  search: '',
  status: '',
  date: ''
})

const pagination = ref({
  current_page: 1,
  total_pages: 1,
  total: 0,
  page_size: 10
})

// 模态框相关数据
const showDetailModal = ref(false)
const selectedAlert = ref(null)
const alertImageUrl = ref('')
const processing = ref(false)
const imageLoading = ref(false)
const imageError = ref(false)

// 获取告警列表
const fetchAlerts = async () => {
  loading.value = true
  try {
    const params = {
      page: pagination.value.current_page,
      page_size: pagination.value.page_size
    }
    
    // 添加筛选参数
    if (searchForm.value.search) {
      // 判断是任务ID还是任务名称搜索
      // 如果输入内容看起来像任务ID（含有TS-或者是纯数字/UUID格式），则使用task_id参数
      if (/^(TS-|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|\d+)/.test(searchForm.value.search)) {
        params.task_id = searchForm.value.search
      } else {
        // 否则使用task_search参数进行任务名称搜索
        params.task_search = searchForm.value.search
      }
    }
    if (searchForm.value.status) {
      params.status = searchForm.value.status
    }
    if (searchForm.value.date) {
      // 将日期转换为后端期望的格式
      params.start_date = searchForm.value.date
      params.end_date = searchForm.value.date
    }
    
    console.log('🔍 获取告警列表参数:', params)
    console.log('🔍 当前筛选表单:', searchForm.value)
    const response = await alertApi.getAlerts(params)
    console.log('🔍 API响应:', response)
    
    if (response.data) {
      alerts.value = response.data.results || response.data
      
      // 处理分页信息
      if (response.data.count !== undefined) {
        pagination.value.total = response.data.count
        pagination.value.total_pages = Math.ceil(response.data.count / pagination.value.page_size)
      }
      
      console.log('告警列表加载成功:', alerts.value)
    }
  } catch (error) {
    console.error('获取告警列表失败:', error)
    // 模拟数据
    alerts.value = [
      {
        id: 'AL-20250824-001',
        task_id: 'TS-20250824-001',
        created_at: '2025-08-24T10:05:30',
        confidence_score: 0.956,
        status: 'unprocessed'
      },
      {
        id: 'AL-20250824-002',
        task_id: 'TS-20250824-005',
        created_at: '2025-08-21T11:02:10',
        confidence_score: 0.882,
        status: 'confirmed'
      },
      {
        id: 'AL-20250824-003',
        task_id: 'TS-20250824-001',
        created_at: '2025-08-24T10:07:00',
        confidence_score: 0.750,
        status: 'false_alarm'
      }
    ]
  } finally {
    loading.value = false
  }
}

// 搜索处理
const handleSearch = () => {
  console.log('🔍 点击筛选按钮，当前筛选条件:', searchForm.value)
  pagination.value.current_page = 1
  fetchAlerts()
}

// 清空筛选
const clearFilters = () => {
  searchForm.value = {
    search: '',
    status: '',
    date: ''
  }
  // 清空路由参数
  router.replace({ name: 'AlertManagement', query: {} })
  handleSearch()
}

// 分页处理
const changePage = (page) => {
  if (page >= 1 && page <= pagination.value.total_pages) {
    pagination.value.current_page = page
    fetchAlerts()
  }
}

// 查看告警详情
const viewAlertDetail = async (alert) => {
  console.log('查看告警详情:', alert)
  selectedAlert.value = alert
  showDetailModal.value = true
  
  // 加载检测图片
  await loadAlertImage(alert)
}

// 关闭详情模态框
const closeDetailModal = () => {
  // 清理Blob URL以释放内存
  if (alertImageUrl.value && alertImageUrl.value.startsWith('blob:')) {
    URL.revokeObjectURL(alertImageUrl.value)
  }
  
  showDetailModal.value = false
  selectedAlert.value = null
  alertImageUrl.value = ''
  imageLoading.value = false
  imageError.value = false
}

// 加载告警图片
const loadAlertImage = async (alert) => {
  try {
    // 重置状态
    imageLoading.value = true
    imageError.value = false
    alertImageUrl.value = ''
    
    console.log('🖼️ 开始加载告警图片')
    console.log('📊 告警信息:', {
      id: alert.id,
      task_id: alert.task_id,
      frame_number: alert.frame_number,
      confidence_score: alert.confidence_score
    })
    
    // 使用配置好的axios实例获取图片
    try {
      const response = await alertApi.getAlertImage(alert.id)
      console.log('🔍 图片API响应成功:', {
        status: response.status,
        dataType: typeof response.data,
        dataSize: response.data.size || 'unknown'
      })
      
      // 创建Blob URL用于显示图片
      const imageBlob = new Blob([response.data], { type: 'image/jpeg' })
      const imageUrl = URL.createObjectURL(imageBlob)
      
      alertImageUrl.value = imageUrl
      console.log('✅ 图片Blob URL已创建:', imageUrl.substring(0, 50) + '...')
      
    } catch (apiError) {
      console.error('❌ 图片API调用失败:', apiError)
      
      // 如果API调用失败，尝试直接使用图片URL (通过代理)
      const fallbackUrl = `/api/alerts/${alert.id}/image/`
      console.log('🔄 尝试fallback图片URL:', fallbackUrl)
      
      // 测试fallback URL是否可用
      const testResponse = await fetch(fallbackUrl)
      if (testResponse.ok) {
        alertImageUrl.value = fallbackUrl
        console.log('✅ Fallback图片URL设置成功')
      } else {
        throw new Error(`Fallback URL也失败: HTTP ${testResponse.status}`)
      }
    }
    
  } catch (error) {
    console.error('❌ 加载图片完全失败:', error)
    imageError.value = true
    alertImageUrl.value = ''
    
    // 提供详细的错误信息
    console.error('错误详情:', {
      message: error.message,
      alertId: alert.id,
      taskId: alert.task_id
    })
  } finally {
    imageLoading.value = false
  }
}

// 图片加载成功处理
const onImageLoad = () => {
  console.log('✅ 图片加载成功:', alertImageUrl.value)
  imageError.value = false
}

// 图片加载错误处理
const onImageError = (event) => {
  console.error('❌ 图片加载失败:', {
    src: event.target.src,
    selectedAlert: selectedAlert.value
  })
  
  imageError.value = true
  console.log('🔍 尝试直接访问图片URL进行调试...')
}

// 重试加载图片
const retryLoadImage = async () => {
  if (selectedAlert.value) {
    console.log('🔄 重试加载图片...')
    // 清理可能存在的旧Blob URL
    if (alertImageUrl.value && alertImageUrl.value.startsWith('blob:')) {
      URL.revokeObjectURL(alertImageUrl.value)
    }
    await loadAlertImage(selectedAlert.value)
  }
}

// 在新窗口打开图片
const openImageInNewTab = () => {
  if (selectedAlert.value) {
    // 优先使用已加载的图片URL
    const urlToOpen = alertImageUrl.value || `/api/alerts/${selectedAlert.value.id}/image/`
    console.log('🔗 在新窗口打开图片:', urlToOpen)
    window.open(urlToOpen, '_blank')
  }
}

// 调试图片URL
const debugImageUrl = async () => {
  if (!selectedAlert.value) return
  
  const alert = selectedAlert.value
  console.log('🔍=== 图片调试信息 ===', {
    alertId: alert.id,
    taskId: alert.task_id,
    frameNumber: alert.frame_number,
    currentImageUrl: alertImageUrl.value,
    imageError: imageError.value,
    imageLoading: imageLoading.value
  })
  
  // 测试多个可能的图片URL
  const testUrls = [
    `/api/alerts/${alert.id}/image/`,
    `http://localhost:8000/api/alerts/${alert.id}/image/`,
    `http://127.0.0.1:8000/api/alerts/${alert.id}/image/`
  ]
  
  for (const url of testUrls) {
    try {
      console.log(`🔍 测试URL: ${url}`)
      const response = await fetch(url)
      console.log(`  状态: ${response.status}`)
      console.log(`  类型: ${response.headers.get('content-type')}`)
      console.log(`  大小: ${response.headers.get('content-length')} bytes`)
    } catch (err) {
      console.log(`  错误: ${err.message}`)
    }
  }
}

// 确认盗窃
const confirmShoplifting = async () => {
  if (!selectedAlert.value) return
  
  processing.value = true
  try {
    console.log('确认盗窃:', selectedAlert.value.id)
    
    // 调用API更新告警状态
    await alertApi.updateStatus(selectedAlert.value.id, {
      status: 'confirmed',
      note: '人工确认为盗窃行为'
    })
    
    // 更新本地数据
    selectedAlert.value.status = 'confirmed'
    
    // 更新列表中的数据
    const index = alerts.value.findIndex(a => a.id === selectedAlert.value.id)
    if (index !== -1) {
      alerts.value[index].status = 'confirmed'
    }
    
    console.log('告警状态已更新为已确认')
    
  } catch (error) {
    console.error('确认盗窃失败:', error)
    alert('操作失败，请稍后重试')
  } finally {
    processing.value = false
  }
}

// 标记误报
const markFalseAlarm = async () => {
  if (!selectedAlert.value) return
  
  processing.value = true
  try {
    console.log('标记误报:', selectedAlert.value.id)
    
    // 调用API更新告警状态
    await alertApi.updateStatus(selectedAlert.value.id, {
      status: 'false_alarm',
      note: '人工标记为误报'
    })
    
    // 更新本地数据
    selectedAlert.value.status = 'false_alarm'
    
    // 更新列表中的数据
    const index = alerts.value.findIndex(a => a.id === selectedAlert.value.id)
    if (index !== -1) {
      alerts.value[index].status = 'false_alarm'
    }
    
    console.log('告警状态已更新为误报')
    
  } catch (error) {
    console.error('标记误报失败:', error)
    alert('操作失败，请稍后重试')
  } finally {
    processing.value = false
  }
}

// 工具函数
const formatAlertId = (id) => {
  if (typeof id === 'string' && id.startsWith('AL-')) {
    return id
  }
  return `AL-${new Date().toISOString().slice(0, 10).replace(/-/g, '')}-${String(id).padStart(3, '0')}`
}

const formatTaskId = (taskId) => {
  if (typeof taskId === 'string' && taskId.startsWith('TS-')) {
    return taskId
  }
  return `TS-${new Date().toISOString().slice(0, 10).replace(/-/g, '')}-${String(taskId).padStart(3, '0')}`
}

const getAlertStatusClass = (status) => {
  const classes = {
    unprocessed: 'status-unprocessed',
    confirmed: 'status-confirmed',
    false_alarm: 'status-false-alarm'
  }
  return classes[status] || 'status-unprocessed'
}

const getAlertStatusText = (status) => {
  const texts = {
    unprocessed: '待处理',
    confirmed: '已确认',
    false_alarm: '误报'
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
  // 检查路由参数，如果有task_id参数则自动填入并筛选
  if (route.query.task_id) {
    console.log('检测到路由参数 task_id:', route.query.task_id)
    searchForm.value.search = route.query.task_id
  }
  
  // 加载初始数据
  fetchAlerts()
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

.filter-section select {
  min-width: 120px;
}

.filter-section input[type="date"] {
  min-width: 150px;
}

.search-input {
  min-width: 250px;
  font-family: inherit;
}

.btn-secondary {
  background-color: #95a5a6;
  color: white;
}

.btn-secondary:hover {
  background-color: #7f8c8d;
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

.status-unprocessed { 
  background-color: #f1c40f; 
  color: #333; 
}

.status-confirmed { 
  background-color: #2ecc71; 
  color: white; 
}

.status-false-alarm { 
  background-color: #bdc3c7; 
  color: #333; 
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

/* 模态框样式 */
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-color: rgba(0, 0, 0, 0.5);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 1000;
}

.modal-content {
  background: white;
  border-radius: 8px;
  max-width: 800px;
  max-height: 90vh;
  width: 90%;
  overflow-y: auto;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.3);
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px;
  border-bottom: 1px solid #e0e0e0;
}

.modal-header h3 {
  margin: 0;
  color: #34495e;
}

.close-btn {
  background: none;
  border: none;
  font-size: 24px;
  cursor: pointer;
  color: #999;
  padding: 0;
  width: 30px;
  height: 30px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  transition: background-color 0.2s;
}

.close-btn:hover {
  background-color: #f0f0f0;
  color: #666;
}

.modal-body {
  padding: 20px;
}

.alert-info {
  margin-bottom: 20px;
  padding: 15px;
  background-color: #f8f9fa;
  border-radius: 6px;
}

.alert-info p {
  margin: 8px 0;
}

.image-section {
  margin-bottom: 20px;
}

.image-section h4 {
  margin-bottom: 15px;
  color: #34495e;
}

.image-container {
  text-align: center;
  border: 2px dashed #ddd;
  border-radius: 8px;
  padding: 20px;
  background-color: #fafafa;
  min-height: 200px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.image-wrapper {
  max-width: 100%;
}

.detection-image {
  max-width: 100%;
  max-height: 400px;
  border-radius: 6px;
  box-shadow: 0 4px 8px rgba(0, 0, 0, 0.1);
  border: 2px solid #007bff;
}

.no-image {
  color: #999;
  text-align: center;
}

.no-image p {
  font-size: 16px;
  margin-bottom: 10px;
}

.no-image small {
  font-size: 12px;
  color: #666;
  display: block;
  margin: 5px 0;
}

.loading-state {
  text-align: center;
  color: #007bff;
  padding: 20px;
}

.loading-state p {
  font-size: 16px;
  margin-bottom: 10px;
}

.error-state {
  text-align: center;
  color: #dc3545;
  padding: 20px;
}

.error-state p {
  font-size: 16px;
  margin-bottom: 15px;
  font-weight: bold;
}

.error-details {
  background-color: #f8d7da;
  border: 1px solid #f5c6cb;
  border-radius: 6px;
  padding: 15px;
  margin: 15px 0;
  text-align: left;
}

.error-details small {
  display: block;
  margin: 5px 0;
  color: #721c24;
  font-family: monospace;
  word-break: break-all;
}

.error-actions {
  margin-top: 15px;
  display: flex;
  gap: 10px;
  justify-content: center;
  flex-wrap: wrap;
}

.error-state .btn {
  margin: 0;
  padding: 8px 12px;
  font-size: 12px;
  border-radius: 4px;
  border: none;
  cursor: pointer;
  transition: all 0.3s;
}

.btn-secondary {
  background-color: #6c757d;
  color: white;
}

.btn-secondary:hover {
  background-color: #5a6268;
}

.btn-info {
  background-color: #17a2b8;
  color: white;
}

.btn-info:hover {
  background-color: #138496;
}

.btn-sm {
  padding: 4px 8px;
  font-size: 12px;
}

.image-info {
  margin-top: 10px;
  text-align: center;
}

.image-info small {
  color: #666;
  font-size: 11px;
  word-break: break-all;
}

.judgment-section {
  border-top: 1px solid #e0e0e0;
  padding-top: 20px;
}

.judgment-section h4 {
  margin-bottom: 15px;
  color: #34495e;
}

.judgment-buttons {
  display: flex;
  gap: 15px;
  justify-content: center;
}

.btn-confirm {
  background-color: #e74c3c;
  color: white;
  padding: 10px 20px;
  border: none;
  border-radius: 5px;
  cursor: pointer;
  font-size: 14px;
  transition: background-color 0.3s;
}

.btn-confirm:hover:not(:disabled) {
  background-color: #c0392b;
}

.btn-false-alarm {
  background-color: #95a5a6;
  color: white;
  padding: 10px 20px;
  border: none;
  border-radius: 5px;
  cursor: pointer;
  font-size: 14px;
  transition: background-color 0.3s;
}

.btn-false-alarm:hover:not(:disabled) {
  background-color: #7f8c8d;
}

.btn-confirm:disabled,
.btn-false-alarm:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.judgment-result {
  border-top: 1px solid #e0e0e0;
  padding-top: 20px;
  text-align: center;
}

.judgment-result h4 {
  margin-bottom: 15px;
  color: #34495e;
}

/* 模态框响应式设计 */
@media (max-width: 768px) {
  .modal-content {
    width: 95%;
    max-height: 95vh;
  }
  
  .modal-header, .modal-body {
    padding: 15px;
  }
  
  .judgment-buttons {
    flex-direction: column;
    gap: 10px;
  }
  
  .btn-confirm, .btn-false-alarm {
    width: 100%;
  }
}
</style>
