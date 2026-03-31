import cv2
import numpy as np
import imutils
import os
import logging
from typing import Dict, List, Tuple, Optional, Callable
from ultralytics import YOLO
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from .models import DetectionTask, DetectionResult, TaskLog
from .relation_manager import TaskRelationManager
import json
from datetime import datetime
from PIL import Image
import io
import sys
import tempfile
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# 导入shoplifting_detection_api
try:
    from shoplifting_detection_api import ShopliftingDetectionAPI
except ImportError:
    ShopliftingDetectionAPI = None

# 导入原始配置参数（与原始代码一致）
try:
    from config.parameters import WIDTH, start_status, shoplifting_status, not_shoplifting_status
    from config.parameters import cls0_rect_color, cls1_rect_color, conf_color, status_color
    from config.parameters import quit_key, frame_name
except ImportError:
    # 如果无法导入配置文件，使用默认值
    WIDTH = 500
    start_status = "Loading..."
    shoplifting_status = "Shoplifting"
    not_shoplifting_status = "Not Shoplifting"
    cls0_rect_color = (0, 255, 255)
    cls1_rect_color = (0, 255, 0)
    conf_color = (255, 255, 0)
    status_color = (0, 0, 255)
    quit_key = 'q'
    frame_name = "Shoplifting Detection"


