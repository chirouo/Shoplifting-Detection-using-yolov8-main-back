from django.contrib import admin
from .models import DetectionTask, UploadedFile, DetectionResult, OutputFile, TaskLog


@admin.register(DetectionTask)
class DetectionTaskAdmin(admin.ModelAdmin):
    list_display = ['task_name', 'file_type', 'status', 'progress', 'user_name', 'created_at', 'completed_at']
    list_filter = ['status', 'file_type', 'created_at']
    search_fields = ['task_name', 'user_name']
    readonly_fields = ['id', 'created_at', 'updated_at']
    
    fieldsets = (
        ('基本信息', {
            'fields': ('id', 'user_id', 'user_name', 'task_name', 'file_type', 'status', 'progress')
        }),
        ('检测参数', {
            'fields': ('confidence_threshold', 'frame_interval')
        }),
        ('统计信息', {
            'fields': ('total_frames', 'processed_frames', 'shoplifting_detected_count')
        }),
        ('时间信息', {
            'fields': ('created_at', 'updated_at', 'started_at', 'completed_at')
        }),
        ('错误信息', {
            'fields': ('error_message',),
            'classes': ('collapse',)
        }),
    )


@admin.register(UploadedFile)
class UploadedFileAdmin(admin.ModelAdmin):
    list_display = ['original_name', 'task_id', 'file_size', 'created_at']
    list_filter = ['created_at']
    search_fields = ['original_name', 'task_id']
    readonly_fields = ['id', 'created_at']


@admin.register(DetectionResult)
class DetectionResultAdmin(admin.ModelAdmin):
    list_display = ['task_id', 'frame_number', 'has_shoplifting', 'confidence_score', 'created_at']
    list_filter = ['has_shoplifting', 'created_at']
    search_fields = ['task_id']
    readonly_fields = ['id', 'created_at']


@admin.register(OutputFile)
class OutputFileAdmin(admin.ModelAdmin):
    list_display = ['task_id', 'file_type', 'file_size', 'created_at']
    list_filter = ['file_type', 'created_at']
    search_fields = ['task_id']
    readonly_fields = ['id', 'created_at']


@admin.register(TaskLog)
class TaskLogAdmin(admin.ModelAdmin):
    list_display = ['task_id', 'level', 'message', 'created_at']
    list_filter = ['level', 'created_at']
    search_fields = ['task_id', 'message']
    readonly_fields = ['id', 'created_at']
