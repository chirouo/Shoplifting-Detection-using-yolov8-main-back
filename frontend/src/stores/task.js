import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { taskApi, alertApi } from '@/api'

export const useTaskStore = defineStore('task', () => {
  // 状态
  const tasks = ref([])
  const alerts = ref([])
  const loading = ref(false)
  const uploadProgress = ref(0)

  // 计算属性
  const taskStats = computed(() => {
    const total = tasks.value.length
    const pending = tasks.value.filter(t => t.status === 'pending').length
    const processing = tasks.value.filter(t => t.status === 'processing').length
    const completed = tasks.value.filter(t => t.status === 'completed').length
    const failed = tasks.value.filter(t => t.status === 'failed').length
    
    return { total, pending, processing, completed, failed }
  })

  const alertStats = computed(() => {
    const total = alerts.value.length
    const unprocessed = alerts.value.filter(a => a.status === 'unprocessed').length
    const confirmed = alerts.value.filter(a => a.status === 'confirmed').length
    const falseAlarm = alerts.value.filter(a => a.status === 'false_alarm').length
    
    return { total, unprocessed, confirmed, falseAlarm }
  })

  // 动作
  const fetchTasks = async (params = {}) => {
    try {
      loading.value = true
      const response = await taskApi.getTasks(params)
      tasks.value = response.data.results || response.data
    } catch (error) {
      console.error('获取任务列表失败:', error)
      throw error
    } finally {
      loading.value = false
    }
  }

  const fetchAlerts = async (params = {}) => {
    try {
      loading.value = true
      const response = await alertApi.getAlerts(params)
      alerts.value = response.data.results || response.data
    } catch (error) {
      console.error('获取告警列表失败:', error)
      throw error
    } finally {
      loading.value = false
    }
  }

  const createTask = async (taskData) => {
    try {
      loading.value = true
      const response = await taskApi.createTask(taskData)
      // 添加到本地列表
      tasks.value.unshift(response.data)
      return response.data
    } catch (error) {
      console.error('创建任务失败:', error)
      throw error
    } finally {
      loading.value = false
    }
  }

  const uploadFile = async (file, onProgress) => {
    try {
      const formData = new FormData()
      formData.append('files', file)
      formData.append('task_name', `检测任务_${new Date().toLocaleString()}`)
      formData.append('file_type', file.type.startsWith('image/') ? 'image' : 'video')
      formData.append('confidence_threshold', 0.8)

      const response = await taskApi.uploadFile(formData, (progress) => {
        uploadProgress.value = progress
        if (onProgress) onProgress(progress)
      })

      return response.data
    } catch (error) {
      console.error('文件上传失败:', error)
      throw error
    }
  }

  const getTaskProgress = async (taskId) => {
    try {
      const response = await taskApi.getTaskProgress(taskId)
      return response.data
    } catch (error) {
      console.error('获取任务进度失败:', error)
      throw error
    }
  }

  const cancelTask = async (taskId) => {
    try {
      await taskApi.cancelTask(taskId)
      // 更新本地状态
      const task = tasks.value.find(t => t.id === taskId)
      if (task) {
        task.status = 'cancelled'
      }
    } catch (error) {
      console.error('取消任务失败:', error)
      throw error
    }
  }

  const restartTask = async (taskId) => {
    try {
      await taskApi.retryTask(taskId)
      // 更新本地状态
      const task = tasks.value.find(t => t.id === taskId)
      if (task) {
        task.status = 'pending'
      }
    } catch (error) {
      console.error('重启任务失败:', error)
      throw error
    }
  }

  return {
    // 状态
    tasks,
    alerts,
    loading,
    uploadProgress,
    // 计算属性
    taskStats,
    alertStats,
    // 动作
    fetchTasks,
    fetchAlerts,
    createTask,
    uploadFile,
    getTaskProgress,
    cancelTask,
    restartTask
  }
})
