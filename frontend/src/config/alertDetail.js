// 告警详情配置
export const AlertDetailConfig = {
  // 默认占位图片
  defaultImage: '/default-detection-placeholder.jpg',
  
  // 图片加载超时时间（毫秒）
  imageLoadTimeout: 10000,
  
  // 状态更新超时时间（毫秒）
  statusUpdateTimeout: 5000,
  
  // 告警状态映射
  statusMap: {
    'unprocessed': {
      text: '待处理',
      class: 'status-unprocessed',
      color: '#f1c40f'
    },
    'confirmed': {
      text: '已确认',
      class: 'status-confirmed', 
      color: '#2ecc71'
    },
    'false_alarm': {
      text: '误报',
      class: 'status-false-alarm',
      color: '#bdc3c7'
    }
  },
  
  // 默认图片路径候选列表
  imageFallbackPaths: [
    '/api/alerts/{id}/image/',
    '/media/processed/{taskId}/shoplifting_frame_{frameNumber}.jpg',
    '/reports/detection_results/shoplifting_frames/shoplifting_frame_{frameNumber}.jpg'
  ]
};
