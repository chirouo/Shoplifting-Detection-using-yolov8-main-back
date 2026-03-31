#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
YOLOv8 盗窃行为检测快速训练脚本
简化版本，用于快速开始训练

作者: AI Assistant
日期: 2024
"""

import os
import sys
import json
import shutil
import random
import logging
from pathlib import Path
from typing import Dict, List, Tuple, Optional

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('quick_training.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def create_sample_dataset():
    """创建示例数据集（用于演示）"""
    logger.info("创建示例数据集...")
    
    # 创建数据集目录结构
    dataset_dir = Path("sample_dataset")
    dataset_dir.mkdir(exist_ok=True)
    
    # 创建YOLO格式的目录结构
    for split in ['train', 'val', 'test']:
        (dataset_dir / split / 'images').mkdir(parents=True, exist_ok=True)
        (dataset_dir / split / 'labels').mkdir(parents=True, exist_ok=True)
    
    # 创建示例图像和标注
    total_samples = 200
    for i in range(total_samples):
        # 创建随机图像（模拟监控画面）
        import numpy as np
        import cv2
        
        # 创建640x640的图像
        img = np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
        
        # 添加一些随机形状模拟人物
        for _ in range(random.randint(1, 3)):
            x = random.randint(50, 590)
            y = random.randint(50, 590)
            w = random.randint(30, 100)
            h = random.randint(60, 150)
            color = (random.randint(0, 255), random.randint(0, 255), random.randint(0, 255))
            cv2.rectangle(img, (x, y), (x + w, y + h), color, -1)
        
        # 决定是正常行为还是盗窃行为
        is_shoplifting = random.random() < 0.3  # 30%的概率是盗窃行为
        class_id = 1 if is_shoplifting else 0
        
        # 保存图像
        img_path = dataset_dir / 'train' / 'images' / f"sample_{i:04d}.jpg"
        cv2.imwrite(str(img_path), img)
        
        # 创建标注文件
        label_path = dataset_dir / 'train' / 'labels' / f"sample_{i:04d}.txt"
        with open(label_path, 'w') as f:
            # 为每个人物创建边界框
            for _ in range(random.randint(1, 2)):
                x_center = random.uniform(0.2, 0.8)
                y_center = random.uniform(0.2, 0.8)
                width = random.uniform(0.1, 0.3)
                height = random.uniform(0.2, 0.4)
                f.write(f"{class_id} {x_center:.6f} {y_center:.6f} {width:.6f} {height:.6f}\n")
    
    # 分割数据集
    train_files = list((dataset_dir / 'train' / 'images').glob("*.jpg"))
    random.shuffle(train_files)
    
    # 70% 训练, 20% 验证, 10% 测试
    train_count = int(len(train_files) * 0.7)
    val_count = int(len(train_files) * 0.2)
    
    # 移动文件到验证集
    for img_path in train_files[train_count:train_count + val_count]:
        # 移动图像
        val_img_path = dataset_dir / 'val' / 'images' / img_path.name
        shutil.move(str(img_path), str(val_img_path))
        
        # 移动标签
        label_path = dataset_dir / 'train' / 'labels' / f"{img_path.stem}.txt"
        if label_path.exists():
            val_label_path = dataset_dir / 'val' / 'labels' / f"{img_path.stem}.txt"
            shutil.move(str(label_path), str(val_label_path))
    
    # 移动文件到测试集
    for img_path in train_files[train_count + val_count:]:
        # 移动图像
        test_img_path = dataset_dir / 'test' / 'images' / img_path.name
        shutil.move(str(img_path), str(test_img_path))
        
        # 移动标签
        label_path = dataset_dir / 'train' / 'labels' / f"{img_path.stem}.txt"
        if label_path.exists():
            test_label_path = dataset_dir / 'test' / 'labels' / f"{img_path.stem}.txt"
            shutil.move(str(label_path), str(test_label_path))
    
    # 创建dataset.yaml
    yaml_content = """path: sample_dataset
