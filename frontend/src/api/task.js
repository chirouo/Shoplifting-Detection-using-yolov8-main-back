import request from './request'

export const taskApi = {
  // 获取任务列表
  getTasks(params = {}) {
    return request({
      url: '/tasks/',
      method: 'get',
      params
    })
  },

  // 获取任务详情
  getTaskDetail(id) {
    return request({
      url: `/tasks/${id}/`,
      method: 'get'
    })
  },

  // 创建新任务
  createTask(data) {
    return request({
      url: '/tasks/',
      method: 'post',
      data
    })
  },

  // 更新任务
  updateTask(id, data) {
    return request({
      url: `/tasks/${id}/`,
      method: 'put',
      data
    })
  },

  // 删除任务
  deleteTask(id) {
    return request({
      url: `/tasks/${id}/`,
      method: 'delete'
    })
  },

  // 文件上传（创建任务）
  uploadFile(formData, onProgress) {
    return request({
      url: '/tasks/',
      method: 'post',
      data: formData,
      headers: {
        'Content-Type': 'multipart/form-data'
      },
      onUploadProgress: (progressEvent) => {
        if (onProgress && progressEvent.total) {
          const percentage = Math.round((progressEvent.loaded * 100) / progressEvent.total)
          onProgress(percentage)
        }
      }
    })
  },

  // 获取任务进度
  getTaskProgress(taskId) {
    return request({
      url: `/tasks/${taskId}/progress/`,
      method: 'get'
    })
  },

  // 取消任务
  cancelTask(taskId) {
    return request({
      url: `/tasks/${taskId}/cancel/`,
      method: 'post'
    })
  },

  // 重新执行任务
  retryTask(taskId) {
    return request({
      url: `/tasks/${taskId}/retry/`,
      method: 'post'
    })
  },

  // 获取任务统计信息
  getTaskStatistics(params = {}) {
    return request({
      url: '/tasks/statistics/',
      method: 'get',
      params
    })
  },

  // 批量删除任务
  batchDeleteTasks(taskIds) {
    return request({
      url: '/tasks/batch_delete/',
      method: 'post',
      data: { task_ids: taskIds }
    })
  },

  // 导出任务数据
  exportTasks(params = {}) {
    return request({
      url: '/tasks/export/',
      method: 'get',
      params,
      responseType: 'blob'
    })
  }
}
