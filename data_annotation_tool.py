#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
盗窃行为检测数据标注工具
用于标注训练数据，支持图片和视频帧标注

作者: AI Assistant
日期: 2024
"""

import os
import sys
import json
import cv2
import numpy as np
from pathlib import Path
from typing import List, Tuple, Dict, Optional
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk, ImageDraw, ImageFont
import argparse


class BoundingBox:
    """边界框类"""
    
    def __init__(self, x1: int, y1: int, x2: int, y2: int, class_id: int, class_name: str):
        self.x1, self.y1, self.x2, self.y2 = x1, y1, x2, y2
        self.class_id = class_id
        self.class_name = class_name
    
    def to_yolo_format(self, img_width: int, img_height: int) -> Tuple[float, float, float, float]:
        """转换为YOLO格式 (x_center, y_center, width, height)"""
        x_center = (self.x1 + self.x2) / 2 / img_width
        y_center = (self.y1 + self.y2) / 2 / img_height
        width = (self.x2 - self.x1) / img_width
        height = (self.y2 - self.y1) / img_height
        return x_center, y_center, width, height
    
    def contains_point(self, x: int, y: int) -> bool:
        """检查点是否在边界框内"""
        return self.x1 <= x <= self.x2 and self.y1 <= y <= self.y2
    
    def draw(self, canvas, color: str = "red", width: int = 2):
        """在画布上绘制边界框"""
        canvas.create_rectangle(
            self.x1, self.y1, self.x2, self.y2,
            outline=color, width=width, tags="bbox"
        )
        # 绘制类别标签
        canvas.create_text(
            self.x1, self.y1 - 10,
            text=self.class_name,
            anchor="sw",
            fill=color,
            font=("Arial", 10, "bold"),
            tags="bbox"
        )


class AnnotationTool:
    """标注工具主类"""
    
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("盗窃行为检测数据标注工具")
        self.root.geometry("1200x800")
        
        # 数据相关
        self.image_files = []
        self.current_image_index = 0
        self.current_image = None
        self.current_image_path = None
        self.annotations = {}  # {image_path: [BoundingBox]}
        
        # 标注相关
        self.current_class = 0  # 0: normal, 1: shoplifting
        self.class_names = ["normal", "shoplifting"]
        self.drawing = False
        self.start_x = 0
        self.start_y = 0
        self.current_bbox = None
        
        # 缩放相关
        self.scale_factor = 1.0
        self.original_size = None
        
        self.setup_ui()
        self.load_annotations()
    
    def setup_ui(self):
        """设置用户界面"""
        # 主框架
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 顶部工具栏
        toolbar = ttk.Frame(main_frame)
        toolbar.pack(fill=tk.X, pady=(0, 10))
        
        # 文件操作按钮
        ttk.Button(toolbar, text="打开文件夹", command=self.open_folder).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(toolbar, text="保存标注", command=self.save_annotations).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(toolbar, text="导出YOLO格式", command=self.export_yolo).pack(side=tk.LEFT, padx=(0, 5))
        
        # 类别选择
        ttk.Label(toolbar, text="类别:").pack(side=tk.LEFT, padx=(20, 5))
        self.class_var = tk.StringVar(value=self.class_names[0])
        class_combo = ttk.Combobox(toolbar, textvariable=self.class_var, values=self.class_names, state="readonly")
        class_combo.pack(side=tk.LEFT, padx=(0, 10))
        class_combo.bind("<<ComboboxSelected>>", self.on_class_change)
        
        # 快捷键说明
        ttk.Label(toolbar, text="快捷键: N-正常行为, S-盗窃行为, Delete-删除选中框, 方向键-切换图片").pack(side=tk.LEFT, padx=(20, 0))
        
        # 主内容区域
        content_frame = ttk.Frame(main_frame)
        content_frame.pack(fill=tk.BOTH, expand=True)
        
        # 左侧图片显示区域
        self.canvas_frame = ttk.Frame(content_frame)
        self.canvas_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        self.canvas = tk.Canvas(self.canvas_frame, bg="white")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        # 绑定鼠标事件
        self.canvas.bind("<Button-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
        self.canvas.bind("<Button-3>", self.on_right_click)
        
        # 绑定键盘事件
        self.root.bind("<Key>", self.on_key_press)
        
        # 右侧信息面板
        info_frame = ttk.Frame(content_frame, width=300)
        info_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(10, 0))
        info_frame.pack_propagate(False)
        
        # 图片信息
        ttk.Label(info_frame, text="图片信息", font=("Arial", 12, "bold")).pack(pady=(0, 10))
        self.info_text = tk.Text(info_frame, height=10, width=35)
        self.info_text.pack(fill=tk.X, pady=(0, 10))
        
        # 标注列表
        ttk.Label(info_frame, text="当前标注", font=("Arial", 12, "bold")).pack(pady=(0, 10))
        self.annotation_listbox = tk.Listbox(info_frame, height=15)
        self.annotation_listbox.pack(fill=tk.BOTH, expand=True)
        self.annotation_listbox.bind("<Delete>", self.delete_selected_annotation)
        
        # 底部状态栏
        self.status_var = tk.StringVar(value="就绪")
        status_bar = ttk.Label(main_frame, textvariable=self.status_var, relief=tk.SUNKEN)
        status_bar.pack(fill=tk.X, pady=(10, 0))
    
    def open_folder(self):
        """打开图片文件夹"""
        folder_path = filedialog.askdirectory(title="选择图片文件夹")
        if folder_path:
            self.image_files = []
            for ext in ['*.jpg', '*.jpeg', '*.png', '*.bmp']:
                self.image_files.extend(Path(folder_path).glob(ext))
            self.image_files.sort()
            
            if self.image_files:
                self.current_image_index = 0
                self.load_current_image()
                self.status_var.set(f"已加载 {len(self.image_files)} 张图片")
            else:
                messagebox.showwarning("警告", "所选文件夹中没有找到图片文件")
    
    def load_current_image(self):
        """加载当前图片"""
        if not self.image_files or self.current_image_index >= len(self.image_files):
            return
        
        self.current_image_path = str(self.image_files[self.current_image_index])
        
        # 加载图片
        self.current_image = cv2.imread(self.current_image_path)
        if self.current_image is None:
            messagebox.showerror("错误", f"无法加载图片: {self.current_image_path}")
            return
        
        # 转换为RGB
        self.current_image = cv2.cvtColor(self.current_image, cv2.COLOR_BGR2RGB)
        self.original_size = self.current_image.shape[:2]
        
        # 调整图片大小以适应画布
        self.resize_image_to_canvas()
        
        # 显示图片
        self.display_image()
        
        # 显示标注
        self.display_annotations()
        
        # 更新信息
        self.update_info()
    
    def resize_image_to_canvas(self):
        """调整图片大小以适应画布"""
        if self.current_image is None:
            return
        
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
        
        if canvas_width <= 1 or canvas_height <= 1:
            # 画布还未初始化，使用默认大小
            canvas_width, canvas_height = 800, 600
        
        img_height, img_width = self.current_image.shape[:2]
        
        # 计算缩放比例
        scale_x = canvas_width / img_width
        scale_y = canvas_height / img_height
        self.scale_factor = min(scale_x, scale_y, 1.0)  # 不放大图片
        
        # 调整图片大小
        new_width = int(img_width * self.scale_factor)
        new_height = int(img_height * self.scale_factor)
        
        self.current_image_resized = cv2.resize(self.current_image, (new_width, new_height))
    
    def display_image(self):
        """在画布上显示图片"""
        if self.current_image_resized is None:
            return
        
        # 清除画布
        self.canvas.delete("all")
        
        # 转换为PIL图片
        pil_image = Image.fromarray(self.current_image_resized)
        self.photo = ImageTk.PhotoImage(pil_image)
        
        # 在画布中央显示图片
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
        
        if canvas_width <= 1 or canvas_height <= 1:
            canvas_width, canvas_height = 800, 600
        
        x = (canvas_width - self.photo.width()) // 2
        y = (canvas_height - self.photo.height()) // 2
        
        self.canvas.create_image(x, y, anchor=tk.NW, image=self.photo, tags="image")
        
        # 更新画布滚动区域
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
    
    def display_annotations(self):
        """显示当前图片的标注"""
        if self.current_image_path not in self.annotations:
            return
        
        for bbox in self.annotations[self.current_image_path]:
            # 调整边界框坐标
            x1 = int(bbox.x1 * self.scale_factor)
            y1 = int(bbox.y1 * self.scale_factor)
            x2 = int(bbox.x2 * self.scale_factor)
            y2 = int(bbox.y2 * self.scale_factor)
            
            # 创建临时边界框用于显示
            temp_bbox = BoundingBox(x1, y1, x2, y2, bbox.class_id, bbox.class_name)
            temp_bbox.draw(self.canvas, "blue" if bbox.class_id == 0 else "red")
    
    def update_info(self):
        """更新信息显示"""
        if self.current_image_path is None:
            return
        
        # 更新图片信息
        info_text = f"图片: {Path(self.current_image_path).name}\n"
        info_text += f"尺寸: {self.original_size[1]} x {self.original_size[0]}\n"
        info_text += f"进度: {self.current_image_index + 1} / {len(self.image_files)}\n"
        info_text += f"当前类别: {self.class_names[self.current_class]}\n"
        
        if self.current_image_path in self.annotations:
            info_text += f"标注数量: {len(self.annotations[self.current_image_path])}"
        
        self.info_text.delete(1.0, tk.END)
        self.info_text.insert(1.0, info_text)
        
        # 更新标注列表
        self.annotation_listbox.delete(0, tk.END)
        if self.current_image_path in self.annotations:
            for i, bbox in enumerate(self.annotations[self.current_image_path]):
                self.annotation_listbox.insert(tk.END, f"{i+1}. {bbox.class_name} ({bbox.x1},{bbox.y1},{bbox.x2},{bbox.y2})")
    
    def on_mouse_down(self, event):
        """鼠标按下事件"""
        self.drawing = True
        self.start_x = event.x
        self.start_y = event.y
    
    def on_mouse_drag(self, event):
        """鼠标拖拽事件"""
        if not self.drawing:
            return
        
        # 删除之前的临时矩形
        self.canvas.delete("temp_rect")
        
        # 绘制临时矩形
        self.canvas.create_rectangle(
            self.start_x, self.start_y, event.x, event.y,
            outline="yellow", width=2, tags="temp_rect"
        )
    
    def on_mouse_up(self, event):
        """鼠标释放事件"""
        if not self.drawing:
            return
        
        self.drawing = False
        
        # 删除临时矩形
        self.canvas.delete("temp_rect")
        
        # 计算边界框坐标（转换回原始图片坐标）
        x1 = min(self.start_x, event.x) / self.scale_factor
        y1 = min(self.start_y, event.y) / self.scale_factor
        x2 = max(self.start_x, event.x) / self.scale_factor
        y2 = max(self.start_y, event.y) / self.scale_factor
        
        # 确保坐标在图片范围内
        x1 = max(0, min(x1, self.original_size[1]))
        y1 = max(0, min(y1, self.original_size[0]))
        x2 = max(0, min(x2, self.original_size[1]))
        y2 = max(0, min(y2, self.original_size[0]))
        
        # 检查边界框大小
        if abs(x2 - x1) < 10 or abs(y2 - y1) < 10:
            return  # 边界框太小，忽略
        
        # 创建边界框
        bbox = BoundingBox(int(x1), int(y1), int(x2), int(y2), self.current_class, self.class_names[self.current_class])
        
        # 添加到标注列表
        if self.current_image_path not in self.annotations:
            self.annotations[self.current_image_path] = []
        self.annotations[self.current_image_path].append(bbox)
        
        # 重新显示标注
        self.display_annotations()
        self.update_info()
    
    def on_right_click(self, event):
        """右键点击事件（删除边界框）"""
        # 转换坐标
        x = event.x / self.scale_factor
        y = event.y / self.scale_factor
        
        if self.current_image_path in self.annotations:
            for i, bbox in enumerate(self.annotations[self.current_image_path]):
                if bbox.contains_point(x, y):
                    del self.annotations[self.current_image_path][i]
                    self.display_annotations()
                    self.update_info()
                    break
    
    def on_key_press(self, event):
        """键盘事件处理"""
        if event.char.lower() == 'n':
            self.current_class = 0
            self.class_var.set(self.class_names[0])
        elif event.char.lower() == 's':
            self.current_class = 1
            self.class_var.set(self.class_names[1])
        elif event.keysym == 'Delete':
            self.delete_selected_annotation()
        elif event.keysym == 'Left':
            self.previous_image()
        elif event.keysym == 'Right':
            self.next_image()
    
    def on_class_change(self, event):
        """类别选择改变"""
        self.current_class = self.class_names.index(self.class_var.get())
    
    def delete_selected_annotation(self, event=None):
        """删除选中的标注"""
        selection = self.annotation_listbox.curselection()
        if selection and self.current_image_path in self.annotations:
            index = selection[0]
            if index < len(self.annotations[self.current_image_path]):
                del self.annotations[self.current_image_path][index]
                self.display_annotations()
                self.update_info()
    
    def previous_image(self):
        """上一张图片"""
        if self.current_image_index > 0:
            self.current_image_index -= 1
            self.load_current_image()
    
    def next_image(self):
        """下一张图片"""
        if self.current_image_index < len(self.image_files) - 1:
            self.current_image_index += 1
            self.load_current_image()
    
    def save_annotations(self):
        """保存标注"""
        if not self.annotations:
            messagebox.showwarning("警告", "没有标注数据可保存")
            return
        
        file_path = filedialog.asksaveasfilename(
            title="保存标注文件",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        
        if file_path:
            # 转换标注格式
            save_data = {}
            for image_path, bboxes in self.annotations.items():
                save_data[image_path] = []
                for bbox in bboxes:
                    save_data[image_path].append({
                        'x1': bbox.x1,
                        'y1': bbox.y1,
                        'x2': bbox.x2,
                        'y2': bbox.y2,
                        'class_id': bbox.class_id,
                        'class_name': bbox.class_name
                    })
            
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(save_data, f, indent=2, ensure_ascii=False)
            
            messagebox.showinfo("成功", f"标注已保存到: {file_path}")
    
    def load_annotations(self):
        """加载标注"""
        file_path = filedialog.askopenfilename(
            title="加载标注文件",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        
        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                self.annotations = {}
                for image_path, bboxes_data in data.items():
                    self.annotations[image_path] = []
                    for bbox_data in bboxes_data:
                        bbox = BoundingBox(
                            bbox_data['x1'], bbox_data['y1'],
                            bbox_data['x2'], bbox_data['y2'],
                            bbox_data['class_id'], bbox_data['class_name']
                        )
                        self.annotations[image_path].append(bbox)
                
                messagebox.showinfo("成功", f"已加载标注文件: {file_path}")
                
            except Exception as e:
                messagebox.showerror("错误", f"加载标注文件失败: {e}")
    
    def export_yolo(self):
        """导出为YOLO格式"""
        if not self.annotations:
            messagebox.showwarning("警告", "没有标注数据可导出")
            return
        
        output_dir = filedialog.askdirectory(title="选择输出目录")
        if not output_dir:
            return
        
        output_path = Path(output_dir)
        
        # 创建目录结构
        for split in ['train', 'val', 'test']:
            (output_path / split / 'images').mkdir(parents=True, exist_ok=True)
            (output_path / split / 'labels').mkdir(parents=True, exist_ok=True)
        
        # 分割数据集
        image_paths = list(self.annotations.keys())
        random.shuffle(image_paths)
        
        total = len(image_paths)
        train_count = int(total * 0.7)
        val_count = int(total * 0.2)
        
        train_images = image_paths[:train_count]
        val_images = image_paths[train_count:train_count + val_count]
        test_images = image_paths[train_count + val_count:]
        
        # 导出标注
        for split_name, images in [('train', train_images), ('val', val_images), ('test', test_images)]:
            for image_path in images:
                if image_path not in self.annotations:
                    continue
                
                # 复制图片
                src_path = Path(image_path)
                dst_path = output_path / split_name / 'images' / src_path.name
                if src_path.exists():
                    import shutil
                    shutil.copy2(src_path, dst_path)
                
                # 创建标签文件
                label_path = output_path / split_name / 'labels' / f"{src_path.stem}.txt"
                
                # 获取图片尺寸
                img = cv2.imread(image_path)
                if img is None:
                    continue
                
                img_height, img_width = img.shape[:2]
                
                with open(label_path, 'w') as f:
                    for bbox in self.annotations[image_path]:
                        x_center, y_center, width, height = bbox.to_yolo_format(img_width, img_height)
                        f.write(f"{bbox.class_id} {x_center:.6f} {y_center:.6f} {width:.6f} {height:.6f}\n")
        
        # 创建dataset.yaml
        yaml_content = f"""path: {output_path}
train: train/images
val: val/images
test: test/images
nc: 2
names: ['normal', 'shoplifting']
"""
        
        with open(output_path / 'dataset.yaml', 'w', encoding='utf-8') as f:
            f.write(yaml_content)
        
        messagebox.showinfo("成功", f"YOLO格式数据已导出到: {output_path}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='盗窃行为检测数据标注工具')
    parser.add_argument('--folder', type=str, help='图片文件夹路径')
    
    args = parser.parse_args()
    
    # 创建主窗口
    root = tk.Tk()
    app = AnnotationTool(root)
    
    # 如果指定了文件夹，自动加载
    if args.folder:
        app.image_files = list(Path(args.folder).glob("*.jpg")) + list(Path(args.folder).glob("*.png"))
        app.image_files.sort()
        if app.image_files:
            app.current_image_index = 0
            app.load_current_image()
    
    # 运行应用
    root.mainloop()


if __name__ == "__main__":
    import random
    main()
