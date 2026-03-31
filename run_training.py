#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
YOLOv8 盗窃行为检测训练启动脚本
提供交互式菜单，方便用户选择训练选项

作者: AI Assistant
日期: 2024
"""

import os
import sys
import subprocess
from pathlib import Path


def print_banner():
    """打印欢迎横幅"""
    print("=" * 60)
    print("    YOLOv8 盗窃行为检测模型训练工具")
    print("=" * 60)
    print()


def check_dependencies():
    """检查依赖是否安装"""
    print("检查依赖...")
    
    required_packages = [
        ('ultralytics', 'pip install ultralytics'),
        ('cv2', 'pip install opencv-python'),
        ('numpy', 'pip install numpy'),
        ('PIL', 'pip install pillow'),
        ('matplotlib', 'pip install matplotlib'),
        ('seaborn', 'pip install seaborn'),
        ('yaml', 'pip install pyyaml'),
        ('pandas', 'pip install pandas')
    ]
    
    missing_packages = []
    
    for package, install_cmd in required_packages:
        try:
            if package == 'cv2':
                import cv2
            elif package == 'PIL':
                from PIL import Image
            elif package == 'yaml':
                import yaml
            else:
                __import__(package)
            print(f"✓ {package}")
        except ImportError:
            print(f"✗ {package} - 未安装")
            missing_packages.append((package, install_cmd))
    
    if missing_packages:
        print("\n缺少以下依赖包:")
        for package, install_cmd in missing_packages:
            print(f"  {install_cmd}")
        print("\n请先安装缺少的依赖包，然后重新运行此脚本。")
        return False
    
    print("✓ 所有依赖包已安装")
    return True


def show_menu():
    """显示主菜单"""
    print("\n请选择操作:")
    print("1. 快速训练（使用示例数据）")
    print("2. 使用自定义数据集训练")
    print("3. 启动数据标注工具")
    print("4. 评估现有模型")
    print("5. 导出模型")
    print("6. 查看训练指南")
    print("0. 退出")
    print()


def quick_training():
    """快速训练"""
    print("\n=== 快速训练 ===")
    print("将使用示例数据进行训练，适合新手体验。")
    
    # 获取训练参数
    try:
        epochs = int(input("训练轮数 (默认50): ") or "50")
        batch_size = int(input("批次大小 (默认16): ") or "16")
        img_size = int(input("图像尺寸 (默认640): ") or "640")
    except ValueError:
        print("输入无效，使用默认值")
        epochs, batch_size, img_size = 50, 16, 640
    
    print(f"\n开始训练...")
    print(f"参数: epochs={epochs}, batch_size={batch_size}, img_size={img_size}")
    
    # 运行训练
    cmd = [
        sys.executable, "quick_train.py",
        "--epochs", str(epochs),
        "--batch-size", str(batch_size),
        "--img-size", str(img_size)
    ]
    
    try:
        subprocess.run(cmd, check=True)
        print("\n训练完成！")
    except subprocess.CalledProcessError as e:
        print(f"\n训练失败: {e}")
    except FileNotFoundError:
        print("\n错误: 找不到 quick_train.py 文件")


def custom_training():
    """自定义数据集训练"""
    print("\n=== 自定义数据集训练 ===")
    
    # 检查数据集
    data_yaml = input("数据集配置文件路径 (dataset.yaml): ").strip()
    if not data_yaml:
        print("请提供数据集配置文件路径")
        return
    
    if not os.path.exists(data_yaml):
        print(f"错误: 文件不存在 {data_yaml}")
        return
    
    # 获取训练参数
    try:
        epochs = int(input("训练轮数 (默认100): ") or "100")
        batch_size = int(input("批次大小 (默认16): ") or "16")
        img_size = int(input("图像尺寸 (默认640): ") or "640")
    except ValueError:
        print("输入无效，使用默认值")
        epochs, batch_size, img_size = 100, 16, 640
    
    print(f"\n开始训练...")
    print(f"数据集: {data_yaml}")
    print(f"参数: epochs={epochs}, batch_size={batch_size}, img_size={img_size}")
    
    # 运行训练
    cmd = [
        sys.executable, "quick_train.py",
        "--data-yaml", data_yaml,
        "--epochs", str(epochs),
        "--batch-size", str(batch_size),
        "--img-size", str(img_size)
    ]
    
    try:
        subprocess.run(cmd, check=True)
        print("\n训练完成！")
    except subprocess.CalledProcessError as e:
        print(f"\n训练失败: {e}")
    except FileNotFoundError:
        print("\n错误: 找不到 quick_train.py 文件")


def start_annotation_tool():
    """启动标注工具"""
    print("\n=== 数据标注工具 ===")
    
    folder = input("图片文件夹路径 (可选): ").strip()
    
    cmd = [sys.executable, "data_annotation_tool.py"]
    if folder:
        cmd.extend(["--folder", folder])
    
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        print(f"\n标注工具运行失败: {e}")
    except FileNotFoundError:
        print("\n错误: 找不到 data_annotation_tool.py 文件")


def evaluate_model():
    """评估模型"""
    print("\n=== 模型评估 ===")
    
    model_path = input("模型文件路径 (.pt): ").strip()
    if not model_path:
        print("请提供模型文件路径")
        return
    
    if not os.path.exists(model_path):
        print(f"错误: 文件不存在 {model_path}")
        return
    
    data_yaml = input("数据集配置文件路径 (可选): ").strip()
    
    cmd = [sys.executable, "quick_train.py", "--skip-training", "--model-path", model_path]
    if data_yaml:
        cmd.extend(["--data-yaml", data_yaml])
    
    try:
        subprocess.run(cmd, check=True)
        print("\n评估完成！")
    except subprocess.CalledProcessError as e:
        print(f"\n评估失败: {e}")
    except FileNotFoundError:
        print("\n错误: 找不到 quick_train.py 文件")


def export_model():
    """导出模型"""
    print("\n=== 模型导出 ===")
    
    model_path = input("模型文件路径 (.pt): ").strip()
    if not model_path:
        print("请提供模型文件路径")
        return
    
    if not os.path.exists(model_path):
        print(f"错误: 文件不存在 {model_path}")
        return
    
    print("可用的导出格式:")
    print("1. ONNX (推荐)")
    print("2. TorchScript")
    print("3. CoreML")
    print("4. TensorRT")
    
    format_choice = input("选择格式 (1-4, 默认1): ").strip()
    
    format_map = {
        '1': 'onnx',
        '2': 'torchscript',
        '3': 'coreml',
        '4': 'engine'
    }
    
    export_format = format_map.get(format_choice, 'onnx')
    
    cmd = [
        sys.executable, "quick_train.py",
        "--skip-training",
        "--model-path", model_path,
        "--export-format", export_format
    ]
    
    try:
        subprocess.run(cmd, check=True)
        print(f"\n模型导出完成！格式: {export_format}")
    except subprocess.CalledProcessError as e:
        print(f"\n导出失败: {e}")
    except FileNotFoundError:
        print("\n错误: 找不到 quick_train.py 文件")


def show_guide():
    """显示训练指南"""
    print("\n=== 训练指南 ===")
    
    guide_file = "TRAINING_GUIDE.md"
    if os.path.exists(guide_file):
        try:
            with open(guide_file, 'r', encoding='utf-8') as f:
                content = f.read()
                print(content)
        except Exception as e:
            print(f"读取指南文件失败: {e}")
    else:
        print("训练指南文件不存在")
        print("\n基本使用步骤:")
        print("1. 准备数据 (使用标注工具)")
        print("2. 创建 dataset.yaml 配置文件")
        print("3. 运行训练脚本")
        print("4. 评估和导出模型")


def main():
    """主函数"""
    print_banner()
    
    # 检查依赖
    if not check_dependencies():
        return
    
    while True:
        show_menu()
        
        try:
            choice = input("请输入选择 (0-6): ").strip()
            
            if choice == '0':
                print("再见！")
                break
            elif choice == '1':
                quick_training()
            elif choice == '2':
                custom_training()
            elif choice == '3':
                start_annotation_tool()
            elif choice == '4':
                evaluate_model()
            elif choice == '5':
                export_model()
            elif choice == '6':
                show_guide()
            else:
                print("无效选择，请重新输入")
                
        except KeyboardInterrupt:
            print("\n\n用户中断，退出程序")
            break
        except Exception as e:
            print(f"发生错误: {e}")


if __name__ == "__main__":
    main()
