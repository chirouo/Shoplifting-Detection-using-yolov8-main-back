from celery import shared_task
from django.utils import timezone
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
import os
import cv2
import logging
import uuid
from datetime import datetime

from .models import DetectionTask, UploadedFile, OutputFile, TaskLog
from .services import detection_service
from .relation_manager import TaskRelationManager


logger = logging.getLogger(__name__)


@shared_task(bind=True)
def process_detection_task(self, task_id):
    """
    异步处理检测任务
    
    Args:
        task_id: 任务ID
    """
    try:
        # 获取任务
        task = DetectionTask.objects.get(id=task_id)
        
        # 更新任务状态
        task.status = 'processing'
        task.started_at = timezone.now()
        task.progress = 0
        task.save()
        
        # 记录开始日志
        TaskLog.objects.create(
            task=task,
            level='info',
            message='开始处理检测任务',
            details={'task_id': task_id}
        )
        
        # 获取上传的文件
        uploaded_files = TaskRelationManager.get_task_uploaded_files(task.id)
        
        if not uploaded_files.exists():
            raise Exception("没有找到上传的文件")
        
        total_files = uploaded_files.count()
        processed_files = 0
        
        for uploaded_file in uploaded_files:
            try:
                # 更新进度回调
                def progress_callback(progress):
                    file_progress = (processed_files / total_files) * 100
                    current_file_progress = (progress / 100) * (100 / total_files)
                    total_progress = min(int(file_progress + current_file_progress), 100)
                    
                    task.progress = total_progress
                    task.save()
                
                # 获取文件路径
                file_path = uploaded_file.file.path
                
                # 根据文件类型进行检测
                if task.file_type == 'image':
                    result = _process_image_file(task, uploaded_file, file_path, progress_callback)
                elif task.file_type == 'video':
                    result = _process_video_file(task, uploaded_file, file_path, progress_callback)
                else:
                    raise Exception(f"不支持的文件类型: {task.file_type}")
                
                if not result['success']:
                    raise Exception(result.get('error', '处理文件失败'))
                
                processed_files += 1
                
                # 记录文件处理完成日志
                log_data = {
                    'level': 'info',
                    'message': f'文件处理完成: {uploaded_file.original_name}',
                    'details': result
                }
                TaskRelationManager.create_task_log_with_validation(log_data, task.id)
                
            except Exception as e:
                logger.error(f"处理文件失败 {uploaded_file.original_name}: {e}")
                log_data = {
                    'level': 'error',
                    'message': f'处理文件失败: {uploaded_file.original_name}',
                    'details': {'error': str(e)}
                }
                TaskRelationManager.create_task_log_with_validation(log_data, task.id)
                # 继续处理其他文件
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
        
        return {
            'success': True,
            'task_id': task_id,
            'message': '任务处理完成'
        }
        
    except DetectionTask.DoesNotExist:
        logger.error(f"任务不存在: {task_id}")
        return {'success': False, 'error': '任务不存在'}
        
    except Exception as e:
        logger.error(f"处理任务失败 {task_id}: {e}")
        
        try:
            task = DetectionTask.objects.get(id=task_id)
            task.status = 'failed'
            task.error_message = str(e)
            task.completed_at = timezone.now()
            task.save()
            
            TaskLog.objects.create(
                task=task,
                level='error',
                message='任务处理失败',
                details={'error': str(e)}
            )
        except:
            pass
        
        return {'success': False, 'error': str(e)}


def _process_image_file(task, uploaded_file, file_path, progress_callback):
    """
    处理图片文件
    
    Args:
        task: 检测任务
        uploaded_file: 上传文件对象
        file_path: 文件路径
        progress_callback: 进度回调函数
    """
    try:
        # 使用检测服务处理图片
        result = detection_service.detect_image(
            image_path=file_path,
            task_id=str(task.id),
            progress_callback=progress_callback
        )
        
        if not result['success']:
            return result
        
        # 保存处理后的图片
        processed_frame = result['processed_frame']
        output_filename = f"processed_{uploaded_file.original_name}"
        output_path = _save_processed_image(task, processed_frame, output_filename)
        
        # 创建输出文件记录
        if output_path:
            with open(output_path, 'rb') as f:
                output_file_data = {
                    'file_type': 'processed_image',
                    'file_size': os.path.getsize(output_path),
                    'description': f'处理后的图片: {uploaded_file.original_name}'
                }
                output_file = TaskRelationManager.create_output_file_with_validation(output_file_data, task.id)
                output_file.file.save(
                    os.path.basename(output_path),
                    ContentFile(f.read()),
                    save=True
                )
        
        return {
            'success': True,
            'file_type': 'image',
            'detection_data': result['detection_data'],
            'output_path': output_path
        }
        
    except Exception as e:
        logger.error(f"处理图片文件失败: {e}")
        return {'success': False, 'error': str(e)}


