<template>
  <el-dialog
    v-model="dialogVisible"
    title="告警详情"
    width="80%"
    :before-close="handleClose"
  >
    <div v-if="alertData" class="alert-detail">
      <!-- 基础信息 -->
      <el-card class="detail-card" shadow="never">
        <template #header>
          <span class="card-title">基础信息</span>
        </template>
        <el-row :gutter="20">
          <el-col :span="8">
            <div class="info-item">
              <span class="label">告警ID：</span>
              <span class="value">{{ alertData.id }}</span>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="info-item">
              <span class="label">关联任务：</span>
              <span class="value">{{ alertData.task_id }}</span>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="info-item">
              <span class="label">告警时间：</span>
              <span class="value">{{ formatTime(alertData.created_at) }}</span>
            </div>
          </el-col>
        </el-row>
        <el-row :gutter="20" style="margin-top: 20px;">
          <el-col :span="8">
            <div class="info-item">
              <span class="label">置信度：</span>
              <span class="value confidence">{{ (alertData.confidence * 100).toFixed(1) }}%</span>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="info-item">
              <span class="label">当前状态：</span>
              <el-tag :type="getStatusType(alertData.status)">
                {{ getStatusText(alertData.status) }}
              </el-tag>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="info-item">
              <span class="label">检测区域：</span>
              <span class="value">{{ formatBbox(alertData.bbox) }}</span>
            </div>
          </el-col>
        </el-row>
      </el-card>

      <!-- 检测图像 -->
      <el-card class="detail-card" shadow="never" style="margin-top: 20px;">
        <template #header>
          <span class="card-title">检测图像</span>
        </template>
        <div class="image-container">
          <el-image
            v-if="alertData.image_url"
            :src="alertData.image_url"
            fit="contain"
            style="max-width: 100%; max-height: 400px;"
            :preview-src-list="[alertData.image_url]"
          >
            <template #error>
              <div class="image-slot">
                <el-icon><Picture /></el-icon>
                <span>图像加载失败</span>
              </div>
            </template>
          </el-image>
          <div v-else class="image-slot">
            <el-icon><Picture /></el-icon>
            <span>暂无图像</span>
          </div>
        </div>
      </el-card>

      <!-- 处理记录 -->
      <el-card class="detail-card" shadow="never" style="margin-top: 20px;">
        <template #header>
          <span class="card-title">处理记录</span>
        </template>
        <el-timeline>
          <el-timeline-item
            v-for="record in alertData.processing_records"
            :key="record.id"
            :timestamp="formatTime(record.created_at)"
            placement="top"
          >
            <el-card>
              <h4>{{ record.action }}</h4>
              <p v-if="record.note">{{ record.note }}</p>
              <small>操作人：{{ record.operator || '系统' }}</small>
            </el-card>
          </el-timeline-item>
        </el-timeline>
      </el-card>
    </div>

    <template #footer>
      <div class="dialog-footer">
        <el-button @click="handleClose">关闭</el-button>
        <el-button 
          v-if="alertData && alertData.status === 'unprocessed'"
          type="success" 
          @click="handleConfirm"
        >
          确认告警
        </el-button>
        <el-button 
          v-if="alertData && alertData.status === 'unprocessed'"
          type="warning" 
          @click="handleMarkFalseAlarm"
        >
          标记误报
        </el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import { Picture } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { alertApi } from '@/api/alert'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false
  },
  alertData: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['update:modelValue', 'refresh'])

const dialogVisible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value)
})

const handleClose = () => {
  dialogVisible.value = false
}

const handleConfirm = async () => {
  try {
    await alertApi.updateStatus(props.alertData.id, {
      status: 'confirmed',
      note: '人工确认为真实告警'
    })
    ElMessage.success('告警已确认')
    emit('refresh')
    handleClose()
  } catch (error) {
    ElMessage.error('操作失败：' + error.message)
  }
}

const handleMarkFalseAlarm = async () => {
  try {
    await alertApi.updateStatus(props.alertData.id, {
      status: 'false_alarm',
      note: '人工标记为误报'
    })
    ElMessage.success('已标记为误报')
    emit('refresh')
    handleClose()
  } catch (error) {
    ElMessage.error('操作失败：' + error.message)
  }
}

const getStatusType = (status) => {
  const statusMap = {
    'unprocessed': 'warning',
    'confirmed': 'success',
    'false_alarm': 'info'
  }
  return statusMap[status] || 'info'
}

const getStatusText = (status) => {
  const statusMap = {
    'unprocessed': '待处理',
    'confirmed': '已确认',
    'false_alarm': '误报'
  }
  return statusMap[status] || '未知'
}

const formatTime = (timeStr) => {
  if (!timeStr) return '-'
  return new Date(timeStr).toLocaleString('zh-CN')
}

const formatBbox = (bbox) => {
  if (!bbox || !Array.isArray(bbox) || bbox.length !== 4) return '-'
  return `(${bbox[0]}, ${bbox[1]}, ${bbox[2]}, ${bbox[3]})`
}
</script>

<style scoped>
.alert-detail {
  max-height: 70vh;
  overflow-y: auto;
}

.detail-card {
  margin-bottom: 20px;
}

.card-title {
  font-weight: bold;
  font-size: 16px;
  color: #34495e;
}

.info-item {
  margin-bottom: 15px;
}

.label {
  font-weight: bold;
  color: #666;
  margin-right: 8px;
}

.value {
  color: #333;
}

.confidence {
  font-weight: bold;
  color: #e67e22;
}

.image-container {
  text-align: center;
  padding: 20px;
}

.image-slot {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  color: #909399;
  height: 200px;
}

.image-slot .el-icon {
  font-size: 30px;
  margin-bottom: 10px;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
</style>