class ShopliftingDetectionService:
    """盗窃检测服务类 - 直接调用quick_test.py的ShopliftingDetectionAPI"""
    
    def __init__(self, model_path: str = None, confidence_threshold: float = 0.8, frame_interval: int = 10):
        """
        初始化检测服务
        
        Args:
            model_path: YOLO模型文件路径
            confidence_threshold: 置信度阈值
            frame_interval: 检测时间间隔(帧)
        """
        self.model_path = model_path or "configs/shoplifting_wights.pt"
        self.confidence_threshold = confidence_threshold
        self.frame_interval = frame_interval
        self.logger = logging.getLogger(__name__)
        
        # 初始化shoplifting_detection_api
        self.detection_api = None
        self._init_detection_api()
        
        # 保持原有参数兼容性
        self.WIDTH = WIDTH
        self.cls0_rect_color = cls0_rect_color
        self.cls1_rect_color = cls1_rect_color
        self.conf_color = conf_color
        self.status_color = status_color
        self.start_status = start_status
        self.shoplifting_status = shoplifting_status
        self.not_shoplifting_status = not_shoplifting_status
        
    def _init_detection_api(self):
        """初始化ShopliftingDetectionAPI"""
        try:
            if ShopliftingDetectionAPI is None:
                self.logger.error("无法导入ShopliftingDetectionAPI")
                return False
                
            self.detection_api = ShopliftingDetectionAPI(
                model_path=self.model_path,
                confidence_threshold=self.confidence_threshold
            )
            self.logger.info("成功初始化ShopliftingDetectionAPI")
            return True
            
        except Exception as e:
            self.logger.error(f"初始化ShopliftingDetectionAPI失败: {e}")
            return False
    
    def load_model(self) -> bool:
        """加载YOLO模型 - 通过detection_api加载"""
        if self.detection_api is None:
            return self._init_detection_api()
        
        # 检查API是否已经加载模型
        if hasattr(self.detection_api, 'model') and self.detection_api.model is not None:
            self.logger.info("模型已经加载")
            return True
        else:
            self.logger.warning("模型未加载，但API结构正常")
            return False
    
    def _save_shoplifting_frame(self, frame: np.ndarray, task_id: str, 
                               frame_number: int, timestamp: float = None) -> str:
        """
        保存检测到盗窃行为的帧为图片文件
        
        Args:
            frame: 处理后的帧图像
            task_id: 任务ID
            frame_number: 帧号
            timestamp: 时间戳
            
        Returns:
            保存的图片文件路径
        """
        try:
            # 创建文件名
            timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"shoplifting_frame_{frame_number:06d}_{timestamp_str}.jpg"
            
            # 转换OpenCV图像为PIL图像
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(frame_rgb)
            
            # 保存到内存缓冲区
            buffer = io.BytesIO()
            pil_image.save(buffer, format='JPEG', quality=95)
            buffer.seek(0)
            
            # 创建Django文件对象
            django_file = ContentFile(buffer.getvalue(), name=filename)
            
            # 构建文件路径
            file_path = f"processed/{task_id}/{filename}"
            
            # 保存文件
            saved_path = default_storage.save(file_path, django_file)
            
            self.logger.info(f"盗窃帧已保存: {saved_path}")
            return saved_path
            
        except Exception as e:
            self.logger.error(f"保存盗窃帧失败: {e}")
            return None
    
    def detect_image(self, image_path: str, task_id: str = None, 
                    progress_callback: Callable = None) -> Dict:
        """
        检测单张图片 - 直接调用shoplifting_detection_api
        
        Args:
            image_path: 图片路径
            task_id: 任务ID
            progress_callback: 进度回调函数
            
        Returns:
            检测结果字典
        """
        try:
            if self.detection_api is None:
                if not self._init_detection_api():
                    return {"success": False, "error": "检测API初始化失败"}
            
            self.logger.info(f"开始图片检测: {image_path}")
            self.logger.info("使用shoplifting_detection_api进行检测，专注于shoplifting现象")
            
            # 创建临时输出目录
            temp_output_dir = tempfile.mkdtemp(prefix="shoplifting_detection_")
            
            # 调用detection_api进行图片检测
            api_result = self.detection_api.detect_image(image_path, output_dir=temp_output_dir)
            
            if not api_result["success"]:
                return {"success": False, "error": api_result.get("error", "检测失败")}
            
            # 处理检测结果
            detection_info = api_result["detection_info"]
            has_shoplifting = api_result["has_shoplifting"]
            
            # 构建返回数据
            detection_data = {
                "has_shoplifting": has_shoplifting,
                "status": detection_info.get("status", "Unknown"),
                "detections": detection_info.get("detections", []),
                "shoplifting_count": len([d for d in detection_info.get("detections", []) if d.get("class") == 1])
            }
            
            # 如果检测到盗窃行为且有输出文件，保存到告警管理
            if has_shoplifting and "output_file" in api_result and task_id:
                try:
                    # 读取API生成的检测图片
                    processed_image = cv2.imread(api_result["output_file"])
                    if processed_image is not None:
                        # 保存到Django文件系统
                        saved_image_path = self._save_shoplifting_frame(
                            processed_image, task_id, 0, 0
                        )
                        detection_data["saved_image_path"] = saved_image_path
                        self.logger.info(f"图片检测到盗窃行为，已保存到告警管理: {saved_image_path}")
                except Exception as e:
                    self.logger.error(f"保存检测图片失败: {e}")
            
            # 更新进度
            if progress_callback:
                progress_callback(100)
            
            # 保存检测结果到数据库
            if task_id:
                self._save_detection_result(task_id, detection_data, frame_number=0)
                
                # 【新增】为图片检测也更新最终统计，确保前端显示正确
                try:
                    from detection.models import DetectionTask, DetectionResult
                    task = DetectionTask.objects.get(id=task_id)
                    
                    # 统计该任务实际保存的告警数量
                    actual_alert_count = DetectionResult.objects.filter(
                        task_id=task_id, 
                        has_shoplifting=True
                    ).count()
                    
                    # 更新任务的最终统计
                    task.shoplifting_detected_count = actual_alert_count
                    task.total_frames = 1  # 图片只有1帧
                    task.processed_frames = 1
                    task.save()
                    
                    self.logger.info(f"✅ 图片检测统计已更新: 检测到 {actual_alert_count} 次盗窃行为")
                    
                except Exception as e:
                    self.logger.error(f"更新图片检测统计失败: {e}")
            
            # 清理临时文件
            try:
                import shutil
                shutil.rmtree(temp_output_dir)
            except:
                pass
            
            return {
                "success": True,
                "detection_data": detection_data,
                "api_result": api_result
            }
            
        except Exception as e:
            self.logger.error(f"图片检测失败: {e}")
            return {"success": False, "error": str(e)}
    
    def detect_video(self, video_path: str, task_id: str = None, 
                    progress_callback: Callable = None, 
                    output_path: str = None, frame_interval: int = 10) -> Dict:
        """
        检测视频文件 - 直接调用shoplifting_detection_api（每10帧检测一次）
        
        Args:
            video_path: 视频路径
            task_id: 任务ID
            progress_callback: 进度回调函数
            output_path: 输出视频路径
            frame_interval: 检测间隔（默认每10帧检测一次）
            
        Returns:
            检测结果字典
        """
        try:
            if self.detection_api is None:
                if not self._init_detection_api():
                    return {"success": False, "error": "检测API初始化失败"}
            
            self.logger.info(f"开始视频检测: {video_path}")
            self.logger.info(f"使用shoplifting_detection_api进行检测，每{frame_interval}帧检测一次")
            self.logger.info("专注于shoplifting检测，不检测其他物品")
            
            # 创建项目报告输出目录
            project_reports_dir = "reports/detection_results"
            os.makedirs(project_reports_dir, exist_ok=True)
            
            # 创建临时输出目录用于API处理
            temp_output_dir = tempfile.mkdtemp(prefix="shoplifting_video_detection_")
            
            # 调用detection_api进行视频检测
            api_result = self.detection_api.detect_video(
                video_path, 
                output_dir=temp_output_dir,
                frame_interval=frame_interval
            )
            
            if not api_result["success"]:
                return {"success": False, "error": api_result.get("error", "检测失败")}
            
            # 处理检测结果
            report = api_result["report"]
            shoplifting_frames = report["shoplifting_frames"]
            
            # 处理检测到的盗窃帧，上传到告警管理界面
            saved_shoplifting_frames = []
            for frame_info in shoplifting_frames:
                if task_id and "saved_file" in frame_info:
                    try:
                        # 读取API生成的检测帧
                        frame_image = cv2.imread(frame_info["saved_file"])
                        if frame_image is not None:
                            # 保存到Django文件系统和告警管理
                            saved_image_path = self._save_shoplifting_frame(
                                frame_image, 
                                task_id, 
                                frame_info["frame_number"],
                                frame_info["timestamp"]
                            )
                            
                            if saved_image_path:
                                # 保存检测结果到数据库
                                detection_data = {
                                    "has_shoplifting": True,
                                    "status": "Shoplifting",
                                    "detections": frame_info["detection_info"].get("detections", []),
                                    "shoplifting_count": 1,
                                    "saved_image_path": saved_image_path
                                }
                                
                                self._save_detection_result(
                                    task_id, 
                                    detection_data, 
                                    frame_number=frame_info["frame_number"],
                                    timestamp=frame_info["timestamp"]
                                )
                                
                                saved_shoplifting_frames.append({
                                    "frame_number": frame_info["frame_number"],
                                    "timestamp": frame_info["timestamp"],
                                    "saved_path": saved_image_path
                                })
                                
                                self.logger.info(f"第{frame_info['frame_number']}帧检测到盗窃行为，已保存到告警管理")
                    
                    except Exception as e:
                        self.logger.error(f"处理盗窃帧{frame_info['frame_number']}失败: {e}")
            
            # 更新进度
            if progress_callback:
                progress_callback(100)
            
            # 将检测报告复制到项目目录
            project_report_path = None
            if "report_file" in api_result and os.path.exists(api_result["report_file"]):
                try:
                    # 生成项目报告文件名
                    report_filename = os.path.basename(api_result["report_file"])
                    project_report_path = os.path.join(project_reports_dir, report_filename)
                    
                    # 复制报告文件
                    import shutil
                    shutil.copy2(api_result["report_file"], project_report_path)
                    
                    self.logger.info(f"检测报告已保存到项目目录: {project_report_path}")
                    
                    # 更新api_result中的报告路径
                    api_result["project_report_file"] = project_report_path
                    
                except Exception as e:
                    self.logger.error(f"复制检测报告失败: {e}")
            
            # 将检测到的盗窃帧也复制到项目目录
            project_frames_dir = os.path.join(project_reports_dir, "shoplifting_frames")
            os.makedirs(project_frames_dir, exist_ok=True)
            
            for frame_info in shoplifting_frames:
                if "saved_file" in frame_info and os.path.exists(frame_info["saved_file"]):
                    try:
                        frame_filename = os.path.basename(frame_info["saved_file"])
                        project_frame_path = os.path.join(project_frames_dir, frame_filename)
                        shutil.copy2(frame_info["saved_file"], project_frame_path)
                        frame_info["project_saved_file"] = project_frame_path
                    except Exception as e:
                        self.logger.error(f"复制盗窃帧{frame_info.get('frame_number', 'unknown')}失败: {e}")
            
            # 清理临时文件
            try:
                import shutil
                shutil.rmtree(temp_output_dir)
            except:
                pass
            
            # 返回统计结果
            total_frames = report["total_frames"]
            processed_frames = report["processed_frames"]
            detected_frames = processed_frames // frame_interval  # 实际检测的帧数
            shoplifting_count = len(shoplifting_frames)
            
            # 【关键修复】最终更新任务的shoplifting_detected_count统计
            # 确保数据库中的统计与实际检测到的告警数量一致
            if task_id:
                try:
                    from detection.models import DetectionTask, DetectionResult
                    task = DetectionTask.objects.get(id=task_id)
                    
                    # 统计该任务实际保存的告警数量
                    actual_alert_count = DetectionResult.objects.filter(
                        task_id=task_id, 
                        has_shoplifting=True
                    ).count()
                    
                    # 更新任务的最终统计
                    task.shoplifting_detected_count = actual_alert_count
                    task.total_frames = total_frames
                    task.processed_frames = processed_frames
                    task.save()
                    
                    self.logger.info(f"✅ 已更新任务最终统计: 检测到 {actual_alert_count} 次盗窃行为")
                    
                except Exception as e:
                    self.logger.error(f"更新任务最终统计失败: {e}")
            
            self.logger.info(f"视频检测完成!")
            self.logger.info(f"总帧数: {total_frames}")
            self.logger.info(f"检测帧数: {detected_frames}")
            self.logger.info(f"发现盗窃帧数: {shoplifting_count}")
            self.logger.info(f"已保存{len(saved_shoplifting_frames)}个盗窃帧到告警管理界面")
            if project_report_path:
                self.logger.info(f"检测报告已保存在项目目录: {project_report_path}")
            
            return {
                "success": True,
                "total_frames": total_frames,
                "processed_frames": processed_frames,
                "detected_frames": detected_frames,
                "shoplifting_count": shoplifting_count,
                "saved_shoplifting_frames": saved_shoplifting_frames,
                "frame_interval": frame_interval,
                "project_report_path": project_report_path,
                "project_frames_dir": project_frames_dir,
                "api_result": api_result
            }
            
        except Exception as e:
            self.logger.error(f"视频检测失败: {e}")
            return {"success": False, "error": str(e)}
    
    def _process_detection_result(self, frame: np.ndarray) -> Dict:
        """
        完全基于quick_test.py和shoplifting_detection_api.py的检测逻辑
        专注于盗窃检测，不检测其他物品（chair, person, handbag等）
        只处理clas==1（shoplifting）的检测结果，将可疑画面上传到告警管理界面
        
        Args:
            frame: 输入帧
            
        Returns:
            处理后的检测数据
        """
        try:
            if self.model is None:
                return {
                    "has_shoplifting": False,
                    "status": "Error: 模型未加载",
                    "detections": [],
                    "shoplifting_count": 0
                }
            
            # 完全复制shoplifting_detection_api.py的检测逻辑
            # 调整帧大小
            frame = imutils.resize(frame, width=self.WIDTH)
            
            # 进行预测（与原始代码完全一致）
            result = self.model.predict(frame)
            cc_data = np.array(result[0].boxes.data)
            
            has_shoplifting = False
            shoplifting_detections = []
            status = self.start_status
            
            # 完全复制原始shoplifting_detection.py和API的检测逻辑
            if len(cc_data) != 0:
                xywh = np.array(result[0].boxes.xywh).astype("int32")
                xyxy = np.array(result[0].boxes.xyxy).astype("int32")
                
                for (x1, y1, _, _), (_, _, w, h), (_, _, _, _, conf, clas) in zip(xyxy, xywh, cc_data):
                    # 提取person区域（复制原始逻辑）
                    person = frame[y1:y1+h, x1:x1+w]
                    
                    # 只处理盗窃行为检测（clas == 1），完全忽略其他物品检测
                    if clas == 1:  # 检测到盗窃行为
                        has_shoplifting = True
                        status = self.shoplifting_status
                        
                        # 完全复制原始绘制逻辑（与shoplifting_detection.py一致）
                        cv2.rectangle(frame, (x1, y1), (x1+w, y1+h), self.cls1_rect_color, 2)
                        half_w = w / 2
                        half_h = h / 2
                        x = int(half_w + x1)
                        cv2.circle(frame, (x, y1), 6, (0, 0, 255), 8)
                        
                        # 显示置信度（与原始代码一致）
                        text = "{}%".format(np.round(conf*100, 2))
                        cv2.putText(frame, text, (x1+10, y1-10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.conf_color, 2)
                        
                        detection_info = {
                            "class": int(clas),
                            "confidence": float(conf),
                            "bbox": [int(x1), int(y1), int(x1+w), int(y1+h)],
                            "size": [int(w), int(h)]
                        }
                        
                        shoplifting_detections.append(detection_info)
                        
                        self.logger.info(f"检测到盗窃行为 - 置信度: {conf*100:.2f}%, 位置: [{x1}, {y1}, {x1+w}, {y1+h}]")
                    
                    # 完全忽略其他类别检测（不处理clas==0和其他物品）
                    # 专注于shoplifting检测，符合用户要求
                
            # 显示检测状态（复制原始逻辑）
            cv2.putText(frame, status, (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.7, self.status_color, 2)
            
            return {
                "has_shoplifting": has_shoplifting,
                "status": status,
                "detections": shoplifting_detections,
                "shoplifting_count": len(shoplifting_detections)
            }
            
        except Exception as e:
            self.logger.error(f"检测处理失败: {e}")
            return {
                "has_shoplifting": False,
                "status": "Error",
                "detections": [],
                "shoplifting_count": 0,
                "error": str(e)
            }
    
    def _save_detection_result(self, task_id: str, detection_data: Dict, 
                              frame_number: int = None, timestamp: float = None):
        """
        保存检测结果到数据库
        
        Args:
            task_id: 任务ID
            detection_data: 检测数据
            frame_number: 帧号
            timestamp: 时间戳
        """
        try:
            # 验证任务存在
            if not TaskRelationManager.check_task_exists(task_id):
                self.logger.error(f"任务 {task_id} 不存在")
                return
            
            # 只保存检测到盗窃行为的结果，这些会自动出现在告警管理界面供人工复查
            # 不保存未检测到盗窃的结果，符合用户要求的专注于shoplifting检测
            if not detection_data.get("has_shoplifting", False):
                return  # 不保存未检测到盗窃的结果
                
            # 准备检测结果数据（基于原始检测逻辑）
            shoplifting_detections = detection_data.get("shoplifting_detections", [])
            max_confidence = 0
            if shoplifting_detections:
                max_confidence = max([d.get("confidence", 0) for d in shoplifting_detections], default=0)
            elif detection_data.get("detections"):
                max_confidence = max([d.get("confidence", 0) for d in detection_data.get("detections", [])], default=0)
            
            result_data = {
                'frame_number': frame_number,
                'timestamp': timestamp,
                'has_shoplifting': detection_data.get("has_shoplifting", False),
                'confidence_score': max_confidence,
                'bounding_boxes': detection_data.get("detections", [])
            }
            
            # 创建检测结果记录
            detection_result = TaskRelationManager.create_detection_result_with_validation(result_data, task_id)
            
            # 如果有保存的图片路径，更新DetectionResult记录
            saved_image_path = detection_data.get("saved_image_path")
            if saved_image_path and detection_result:
                try:
                    # 从 Django 的 default_storage 路径转换为相对路径
                    from django.conf import settings
                    if saved_image_path.startswith(settings.MEDIA_ROOT):
                        # 如果是绝对路径，转换为相对路径
                        relative_path = os.path.relpath(saved_image_path, settings.MEDIA_ROOT)
                        detection_result.processed_image = relative_path
                    else:
                        # 如果已经是相对路径或Django文件路径，直接使用
                        detection_result.processed_image = saved_image_path
                    
                    detection_result.status = 'unprocessed'  # 设置为待处理状态，用于告警管理
                    detection_result.save()
                    self.logger.info(f"已更新检测结果的图片路径: {saved_image_path}")
                except Exception as e:
                    self.logger.error(f"更新检测结果图片路径失败: {e}")
            
            # 【修复】不在每次保存检测结果时更新统计，改为在检测完成后统一更新
            # 这样避免重复计数和数据不一致问题
            # 统计更新将在detect_video()和detect_image()的最后进行
            
        except Exception as e:
            self.logger.error(f"保存检测结果失败: {e}")
    
    def _log_task_message(self, task_id: str, level: str, message: str, details: Dict = None):
        """
        记录任务日志
        
        Args:
            task_id: 任务ID
            level: 日志级别
            message: 日志消息
            details: 详细信息
        """
        try:
            log_data = {
                'level': level,
                'message': message,
                'details': details or {}
            }
            TaskRelationManager.create_task_log_with_validation(log_data, task_id)
        except Exception as e:
            self.logger.error(f"记录任务日志失败: {e}")


# 创建全局检测服务实例
detection_service = ShopliftingDetectionService()
