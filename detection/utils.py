from django.db.models import Q, Count, Avg, Max, Min
from django.utils import timezone
from datetime import datetime, timedelta
import json
import logging

from .models import DetectionTask, DetectionResult, TaskLog


logger = logging.getLogger(__name__)


class DetectionAnalyzer:
    """检测结果分析器"""
    
    @staticmethod
    def get_task_summary(task_id):
        """
        获取任务摘要信息
        
        Args:
            task_id: 任务ID
            
        Returns:
            任务摘要字典
        """
        try:
            task = DetectionTask.objects.get(id=task_id)
            results = task.results.all()
            
            # 基础统计
            total_results = results.count()
            shoplifting_results = results.filter(has_shoplifting=True).count()
            
            # 置信度统计
            confidence_stats = results.aggregate(
                max_confidence=Max('confidence_score'),
                min_confidence=Min('confidence_score'),
                avg_confidence=Avg('confidence_score')
            )
            
            # 时间分布分析（对于视频）
            timeline_data = []
            if task.file_type == 'video' and total_results > 0:
                timeline_data = DetectionAnalyzer._analyze_detection_timeline(results)
            
            return {
                'task_id': str(task.id),
                'task_name': task.task_name,
                'file_type': task.file_type,
                'status': task.status,
                'total_frames': task.total_frames,
                'processed_frames': task.processed_frames,
                'total_detections': total_results,
                'shoplifting_detections': shoplifting_results,
                'shoplifting_rate': (shoplifting_results / total_results * 100) if total_results > 0 else 0,
                'confidence_stats': confidence_stats,
                'timeline_data': timeline_data,
                'processing_time': task.duration,
                'created_at': task.created_at,
                'completed_at': task.completed_at
            }
            
        except DetectionTask.DoesNotExist:
            return None
        except Exception as e:
            logger.error(f"获取任务摘要失败: {e}")
            return None
    
    @staticmethod
    def _analyze_detection_timeline(results):
        """
        分析检测时间线
        
        Args:
            results: 检测结果查询集
            
        Returns:
            时间线数据列表
        """
        timeline_data = []
        
        # 按时间戳排序
        ordered_results = results.order_by('timestamp')
        
        # 统计每秒的检测情况
        current_second = 0
        second_detections = 0
        second_shoplifting = 0
        
        for result in ordered_results:
            if result.timestamp:
                second = int(result.timestamp)
                
                if second != current_second:
                    # 保存上一秒的数据
                    if current_second > 0 or second_detections > 0:
                        timeline_data.append({
                            'second': current_second,
                            'detections': second_detections,
                            'shoplifting_count': second_shoplifting,
                            'has_shoplifting': second_shoplifting > 0
                        })
                    
                    # 重置计数器
                    current_second = second
                    second_detections = 0
                    second_shoplifting = 0
                
                second_detections += 1
                if result.has_shoplifting:
                    second_shoplifting += 1
        
        # 添加最后一秒的数据
        if second_detections > 0:
            timeline_data.append({
                'second': current_second,
                'detections': second_detections,
                'shoplifting_count': second_shoplifting,
                'has_shoplifting': second_shoplifting > 0
            })
        
        return timeline_data
    
    @staticmethod
    def get_system_statistics(days=30):
        """
        获取系统统计信息
        
        Args:
            days: 统计天数
            
        Returns:
            系统统计字典
        """
        try:
            # 时间范围
            end_date = timezone.now()
            start_date = end_date - timedelta(days=days)
            
            # 任务统计
            tasks = DetectionTask.objects.filter(created_at__gte=start_date)
            
            task_stats = {
                'total_tasks': tasks.count(),
                'completed_tasks': tasks.filter(status='completed').count(),
                'failed_tasks': tasks.filter(status='failed').count(),
                'processing_tasks': tasks.filter(status='processing').count(),
                'pending_tasks': tasks.filter(status='pending').count(),
            }
            
            # 文件类型分布
            file_type_stats = tasks.values('file_type').annotate(count=Count('id'))
            
            # 检测结果统计
            total_shoplifting = DetectionResult.objects.filter(
                task__in=tasks,
                has_shoplifting=True
            ).count()
            
            total_detections = DetectionResult.objects.filter(task__in=tasks).count()
            
            # 性能统计
            completed_tasks = tasks.filter(
                status='completed',
                started_at__isnull=False,
                completed_at__isnull=False
            )
            
            performance_stats = completed_tasks.aggregate(
                avg_processing_time=Avg('completed_at') - Avg('started_at')
            )
            
            # 每日任务数量趋势
            daily_tasks = []
            for i in range(days):
                day = start_date + timedelta(days=i)
                day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
                day_end = day_start + timedelta(days=1)
                
                daily_count = tasks.filter(
                    created_at__gte=day_start,
                    created_at__lt=day_end
                ).count()
                
                daily_tasks.append({
                    'date': day.strftime('%Y-%m-%d'),
                    'task_count': daily_count
                })
            
            return {
                'period_days': days,
                'task_statistics': task_stats,
                'file_type_distribution': list(file_type_stats),
                'detection_statistics': {
                    'total_detections': total_detections,
                    'shoplifting_detections': total_shoplifting,
                    'shoplifting_rate': (total_shoplifting / total_detections * 100) if total_detections > 0 else 0
                },
                'performance_statistics': performance_stats,
                'daily_trends': daily_tasks
            }
            
        except Exception as e:
            logger.error(f"获取系统统计失败: {e}")
            return None
    
    @staticmethod
    def search_tasks(query_params):
        """
        搜索和过滤任务
        
        Args:
            query_params: 查询参数字典
            
        Returns:
            过滤后的任务查询集
        """
        queryset = DetectionTask.objects.all()
        
        # 状态过滤
        status = query_params.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        # 文件类型过滤
        file_type = query_params.get('file_type')
        if file_type:
            queryset = queryset.filter(file_type=file_type)
        
        # 时间范围过滤
        start_date = query_params.get('start_date')
        end_date = query_params.get('end_date')
        
        if start_date:
            try:
                start_datetime = datetime.fromisoformat(start_date)
                queryset = queryset.filter(created_at__gte=start_datetime)
            except ValueError:
                pass
        
        if end_date:
            try:
                end_datetime = datetime.fromisoformat(end_date)
                queryset = queryset.filter(created_at__lte=end_datetime)
            except ValueError:
                pass
        
        # 用户过滤
        user_id = query_params.get('user_id')
        if user_id:
            queryset = queryset.filter(user_id=user_id)
        
        # 搜索关键词
        search = query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(task_name__icontains=search) |
                Q(user_name__icontains=search)
            )
        
        # 是否检测到盗窃行为
        has_shoplifting = query_params.get('has_shoplifting')
        if has_shoplifting is not None:
            has_shoplifting_bool = has_shoplifting.lower() in ['true', '1', 'yes']
            if has_shoplifting_bool:
                queryset = queryset.filter(shoplifting_detected_count__gt=0)
            else:
                queryset = queryset.filter(shoplifting_detected_count=0)
        
        return queryset.order_by('-created_at')
    
    @staticmethod
    def export_detection_results(task_id, format='json'):
        """
        导出检测结果
        
        Args:
            task_id: 任务ID
            format: 导出格式 ('json', 'csv')
            
        Returns:
            导出的数据
        """
        try:
            task = DetectionTask.objects.get(id=task_id)
            results = task.results.all().order_by('frame_number')
            
            if format == 'json':
                return DetectionAnalyzer._export_json(task, results)
            elif format == 'csv':
                return DetectionAnalyzer._export_csv(task, results)
            else:
                raise ValueError(f"不支持的导出格式: {format}")
                
        except DetectionTask.DoesNotExist:
            return None
        except Exception as e:
            logger.error(f"导出检测结果失败: {e}")
            return None
    
    @staticmethod
    def _export_json(task, results):
        """导出JSON格式"""
        data = {
            'task_info': {
                'id': str(task.id),
                'name': task.task_name,
                'file_type': task.file_type,
                'status': task.status,
                'created_at': task.created_at.isoformat(),
                'completed_at': task.completed_at.isoformat() if task.completed_at else None
            },
            'detection_results': []
        }
        
        for result in results:
            data['detection_results'].append({
                'frame_number': result.frame_number,
                'timestamp': result.timestamp,
                'has_shoplifting': result.has_shoplifting,
                'confidence_score': result.confidence_score,
                'bounding_boxes': result.bounding_boxes,
                'detected_at': result.created_at.isoformat()
            })
        
        return json.dumps(data, indent=2, ensure_ascii=False)
    
    @staticmethod
    def _export_csv(task, results):
        """导出CSV格式"""
        import csv
        import io
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # 写入表头
        writer.writerow([
            'Frame Number', 'Timestamp', 'Has Shoplifting', 
            'Confidence Score', 'Detection Count', 'Detected At'
        ])
        
        # 写入数据
        for result in results:
            writer.writerow([
                result.frame_number,
                result.timestamp,
                result.has_shoplifting,
                result.confidence_score,
                len(result.bounding_boxes),
                result.created_at.isoformat()
            ])
        
        return output.getvalue()


