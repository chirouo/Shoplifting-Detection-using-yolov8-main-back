from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.db.models import Q, Count, Avg
from django.utils import timezone
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
import os
import cv2
import uuid
import logging
from datetime import datetime

from .models import DetectionTask, UploadedFile, DetectionResult, OutputFile, TaskLog
from .serializers import (
    DetectionTaskSerializer, DetectionTaskCreateSerializer, DetectionTaskListSerializer,
    DetectionTaskUpdateSerializer, TaskProgressSerializer, DetectionStatisticsSerializer,
    UploadedFileSerializer, DetectionResultSerializer, OutputFileSerializer,
    TaskLogSerializer, FileUploadSerializer
)
from .tasks import process_detection_task, generate_detection_report
from .utils import DetectionAnalyzer, TaskManager
from .relation_manager import TaskRelationManager, DataValidationManager
from .services import ShopliftingDetectionService


logger = logging.getLogger(__name__)


class DetectionTaskViewSet(viewsets.ModelViewSet):
    """检测任务视图集"""
    
    queryset = DetectionTask.objects.all().order_by('-created_at')
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    
    def get_serializer_class(self):
        if self.action == 'create':
            return DetectionTaskCreateSerializer
        elif self.action == 'list':
            return DetectionTaskListSerializer
        elif self.action in ['update', 'partial_update']:
            return DetectionTaskUpdateSerializer
        return DetectionTaskSerializer
    
    def create(self, request, *args, **kwargs):
        """创建新的检测任务"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        try:
            # 准备任务数据
            task_data = serializer.validated_data.copy()
            files = task_data.pop('files')
            
            # 添加用户信息
            if request.user.is_authenticated:
                task_data['user_id'] = request.user.id
                task_data['user_name'] = request.user.username
            
            # 验证任务数据
            validation_errors = DataValidationManager.validate_task_data(task_data)
            if validation_errors:
                return Response(
                    {'errors': validation_errors},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # 创建任务
            task = TaskRelationManager.create_task_with_validation(task_data)
            if not task:
                return Response(
                    {'error': '创建任务失败'},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
            
            # 保存上传的文件
            uploaded_files = []
            for file in files:
                # 获取文件信息
                file_info = self._get_file_info(file)
                
                file_data = {
                    'file': file,
                    'original_name': file.name,
                    'file_size': file.size,
                    **file_info
                }
                
                # 验证文件数据
                file_validation_errors = DataValidationManager.validate_file_data({
                    'original_name': file.name,
                    'file_size': file.size
                })
                if file_validation_errors:
                    # 删除已创建的任务
                    task.delete()
                    return Response(
                        {'errors': file_validation_errors},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                uploaded_file = TaskRelationManager.create_uploaded_file_with_validation(
                    file_data, task.id
                )
                uploaded_files.append(uploaded_file)
            
            # 启动检测处理（同步方式，便于测试）
            try:
                # 创建检测服务实例
                detection_service = ShopliftingDetectionService(
                    confidence_threshold=task.confidence_threshold,
                    frame_interval=task.frame_interval
                )
                
                logger.info(f"开始处理任务 {task.id} 的检测")
                
                # 在后台启动处理（可以选择同步或异步）
                # 这里使用同步方式便于调试
                self._process_uploaded_files_sync(task, uploaded_files, detection_service)
                
                logger.info(f"任务 {task.id} 检测处理已启动")
                
            except Exception as e:
                logger.warning(f"启动检测处理失败: {e}")
                # 不影响任务创建，只是记录警告
            
            # 记录日志
            log_data = {
                'level': 'info',
                'message': '任务创建成功，开始处理',
                'details': {'uploaded_files_count': len(uploaded_files)}
            }
            TaskRelationManager.create_task_log_with_validation(log_data, task.id)
            
            # 返回完整的任务信息
            response_serializer = DetectionTaskSerializer(task)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            logger.error(f"创建任务失败: {e}")
            return Response(
                {'error': f'创建任务失败: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def list(self, request, *args, **kwargs):
        """获取任务列表，支持搜索和筛选，只显示当前用户的任务"""
        # 使用搜索方法获取过滤后的查询集
        queryset = DetectionAnalyzer.search_tasks(request.query_params)
        
        # 过滤出当前用户的任务
        queryset = queryset.filter(user_id=request.user.id)
        
        # 应用分页
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        # 如果没有分页，返回所有结果
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    def _get_file_info(self, file):
        """获取文件信息（宽度、高度、时长等）"""
        info = {}
        
        try:
            # 检查文件类型
            file_extension = file.name.lower().split('.')[-1] if '.' in file.name else ''
            logger.info(f"正在处理文件: {file.name}, 类型: {file_extension}")
            
            # 对于图片文件，使用PIL
            if file_extension in ['jpg', 'jpeg', 'png', 'bmp', 'gif']:
                try:
                    from PIL import Image
                    file.seek(0)
                    with Image.open(file) as img:
                        info['width'] = img.width
                        info['height'] = img.height
                        logger.info(f"图片信息获取成功: {info['width']}x{info['height']}")
                    file.seek(0)
                    return info
                except Exception as e:
                    logger.warning(f"使用PIL获取图片信息失败: {e}")
            
            # 对于视频文件，直接返回默认值，避免 OpenCV 问题
            if file_extension in ['mp4', 'avi', 'mov', 'mkv', 'wmv', 'flv', 'webm', 'm4v', '3gp']:
                logger.info(f"检测到视频文件，使用默认参数")
                info.update({
                    'width': 1920,
                    'height': 1080,
                    'duration': 60.0,  # 默认1分钟
                    'fps': 30.0
                })
                return info
            
            # 对于其他类型文件，返回默认图片尺寸
            logger.info(f"未知文件类型，使用默认参数")
            info.update({
                'width': 1920,
                'height': 1080
            })
            
        except Exception as e:
            logger.error(f"获取文件信息失败: {e}")
            # 返回默认值以避免系统崩溃
            info.update({
                'width': 1920,
                'height': 1080
            })
        
        return info
    
    def _process_uploaded_files_sync(self, task, uploaded_files, detection_service):
        """
        同步处理上传的文件
        
        Args:
            task: 检测任务对象
            uploaded_files: 上传文件列表
            detection_service: 检测服务实例
        """
        try:
            # 更新任务状态
            task.status = 'processing'
            task.started_at = timezone.now()
            task.progress = 0
            task.save()
            
            total_files = len(uploaded_files)
            processed_files = 0
            
            for uploaded_file in uploaded_files:
                try:
                    file_path = uploaded_file.file.path
                    
                    # 进度回调函数
                    def progress_callback(progress):
                        file_progress = (processed_files / total_files) * 100
                        current_file_progress = (progress / 100) * (100 / total_files)
                        total_progress = min(int(file_progress + current_file_progress), 100)
                        task.progress = total_progress
                        task.save()
                    
                    # 根据文件类型进行检测
                    if task.file_type == 'image':
                        result = detection_service.detect_image(
                            image_path=file_path,
                            task_id=str(task.id),
                            progress_callback=progress_callback
                        )
                    elif task.file_type == 'video':
                        # 为视频创建输出文件路径
                        import uuid
                        output_filename = f"processed_{uuid.uuid4()}_{uploaded_file.original_name}"
                        output_path = os.path.join(default_storage.location, 'outputs', str(task.id), output_filename)
                        os.makedirs(os.path.dirname(output_path), exist_ok=True)
                        
                        result = detection_service.detect_video(
                            video_path=file_path,
                            task_id=str(task.id),
                            progress_callback=progress_callback,
                            output_path=output_path,
                            frame_interval=task.frame_interval  # 使用任务的frame_interval参数
                        )
                        
                        # 创建输出文件记录
                        if result.get('success') and os.path.exists(output_path):
                            output_file_data = {
                                'file_type': 'processed_video',
                                'file_size': os.path.getsize(output_path),
                                'description': f'处理后的视频: {uploaded_file.original_name}'
                            }
                            output_file = TaskRelationManager.create_output_file_with_validation(
                                output_file_data, task.id
                            )
                            # 保存文件关联
                            with open(output_path, 'rb') as f:
                                output_file.file.save(
                                    output_filename,
                                    ContentFile(f.read()),
                                    save=True
                                )
                    else:
                        raise Exception(f"不支持的文件类型: {task.file_type}")
                    
                    if result.get('success'):
                        processed_files += 1
                        # 记录成功日志
                        log_data = {
                            'level': 'info',
                            'message': f'文件处理完成: {uploaded_file.original_name}',
                            'details': result
                        }
                        TaskRelationManager.create_task_log_with_validation(log_data, task.id)
                    else:
                        logger.error(f"文件处理失败: {result.get('error', '未知错误')}")
                        
                except Exception as e:
                    logger.error(f"处理文件失败 {uploaded_file.original_name}: {e}")
                    log_data = {
                        'level': 'error',
                        'message': f'处理文件失败: {uploaded_file.original_name}',
                        'details': {'error': str(e)}
                    }
                    TaskRelationManager.create_task_log_with_validation(log_data, task.id)
                    continue
            
            # 更新任务完成状态
            task.status = 'completed'
            task.progress = 100
            task.completed_at = timezone.now()
            task.save()
            
            # 记录完成日志
            log_data = {
                'level': 'info',
                'message': '检测任务完成',
                'details': {
                    'total_files': total_files,
                    'processed_files': processed_files,
                    'shoplifting_detected_count': task.shoplifting_detected_count
                }
            }
            TaskRelationManager.create_task_log_with_validation(log_data, task.id)
            
        except Exception as e:
            logger.error(f"同步处理任务失败: {e}")
            task.status = 'failed'
            task.error_message = str(e)
            task.completed_at = timezone.now()
            task.save()
            
            # 记录错误日志
            log_data = {
                'level': 'error',
                'message': '同步检测任务失败',
                'details': {'error': str(e)}
            }
            TaskRelationManager.create_task_log_with_validation(log_data, task.id)
    
    @action(detail=True, methods=['get'])
    def progress(self, request, pk=None):
        """获取任务进度"""
        task = self.get_object()
        serializer = TaskProgressSerializer({
            'task_id': task.id,
            'status': task.status,
            'progress': task.progress,
            'total_frames': task.total_frames,
            'processed_frames': task.processed_frames,
            'shoplifting_detected_count': task.shoplifting_detected_count,
            'error_message': task.error_message,
            'started_at': task.started_at,
            'updated_at': task.updated_at,
        })
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """取消任务"""
        task = self.get_object()
        
        if task.status in ['pending', 'processing']:
            task.status = 'cancelled'
            task.save()
            
            TaskLog.objects.create(
                task=task,
                level='info',
                message='任务已被用户取消'
            )
            
            return Response({'message': '任务已取消'})
        else:
            return Response(
                {'error': '只能取消等待中或处理中的任务'},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def restart(self, request, pk=None):
        """重启失败的任务"""
        task = self.get_object()
        
        if task.status == 'failed':
            task.status = 'pending'
            task.progress = 0
            task.processed_frames = 0
            task.shoplifting_detected_count = 0
            task.error_message = None
            task.started_at = None
            task.completed_at = None
            task.save()
            
            # 清除之前的检测结果
            TaskRelationManager.get_task_detection_results(task.id).delete()
            
            # 重新启动任务
            process_detection_task.delay(str(task.id))
            
            TaskLog.objects.create(
                task=task,
                level='info',
                message='任务重新启动'
            )
            
            return Response({'message': '任务已重新启动'})
        else:
            return Response(
                {'error': '只能重启失败的任务'},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """获取检测统计信息"""
        tasks = DetectionTask.objects.all()
        
        stats = {
            'total_tasks': tasks.count(),
            'pending_tasks': tasks.filter(status='pending').count(),
            'processing_tasks': tasks.filter(status='processing').count(),
            'completed_tasks': tasks.filter(status='completed').count(),
            'failed_tasks': tasks.filter(status='failed').count(),
            'total_shoplifting_detected': tasks.aggregate(
                total=Count('shoplifting_detected_count')
            )['total'] or 0,
            'average_processing_time': 0
        }
        
        # 计算平均处理时间
        completed_tasks = tasks.filter(
            status='completed', 
            started_at__isnull=False, 
            completed_at__isnull=False
        )
        
        if completed_tasks.exists():
            durations = [
                (task.completed_at - task.started_at).total_seconds()
                for task in completed_tasks
            ]
            stats['average_processing_time'] = sum(durations) / len(durations)
        
        serializer = DetectionStatisticsSerializer(stats)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def run_detection_sync(self, request, pk=None):
        """同步运行检测（不依赖Celery）"""
        task = self.get_object()
        
        try:
            # 导入检测服务和处理函数
            from .services import detection_service
            from .tasks import _process_image_file, _process_video_file
            
            # 更新任务状态
            task.status = 'processing'
            task.started_at = timezone.now()
            task.progress = 0
            task.save()
            
            # 记录开始日志
            log_data = {
                'level': 'info',
                'message': '开始同步处理检测任务',
                'details': {'task_id': str(task.id)}
            }
            TaskRelationManager.create_task_log_with_validation(log_data, task.id)
            
            # 获取上传的文件
            uploaded_files = TaskRelationManager.get_task_uploaded_files(task.id)
            
            if not uploaded_files.exists():
                return Response({'error': '没有找到上传的文件'}, 
                              status=status.HTTP_400_BAD_REQUEST)
            
            total_files = uploaded_files.count()
            processed_files = 0
            results = []
            
            for uploaded_file in uploaded_files:
                try:
                    file_path = uploaded_file.file.path
                    
                    def progress_callback(progress):
                        file_progress = (processed_files / total_files) * 100
                        current_file_progress = (progress / 100) * (100 / total_files)
                        total_progress = min(int(file_progress + current_file_progress), 100)
                        task.progress = total_progress
                        task.save()
                    
                    # 根据文件类型进行检测
                    if task.file_type == 'image':
                        result = _process_image_file(task, uploaded_file, file_path, progress_callback)
                    elif task.file_type == 'video':
                        result = _process_video_file(task, uploaded_file, file_path, progress_callback)
                    else:
                        raise Exception(f"不支持的文件类型: {task.file_type}")
                    
                    if result['success']:
                        results.append(result)
                        processed_files += 1
                        
                        # 记录成功日志
                        log_data = {
                            'level': 'info',
                            'message': f'文件处理完成: {uploaded_file.original_name}',
                            'details': result
                        }
                        TaskRelationManager.create_task_log_with_validation(log_data, task.id)
                    else:
                        raise Exception(result.get('error', '处理文件失败'))
                        
                except Exception as e:
                    logger.error(f"处理文件失败 {uploaded_file.original_name}: {e}")
                    log_data = {
                        'level': 'error',
                        'message': f'处理文件失败: {uploaded_file.original_name}',
                        'details': {'error': str(e)}
                    }
                    TaskRelationManager.create_task_log_with_validation(log_data, task.id)
                    continue
            
            # 更新任务完成状态
            task.status = 'completed'
            task.progress = 100
            task.completed_at = timezone.now()
            task.save()
            
            # 记录完成日志
            log_data = {
                'level': 'info',
                'message': '同步检测任务完成',
                'details': {
                    'total_files': total_files,
                    'processed_files': processed_files,
                    'shoplifting_detected_count': task.shoplifting_detected_count
                }
            }
            TaskRelationManager.create_task_log_with_validation(log_data, task.id)
            
            return Response({
                'message': '检测完成', 
                'task_id': str(task.id),
                'results': results,
                'shoplifting_detected_count': task.shoplifting_detected_count
            })
            
        except Exception as e:
            logger.error(f"同步检测失败: {e}")
            task.status = 'failed'
            task.error_message = str(e)
            task.completed_at = timezone.now()
            task.save()
            
            # 记录错误日志
            log_data = {
                'level': 'error',
                'message': '同步检测任务失败',
                'details': {'error': str(e)}
            }
            TaskRelationManager.create_task_log_with_validation(log_data, task.id)
            
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'])
    def download_result(self, request, pk=None):
        """下载检测结果文件"""
        task = self.get_object()
        file_type = request.query_params.get('type', 'processed_video')
        
        try:
            output_file = task.output_files.get(file_type=file_type)
            if not output_file.file:
                raise Http404("文件不存在")
            
            response = FileResponse(
                output_file.file.open('rb'),
                as_attachment=True,
                filename=os.path.basename(output_file.file.name)
            )
            return response
            
        except OutputFile.DoesNotExist:
            raise Http404("请求的文件类型不存在")
        except Exception as e:
            logger.error(f"下载文件失败: {e}")
            return Response(
                {'error': '下载文件失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class UploadedFileViewSet(viewsets.ReadOnlyModelViewSet):
    """上传文件视图集"""
    
    queryset = UploadedFile.objects.all()
    serializer_class = UploadedFileSerializer
    permission_classes = [AllowAny]
    
    @action(detail=True, methods=['get'])
    def download(self, request, pk=None):
        """下载原始文件"""
        uploaded_file = self.get_object()
        
        try:
            if not uploaded_file.file:
                raise Http404("文件不存在")
            
            response = FileResponse(
                uploaded_file.file.open('rb'),
                as_attachment=True,
                filename=uploaded_file.original_name
            )
            return response
            
        except Exception as e:
            logger.error(f"下载文件失败: {e}")
            return Response(
                {'error': '下载文件失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DetectionResultViewSet(viewsets.ReadOnlyModelViewSet):
    """检测结果视图集"""
    
    queryset = DetectionResult.objects.all()
    serializer_class = DetectionResultSerializer
    permission_classes = [AllowAny]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        task_id = self.request.query_params.get('task_id')
        has_shoplifting = self.request.query_params.get('has_shoplifting')
        
        if task_id:
            queryset = queryset.filter(task_id=task_id)
        
        if has_shoplifting is not None:
            has_shoplifting_bool = has_shoplifting.lower() in ['true', '1', 'yes']
            queryset = queryset.filter(has_shoplifting=has_shoplifting_bool)
        
        return queryset.order_by('frame_number')


class TaskLogViewSet(viewsets.ReadOnlyModelViewSet):
    """任务日志视图集"""
    
    queryset = TaskLog.objects.all()
    serializer_class = TaskLogSerializer
    permission_classes = [AllowAny]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        task_id = self.request.query_params.get('task_id')
        level = self.request.query_params.get('level')
        
        if task_id:
            queryset = queryset.filter(task_id=task_id)
        
        if level:
            queryset = queryset.filter(level=level)
        
        return queryset.order_by('-created_at')
    
    @action(detail=False, methods=['get']) 
    def recent_logs(self, request):
        """获取最近的日志"""
        limit = int(request.query_params.get('limit', 100))
        logs = self.get_queryset()[:limit]
        serializer = self.get_serializer(logs, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def error_logs(self, request):
        """获取错误日志"""
        error_logs = self.get_queryset().filter(level='error')
        serializer = self.get_serializer(error_logs, many=True)
        return Response(serializer.data)


class OutputFileViewSet(viewsets.ReadOnlyModelViewSet):
    """输出文件视图集"""
    
    queryset = OutputFile.objects.all()
    serializer_class = OutputFileSerializer
    permission_classes = [AllowAny]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        task_id = self.request.query_params.get('task_id')
        file_type = self.request.query_params.get('file_type')
        
        if task_id:
            queryset = queryset.filter(task_id=task_id)
        
        if file_type:
            queryset = queryset.filter(file_type=file_type)
        
        return queryset.order_by('-created_at')
    
    @action(detail=True, methods=['get'])
    def download(self, request, pk=None):
        """下载输出文件"""
        output_file = self.get_object()
        
        try:
            if not output_file.file:
                raise Http404("文件不存在")
            
            response = FileResponse(
                output_file.file.open('rb'),
                as_attachment=True,
                filename=os.path.basename(output_file.file.name)
            )
            return response
            
        except Exception as e:
            logger.error(f"下载输出文件失败: {e}")
            return Response(
                {'error': '下载文件失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['get']) 
    def recent_logs(self, request):
        """获取最近的日志"""
        limit = int(request.query_params.get('limit', 100))
        logs = self.get_queryset()[:limit]
        serializer = self.get_serializer(logs, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def error_logs(self, request):
        """获取错误日志"""
        error_logs = self.get_queryset().filter(level='error')
        serializer = self.get_serializer(error_logs, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get']) 
    def recent_logs(self, request):
        """获取最近的日志"""
        limit = int(request.query_params.get('limit', 100))
        logs = self.get_queryset()[:limit]
        serializer = self.get_serializer(logs, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def error_logs(self, request):
        """获取错误日志"""
        error_logs = self.get_queryset().filter(level='error')
        serializer = self.get_serializer(error_logs, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def summary(self, request, pk=None):
        """获取任务详细摘要"""
        task = self.get_object()
        summary = DetectionAnalyzer.get_task_summary(str(task.id))
        
        if summary:
            return Response(summary)
        else:
            return Response(
                {'error': '获取任务摘要失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['post'])
    def generate_report(self, request, pk=None):
        """生成检测报告"""
        task = self.get_object()
        
        if task.status != 'completed':
            return Response(
                {'error': '只能为已完成的任务生成报告'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 启动报告生成任务
        generate_detection_report.delay(str(task.id))
        
        return Response({'message': '报告生成已开始，请稍后查看输出文件'})
    
    @action(detail=True, methods=['get'])
    def export_results(self, request, pk=None):
        """导出检测结果"""
        task = self.get_object()
        export_format = request.query_params.get('format', 'json')
        
        exported_data = DetectionAnalyzer.export_detection_results(
            str(task.id), export_format
        )
        
        if exported_data is None:
            return Response(
                {'error': '导出失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        filename = f"detection_results_{task.id}.{export_format}"
        
        if export_format == 'json':
            response = Response(
                exported_data,
                content_type='application/json',
                headers={'Content-Disposition': f'attachment; filename="{filename}"'}
            )
        else:  # csv
            response = Response(
                exported_data,
                content_type='text/csv',
                headers={'Content-Disposition': f'attachment; filename="{filename}"'}
            )
        
        return response
    
    @action(detail=False, methods=['post'])
    def batch_delete(self, request):
        """批量删除任务"""
        task_ids = request.data.get('task_ids', [])
        delete_files = request.data.get('delete_files', True)
        
        if not task_ids:
            return Response(
                {'error': '请提供要删除的任务ID'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        result = TaskManager.batch_delete_tasks(task_ids, delete_files)
        
        if result['success']:
            return Response(result)
        else:
            return Response(
                result,
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['post'])
    def batch_cancel(self, request):
        """批量取消任务"""
        task_ids = request.data.get('task_ids', [])
        
        if not task_ids:
            return Response(
                {'error': '请提供要取消的任务ID'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        result = TaskManager.batch_cancel_tasks(task_ids)
        
        if result['success']:
            return Response(result)
        else:
            return Response(
                result,
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['get'])
    def system_statistics(self, request):
        """获取系统统计信息"""
        days = int(request.query_params.get('days', 30))
        stats = DetectionAnalyzer.get_system_statistics(days)
        
        if stats:
            return Response(stats)
        else:
            return Response(
                {'error': '获取统计信息失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def get_queryset(self):
        """自定义查询集，支持搜索和过滤"""
        print(f"🔍 get_queryset 被调用，action: {self.action}")
        print(f"🔍 query_params: {dict(self.request.query_params)}")
        
        if self.action == 'list':
            result = DetectionAnalyzer.search_tasks(self.request.query_params)
            print(f"🔍 search_tasks 返回结果: {result.count()} 条")
            return result
        return super().get_queryset()
