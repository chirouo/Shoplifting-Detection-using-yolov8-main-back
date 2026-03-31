from rest_framework import serializers
from django.contrib.auth.models import User
from .models import DetectionTask, UploadedFile, DetectionResult, OutputFile, TaskLog
from .relation_manager import TaskRelationManager


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email']


class UploadedFileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UploadedFile
        fields = '__all__'
        read_only_fields = ['id', 'created_at']


class DetectionResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = DetectionResult
        fields = '__all__'
        read_only_fields = ['id', 'created_at']


class OutputFileSerializer(serializers.ModelSerializer):
    class Meta:
        model = OutputFile
        fields = '__all__'
        read_only_fields = ['id', 'created_at']


class TaskLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskLog
        fields = '__all__'
        read_only_fields = ['id', 'created_at']


class DetectionTaskSerializer(serializers.ModelSerializer):
    uploaded_files = serializers.SerializerMethodField()
    results = serializers.SerializerMethodField()
    output_files = serializers.SerializerMethodField()
    logs = serializers.SerializerMethodField()
    duration = serializers.ReadOnlyField()
    
    class Meta:
        model = DetectionTask
        fields = '__all__'
        read_only_fields = [
            'id', 'created_at', 'updated_at', 'started_at', 'completed_at',
            'progress', 'total_frames', 'processed_frames', 'shoplifting_detected_count',
            'error_message'
        ]
    
    def get_uploaded_files(self, obj):
        files = TaskRelationManager.get_task_uploaded_files(obj.id)
        return UploadedFileSerializer(files, many=True).data
    
    def get_results(self, obj):
        results = TaskRelationManager.get_task_detection_results(obj.id)
        return DetectionResultSerializer(results, many=True).data
    
    def get_output_files(self, obj):
        files = TaskRelationManager.get_task_output_files(obj.id)
        return OutputFileSerializer(files, many=True).data
    
    def get_logs(self, obj):
        logs = TaskRelationManager.get_task_logs(obj.id)
        return TaskLogSerializer(logs, many=True).data


class DetectionTaskCreateSerializer(serializers.ModelSerializer):
    """创建检测任务的序列化器"""
    files = serializers.ListField(
        child=serializers.FileField(max_length=1000000, allow_empty_file=False),
        write_only=True,
        required=True,
        help_text="上传的文件列表"
    )
    
    class Meta:
        model = DetectionTask
        fields = ['task_name', 'file_type', 'confidence_threshold', 'frame_interval', 'files']
        
    def validate_files(self, files):
        """验证上传文件"""
        if not files:
            raise serializers.ValidationError("至少需要上传一个文件")
        
        for file in files:
            # 检查文件大小 (100MB限制)
            if file.size > 100 * 1024 * 1024:
                raise serializers.ValidationError(f"文件 {file.name} 过大，最大支持100MB")
            
            # 检查文件扩展名
            allowed_extensions = {
                'image': ['.jpg', '.jpeg', '.png', '.bmp', '.gif'],
                'video': ['.mp4', '.avi', '.mov', '.mkv', '.wmv', '.flv']
            }
            
            file_type = self.initial_data.get('file_type')
            if file_type in allowed_extensions:
                file_ext = '.' + file.name.split('.')[-1].lower()
                if file_ext not in allowed_extensions[file_type]:
                    raise serializers.ValidationError(
                        f"文件 {file.name} 格式不支持。{file_type}类型支持的格式: {', '.join(allowed_extensions[file_type])}"
                    )
        
        return files
    
    def validate_confidence_threshold(self, value):
        """验证置信度阈值"""
        if value < 0.1 or value > 1.0:
            raise serializers.ValidationError("置信度阈值必须在0.1到1.0之间")
        return value
    
    def validate_frame_interval(self, value):
        """验证检测时间间隔"""
        if value < 1 or value > 100:
            raise serializers.ValidationError("检测时间间隔必须在1到100帧之间")
        return value


class DetectionTaskListSerializer(serializers.ModelSerializer):
    """任务列表序列化器（简化版）"""
    files_count = serializers.SerializerMethodField()
    results_count = serializers.SerializerMethodField()
    duration = serializers.ReadOnlyField()
    
    class Meta:
        model = DetectionTask
        fields = [
            'id', 'task_name', 'file_type', 'status', 'progress',
            'confidence_threshold', 'frame_interval', 'total_frames', 'processed_frames',
            'shoplifting_detected_count', 'created_at', 'updated_at',
            'started_at', 'completed_at', 'user_id', 'user_name', 'files_count',
            'results_count', 'duration', 'error_message'
        ]
    
    def get_files_count(self, obj):
        return TaskRelationManager.get_task_uploaded_files(obj.id).count()
    
    def get_results_count(self, obj):
        return TaskRelationManager.get_task_detection_results(obj.id).count()


class DetectionTaskUpdateSerializer(serializers.ModelSerializer):
    """更新检测任务的序列化器"""
    
    class Meta:
        model = DetectionTask
        fields = ['task_name', 'confidence_threshold', 'frame_interval']


class TaskProgressSerializer(serializers.Serializer):
    """任务进度序列化器"""
    task_id = serializers.UUIDField()
    status = serializers.CharField()
    progress = serializers.IntegerField()
    total_frames = serializers.IntegerField()
    processed_frames = serializers.IntegerField()
    shoplifting_detected_count = serializers.IntegerField()
    error_message = serializers.CharField(allow_blank=True, allow_null=True)
    started_at = serializers.DateTimeField(allow_null=True)
    updated_at = serializers.DateTimeField()


class DetectionStatisticsSerializer(serializers.Serializer):
    """检测统计序列化器"""
    total_tasks = serializers.IntegerField()
    pending_tasks = serializers.IntegerField()
    processing_tasks = serializers.IntegerField()
    completed_tasks = serializers.IntegerField()
    failed_tasks = serializers.IntegerField()
    total_shoplifting_detected = serializers.IntegerField()
    average_processing_time = serializers.FloatField()
    
    
class FileUploadSerializer(serializers.Serializer):
    """单独文件上传序列化器"""
    file = serializers.FileField()
    
    def validate_file(self, file):
        # 检查文件大小
        if file.size > 100 * 1024 * 1024:  # 100MB
            raise serializers.ValidationError("文件过大，最大支持100MB")
        return file
