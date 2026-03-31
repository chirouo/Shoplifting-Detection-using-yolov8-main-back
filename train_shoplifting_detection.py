#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
YOLOv8 盗窃行为检测模型训练脚本
包含数据准备、模型训练、评估和部署的完整流程

作者: AI Assistant
日期: 2024
"""

import os
import sys
import json
import shutil
import random
import logging
import argparse
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import yaml

import cv2
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
import matplotlib.pyplot as plt
import seaborn as sns

from ultralytics import YOLO
from ultralytics.utils import LOGGER
from ultralytics.utils.ops import Profile
from ultralytics.utils.torch_utils import select_device
from ultralytics.utils.metrics import ConfusionMatrix, DetMetrics
from ultralytics.utils.plotting import plot_results, plot_results_files

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('training.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 设置matplotlib中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False


class ShopliftingDatasetPreparator:
    """盗窃行为数据集准备器"""
    
    def __init__(self, data_root: str, output_dir: str):
        """
        初始化数据集准备器
        
        Args:
            data_root: 原始数据根目录
            output_dir: 输出目录
        """
        self.data_root = Path(data_root)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建YOLO格式的目录结构
        self.yolo_dirs = {
            'train': self.output_dir / 'train',
            'val': self.output_dir / 'val',
            'test': self.output_dir / 'test'
        }
        
        for dir_path in self.yolo_dirs.values():
            (dir_path / 'images').mkdir(parents=True, exist_ok=True)
            (dir_path / 'labels').mkdir(parents=True, exist_ok=True)
        
        # 类别定义
        self.classes = ['normal', 'shoplifting']  # 0: 正常行为, 1: 盗窃行为
        self.class_mapping = {cls: idx for idx, cls in enumerate(self.classes)}
        
        logger.info(f"数据集准备器初始化完成，类别: {self.classes}")
    
    def create_yaml_config(self):
        """创建YOLO训练配置文件"""
        config = {
            'path': str(self.output_dir),
            'train': 'train/images',
            'val': 'val/images',
            'test': 'test/images',
            'nc': len(self.classes),
            'names': self.classes
        }
        
        config_path = self.output_dir / 'dataset.yaml'
        with open(config_path, 'w', encoding='utf-8') as f:
            yaml.dump(config, f, default_flow_style=False, allow_unicode=True)
        
        logger.info(f"YOLO配置文件已创建: {config_path}")
        return config_path
    
    def convert_annotations(self, annotation_file: str, image_dir: str, output_split: str):
        """
        转换标注文件为YOLO格式
        
        Args:
            annotation_file: 标注文件路径
            image_dir: 图像目录
            output_split: 输出分割 (train/val/test)
        """
        # 这里需要根据您的标注格式进行调整
        # 假设标注文件是CSV格式，包含: image_path, x1, y1, x2, y2, class_name
        
        df = pd.read_csv(annotation_file)
        
        for _, row in df.iterrows():
            image_path = Path(image_dir) / row['image_path']
            if not image_path.exists():
                logger.warning(f"图像文件不存在: {image_path}")
                continue
            
            # 读取图像获取尺寸
            img = cv2.imread(str(image_path))
            if img is None:
                logger.warning(f"无法读取图像: {image_path}")
                continue
            
            img_height, img_width = img.shape[:2]
            
            # 转换边界框坐标 (x1,y1,x2,y2) -> (x_center, y_center, width, height)
            x1, y1, x2, y2 = row['x1'], row['y1'], row['x2'], row['y2']
            class_name = row['class_name']
            
            if class_name not in self.class_mapping:
                logger.warning(f"未知类别: {class_name}")
                continue
            
            class_id = self.class_mapping[class_name]
            
            # 转换为YOLO格式 (归一化坐标)
            x_center = (x1 + x2) / 2 / img_width
            y_center = (y1 + y2) / 2 / img_height
            width = (x2 - x1) / img_width
            height = (y2 - y1) / img_height
            
            # 确保坐标在[0,1]范围内
            x_center = max(0, min(1, x_center))
            y_center = max(0, min(1, y_center))
            width = max(0, min(1, width))
            height = max(0, min(1, height))
            
            # 保存图像
            output_image_path = self.yolo_dirs[output_split] / 'images' / image_path.name
            shutil.copy2(image_path, output_image_path)
            
            # 保存标签
            label_path = self.yolo_dirs[output_split] / 'labels' / f"{image_path.stem}.txt"
            with open(label_path, 'w') as f:
                f.write(f"{class_id} {x_center:.6f} {y_center:.6f} {width:.6f} {height:.6f}\n")
    
    def split_dataset(self, train_ratio: float = 0.7, val_ratio: float = 0.2, test_ratio: float = 0.1):
        """
        分割数据集
        
        Args:
            train_ratio: 训练集比例
            val_ratio: 验证集比例
            test_ratio: 测试集比例
        """
        assert abs(train_ratio + val_ratio + test_ratio - 1.0) < 1e-6, "比例总和必须为1"
        
        # 获取所有图像文件
        all_images = list(self.data_root.rglob("*.jpg")) + list(self.data_root.rglob("*.png"))
        random.shuffle(all_images)
        
        total_count = len(all_images)
        train_count = int(total_count * train_ratio)
        val_count = int(total_count * val_ratio)
        
        # 分割数据集
        train_images = all_images[:train_count]
        val_images = all_images[train_count:train_count + val_count]
        test_images = all_images[train_count + val_count:]
        
        logger.info(f"数据集分割完成: 训练集 {len(train_images)}, 验证集 {len(val_images)}, 测试集 {len(test_images)}")
        
        # 复制文件到对应目录
        for split_name, images in [('train', train_images), ('val', val_images), ('test', test_images)]:
            for img_path in images:
                # 复制图像
                dst_img = self.yolo_dirs[split_name] / 'images' / img_path.name
                shutil.copy2(img_path, dst_img)
                
                # 复制对应的标签文件
                label_path = img_path.parent / 'labels' / f"{img_path.stem}.txt"
                if label_path.exists():
                    dst_label = self.yolo_dirs[split_name] / 'labels' / f"{img_path.stem}.txt"
                    shutil.copy2(label_path, dst_label)


class ShopliftingModelTrainer:
    """盗窃行为检测模型训练器"""
    
    def __init__(self, config: Dict):
        """
        初始化训练器
        
        Args:
            config: 训练配置
        """
        self.config = config
        self.device = select_device(config.get('device', ''))
        self.model = None
        self.results = None
        
        # 创建输出目录
        self.output_dir = Path(config['output_dir'])
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"训练器初始化完成，设备: {self.device}")
    
    def load_model(self, model_type: str = 'yolov8n.pt'):
        """
        加载预训练模型
        
        Args:
            model_type: 模型类型 (yolov8n.pt, yolov8s.pt, yolov8m.pt, yolov8l.pt, yolov8x.pt)
        """
        try:
            self.model = YOLO(model_type)
            logger.info(f"成功加载模型: {model_type}")
            return True
        except Exception as e:
            logger.error(f"加载模型失败: {e}")
            return False
    
    def train(self, data_yaml: str):
        """
        训练模型
        
        Args:
            data_yaml: 数据集配置文件路径
        """
        if self.model is None:
            logger.error("模型未加载")
            return False
        
        try:
            # 开始训练
            logger.info("开始训练模型...")
            
            self.results = self.model.train(
                data=data_yaml,
                epochs=self.config['epochs'],
                imgsz=self.config['img_size'],
                batch=self.config['batch_size'],
                device=self.device,
                workers=self.config['workers'],
                patience=self.config['patience'],
                save=True,
                save_period=self.config['save_period'],
                project=str(self.output_dir),
                name=self.config['experiment_name'],
                exist_ok=True,
                pretrained=True,
                optimizer=self.config['optimizer'],
                verbose=True,
                seed=self.config['seed'],
                deterministic=True,
                single_cls=False,
                rect=False,
                cos_lr=self.config['cos_lr'],
                close_mosaic=self.config['close_mosaic'],
                resume=False,
                amp=True,
                fraction=1.0,
                cache=False,
                overlap_mask=True,
                mask_ratio=4,
                dropout=0.0,
                val=True,
                plots=True
            )
            
            logger.info("训练完成!")
            return True
            
        except Exception as e:
            logger.error(f"训练失败: {e}")
            return False
    
    def evaluate(self, data_yaml: str):
        """
        评估模型
        
        Args:
            data_yaml: 数据集配置文件路径
        """
        if self.model is None:
            logger.error("模型未加载")
            return None
        
        try:
            logger.info("开始评估模型...")
            
            # 在验证集上评估
            metrics = self.model.val(data=data_yaml)
            
            # 保存评估结果
            eval_results = {
                'mAP50': float(metrics.box.map50),
                'mAP50-95': float(metrics.box.map),
                'precision': float(metrics.box.mp),
                'recall': float(metrics.box.mr),
                'f1': float(metrics.box.map50 * 2 / (metrics.box.map50 + 1))
            }
            
            # 保存到文件
            results_file = self.output_dir / 'evaluation_results.json'
            with open(results_file, 'w', encoding='utf-8') as f:
                json.dump(eval_results, f, indent=2, ensure_ascii=False)
            
            logger.info(f"评估完成，结果已保存到: {results_file}")
            logger.info(f"mAP50: {eval_results['mAP50']:.4f}")
            logger.info(f"mAP50-95: {eval_results['mAP50-95']:.4f}")
            
            return eval_results
            
        except Exception as e:
            logger.error(f"评估失败: {e}")
            return None
    
    def export_model(self, format: str = 'onnx'):
        """
        导出模型
        
        Args:
            format: 导出格式 (onnx, torchscript, coreml, etc.)
        """
        if self.model is None:
            logger.error("模型未加载")
            return False
        
        try:
            logger.info(f"导出模型为 {format} 格式...")
            
            # 获取最佳模型路径
            best_model_path = self.output_dir / self.config['experiment_name'] / 'weights' / 'best.pt'
            if not best_model_path.exists():
                logger.error(f"最佳模型文件不存在: {best_model_path}")
                return False
            
            # 加载最佳模型
            best_model = YOLO(str(best_model_path))
            
            # 导出模型
            export_path = best_model.export(format=format, imgsz=self.config['img_size'])
            
            logger.info(f"模型导出完成: {export_path}")
            return str(export_path)
            
        except Exception as e:
            logger.error(f"模型导出失败: {e}")
            return False


class ShopliftingModelAnalyzer:
    """模型分析器"""
    
    def __init__(self, model_path: str, output_dir: str):
        """
        初始化分析器
        
        Args:
            model_path: 模型路径
            output_dir: 输出目录
        """
        self.model_path = Path(model_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.model = None
        
        if self.model_path.exists():
            self.model = YOLO(str(self.model_path))
            logger.info(f"成功加载模型: {model_path}")
        else:
            logger.error(f"模型文件不存在: {model_path}")
    
    def analyze_predictions(self, test_images_dir: str, save_results: bool = True):
        """
        分析模型预测结果
        
        Args:
            test_images_dir: 测试图像目录
            save_results: 是否保存结果
        """
        if self.model is None:
            logger.error("模型未加载")
            return
        
        test_images = list(Path(test_images_dir).glob("*.jpg")) + list(Path(test_images_dir).glob("*.png"))
        
        results = []
        for img_path in test_images:
            # 进行预测
            predictions = self.model.predict(str(img_path), conf=0.5, save=False)
            
            for pred in predictions:
                boxes = pred.boxes
                if boxes is not None:
                    for box in boxes:
                        result = {
                            'image': img_path.name,
                            'class_id': int(box.cls[0]),
                            'class_name': self.model.names[int(box.cls[0])],
                            'confidence': float(box.conf[0]),
                            'bbox': box.xyxy[0].tolist()
                        }
                        results.append(result)
        
        # 保存结果
        if save_results:
            results_file = self.output_dir / 'prediction_analysis.json'
            with open(results_file, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
            
            logger.info(f"预测分析结果已保存: {results_file}")
        
        return results
    
    def plot_confusion_matrix(self, data_yaml: str):
        """
        绘制混淆矩阵
        
        Args:
            data_yaml: 数据集配置文件路径
        """
        if self.model is None:
            logger.error("模型未加载")
            return
        
        try:
            # 获取混淆矩阵
            metrics = self.model.val(data=data_yaml)
            confusion_matrix = metrics.confusion_matrix.matrix
            
            # 绘制混淆矩阵
            plt.figure(figsize=(10, 8))
            sns.heatmap(
                confusion_matrix, 
                annot=True, 
                fmt='d', 
                cmap='Blues',
                xticklabels=['normal', 'shoplifting'],
                yticklabels=['normal', 'shoplifting']
            )
            plt.title('混淆矩阵')
            plt.xlabel('预测类别')
            plt.ylabel('真实类别')
            
            # 保存图片
            cm_path = self.output_dir / 'confusion_matrix.png'
            plt.savefig(cm_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            logger.info(f"混淆矩阵已保存: {cm_path}")
            
        except Exception as e:
            logger.error(f"绘制混淆矩阵失败: {e}")
    
    def generate_training_report(self, training_results_dir: str):
        """
        生成训练报告
        
        Args:
            training_results_dir: 训练结果目录
        """
        results_dir = Path(training_results_dir)
        
        # 读取训练结果
        results_file = results_dir / 'results.csv'
        if not results_file.exists():
            logger.error(f"训练结果文件不存在: {results_file}")
            return
        
        # 绘制训练曲线
        plot_results_files(str(results_file), dir=str(self.output_dir), segment=True)
        
        logger.info(f"训练报告已生成: {self.output_dir}")


def create_sample_data():
    """创建示例数据（用于演示）"""
    logger.info("创建示例数据...")
    
    # 创建示例目录结构
    sample_data_dir = Path("sample_data")
    sample_data_dir.mkdir(exist_ok=True)
    
    # 创建示例图像和标注
    for i in range(100):
        # 创建随机图像
        img = np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
        img_path = sample_data_dir / f"sample_{i:03d}.jpg"
        cv2.imwrite(str(img_path), img)
        
        # 创建示例标注文件
        label_path = sample_data_dir / f"sample_{i:03d}.txt"
        with open(label_path, 'w') as f:
            # 随机生成标注（仅用于演示）
            class_id = random.randint(0, 1)
            x_center = random.uniform(0.2, 0.8)
            y_center = random.uniform(0.2, 0.8)
            width = random.uniform(0.1, 0.3)
            height = random.uniform(0.1, 0.3)
            f.write(f"{class_id} {x_center:.6f} {y_center:.6f} {width:.6f} {height:.6f}\n")
    
    logger.info(f"示例数据已创建: {sample_data_dir}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='YOLOv8 盗窃行为检测模型训练')
    parser.add_argument('--mode', choices=['prepare', 'train', 'evaluate', 'analyze', 'all'], 
                       default='all', help='运行模式')
    parser.add_argument('--data-root', type=str, default='data', help='原始数据根目录')
    parser.add_argument('--output-dir', type=str, default='output', help='输出目录')
    parser.add_argument('--model-type', type=str, default='yolov8n.pt', help='模型类型')
    parser.add_argument('--epochs', type=int, default=100, help='训练轮数')
    parser.add_argument('--batch-size', type=int, default=16, help='批次大小')
    parser.add_argument('--img-size', type=int, default=640, help='图像尺寸')
    parser.add_argument('--device', type=str, default='', help='设备 (cpu, 0, 1, ...)')
    
    args = parser.parse_args()
    
    # 训练配置
    config = {
        'epochs': args.epochs,
        'batch_size': args.batch_size,
        'img_size': args.img_size,
        'device': args.device,
        'workers': 8,
        'patience': 50,
        'save_period': 10,
        'output_dir': args.output_dir,
        'experiment_name': 'shoplifting_detection',
        'optimizer': 'auto',
        'seed': 42,
        'cos_lr': True,
        'close_mosaic': 10
    }
    
    # 创建输出目录
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    if args.mode in ['prepare', 'all']:
        # 数据准备
        logger.info("=== 数据准备阶段 ===")
        preparator = ShopliftingDatasetPreparator(args.data_root, str(output_dir / 'dataset'))
        
        # 如果数据不存在，创建示例数据
        if not Path(args.data_root).exists():
            logger.warning(f"数据目录不存在: {args.data_root}，创建示例数据...")
            create_sample_data()
            args.data_root = "sample_data"
        
        # 分割数据集
        preparator.split_dataset()
        
        # 创建YOLO配置文件
        data_yaml = preparator.create_yaml_config()
        logger.info(f"数据集准备完成: {data_yaml}")
    
    if args.mode in ['train', 'all']:
        # 模型训练
        logger.info("=== 模型训练阶段 ===")
        trainer = ShopliftingModelTrainer(config)
        
        if trainer.load_model(args.model_type):
            data_yaml = str(output_dir / 'dataset' / 'dataset.yaml')
            if trainer.train(data_yaml):
                logger.info("训练完成!")
    
    if args.mode in ['evaluate', 'all']:
        # 模型评估
        logger.info("=== 模型评估阶段 ===")
        trainer = ShopliftingModelTrainer(config)
        
        if trainer.load_model(args.model_type):
            data_yaml = str(output_dir / 'dataset' / 'dataset.yaml')
            results = trainer.evaluate(data_yaml)
            if results:
                logger.info("评估完成!")
    
    if args.mode in ['analyze', 'all']:
        # 模型分析
        logger.info("=== 模型分析阶段 ===")
        best_model_path = output_dir / config['experiment_name'] / 'weights' / 'best.pt'
        
        if best_model_path.exists():
            analyzer = ShopliftingModelAnalyzer(str(best_model_path), str(output_dir / 'analysis'))
            
            # 分析预测结果
            test_images_dir = str(output_dir / 'dataset' / 'test' / 'images')
            if Path(test_images_dir).exists():
                analyzer.analyze_predictions(test_images_dir)
            
            # 绘制混淆矩阵
            data_yaml = str(output_dir / 'dataset' / 'dataset.yaml')
            analyzer.plot_confusion_matrix(data_yaml)
            
            # 生成训练报告
            training_results_dir = str(output_dir / config['experiment_name'])
            analyzer.generate_training_report(training_results_dir)
            
            logger.info("分析完成!")
        else:
            logger.warning(f"最佳模型文件不存在: {best_model_path}")
    
    logger.info("所有任务完成!")


if __name__ == "__main__":
    main()