class TaskManager:
    """任务管理器"""
    
    @staticmethod
    def batch_delete_tasks(task_ids, delete_files=True):
        """
        批量删除任务
        
        Args:
            task_ids: 任务ID列表
            delete_files: 是否删除相关文件
            
        Returns:
            删除结果
        """
        try:
            deleted_count = 0
            errors = []
            
            for task_id in task_ids:
                try:
                    task = DetectionTask.objects.get(id=task_id)
                    
                    # 删除文件
                    if delete_files:
                        for uploaded_file in task.uploaded_files.all():
                            if uploaded_file.file:
                                uploaded_file.file.delete()
                        
                        for output_file in task.output_files.all():
                            if output_file.file:
                                output_file.file.delete()
                    
                    # 删除任务
                    task.delete()
                    deleted_count += 1
                    
                except DetectionTask.DoesNotExist:
                    errors.append(f"任务 {task_id} 不存在")
                except Exception as e:
                    errors.append(f"删除任务 {task_id} 失败: {str(e)}")
            
            return {
                'success': True,
                'deleted_count': deleted_count,
                'errors': errors
            }
            
        except Exception as e:
            logger.error(f"批量删除任务失败: {e}")
            return {'success': False, 'error': str(e)}
    
    @staticmethod
    def batch_cancel_tasks(task_ids):
        """
        批量取消任务
        
        Args:
            task_ids: 任务ID列表
            
        Returns:
            取消结果
        """
        try:
            cancelled_count = 0
            errors = []
            
            for task_id in task_ids:
                try:
                    task = DetectionTask.objects.get(id=task_id)
                    
                    if task.status in ['pending', 'processing']:
                        task.status = 'cancelled'
                        task.save()
                        
                        TaskLog.objects.create(
                            task=task,
                            level='info',
                            message='任务被批量取消'
                        )
                        
                        cancelled_count += 1
                    else:
                        errors.append(f"任务 {task_id} 状态为 {task.status}，无法取消")
                    
                except DetectionTask.DoesNotExist:
                    errors.append(f"任务 {task_id} 不存在")
                except Exception as e:
                    errors.append(f"取消任务 {task_id} 失败: {str(e)}")
            
            return {
                'success': True,
                'cancelled_count': cancelled_count,
                'errors': errors
            }
            
        except Exception as e:
            logger.error(f"批量取消任务失败: {e}")
            return {'success': False, 'error': str(e)}