def _process_video_file(task, uploaded_file, file_path, progress_callback):
    """
    处理视频文件
    
    Args:
        task: 检测任务
        uploaded_file: 上传文件对象
        file_path: 文件路径
        progress_callback: 进度回调函数
    """
    try:
        # 创建输出视频路径
        output_filename = f"processed_{uuid.uuid4()}_{uploaded_file.original_name}"
        output_path = os.path.join(default_storage.location, 'outputs', str(task.id), output_filename)
        
        # 确保输出目录存在
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        # 使用检测服务处理视频
        result = detection_service.detect_video(
            video_path=file_path,
            task_id=str(task.id),
            progress_callback=progress_callback,
            output_path=output_path
        )
        
        if not result['success']:
            return result
        
        # 更新任务统计信息
        task.total_frames = result.get('total_frames', 0)
        task.processed_frames = result.get('processed_frames', 0)
        task.save()
        
        # 创建输出文件记录
        if os.path.exists(output_path):
            with open(output_path, 'rb') as f:
                output_file_data = {
                    'file_type': 'processed_video',
                    'file_size': os.path.getsize(output_path),
                    'description': f'处理后的视频: {uploaded_file.original_name}'
                }
                output_file = TaskRelationManager.create_output_file_with_validation(output_file_data, task.id)
                output_file.file.save(
                    output_filename,
                    ContentFile(f.read()),
                    save=True
                )
        
        return {
            'success': True,
            'file_type': 'video',
            'total_frames': result.get('total_frames', 0),
            'processed_frames': result.get('processed_frames', 0),
            'shoplifting_count': result.get('shoplifting_count', 0),
            'output_path': output_path
        }
        
    except Exception as e:
        logger.error(f"处理视频文件失败: {e}")
        return {'success': False, 'error': str(e)}


def _save_processed_image(task, image, filename):
    """
    保存处理后的图片
    
    Args:
        task: 检测任务
        image: OpenCV图片对象
        filename: 文件名
    """
    try:
        # 创建输出目录
        output_dir = os.path.join(default_storage.location, 'outputs', str(task.id))
        os.makedirs(output_dir, exist_ok=True)
        
        # 生成输出路径
        output_path = os.path.join(output_dir, filename)
        
        # 保存图片
        cv2.imwrite(output_path, image)
        
        return output_path
        
    except Exception as e:
        logger.error(f"保存处理后图片失败: {e}")
        return None


@shared_task
def cleanup_old_files():
    """
    清理旧文件的定时任务
    """
    try:
        from datetime import timedelta
        from django.utils import timezone
        
        # 删除30天前的已完成任务文件
        cutoff_date = timezone.now() - timedelta(days=30)
        old_tasks = DetectionTask.objects.filter(
            created_at__lt=cutoff_date,
            status__in=['completed', 'failed', 'cancelled']
        )
        
        deleted_count = 0
        for task in old_tasks:
            try:
                # 删除相关文件
                for uploaded_file in task.uploaded_files.all():
                    if uploaded_file.file:
                        uploaded_file.file.delete()
                
                for output_file in task.output_files.all():
                    if output_file.file:
                        output_file.file.delete()
                
                # 删除任务记录
                task.delete()
                deleted_count += 1
                
            except Exception as e:
                logger.error(f"删除任务 {task.id} 失败: {e}")
        
        logger.info(f"清理完成，删除了 {deleted_count} 个旧任务")
        return {'deleted_count': deleted_count}
        
    except Exception as e:
        logger.error(f"清理旧文件失败: {e}")
        return {'error': str(e)}


@shared_task
def generate_detection_report(task_id):
    """
    生成检测报告
    
    Args:
        task_id: 任务ID
    """
    try:
        task = DetectionTask.objects.get(id=task_id)
        
        # 收集检测结果统计
        results = TaskRelationManager.get_task_detection_results(task.id)
        total_detections = results.count()
        shoplifting_detections = results.filter(has_shoplifting=True).count()
        
        # 生成报告内容
        report_data = {
            'task_info': {
                'id': str(task.id),
                'name': task.task_name,
                'file_type': task.file_type,
                'created_at': task.created_at.isoformat(),
                'completed_at': task.completed_at.isoformat() if task.completed_at else None,
                'duration': task.duration
            },
            'statistics': {
                'total_frames': task.total_frames,
                'processed_frames': task.processed_frames,
                'total_detections': total_detections,
                'shoplifting_detections': shoplifting_detections,
                'shoplifting_rate': (shoplifting_detections / total_detections * 100) if total_detections > 0 else 0
            },
            'detection_timeline': [
                {
                    'frame_number': result.frame_number,
                    'timestamp': result.timestamp,
                    'has_shoplifting': result.has_shoplifting,
                    'confidence_score': result.confidence_score
                }
                for result in results.order_by('frame_number')
            ]
        }
        
        # 保存报告文件
        import json
        report_filename = f"detection_report_{task.id}.json"
        report_content = json.dumps(report_data, indent=2, ensure_ascii=False)
        
        output_file_data = {
            'file_type': 'detection_report',
            'file_size': len(report_content.encode('utf-8')),
            'description': '检测结果报告'
        }
        
        output_file = TaskRelationManager.create_output_file_with_validation(output_file_data, task.id)
        
        output_file.file.save(
            report_filename,
            ContentFile(report_content.encode('utf-8')),
            save=True
        )
        
        return {'success': True, 'report_file_id': str(output_file.id)}
        
    except Exception as e:
        logger.error(f"生成检测报告失败: {e}")
        return {'success': False, 'error': str(e)}
