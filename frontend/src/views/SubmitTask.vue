<template>
  <div class="submit-task">
    <h1>提交检测任务</h1>
    
    <div class="card">
      <div 
        class="upload-area" 
        @click="selectFile"
        @dragover.prevent="handleDragOver"
        @dragleave.prevent="handleDragLeave"
        @drop.prevent="handleDrop"
        :class="{ 'drag-over': isDragOver, 'has-file': selectedFile }"
      >
        <div class="upload-icon">⬆️</div>
        <p v-if="!selectedFile">将视频文件拖拽至此，或点击选择文件</p>
        <div v-else class="file-info">
          <p><strong>{{ selectedFile.name }}</strong></p>
          <p>{{ formatFileSize(selectedFile.size) }} - {{ getFileTypeText(selectedFile) }}</p>
          <div class="file-actions">
            <button @click.stop="clearFile" class="btn btn-danger">重新选择</button>
            <button @click.stop="uploadFile" class="btn btn-primary" :disabled="uploading">
              {{ uploading ? '上传中...' : '开始上传' }}
            </button>
          </div>
        </div>
        
        <input 
          ref="fileInput" 
          type="file" 
          accept="image/*,video/*" 
          @change="handleFileSelect" 
          style="display: none;"
        />
      </div>
      
      <!-- 上传进度条 -->
      <div v-if="uploading" class="progress-bar" :class="{ 'visible': uploading }">
        <div class="progress-bar-fill" :style="{ width: uploadProgress + '%' }"></div>
      </div>
      
      <!-- 上传状态 -->
      <p v-if="uploadStatus" class="upload-status" :class="statusClass">{{ uploadStatus }}</p>
    </div>
    
    <!-- 任务配置 -->
    <div class="card">
      <h3>任务配置</h3>
      <div class="config-form">
        <div class="form-group">
          <label for="taskName">任务名称:</label>
          <input 
            id="taskName"
            type="text" 
            v-model="taskName" 
            placeholder="请输入任务名称（可留空，系统自动生成）" 
            :disabled="uploading"
            class="form-input"
          />
        </div>
        
        <div class="form-group">
          <label for="confidence">置信度阈值: {{ (confidenceThreshold * 100).toFixed(0) }}%</label>
          <input 
            id="confidence"
            type="range" 
            v-model="confidenceThreshold" 
            min="0.1" 
            max="1" 
            step="0.1"
            :disabled="uploading"
            class="form-range"
          />
        </div>
        
        <div class="form-group" v-if="selectedFile && selectedFile.type.startsWith('video/')">
          <label for="frameInterval">检测时间间隔: {{ frameInterval }} 帧</label>
          <input 
            id="frameInterval"
            type="range" 
            v-model="frameInterval" 
            min="1" 
            max="50" 
            step="1"
            :disabled="uploading"
            class="form-range"
          />
          <p class="help-text">间隔越小检测越精细，但处理时间越长。推荐值：10-20帧</p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { taskApi } from '@/api'

// 响应式数据
const fileInput = ref(null)
const selectedFile = ref(null)
const uploading = ref(false)
const uploadProgress = ref(0)
const uploadStatus = ref('')
const statusClass = ref('')
const taskName = ref('')
const confidenceThreshold = ref(0.8)
const frameInterval = ref(10)
const isDragOver = ref(false)

// 选择文件
const selectFile = () => {
  if (fileInput.value) {
    fileInput.value.click()
  }
}

// 处理文件选择
const handleFileSelect = (event) => {
  const file = event.target.files[0]
  if (file) {
    selectedFile.value = file
    uploadStatus.value = `文件 "${file.name}" 已选择`
    statusClass.value = 'status-info'
    console.log('选择的文件:', file)
  }
}

// 处理拖拽悬停
const handleDragOver = (event) => {
  isDragOver.value = true
}

// 处理拖拽离开
const handleDragLeave = (event) => {
  isDragOver.value = false
}

// 处理文件拖拽
const handleDrop = (event) => {
  isDragOver.value = false
  const files = event.dataTransfer.files
  if (files.length > 0) {
    const file = files[0]
    // 检查文件类型
    if (file.type.startsWith('image/') || file.type.startsWith('video/')) {
      selectedFile.value = file
      uploadStatus.value = `文件 "${file.name}" 已选择`
      statusClass.value = 'status-info'
      console.log('拖拽选择的文件:', file)
    } else {
      uploadStatus.value = '不支持的文件类型，请选择图片或视频文件'
      statusClass.value = 'status-error'
    }
  }
}

// 清除文件
const clearFile = () => {
  selectedFile.value = null
  if (fileInput.value) {
    fileInput.value.value = ''
  }
  uploadProgress.value = 0
  uploadStatus.value = ''
  statusClass.value = ''
}

