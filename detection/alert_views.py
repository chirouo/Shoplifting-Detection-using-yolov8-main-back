from rest_framework.viewsets import ModelViewSet
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status, filters
from rest_framework.permissions import IsAuthenticated
from django.db import models
from django.db.models import Q, Count
from django.utils import timezone
from django.http import FileResponse, Http404
from django.core.files.storage import default_storage
from datetime import timedelta, datetime
import logging
import os

from .models import DetectionResult
from .alert_serializers import (
    AlertListSerializer, AlertDetailSerializer, AlertStatusUpdateSerializer,
    AlertBatchUpdateSerializer, AlertStatisticsSerializer
)
from .relation_manager import TaskRelationManager

logger = logging.getLogger(__name__)


class AlertViewSet(ModelViewSet):
    """告警管理视图集"""
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """获取有告警的检测结果（根据任务的置信度阈值或检测到盗窃），只显示当前用户的数据"""
        from .models import DetectionTask
        
        # 只获取当前用户的任务
        user_tasks = DetectionTask.objects.filter(user_id=self.request.user.id)
        user_task_ids = [str(task.id) for task in user_tasks]
        
        # 使用数据库JOIN操作替代子查询，避免MySQL限制
        # 首先获取用户所有任务的置信度阈值设置
        task_thresholds = {task.id: task.confidence_threshold 
                          for task in user_tasks}
        
        # 获取所有可能的告警结果（只包括用户的任务）
        all_results = DetectionResult.objects.filter(
            task_id__in=user_task_ids
        ).filter(
            models.Q(has_shoplifting=True) |  # 直接检测到盗窃的
            models.Q(confidence_score__gte=0.1)  # 所有有置信度的结果
        )
        
        # 在Python层面进行精确筛选
        qualified_ids = []
        
        for result in all_results:
            should_include = False
            
            # 直接检测到盗窃的一定包含
            if result.has_shoplifting:
                should_include = True
            else:
                # 检查是否满足任务的置信度阈值
                task_threshold = task_thresholds.get(result.task_id)
                if task_threshold is not None:
                    if result.confidence_score >= task_threshold:
                        should_include = True
                else:
                    # 如果任务不存在，使用默认70%阈值
                    if result.confidence_score >= 0.7:
                        should_include = True
            
            if should_include:
                qualified_ids.append(result.id)
        
        # 根据筛选结果重新构建查询集
        queryset = DetectionResult.objects.filter(id__in=qualified_ids).order_by('-created_at')
        
        # 添加调试日志
        logger.info(f"🔍 告警查询 - 基础查询集: {queryset.count()} 条记录")
        
        # 获取请求参数（兼容不同的请求对象类型）
        if hasattr(self.request, 'query_params'):
            query_params = self.request.query_params
        else:
            query_params = getattr(self.request, 'GET', {})
        
        logger.info(f"🔍 告警查询 - 请求参数: {dict(query_params)}")
        
        # 状态筛选
        status_filter = query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
            logger.info(f"🔍 状态筛选 '{status_filter}': {queryset.count()} 条记录")
        
        # 任务ID筛选
        task_id_filter = query_params.get('task_id')
        if task_id_filter:
            queryset = queryset.filter(task_id=task_id_filter)
            logger.info(f"🔍 任务ID筛选 '{task_id_filter}': {queryset.count()} 条记录")
        
        # 任务搜索（保留原有功能）
        task_search = query_params.get('task_search')
        if task_search:
            # 通过任务名称搜索相关的任务ID
            matching_tasks = TaskRelationManager.search_tasks_by_name(task_search)
            task_ids = [task.id for task in matching_tasks]
            if task_ids:
                queryset = queryset.filter(task_id__in=task_ids)
                logger.info(f"🔍 任务搜索 '{task_search}': 找到 {len(task_ids)} 个匹配任务, {queryset.count()} 条记录")
            else:
                queryset = queryset.none()
                logger.info(f"🔍 任务搜索 '{task_search}': 未找到匹配任务")
        
        # 置信度范围筛选
        confidence_min = query_params.get('confidence_min')
        confidence_max = query_params.get('confidence_max')
        if confidence_min:
            queryset = queryset.filter(confidence_score__gte=float(confidence_min) / 100)
            logger.info(f"🔍 最小置信度筛选 {confidence_min}%: {queryset.count()} 条记录")
        if confidence_max:
            queryset = queryset.filter(confidence_score__lte=float(confidence_max) / 100)
            logger.info(f"🔍 最大置信度筛选 {confidence_max}%: {queryset.count()} 条记录")
        
        # 时间范围筛选
        start_date = query_params.get('start_date')
        end_date = query_params.get('end_date')
        if start_date:
            start_datetime = datetime.strptime(start_date, '%Y-%m-%d')
            queryset = queryset.filter(created_at__gte=start_datetime)
            logger.info(f"🔍 开始日期筛选 {start_date}: {queryset.count()} 条记录")
        if end_date:
            end_datetime = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            queryset = queryset.filter(created_at__lt=end_datetime)
            logger.info(f"🔍 结束日期筛选 {end_date}: {queryset.count()} 条记录")
        
        logger.info(f"🔍 最终查询结果: {queryset.count()} 条记录")
        return queryset
    
    def get_serializer_class(self):
        """根据动作选择序列化器"""
        if self.action == 'list':
            return AlertListSerializer
        elif self.action == 'retrieve':
            return AlertDetailSerializer
        elif self.action == 'update_status':
            return AlertStatusUpdateSerializer
        elif self.action == 'batch_update_status':
            return AlertBatchUpdateSerializer
        elif self.action == 'statistics':
            return AlertStatisticsSerializer
        return AlertDetailSerializer
    
    def list(self, request, *args, **kwargs):
        """获取告警列表"""
        try:
            queryset = self.filter_queryset(self.get_queryset())
            page = self.paginate_queryset(queryset)
            
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)
            
            serializer = self.get_serializer(queryset, many=True)
            return Response(serializer.data)
            
        except Exception as e:
            logger.error(f"获取告警列表失败: {e}")
            return Response(
                {'error': '获取告警列表失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def retrieve(self, request, *args, **kwargs):
        """获取告警详情"""
        try:
            instance = self.get_object()
            serializer = self.get_serializer(instance)
            return Response(serializer.data)
            
        except Exception as e:
            logger.error(f"获取告警详情失败: {e}")
            return Response(
                {'error': '获取告警详情失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['post'])
    def update_status(self, request, pk=None):
        """更新告警状态"""
        try:
            alert = self.get_object()
            serializer = AlertStatusUpdateSerializer(data=request.data)
            
            if serializer.is_valid():
                alert.status = serializer.validated_data['status']
                if 'note' in serializer.validated_data:
                    alert.notes = serializer.validated_data['note']
                alert.save()
                
                return Response({
                    'message': '状态更新成功',
                    'status': alert.status
                })
            
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
        except Exception as e:
            logger.error(f"更新告警状态失败: {e}")
            return Response(
                {'error': '更新状态失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['post'])
    def batch_update_status(self, request):
        """批量更新告警状态"""
        try:
            serializer = AlertBatchUpdateSerializer(data=request.data)
            
            if serializer.is_valid():
                ids = serializer.validated_data['ids']
                new_status = serializer.validated_data['status']
                note = serializer.validated_data.get('note', '')
                
                updated_count = DetectionResult.objects.filter(
                    id__in=ids
                ).update(
                    status=new_status,
                    notes=note
                )
                
                return Response({
                    'message': f'成功更新 {updated_count} 个告警状态',
                    'updated_count': updated_count
                })
            
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
        except Exception as e:
            logger.error(f"批量更新告警状态失败: {e}")
            return Response(
                {'error': '批量更新失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['post'])
    def batch_delete(self, request):
        """批量删除告警"""
        try:
            ids = request.data.get('ids', [])
            if not ids:
                return Response(
                    {'error': '请提供要删除的告警ID'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            deleted_count, _ = DetectionResult.objects.filter(
                id__in=ids
            ).delete()
            
            return Response({
                'message': f'成功删除 {deleted_count} 个告警',
                'deleted_count': deleted_count
            })
            
        except Exception as e:
            logger.error(f"批量删除告警失败: {e}")
            return Response(
                {'error': '批量删除失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """获取告警统计信息"""
        try:
            # 基础统计
            queryset = self.get_queryset()
            total = queryset.count()
            unprocessed = queryset.filter(status='unprocessed').count()
            confirmed = queryset.filter(status='confirmed').count()
            false_alarm = queryset.filter(status='false_alarm').count()
            
            # 每日统计（最近7天）
            daily_stats = []
            for i in range(7):
                date = timezone.now().date() - timedelta(days=i)
                day_count = queryset.filter(
                    created_at__date=date
                ).count()
                daily_stats.append({
                    'date': date.isoformat(),
                    'count': day_count
                })
            
            statistics_data = {
                'total': total,
                'unprocessed': unprocessed,
                'confirmed': confirmed,
                'false_alarm': false_alarm,
                'daily_stats': daily_stats
            }
            
            serializer = AlertStatisticsSerializer(statistics_data)
            return Response(serializer.data)
            
        except Exception as e:
            logger.error(f"获取告警统计失败: {e}")
            return Response(
                {'error': '获取统计信息失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['get'])
    def export(self, request):
        """导出告警数据"""
        try:
            import csv
            from django.http import HttpResponse
            
            queryset = self.filter_queryset(self.get_queryset())
            
            response = HttpResponse(content_type='text/csv; charset=utf-8')
            response['Content-Disposition'] = 'attachment; filename="alerts.csv"'
            response.write('\ufeff')  # BOM for Excel
            
            writer = csv.writer(response)
            writer.writerow([
                '告警ID', '关联任务', '告警时间', '置信度', '状态', '备注'
            ])
            
            for alert in queryset:
                writer.writerow([
                    f'AL-{alert.id[:8]}',
                    f'TS-{alert.task_id[:8]}',
                    alert.detection_time.strftime('%Y-%m-%d %H:%M:%S'),
                    f'{alert.confidence_score * 100:.1f}%',
                    alert.status,
                    alert.notes or ''
                ])
            
            return response
            
        except Exception as e:
            logger.error(f"导出告警数据失败: {e}")
            return Response(
                {'error': '导出失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['get'])
    def image(self, request, pk=None):
        """获取告警检测图片"""
        try:
            alert = self.get_object()
            logger.info(f"获取告警图片: ID={alert.id}, 任务ID={alert.task_id}, 帧号={alert.frame_number}")
            
            # 查找相关的检测图片文件
            image_path = None
            
            # 首先尝试从 processed_image 字段获取
            if alert.processed_image:
                try:
                    image_path = alert.processed_image.path
                except ValueError:
                    # 如果文件不存在，继续查找其他路径
                    pass
            
            # 如果 processed_image 不存在，尝试查找相关的输出文件
            if not image_path or not os.path.exists(image_path):
                from .models import OutputFile
                output_files = OutputFile.objects.filter(
                    task_id=alert.task_id,
                    file_type='processed_image'
                ).order_by('-created_at')
                
                if output_files.exists():
                    try:
                        image_path = output_files.first().file.path
                    except ValueError:
                        pass
            
            # 如果还是没有找到，尝试从项目目录查找
            if not image_path or not os.path.exists(image_path):
                # 根据告警信息构建可能的文件路径
                # 实际文件命名格式: {任务ID}_frame_{帧号}_shoplifting_{时间戳}.jpg
                possible_patterns = [
                    f"reports/detection_results/shoplifting_frames/{alert.task_id}_frame_{alert.frame_number:06d}_*.jpg",
                    f"reports/detection_results/shoplifting_frames/*_frame_{alert.frame_number:06d}_*.jpg",
                    f"reports/detection_results/shoplifting_frames/shoplifting_frame_{alert.frame_number:06d}_*.jpg",
                    f"media/processed/{alert.task_id}/shoplifting_frame_{alert.frame_number:06d}_*.jpg",
                    f"output/shoplifting_frames/shoplifting_frame_{alert.frame_number:06d}_*.jpg"
                ]
                
                import glob
                for pattern in possible_patterns:
                    logger.info(f"尝试查找图片模式: {pattern}")
                    matching_files = glob.glob(pattern)
                    if matching_files:
                        image_path = matching_files[0]
                        logger.info(f"找到图片文件: {image_path}")
                        break
                    else:
                        logger.info(f"模式未找到文件: {pattern}")
            
            if not image_path or not os.path.exists(image_path):
                # 如果没有找到具体的图片，返回错误信息
                logger.error(f"未找到告警图片: 告警ID={alert.id}, 任务ID={alert.task_id}, 帧号={alert.frame_number}")
                return Response(
                    {'error': '检测图片不存在'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # 返回图片文件
            try:
                response = FileResponse(
                    open(image_path, 'rb'),
                    content_type='image/jpeg'
                )
                response['Content-Disposition'] = f'inline; filename="alert_{alert.id}_detection.jpg"'
                return response
            except IOError:
                return Response(
                    {'error': '图片文件读取失败'},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
            
        except Exception as e:
            logger.error(f"获取告警图片失败: {e}")
            return Response(
                {'error': '获取图片失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
