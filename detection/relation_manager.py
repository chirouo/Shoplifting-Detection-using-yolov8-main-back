"""
数据关系管理工具类
用于维护没有外键约束的数据表关系
"""

from django.db.models import Q
from .models import DetectionTask, UploadedFile, DetectionResult, OutputFile, TaskLog


class TaskRelationManager:
    """任务关系管理器"""
    
    @staticmethod
    def get_task_uploaded_files(task_id):
        """获取任务的上传文件列表"""
        return UploadedFile.objects.filter(task_id=str(task_id))
    
    @staticmethod
    def get_task_detection_results(task_id):
        """获取任务的检测结果列表"""
        return DetectionResult.objects.filter(task_id=str(task_id)).order_by('frame_number')
    
    @staticmethod
    def get_task_output_files(task_id):
        """获取任务的输出文件列表"""
        return OutputFile.objects.filter(task_id=str(task_id))
    
    @staticmethod
    def get_task_logs(task_id):
        """获取任务的日志列表"""
        return TaskLog.objects.filter(task_id=str(task_id)).order_by('-created_at')
    
    @staticmethod
    def delete_task_related_data(task_id):
        """删除任务及其相关数据"""
        try:
            # 删除相关数据
            UploadedFile.objects.filter(task_id=str(task_id)).delete()
            DetectionResult.objects.filter(task_id=str(task_id)).delete()
            OutputFile.objects.filter(task_id=str(task_id)).delete()
            TaskLog.objects.filter(task_id=str(task_id)).delete()
            
            # 删除任务本身
            DetectionTask.objects.filter(id=task_id).delete()
            
            return True
        except Exception as e:
            print(f"删除任务相关数据失败: {e}")
            return False
    
    @staticmethod
    def get_task_statistics(task_id):
        """获取任务统计信息"""
        try:
            task = DetectionTask.objects.get(id=task_id)
            
            # 获取相关数据统计
            uploaded_files_count = UploadedFile.objects.filter(task_id=str(task_id)).count()
            detection_results_count = DetectionResult.objects.filter(task_id=str(task_id)).count()
            shoplifting_results_count = DetectionResult.objects.filter(
                task_id=str(task_id), 
                has_shoplifting=True
            ).count()
            output_files_count = OutputFile.objects.filter(task_id=str(task_id)).count()
            logs_count = TaskLog.objects.filter(task_id=str(task_id)).count()
            
            return {
                'task': task,
                'uploaded_files_count': uploaded_files_count,
                'detection_results_count': detection_results_count,
                'shoplifting_results_count': shoplifting_results_count,
                'output_files_count': output_files_count,
                'logs_count': logs_count,
                'shoplifting_rate': (shoplifting_results_count / detection_results_count * 100) if detection_results_count > 0 else 0
            }
        except DetectionTask.DoesNotExist:
            return None
    
    @staticmethod
    def check_task_exists(task_id):
        """检查任务是否存在"""
        return DetectionTask.objects.filter(id=task_id).exists()
    
    @staticmethod
    def get_user_tasks(user_id):
        """获取用户的任务列表"""
        if user_id:
            return DetectionTask.objects.filter(user_id=user_id).order_by('-created_at')
        else:
            return DetectionTask.objects.filter(user_id__isnull=True).order_by('-created_at')
    
    @staticmethod
    def create_task_with_validation(task_data):
        """创建任务并进行数据验证"""
        try:
            # 验证用户ID（如果提供）
            user_id = task_data.get('user_id')
            if user_id:
                # 这里可以添加用户存在性验证逻辑
                # 例如：检查User表中是否存在该用户
                pass
            
            # 创建任务
            task = DetectionTask.objects.create(**task_data)
            return task
        except Exception as e:
            print(f"创建任务失败: {e}")
            return None
    
    @staticmethod
    def create_uploaded_file_with_validation(file_data, task_id):
        """创建上传文件记录并验证任务存在"""
        if not TaskRelationManager.check_task_exists(task_id):
            raise ValueError(f"任务 {task_id} 不存在")
        
        file_data['task_id'] = str(task_id)
        return UploadedFile.objects.create(**file_data)
    
    @staticmethod
    def create_detection_result_with_validation(result_data, task_id):
        """创建检测结果记录并验证任务存在"""
        if not TaskRelationManager.check_task_exists(task_id):
            raise ValueError(f"任务 {task_id} 不存在")
        
        result_data['task_id'] = str(task_id)
        return DetectionResult.objects.create(**result_data)
    
    @staticmethod
    def create_output_file_with_validation(file_data, task_id):
        """创建输出文件记录并验证任务存在"""
        if not TaskRelationManager.check_task_exists(task_id):
            raise ValueError(f"任务 {task_id} 不存在")
        
        file_data['task_id'] = str(task_id)
        return OutputFile.objects.create(**file_data)
    
    @staticmethod
    def create_task_log_with_validation(log_data, task_id):
        """创建任务日志记录并验证任务存在"""
        if not TaskRelationManager.check_task_exists(task_id):
            raise ValueError(f"任务 {task_id} 不存在")
        
        log_data['task_id'] = str(task_id)
        return TaskLog.objects.create(**log_data)
    
    @staticmethod
    def get_task_by_id(task_id):
        """根据ID获取任务"""
        try:
            return DetectionTask.objects.get(id=task_id)
        except DetectionTask.DoesNotExist:
            return None
    
    @staticmethod
    def get_task_files(task_id):
        """获取任务文件"""
        return UploadedFile.objects.filter(task_id=str(task_id))
    
    @staticmethod
    def search_tasks_by_name(search_term):
        """
        根据名称搜索任务
        Args:
            search_term (str): 搜索关键词
        Returns:
            QuerySet: 匹配的任务列表
        """
        if not search_term:
            return DetectionTask.objects.none()
        
        return DetectionTask.objects.filter(
            task_name__icontains=search_term
        ).order_by('-created_at')