train: train/images
val: val/images
test: test/images
nc: 2
names: ['normal', 'shoplifting']
"""
    
    with open(dataset_dir / 'dataset.yaml', 'w', encoding='utf-8') as f:
        f.write(yaml_content)
    
    logger.info(f"示例数据集已创建: {dataset_dir}")
    return str(dataset_dir / 'dataset.yaml')


def train_model(data_yaml: str, epochs: int = 50, batch_size: int = 16, img_size: int = 640):
    """训练YOLOv8模型"""
    try:
        from ultralytics import YOLO
        
        logger.info("开始训练YOLOv8模型...")
        logger.info(f"数据集配置: {data_yaml}")
        logger.info(f"训练参数: epochs={epochs}, batch_size={batch_size}, img_size={img_size}")
        
        # 加载预训练模型
        model = YOLO('yolov8n.pt')  # 使用最小的模型进行快速训练
        
        # 开始训练
        results = model.train(
            data=data_yaml,
            epochs=epochs,
            imgsz=img_size,
            batch=batch_size,
            device='auto',  # 自动选择设备
            workers=4,
            patience=20,
            save=True,
            save_period=10,
            project='shoplifting_detection',
            name='quick_train',
            exist_ok=True,
            pretrained=True,
            optimizer='auto',
            verbose=True,
            seed=42,
            deterministic=True,
            single_cls=False,
            rect=False,
            cos_lr=True,
            close_mosaic=10,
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
        
        # 获取最佳模型路径
        best_model_path = Path('shoplifting_detection/quick_train/weights/best.pt')
        if best_model_path.exists():
            logger.info(f"最佳模型已保存: {best_model_path}")
            return str(best_model_path)
        else:
            logger.error("未找到训练好的模型")
            return None
            
    except ImportError:
        logger.error("未安装ultralytics库，请运行: pip install ultralytics")
        return None
    except Exception as e:
        logger.error(f"训练失败: {e}")
        return None


def evaluate_model(model_path: str, data_yaml: str):
    """评估模型性能"""
    try:
        from ultralytics import YOLO
        
        logger.info("开始评估模型...")
        
        # 加载训练好的模型
        model = YOLO(model_path)
        
        # 在验证集上评估
        metrics = model.val(data=data_yaml)
        
        # 打印评估结果
        logger.info("=== 模型评估结果 ===")
        logger.info(f"mAP50: {metrics.box.map50:.4f}")
        logger.info(f"mAP50-95: {metrics.box.map:.4f}")
        logger.info(f"Precision: {metrics.box.mp:.4f}")
        logger.info(f"Recall: {metrics.box.mr:.4f}")
        
        # 保存评估结果
        eval_results = {
            'mAP50': float(metrics.box.map50),
            'mAP50-95': float(metrics.box.map),
            'precision': float(metrics.box.mp),
            'recall': float(metrics.box.mr),
            'f1': float(metrics.box.map50 * 2 / (metrics.box.map50 + 1))
        }
        
        with open('evaluation_results.json', 'w', encoding='utf-8') as f:
            json.dump(eval_results, f, indent=2, ensure_ascii=False)
        
        logger.info("评估结果已保存到 evaluation_results.json")
        return eval_results
        
    except Exception as e:
        logger.error(f"评估失败: {e}")
        return None


def test_model(model_path: str, test_image_path: str = None):
    """测试模型预测"""
    try:
        from ultralytics import YOLO
        import cv2
        import numpy as np
        
        logger.info("开始测试模型...")
        
        # 加载模型
        model = YOLO(model_path)
        
        if test_image_path and os.path.exists(test_image_path):
            # 使用指定图片测试
            results = model.predict(test_image_path, conf=0.5, save=True)
            logger.info(f"预测结果已保存到 runs/detect/predict* 目录")
        else:
            # 创建测试图片
            logger.info("创建测试图片...")
            test_img = np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
            
            # 添加一些形状模拟人物
            cv2.rectangle(test_img, (100, 100), (200, 300), (255, 0, 0), -1)
            cv2.rectangle(test_img, (400, 150), (500, 350), (0, 255, 0), -1)
            
            test_img_path = "test_image.jpg"
            cv2.imwrite(test_img_path, test_img)
            
            # 进行预测
            results = model.predict(test_img_path, conf=0.5, save=True)
            logger.info(f"测试图片预测完成，结果已保存到 runs/detect/predict* 目录")
        
        return True
        
    except Exception as e:
        logger.error(f"测试失败: {e}")
        return False


def export_model(model_path: str, format: str = 'onnx'):
    """导出模型"""
    try:
        from ultralytics import YOLO
        
        logger.info(f"导出模型为 {format} 格式...")
        
        # 加载模型
        model = YOLO(model_path)
        
        # 导出模型
        export_path = model.export(format=format, imgsz=640)
        
        logger.info(f"模型导出完成: {export_path}")
        return str(export_path)
        
    except Exception as e:
        logger.error(f"模型导出失败: {e}")
        return None


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='YOLOv8 盗窃行为检测快速训练')
    parser.add_argument('--data-yaml', type=str, help='数据集配置文件路径')
    parser.add_argument('--epochs', type=int, default=50, help='训练轮数')
    parser.add_argument('--batch-size', type=int, default=16, help='批次大小')
    parser.add_argument('--img-size', type=int, default=640, help='图像尺寸')
    parser.add_argument('--model-path', type=str, help='预训练模型路径')
    parser.add_argument('--test-image', type=str, help='测试图片路径')
    parser.add_argument('--export-format', type=str, default='onnx', help='导出格式')
    parser.add_argument('--skip-training', action='store_true', help='跳过训练，直接评估')
    
    args = parser.parse_args()
    
    # 设置随机种子
    random.seed(42)
    
    # 数据准备
    if args.data_yaml:
        data_yaml = args.data_yaml
    else:
        logger.info("未指定数据集，创建示例数据集...")
        data_yaml = create_sample_dataset()
    
    if not data_yaml or not os.path.exists(data_yaml):
        logger.error("数据集配置文件不存在")
        return
    
    # 训练模型
    model_path = None
    if not args.skip_training:
        model_path = train_model(
            data_yaml=data_yaml,
            epochs=args.epochs,
            batch_size=args.batch_size,
            img_size=args.img_size
        )
    else:
        model_path = args.model_path
    
    if not model_path or not os.path.exists(model_path):
        logger.error("模型文件不存在，无法继续")
        return
    
    # 评估模型
    logger.info("=== 模型评估 ===")
    eval_results = evaluate_model(model_path, data_yaml)
    
    if eval_results:
        logger.info("=== 评估结果 ===")
        for metric, value in eval_results.items():
            logger.info(f"{metric}: {value:.4f}")
    
    # 测试模型
    logger.info("=== 模型测试 ===")
    test_model(model_path, args.test_image)
    
    # 导出模型
    logger.info("=== 模型导出 ===")
    export_path = export_model(model_path, args.export_format)
    
    if export_path:
        logger.info(f"模型已导出: {export_path}")
    
    logger.info("所有任务完成!")


if __name__ == "__main__":
    main()
