from rest_framework import serializers
from .models import DetectionResult, DetectionTask, UploadedFile
from django.contrib.auth.models import User


class AlertDetailSerializer(serializers.ModelSerializer):
    """告警详情序列化器"""
    task_name = serializers.SerializerMethodField()
    file_name = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()
    processing_records = serializers.SerializerMethodField()
    
    class Meta:
        model = DetectionResult
        fields = [
            'id', 'task_id', 'confidence_score', 'bounding_boxes', 'frame_number',
            'created_at', 'processed_image', 'status', 'notes',
            'task_name', 'file_name', 'image_url', 'processing_records'
        ]
        read_only_fields = ['id', 'created_at']
    
    def get_task_name(self, obj):
        """获取任务名称"""
        try:
            from .relation_manager import TaskRelationManager
            task = TaskRelationManager.get_task_by_id(obj.task_id)
            return task.task_name if task else f"Task-{obj.task_id[:8]}"
        except:
            return f"Task-{obj.task_id[:8]}"
    
    def get_file_name(self, obj):
        """获取文件名"""
        try:
            from .relation_manager import TaskRelationManager
            files = TaskRelationManager.get_task_files(obj.task_id)
            return files[0].file_name if files else "unknown"
        except:
            return "unknown"
    
    def get_image_url(self, obj):
        """获取图片URL"""
        if obj.processed_image:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.processed_image.url)
        return None
    
    def get_processing_records(self, obj):
        """获取处理记录"""
        # 这里可以扩展为真实的处理记录
        records = []
        if obj.status == 'confirmed':
            records.append({
                'id': 1,
                'action': '确认告警',
                'note': '人工确认为真实告警',
                'created_at': obj.detection_time.isoformat(),
                'operator': 'system'
            })
        elif obj.status == 'false_alarm':
            records.append({
                'id': 2,
                'action': '标记误报',
                'note': '人工标记为误报',
                'created_at': obj.detection_time.isoformat(),
                'operator': 'system'
            })
        return records


class AlertListSerializer(serializers.ModelSerializer):
    """告警列表序列化器"""
    task_name = serializers.SerializerMethodField()
    file_name = serializers.SerializerMethodField()
    
    class Meta:
        model = DetectionResult
        fields = [
            'id', 'task_id', 'confidence_score', 'bounding_boxes', 'frame_number',
            'created_at', 'status', 'task_name', 'file_name'
        ]
    
    def get_task_name(self, obj):
        """获取任务名称"""
        try:
            from .relation_manager import TaskRelationManager
            task = TaskRelationManager.get_task_by_id(obj.task_id)
            return task.task_name if task else f"Task-{obj.task_id[:8]}"
        except:
            return f"Task-{obj.task_id[:8]}"
    
    def get_file_name(self, obj):
        """获取文件名"""
        try:
            from .relation_manager import TaskRelationManager
            files = TaskRelationManager.get_task_files(obj.task_id)
            return files[0].file_name if files else "unknown"
        except:
            return "unknown"


class AlertStatusUpdateSerializer(serializers.Serializer):
    """告警状态更新序列化器"""
    status = serializers.ChoiceField(choices=[
        ('unprocessed', '待处理'),
        ('confirmed', '已确认'),
        ('false_alarm', '误报')
    ])
    note = serializers.CharField(max_length=500, required=False, allow_blank=True)


class AlertBatchUpdateSerializer(serializers.Serializer):
    """批量更新告警状态序列化器"""
    ids = serializers.ListField(
        child=serializers.CharField(),
        min_length=1,
        max_length=100
    )
    status = serializers.ChoiceField(choices=[
        ('confirmed', '已确认'),
        ('false_alarm', '误报')
    ])
    note = serializers.CharField(max_length=500, required=False, allow_blank=True)


class AlertStatisticsSerializer(serializers.Serializer):
    """告警统计序列化器"""
    total = serializers.IntegerField()
    unprocessed = serializers.IntegerField()
    confirmed = serializers.IntegerField()
    false_alarm = serializers.IntegerField()
    daily_stats = serializers.ListField(
        child=serializers.DictField(),
        required=False
    )
