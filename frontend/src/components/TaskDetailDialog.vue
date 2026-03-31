<template>
  <el-dialog
    :model-value="visible"
    @update:model-value="$emit('update:visible', $event)"
    title="任务详情"
    width="80%"
    :before-close="handleClose"
  >
    <div v-if="task" class="task-detail">
      <!-- 基本信息 -->
      <el-card class="info-card">
        <template #header>
          <span>基本信息</span>
        </template>
        
        <el-descriptions :column="2" border>
          <el-descriptions-item label="任务ID">{{ task.id }}</el-descriptions-item>
          <el-descriptions-item label="任务名称">{{ task.task_name }}</el-descriptions-item>
          <el-descriptions-item label="文件类型">
            <el-tag :type="task.file_type === 'image' ? 'success' : 'warning'">
              {{ task.file_type === 'image' ? '图片' : '视频' }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="getStatusType(task.status)">
              {{ getStatusText(task.status) }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="置信度阈值">{{ task.confidence_threshold }}</el-descriptions-item>
          <el-descriptions-item label="处理进度">
            <el-progress :percentage="task.progress" />
          </el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ formatDateTime(task.created_at) }}</el-descriptions-item>
          <el-descriptions-item label="完成时间">
            {{ task.completed_at ? formatDateTime(task.completed_at) : '未完成' }}
          </el-descriptions-item>
        </el-descriptions>
      </el-card>
      
      <!-- 检测统计 -->
      <el-card class="stats-card">
        <template #header>
          <span>检测统计</span>
        </template>
        
        <div class="stats-grid">
          <div class="stat-item">
            <div class="stat-value">{{ task.total_frames || 0 }}</div>
            <div class="stat-label">总帧数</div>
          </div>
          <div class="stat-item">
            <div class="stat-value">{{ task.processed_frames || 0 }}</div>
            <div class="stat-label">已处理帧数</div>
          </div>
          <div class="stat-item">
            <div class="stat-value">{{ task.shoplifting_detected_count || 0 }}</div>
            <div class="stat-label">检测到盗窃</div>
          </div>
          <div class="stat-item">
            <div class="stat-value">
              {{ task.total_frames ? Math.round((task.shoplifting_detected_count / task.total_frames) * 100) : 0 }}%
            </div>
            <div class="stat-label">盗窃率</div>
          </div>
        </div>
      </el-card>
      
      <!-- 实时进度（处理中时显示） -->
      <el-card v-if="task.status === 'processing'" class="progress-card">
        <template #header>
          <div class="progress-header">
            <span>实时进度</span>
            <el-button type="primary" size="small" @click="refreshProgress">
              <el-icon><Refresh /></el-icon>
              刷新
            </el-button>
          </div>
        </template>
        
        <div class="progress-info">
          <el-progress 
            :percentage="currentProgress" 
            :status="task.status === 'failed' ? 'exception' : null"
          />
          <div class="progress-text">
            <span>当前进度: {{ currentProgress }}%</span>
            <span v-if="task.error_message" class="error-message">
              错误信息: {{ task.error_message }}
            </span>
          </div>
        </div>
      </el-card>
      
      <!-- 上传文件列表 -->
      <el-card class="files-card">
        <template #header>
          <span>上传文件</span>
        </template>
        
        <el-table :data="uploadedFiles" v-loading="filesLoading">
          <el-table-column prop="original_name" label="文件名" />
          <el-table-column prop="file_size" label="文件大小">
            <template #default="{ row }">
              {{ formatFileSize(row.file_size) }}
            </template>
          </el-table-column>
          <el-table-column prop="width" label="分辨率">
            <template #default="{ row }">
              {{ row.width && row.height ? `${row.width}x${row.height}` : '-' }}
            </template>
          </el-table-column>
          <el-table-column prop="duration" label="时长">
            <template #default="{ row }">
              {{ row.duration ? formatDuration(row.duration) : '-' }}
            </template>
          </el-table-column>
          <el-table-column label="操作">
            <template #default="{ row }">
              <el-button size="small" @click="downloadFile(row)">
                <el-icon><Download /></el-icon>
                下载
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
      
      <!-- 检测结果 -->
      <el-card v-if="task.status === 'completed'" class="results-card">
        <template #header>
          <div class="results-header">
            <span>检测结果</span>
            <div class="result-filters">
              <el-radio-group v-model="resultFilter" size="small">
                <el-radio-button label="all">全部</el-radio-button>
                <el-radio-button label="shoplifting">盗窃行为</el-radio-button>
                <el-radio-button label="normal">正常行为</el-radio-button>
              </el-radio-group>
            </div>
          </div>
        </template>
        
        <el-table :data="filteredResults" v-loading="resultsLoading" max-height="400">
          <el-table-column prop="frame_number" label="帧号" width="80" />
          <el-table-column prop="timestamp" label="时间戳" width="100">
            <template #default="{ row }">
              {{ row.timestamp ? row.timestamp.toFixed(2) + 's' : '-' }}
            </template>
          </el-table-column>
          <el-table-column prop="has_shoplifting" label="检测结果" width="120">
            <template #default="{ row }">
              <el-tag :type="row.has_shoplifting ? 'danger' : 'success'">
                {{ row.has_shoplifting ? '检测到盗窃' : '正常' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="confidence_score" label="置信度" width="120">
            <template #default="{ row }">
              <el-progress 
                :percentage="Math.round(row.confidence_score * 100)" 
                :show-text="false"
              />
              <span class="confidence-text">{{ Math.round(row.confidence_score * 100) }}%</span>
            </template>
          </el-table-column>
          <el-table-column prop="bounding_boxes" label="检测区域" width="100">
            <template #default="{ row }">
              {{ row.bounding_boxes?.length || 0 }} 个
            </template>
          </el-table-column>
          <el-table-column label="操作" width="120">
            <template #default="{ row }">
              <el-button 
                v-if="row.processed_image"
                size="small" 
                type="primary"
                @click="previewResult(row)"
              >
                预览
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
      
      <!-- 任务日志 -->
      <el-card class="logs-card">
        <template #header>
          <span>任务日志</span>
        </template>
        
        <el-table :data="taskLogs" v-loading="logsLoading" max-height="300">
          <el-table-column prop="created_at" label="时间" width="180">
            <template #default="{ row }">
              {{ formatDateTime(row.created_at) }}
            </template>
          </el-table-column>
          <el-table-column prop="level" label="级别" width="80">
            <template #default="{ row }">
              <el-tag :type="getLogLevelType(row.level)" size="small">
                {{ row.level }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="message" label="消息" />
        </el-table>
      </el-card>
    </div>
    
    <template #footer>
      <div class="dialog-footer">
        <el-button @click="handleClose">关闭</el-button>
        <el-button 
          v-if="task?.status === 'processing'" 
          type="warning" 
          @click="cancelTask"
        >
          取消任务
        </el-button>
        <el-button 
          v-if="task?.status === 'failed'" 
          type="success" 
          @click="restartTask"
        >
          重新启动
        </el-button>
        <el-button 
          v-if="task?.status === 'completed'" 
          type="primary" 
          @click="downloadResults"
        >
          下载结果
        </el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script>
import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Download } from '@element-plus/icons-vue'
import { useTaskStore } from '@/stores/task'
import api from '@/api'

export default {
  name: 'TaskDetailDialog',
  components: {
    Refresh,
    Download
  },
  props: {
    visible: Boolean,
    task: Object
  },
  emits: ['update:visible', 'refresh'],
  setup(props, { emit }) {
    const taskStore = useTaskStore()
    
    const filesLoading = ref(false)
    const resultsLoading = ref(false)
    const logsLoading = ref(false)
    const currentProgress = ref(0)
    const resultFilter = ref('all')
    
    const uploadedFiles = ref([])
    const detectionResults = ref([])
    const taskLogs = ref([])
    
    const filteredResults = computed(() => {
      if (resultFilter.value === 'all') return detectionResults.value
      if (resultFilter.value === 'shoplifting') {
        return detectionResults.value.filter(r => r.has_shoplifting)
      }
      return detectionResults.value.filter(r => !r.has_shoplifting)
    })
    
    // 监听任务变化，加载相关数据
    watch(() => props.task, async (newTask) => {
      if (newTask) {
        await Promise.all([
          loadUploadedFiles(),
          loadDetectionResults(),
          loadTaskLogs()
        ])
        
        if (newTask.status === 'processing') {
          refreshProgress()
        }
      }
    }, { immediate: true })
    
    // 加载上传文件
    const loadUploadedFiles = async () => {
      if (!props.task) return
      
      try {
        filesLoading.value = true
        const response = await api.getFiles({ task_id: props.task.id })
        uploadedFiles.value = response.data.results || response.data
      } catch (error) {
        console.error('加载上传文件失败:', error)
      } finally {
        filesLoading.value = false
      }
    }
    
    // 加载检测结果
    const loadDetectionResults = async () => {
      if (!props.task || props.task.status !== 'completed') return
      
      try {
        resultsLoading.value = true
        const response = await api.getResults({ task_id: props.task.id })
        detectionResults.value = response.data.results || response.data
      } catch (error) {
        console.error('加载检测结果失败:', error)
      } finally {
        resultsLoading.value = false
      }
    }
    
    // 加载任务日志
    const loadTaskLogs = async () => {
      if (!props.task) return
      
      try {
        logsLoading.value = true
        const response = await api.getLogs({ task_id: props.task.id })
        taskLogs.value = response.data.results || response.data
      } catch (error) {
        console.error('加载任务日志失败:', error)
      } finally {
        logsLoading.value = false
      }
    }
    
    // 刷新进度
    const refreshProgress = async () => {
      if (!props.task) return
      
      try {
        const progress = await taskStore.getTaskProgress(props.task.id)
        currentProgress.value = progress.progress
        
        // 更新任务状态
        Object.assign(props.task, progress)
        
        if (progress.status === 'completed') {
          await loadDetectionResults()
        }
      } catch (error) {
        console.error('刷新进度失败:', error)
      }
    }
    
    // 操作方法
    const handleClose = () => {
      emit('update:visible', false)
    }
    
    const cancelTask = async () => {
      try {
        await taskStore.cancelTask(props.task.id)
        ElMessage.success('任务已取消')
        emit('refresh')
        handleClose()
      } catch (error) {
        ElMessage.error('取消任务失败')
      }
    }
    
    const restartTask = async () => {
      try {
        await taskStore.restartTask(props.task.id)
        ElMessage.success('任务已重新启动')
        emit('refresh')
        handleClose()
      } catch (error) {
        ElMessage.error('重启任务失败')
      }
    }
    
    const downloadFile = async (file) => {
      try {
        const response = await api.downloadFile(file.id)
        // 创建下载链接
        const url = window.URL.createObjectURL(new Blob([response.data]))
        const link = document.createElement('a')
        link.href = url
        link.setAttribute('download', file.original_name)
        document.body.appendChild(link)
        link.click()
        document.body.removeChild(link)
        window.URL.revokeObjectURL(url)
      } catch (error) {
        ElMessage.error('下载文件失败')
      }
    }
    
    const downloadResults = async () => {
      try {
        const response = await api.exportTaskResults(props.task.id, 'json')
        const url = window.URL.createObjectURL(new Blob([response.data]))
        const link = document.createElement('a')
        link.href = url
        link.setAttribute('download', `detection_results_${props.task.id}.json`)
        document.body.appendChild(link)
        link.click()
        document.body.removeChild(link)
        window.URL.revokeObjectURL(url)
      } catch (error) {
        ElMessage.error('下载结果失败')
      }
    }
    
    const previewResult = (result) => {
      // 预览检测结果图片
      if (result.processed_image) {
        window.open(result.processed_image, '_blank')
      }
    }
    
    // 工具函数
    const getStatusType = (status) => {
      const types = {
        pending: 'warning',
        processing: 'primary',
        completed: 'success',
        failed: 'danger',
        cancelled: 'info'
      }
      return types[status] || 'info'
    }
    
    const getStatusText = (status) => {
      const texts = {
        pending: '等待中',
        processing: '处理中',
        completed: '已完成',
        failed: '失败',
        cancelled: '已取消'
      }
      return texts[status] || status
    }
    
    const getLogLevelType = (level) => {
      const types = {
        info: 'primary',
        warning: 'warning',
        error: 'danger',
        debug: 'info'
      }
      return types[level] || 'info'
    }
    
    const formatDateTime = (dateString) => {
      return new Date(dateString).toLocaleString()
    }
    
    const formatFileSize = (size) => {
      if (size < 1024) return size + ' B'
      if (size < 1024 * 1024) return (size / 1024).toFixed(1) + ' KB'
      return (size / 1024 / 1024).toFixed(1) + ' MB'
    }
    
    const formatDuration = (duration) => {
      const minutes = Math.floor(duration / 60)
      const seconds = Math.floor(duration % 60)
      return `${minutes}:${seconds.toString().padStart(2, '0')}`
    }
    
    return {
      filesLoading,
      resultsLoading,
      logsLoading,
      currentProgress,
      resultFilter,
      uploadedFiles,
      detectionResults,
      taskLogs,
      filteredResults,
      refreshProgress,
      handleClose,
      cancelTask,
      restartTask,
      downloadFile,
      downloadResults,
      previewResult,
      getStatusType,
      getStatusText,
      getLogLevelType,
      formatDateTime,
      formatFileSize,
      formatDuration
    }
  }
}
</script>

<style lang="scss" scoped>
.task-detail {
  .info-card, .stats-card, .progress-card, 
  .files-card, .results-card, .logs-card {
    margin-bottom: 20px;
  }
  
  .stats-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
    gap: 20px;
    
    .stat-item {
      text-align: center;
      padding: 16px;
      background: #f8f9fa;
      border-radius: 8px;
      
      .stat-value {
        font-size: 24px;
        font-weight: bold;
        color: #409eff;
      }
      
      .stat-label {
        font-size: 12px;
        color: #666;
        margin-top: 4px;
      }
    }
  }
  
  .progress-header, .results-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  
  .progress-info {
    .progress-text {
      display: flex;
      justify-content: space-between;
      margin-top: 8px;
      font-size: 14px;
      color: #666;
      
      .error-message {
        color: #f56c6c;
      }
    }
  }
  
  .confidence-text {
    margin-left: 8px;
    font-size: 12px;
    color: #666;
  }
}

.dialog-footer {
  text-align: right;
  
  .el-button {
    margin-left: 8px;
  }
}
</style>
