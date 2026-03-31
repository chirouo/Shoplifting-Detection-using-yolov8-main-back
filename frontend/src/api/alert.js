import request from './request'

export const alertApi = {
  // 获取告警列表
  getAlerts(params = {}) {
    return request({
      url: '/alerts/',
      method: 'get',
      params
    })
  },

  // 获取告警详情
  getAlertDetail(id) {
    return request({
      url: `/alerts/${id}/`,
      method: 'get'
    })
  },

  // 更新告警状态
  updateStatus(id, data) {
    return request({
      url: `/alerts/${id}/update_status/`,
      method: 'post',
      data
    })
  },

  // 批量更新告警状态
  batchUpdateStatus(data) {
    return request({
      url: '/alerts/batch_update_status/',
      method: 'post',
      data
    })
  },

  // 获取告警统计信息
  getStatistics(params = {}) {
    return request({
      url: '/alerts/statistics/',
      method: 'get',
      params
    })
  },

  // 删除告警
  deleteAlert(id) {
    return request({
      url: `/alerts/${id}/`,
      method: 'delete'
    })
  },

  // 批量删除告警
  batchDelete(ids) {
    return request({
      url: '/alerts/batch_delete/',
      method: 'post',
      data: { ids }
    })
  },

  // 导出告警数据
  exportAlerts(params = {}) {
    return request({
      url: '/alerts/export/',
      method: 'get',
      params,
      responseType: 'blob'
    })
  },

  // 获取告警图片
  getAlertImage(id) {
    return request({
      url: `/alerts/${id}/image/`,
      method: 'get',
      responseType: 'blob'
    })
  }
}