class DataValidationManager:
    """数据验证管理器"""
    
    @staticmethod
    def validate_task_data(task_data):
        """验证任务数据"""
        errors = []
        
        # 验证必填字段
        required_fields = ['task_name', 'file_type']
        for field in required_fields:
            if not task_data.get(field):
                errors.append(f"字段 {field} 不能为空")
        
        # 验证文件类型
        valid_file_types = ['image', 'video']
        if task_data.get('file_type') not in valid_file_types:
            errors.append(f"文件类型必须是: {', '.join(valid_file_types)}")
        
        # 验证置信度阈值
        confidence_threshold = task_data.get('confidence_threshold', 0.8)
        if not (0.1 <= confidence_threshold <= 1.0):
            errors.append("置信度阈值必须在0.1到1.0之间")
        
        return errors
    
    @staticmethod
    def validate_file_data(file_data):
        """验证文件数据"""
        errors = []
        
        # 验证必填字段
        required_fields = ['original_name', 'file_size']
        for field in required_fields:
            if not file_data.get(field):
                errors.append(f"字段 {field} 不能为空")
        
        # 验证文件大小
        file_size = file_data.get('file_size', 0)
        max_size = 100 * 1024 * 1024  # 100MB
        if file_size > max_size:
            errors.append(f"文件大小不能超过 {max_size / 1024 / 1024}MB")
        
        return errors


class QueryHelper:
    """查询助手类"""
    
    @staticmethod
    def get_task_full_info(task_id):
        """获取任务完整信息"""
        try:
            task = DetectionTask.objects.get(id=task_id)
            
            return {
                'task': task,
                'uploaded_files': TaskRelationManager.get_task_uploaded_files(task_id),
                'detection_results': TaskRelationManager.get_task_detection_results(task_id),
                'output_files': TaskRelationManager.get_task_output_files(task_id),
                'logs': TaskRelationManager.get_task_logs(task_id),
                'statistics': TaskRelationManager.get_task_statistics(task_id)
            }
        except DetectionTask.DoesNotExist:
            return None
    
    @staticmethod
    def search_tasks_by_status(status):
        """根据状态搜索任务"""
        return DetectionTask.objects.filter(status=status).order_by('-created_at')
    
    @staticmethod
    def search_tasks_by_user(user_id):
        """根据用户ID搜索任务"""
        return DetectionTask.objects.filter(user_id=user_id).order_by('-created_at')
    
    @staticmethod
    def search_results_with_shoplifting(task_id=None):
        """搜索检测到盗窃的结果"""
        queryset = DetectionResult.objects.filter(has_shoplifting=True)
        if task_id:
            queryset = queryset.filter(task_id=str(task_id))
        return queryset.order_by('-created_at')
    
    @staticmethod
    def get_recent_logs(limit=100, level=None):
        """获取最近的日志"""
        queryset = TaskLog.objects.all()
        if level:
            queryset = queryset.filter(level=level)
        return queryset.order_by('-created_at')[:limit]