// 格式化文件大小
const formatFileSize = (bytes) => {
  if (bytes === 0) return '0 Bytes'
  const k = 1024
  const sizes = ['Bytes', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

// 获取文件类型文本
const getFileTypeText = (file) => {
  if (file.type.startsWith('image/')) {
    return '图片'
  } else if (file.type.startsWith('video/')) {
    return '视频'
  }
  return '未知类型'
}

// 上传文件
const uploadFile = async () => {
  if (!selectedFile.value) {
    uploadStatus.value = '请先选择文件'
    statusClass.value = 'status-error'
    return
  }
  
  // 如果没有输入任务名称，自动生成
  let finalTaskName = taskName.value.trim()
  if (!finalTaskName) {
    const timestamp = new Date().toISOString().slice(0, 19).replace('T', '_').replace(/:/g, '-')
    finalTaskName = `检测任务_${timestamp}`
    taskName.value = finalTaskName
  }
  
  uploading.value = true
  uploadProgress.value = 0
  uploadStatus.value = `文件 "${selectedFile.value.name}" 正在上传...`
  statusClass.value = 'status-uploading'
  
  try {
    // 创建FormData对象
    const formData = new FormData()
    
    // 添加文件到files数组中
    formData.append('files', selectedFile.value)
    
    // 添加任务信息
    formData.append('task_name', finalTaskName)
    formData.append('file_type', selectedFile.value.type.startsWith('image/') ? 'image' : 'video')
    formData.append('confidence_threshold', confidenceThreshold.value)
    
    // 只有视频才需要frame_interval参数
    if (selectedFile.value.type.startsWith('video/')) {
      formData.append('frame_interval', frameInterval.value)
    }
    
    console.log('开始上传文件:', {
      fileName: selectedFile.value.name,
      fileSize: selectedFile.value.size,
      fileType: selectedFile.value.type,
      taskName: finalTaskName,
      confidence: confidenceThreshold.value,
      frameInterval: selectedFile.value.type.startsWith('video/') ? frameInterval.value : null
    })
    
    // 模拟进度条动画
    const progressInterval = setInterval(() => {
      if (uploadProgress.value < 90) {
        uploadProgress.value += 10
      }
    }, 200)
    
    // 调用API上传文件
    const response = await taskApi.uploadFile(formData, (progress) => {
      uploadProgress.value = Math.max(uploadProgress.value, progress)
      console.log('上传进度:', progress + '%')
    })
    
    clearInterval(progressInterval)
    uploadProgress.value = 100
    
    console.log('上传成功，服务器响应:', response.data)
    uploadStatus.value = `文件 "${selectedFile.value.name}" 上传成功！正在进行检测...`
    statusClass.value = 'status-success'
    
    // 获取任务ID
    const taskId = response.data.id
    console.log('任务ID:', taskId)
    
    // 在同步处理模式下，等待一段时间让检测完成
    uploadStatus.value = '正在进行检测分析...'
    
    // 轮询检查任务状态，直到完成
    let attempts = 0
    const maxAttempts = 60 // 最多等待5分钟
    
    const checkTaskStatus = async () => {
      try {
        attempts++
        console.log(`第${attempts}次检查任务状态...`)
        
        const taskResponse = await taskApi.getTaskDetail(taskId)
        const taskData = taskResponse.data
        
        console.log('任务状态:', taskData.status, '进度:', taskData.progress, '%')
        
        if (taskData.status === 'completed') {
          // 检测完成，简化显示
          console.log('检测完成！最终结果:', taskData)
          
          // 简化显示逻辑，只显示"检测完成！"
          uploadStatus.value = '检测完成！'
          statusClass.value = 'status-success'
          
          // 延迟清除文件选择，不显示弹窗
          setTimeout(() => {
            clearFile()
            taskName.value = ''
          }, 2000)
          
        } else if (taskData.status === 'failed') {
          // 检测失败
          console.error('检测失败:', taskData.error_message)
          uploadStatus.value = '检测失败: ' + (taskData.error_message || '未知错误')
          statusClass.value = 'status-error'
          
          setTimeout(() => {
            clearFile()
            taskName.value = ''
          }, 2000)
          
        } else if (taskData.status === 'processing' && attempts < maxAttempts) {
          // 仍在处理中，继续等待
          uploadStatus.value = `正在进行检测分析... 进度: ${taskData.progress}%`
          
          // 2秒后再次检查
          setTimeout(checkTaskStatus, 2000)
          
        } else {
          // 超时或未知状态
          console.warn('检查任务状态超时或未知状态:', taskData.status)
          uploadStatus.value = '检测任务状态检查超时，请在历史记录中查看结果'
          statusClass.value = 'status-warning'
          
          setTimeout(() => {
            clearFile()
            taskName.value = ''
          }, 2000)
        }
        
      } catch (error) {
        console.error('检查任务状态失败:', error)
        if (attempts < 3) {
          // 重试最多3次
          setTimeout(checkTaskStatus, 3000)
        } else {
          uploadStatus.value = '无法获取检测结果，请在历史记录中查看'
          statusClass.value = 'status-error'
          
          setTimeout(() => {
            clearFile()
            taskName.value = ''
          }, 2000)
        }
      }
    }
    
    // 开始检查任务状态（等待一下让后端开始处理）
    setTimeout(checkTaskStatus, 2000)
    
  } catch (error) {
    console.error('上传失败:', error)
    
    let errorMessage = '上传失败'
    if (error.response) {
      // 服务器返回错误响应
      const { status, data } = error.response
      console.error('服务器错误响应:', data)
      
      if (data && data.errors) {
        // 处理字段验证错误
        const errorList = []
        for (const [field, messages] of Object.entries(data.errors)) {
          errorList.push(`${field}: ${Array.isArray(messages) ? messages.join(', ') : messages}`)
        }
        errorMessage = errorList.join('\n')
      } else if (data && data.error) {
        errorMessage = data.error
      } else if (data && data.detail) {
        errorMessage = data.detail
      } else {
        errorMessage = `服务器错误 (${status})`
      }
    } else if (error.request) {
      // 网络错误
      errorMessage = '网络连接失败，请检查后端服务是否启动(http://localhost:8000)'
    } else {
      // 其他错误
      errorMessage = error.message || '未知错误'
    }
    
    uploadStatus.value = '上传失败：' + errorMessage
    statusClass.value = 'status-error'
    uploadProgress.value = 0
    
  } finally {
    uploading.value = false
  }
}
</script>

<style scoped>
/* 继承全局样式变量 */
.submit-task {
  /* 移除默认的padding，让card自己处理间距 */
}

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

/* 上传区域样式 */
.upload-area {
  border: 2px dashed #bdc3c7;
  border-radius: 10px;
  padding: 50px 20px;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s ease;
  min-height: 200px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
}

.upload-area:hover {
  background-color: #ecf0f1;
  border-color: #3498db;
}

.upload-area.drag-over {
  background-color: #e8f4fd;
  border-color: #3498db;
  border-style: solid;
}

.upload-area.has-file {
  border-color: #2ecc71;
  background-color: #f0f9f0;
}

.upload-area .upload-icon {
  font-size: 3rem;
  color: #bdc3c7;
  margin-bottom: 10px;
}

.upload-area p {
  font-size: 1.1rem;
  color: #7f8c8d;
  margin: 0;
}

.file-info {
  text-align: center;
}

.file-info p {
  margin: 5px 0;
  color: #2c3e50;
}

.file-actions {
  margin-top: 15px;
  display: flex;
  gap: 10px;
  justify-content: center;
}

/* 进度条样式 */
.progress-bar {
  width: 100%;
  height: 20px;
  background-color: #e0e0e0;
  border-radius: 10px;
  margin-top: 20px;
  overflow: hidden;
  opacity: 0;
  transition: opacity 0.3s ease;
}

.progress-bar.visible {
  opacity: 1;
}

.progress-bar-fill {
  height: 100%;
  width: 0%;
  background-color: #3498db;
  border-radius: 10px;
  transition: width 0.4s ease-in-out;
}

/* 上传状态样式 */
.upload-status {
  margin-top: 10px;
  font-weight: 500;
  text-align: center;
}

.upload-status.status-info {
  color: #3498db;
}

.upload-status.status-uploading {
  color: #f39c12;
}

.upload-status.status-success {
  color: #2ecc71;
}

.upload-status.status-error {
  color: #e74c3c;
}

.upload-status.status-warning {
  color: #f39c12;
  font-weight: bold;
}

/* 按钮样式 */
.btn {
  padding: 10px 20px;
  border: none;
  border-radius: 5px;
  cursor: pointer;
  font-size: 1rem;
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

/* 配置表单样式 */
.config-form {
  max-width: 500px;
}

.form-group {
  margin-bottom: 20px;
}

.form-group label {
  display: block;
  margin-bottom: 8px;
  font-weight: 500;
  color: #2c3e50;
}

.form-input {
  width: 100%;
  padding: 10px 12px;
  border: 1px solid #ddd;
  border-radius: 5px;
  font-size: 1rem;
  transition: border-color 0.3s;
}

.form-input:focus {
  outline: none;
  border-color: #3498db;
  box-shadow: 0 0 0 2px rgba(52, 152, 219, 0.2);
}

.form-input:disabled {
  background-color: #f8f9fa;
  cursor: not-allowed;
}

.form-range {
  width: 100%;
  height: 6px;
  -webkit-appearance: none;
  appearance: none;
  background: #ddd;
  border-radius: 3px;
  outline: none;
}

.form-range::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  width: 20px;
  height: 20px;
  background: #3498db;
  border-radius: 50%;
  cursor: pointer;
}

.form-range::-moz-range-thumb {
  width: 20px;
  height: 20px;
  background: #3498db;
  border-radius: 50%;
  cursor: pointer;
  border: none;
}

.form-range:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.help-text {
  font-size: 0.85rem;
  color: #7f8c8d;
  margin-top: 5px;
  margin-bottom: 0;
  font-style: italic;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .upload-area {
    padding: 30px 15px;
    min-height: 150px;
  }
  
  .upload-area .upload-icon {
    font-size: 2rem;
  }
  
  .upload-area p {
    font-size: 1rem;
  }
  
  .file-actions {
    flex-direction: column;
    align-items: center;
  }
  
  .btn {
    width: 100%;
    max-width: 200px;
  }
}
</style>
