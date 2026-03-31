from django.db import models
import uuid
import os


def upload_file_path(instance, filename):
    """自定义文件上传路径"""
    ext = filename.split('.')[-1]
    filename = f"{uuid.uuid4()}.{ext}"
    return os.path.join('uploads', str(instance.task_id), filename)


def output_file_path(instance, filename):
    """自定义输出文件路径"""
    ext = filename.split('.')[-1]
    filename = f"output_{uuid.uuid4()}.{ext}"
    return os.path.join('outputs', str(instance.task_id), filename)


class DetectionTask(models.Model):
    """检测任务模型"""
    
    TASK_STATUS_CHOICES = [
        ('pending', '等待中'),
        ('processing', '处理中'),
        ('completed', '已完成'),
        ('failed', '失败'),
        ('cancelled', '已取消'),
    ]
    
    FILE_TYPE_CHOICES = [
        ('image', '图片'),
        ('video', '视频'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.IntegerField(null=True, blank=True, verbose_name='用户ID')
    user_name = models.CharField(max_length=150, blank=True, verbose_name='用户名')
    task_name = models.CharField(max_length=255, verbose_name='任务名称')
    file_type = models.CharField(max_length=10, choices=FILE_TYPE_CHOICES, verbose_name='文件类型')
    status = models.CharField(max_length=20, choices=TASK_STATUS_CHOICES, default='pending', verbose_name='任务状态')
    progress = models.IntegerField(default=0, verbose_name='进度百分比')
    
    # 检测参数
    confidence_threshold = models.FloatField(default=0.8, verbose_name='置信度阈值')
    frame_interval = models.IntegerField(default=10, verbose_name='检测时间间隔(帧)')
    
    # 检测结果统计
    total_frames = models.IntegerField(default=0, verbose_name='总帧数')
    processed_frames = models.IntegerField(default=0, verbose_name='已处理帧数')
    shoplifting_detected_count = models.IntegerField(default=0, verbose_name='检测到盗窃行为次数')
    
    # 错误信息
    error_message = models.TextField(blank=True, null=True, verbose_name='错误信息')
    
    # 时间戳
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    started_at = models.DateTimeField(null=True, blank=True, verbose_name='开始时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    
    class Meta:
        verbose_name = '检测任务'
        verbose_name_plural = '检测任务'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.task_name} ({self.get_status_display()})"
    
    @property
    def duration(self):
        """计算任务执行时长"""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None


class UploadedFile(models.Model):
    """上传文件模型"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task_id = models.CharField(max_length=36, verbose_name='检测任务ID')
    file = models.FileField(upload_to=upload_file_path, verbose_name='上传文件')
    original_name = models.CharField(max_length=255, verbose_name='原始文件名')
    file_size = models.BigIntegerField(verbose_name='文件大小(字节)')
    
    # 视频/图片信息
    width = models.IntegerField(null=True, blank=True, verbose_name='宽度')
    height = models.IntegerField(null=True, blank=True, verbose_name='高度')
    duration = models.FloatField(null=True, blank=True, verbose_name='时长(秒)')
    fps = models.FloatField(null=True, blank=True, verbose_name='帧率')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='上传时间')
    
    class Meta:
        verbose_name = '上传文件'
        verbose_name_plural = '上传文件'
    
    def __str__(self):
        return self.original_name


class DetectionResult(models.Model):
    """检测结果模型"""
    
    STATUS_CHOICES = [
        ('unprocessed', '待处理'),
        ('confirmed', '已确认'),
        ('false_alarm', '误报'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task_id = models.CharField(max_length=36, verbose_name='检测任务ID')
    frame_number = models.IntegerField(verbose_name='帧号', null=True, blank=True)
    timestamp = models.FloatField(verbose_name='时间戳(秒)', null=True, blank=True)
    
    # 检测结果
    has_shoplifting = models.BooleanField(default=False, verbose_name='是否检测到盗窃')
    confidence_score = models.FloatField(verbose_name='置信度分数')
    
    # 边界框信息 (JSON格式存储多个检测结果)
    bounding_boxes = models.JSONField(default=list, verbose_name='边界框信息')
    
    # 处理后的图片/视频帧
    processed_image = models.ImageField(upload_to='processed/', null=True, blank=True, verbose_name='处理后图片')
    
    # 告警状态和备注（用于告警管理）
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='unprocessed', verbose_name='告警状态')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='检测时间')
    
    class Meta:
        verbose_name = '检测结果'
        verbose_name_plural = '检测结果'
        ordering = ['frame_number']
        indexes = [
            models.Index(fields=['task_id', 'frame_number']),
            models.Index(fields=['task_id', 'has_shoplifting']),
            models.Index(fields=['status']),  # 为告警状态添加索引
        ]
    
    def __str__(self):
        shoplifting_status = "检测到盗窃" if self.has_shoplifting else "未检测到盗窃"
        return f"任务{self.task_id} - 帧{self.frame_number} - {shoplifting_status}"


class OutputFile(models.Model):
    """输出文件模型"""
    
    FILE_TYPE_CHOICES = [
        ('processed_video', '处理后视频'),
        ('processed_image', '处理后图片'),
        ('detection_report', '检测报告'),
        ('statistics_chart', '统计图表'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task_id = models.CharField(max_length=36, verbose_name='检测任务ID')
    file_type = models.CharField(max_length=20, choices=FILE_TYPE_CHOICES, verbose_name='文件类型')
    file = models.FileField(upload_to=output_file_path, verbose_name='输出文件')
    file_size = models.BigIntegerField(verbose_name='文件大小(字节)')
    description = models.TextField(blank=True, verbose_name='文件描述')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        verbose_name = '输出文件'
        verbose_name_plural = '输出文件'
    
    def __str__(self):
        return f"{self.task_id} - {self.get_file_type_display()}"


class TaskLog(models.Model):
    """任务日志模型"""
    
    LOG_LEVEL_CHOICES = [
        ('info', '信息'),
        ('warning', '警告'),
        ('error', '错误'),
        ('debug', '调试'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task_id = models.CharField(max_length=36, verbose_name='检测任务ID')
    level = models.CharField(max_length=10, choices=LOG_LEVEL_CHOICES, default='info', verbose_name='日志级别')
    message = models.TextField(verbose_name='日志消息')
    details = models.JSONField(default=dict, blank=True, verbose_name='详细信息')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        verbose_name = '任务日志'
        verbose_name_plural = '任务日志'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.task_id} - {self.get_level_display()} - {self.message[:50]}"
