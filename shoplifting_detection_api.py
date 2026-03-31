#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
盗窃检测API接口
基于原始shoplifting_detection.py实现
支持图片和视频输入，检测盗窃行为并保存可疑帧
"""

import os
import cv2
import numpy as np
import imutils
from ultralytics import YOLO
from datetime import datetime
import json
from typing import Dict, List, Tuple, Optional

# 导入原始配置参数
from config.parameters import WIDTH, start_status, shoplifting_status, not_shoplifting_status
from config.parameters import cls0_rect_color, cls1_rect_color, conf_color, status_color
from config.parameters import quit_key, frame_name


class ShopliftingDetectionAPI:
    """盗窃检测API类"""
    
    def __init__(self, model_path: str = "configs/shoplifting_wights.pt", confidence_threshold: float = 0.8):
        """
        初始化检测API
        
        Args:
            model_path: YOLO模型文件路径
            confidence_threshold: 置信度阈值
        """
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.model = None
        self.load_model()
        
        # 使用原始配置参数
        self.WIDTH = WIDTH
        self.start_status = start_status
        self.shoplifting_status = shoplifting_status
        self.not_shoplifting_status = not_shoplifting_status
        self.cls0_rect_color = cls0_rect_color
        self.cls1_rect_color = cls1_rect_color
        self.conf_color = conf_color
        self.status_color = status_color
        
    def load_model(self) -> bool:
        """加载YOLO模型"""
        try:
            if not os.path.exists(self.model_path):
                raise FileNotFoundError(f"模型文件不存在: {self.model_path}")
            
            # 加载模型（完全复制原始代码逻辑）
            self.model = YOLO(self.model_path)
            print(f"[INFO] 成功加载模型: {self.model_path}")
            return True
            
        except Exception as e:
            print(f"[ERROR] 加载模型失败: {e}")
            return False
    
    def detect_frame(self, frame: np.ndarray) -> Tuple[bool, np.ndarray, Dict]:
        """
        检测单帧图像（完全复制原始检测逻辑）
        
        Args:
            frame: 输入帧
            
        Returns:
            (是否检测到盗窃, 处理后的帧, 检测信息)
        """
        if self.model is None:
            return False, frame, {"error": "模型未加载"}
        
        # 调整帧大小（复制原始逻辑）
        frame = imutils.resize(frame, width=self.WIDTH)
        original_frame = frame.copy()
        
        # 进行预测（复制原始逻辑）
        result = self.model.predict(frame)
        cc_data = np.array(result[0].boxes.data)
        
        has_shoplifting = False
        detections = []
        status = self.start_status
        
        # 完全复制原始检测逻辑
        if len(cc_data) != 0:
            xywh = np.array(result[0].boxes.xywh).astype("int32")
            xyxy = np.array(result[0].boxes.xyxy).astype("int32")
            
            for (x1, y1, _, _), (_, _, w, h), (_, _, _, _, conf, clas) in zip(xyxy, xywh, cc_data):
                # 提取person区域（复制原始逻辑）
                person = frame[y1:y1+h, x1:x1+w]
                
                detection_info = {
                    "class": int(clas),
                    "confidence": float(conf),
                    "bbox": [int(x1), int(y1), int(x1+w), int(y1+h)],
                    "size": [int(w), int(h)]
                }
                
                # 完全复制原始检测判断逻辑，但添加置信度阈值控制
                if clas == 1 and conf >= self.confidence_threshold:  # 检测到盗窃行为且满足置信度阈值
                    has_shoplifting = True
                    
                    # 完全复制原始绘制逻辑
                    cv2.rectangle(frame, (x1, y1), (x1+w, y1+h), self.cls1_rect_color, 2)
                    half_w = w / 2
                    half_h = h / 2
                    x = int(half_w + x1)
                    cv2.circle(frame, (x, y1), 6, (0, 0, 255), 8)
                    
                    text = "{}%".format(np.round(conf*100, 2))
                    cv2.putText(frame, text, (x1+10, y1-10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.conf_color, 2)
                    status = self.shoplifting_status
                    
                    detections.append(detection_info)
                    
                elif clas == 0 and conf > 0.8:  # 正常行为
                    # 完全复制原始绘制逻辑
                    cv2.rectangle(frame, (x1, y1), (x1+w, y1+h), self.cls0_rect_color, 1)
                    text = "{}%".format(np.round(conf*100, 2))
                    cv2.putText(frame, text, (x1+10, y1-10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.conf_color, 2)
                    status = self.not_shoplifting_status
                    
                    detections.append(detection_info)
        
        # 添加状态文字（复制原始逻辑）
        cv2.putText(frame, status, (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.7, self.status_color, 2)
        
        detection_result = {
            "has_shoplifting": has_shoplifting,
            "status": status,
            "detections": detections,
            "detection_count": len(detections)
        }
        
        return has_shoplifting, frame, detection_result
    
    def detect_image(self, image_path: str, output_dir: str = "output") -> Dict:
        """
        检测单张图片
        
        Args:
            image_path: 图片路径
            output_dir: 输出目录
            
        Returns:
            检测结果字典
        """
        try:
            # 读取图片
            frame = cv2.imread(image_path)
            if frame is None:
                return {"success": False, "error": "无法读取图片文件"}
            
            # 创建输出目录
            os.makedirs(output_dir, exist_ok=True)
            
            # 进行检测
            has_shoplifting, processed_frame, detection_info = self.detect_frame(frame)
            
            # 生成输出文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = os.path.splitext(os.path.basename(image_path))[0]
            
            result = {
                "success": True,
                "input_file": image_path,
                "has_shoplifting": has_shoplifting,
                "detection_info": detection_info,
                "timestamp": timestamp
            }
            
            if has_shoplifting:
                # 保存检测到盗窃行为的图片
                output_path = os.path.join(output_dir, f"{base_name}_shoplifting_{timestamp}.jpg")
                cv2.imwrite(output_path, processed_frame)
                result["output_file"] = output_path
                print(f"[INFO] 检测到盗窃行为，已保存: {output_path}")
            
            return result
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def detect_video(self, video_path: str, output_dir: str = "output", 
                    frame_interval: int = 10) -> Dict:
        """
        检测视频文件
        
        Args:
            video_path: 视频路径
            output_dir: 输出目录
            frame_interval: 检测间隔（每N帧检测一次）
            
        Returns:
            检测结果字典
        """
        try:
            # 打开视频文件
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                return {"success": False, "error": "无法打开视频文件"}
            
            # 创建输出目录
            os.makedirs(output_dir, exist_ok=True)
            
            # 获取视频信息
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            
            print(f"[INFO] 开始处理视频: {video_path}")
            print(f"[INFO] 总帧数: {total_frames}, FPS: {fps}")
            print(f"[INFO] 检测间隔: 每{frame_interval}帧检测一次")
            
            frame_number = 0
            shoplifting_frames = []
            saved_files = []
            
            # 生成输出文件名前缀
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = os.path.splitext(os.path.basename(video_path))[0]
            
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # 每N帧检测一次
                if frame_number % frame_interval == 0:
                    has_shoplifting, processed_frame, detection_info = self.detect_frame(frame)
                    
                    if has_shoplifting:
                        # 计算时间戳
                        timestamp_sec = frame_number / fps
                        
                        # 保存检测到盗窃行为的帧
                        output_filename = f"{base_name}_frame_{frame_number:06d}_shoplifting_{timestamp}.jpg"
                        output_path = os.path.join(output_dir, output_filename)
                        cv2.imwrite(output_path, processed_frame)
                        
                        frame_info = {
                            "frame_number": frame_number,
                            "timestamp": timestamp_sec,
                            "detection_info": detection_info,
                            "saved_file": output_path
                        }
                        
                        shoplifting_frames.append(frame_info)
                        saved_files.append(output_path)
                        
                        print(f"[INFO] 第{frame_number}帧检测到盗窃行为，已保存: {output_filename}")
                
                frame_number += 1
                
                # 显示进度
                if frame_number % (frame_interval * 10) == 0:
                    progress = (frame_number / total_frames) * 100
                    print(f"[INFO] 处理进度: {progress:.1f}% ({frame_number}/{total_frames})")
            
            cap.release()
            
            # 保存检测结果报告
            report = {
                "input_video": video_path,
                "total_frames": total_frames,
                "processed_frames": frame_number,
                "frame_interval": frame_interval,
                "shoplifting_frames_count": len(shoplifting_frames),
                "shoplifting_frames": shoplifting_frames,
                "saved_files": saved_files,
                "timestamp": timestamp
            }
            
            # 保存JSON报告
            report_path = os.path.join(output_dir, f"{base_name}_detection_report_{timestamp}.json")
            with open(report_path, 'w', encoding='utf-8') as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            
            result = {
                "success": True,
                "report": report,
                "report_file": report_path
            }
            
            print(f"[INFO] 视频检测完成!")
            print(f"[INFO] 总共检测到 {len(shoplifting_frames)} 帧存在盗窃行为")
            print(f"[INFO] 检测报告已保存: {report_path}")
            
            return result
            
        except Exception as e:
            return {"success": False, "error": str(e)}


def main():
    """主函数 - 示例用法"""
    # 创建检测API实例
    api = ShopliftingDetectionAPI()
    
    # 示例1: 检测图片
    # result = api.detect_image("path/to/image.jpg")
    # print("图片检测结果:", result)
    
    # 示例2: 检测视频
    # result = api.detect_video("path/to/video.mp4", frame_interval=10)
    # print("视频检测结果:", result)
    
    print("盗窃检测API已初始化完成")
    print("使用方法:")
    print("1. 检测图片: api.detect_image('图片路径')")
    print("2. 检测视频: api.detect_video('视频路径', frame_interval=10)")


if __name__ == "__main__":
    main()
