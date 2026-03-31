# 智能安防盗窃检测系统技术文档

## 1. 项目概述

### 1.1 项目背景
随着零售业的快速发展，商品失窃问题日益严重，传统的监控系统依赖人工观察，效率低下且容易遗漏。本项目旨在利用先进的计算机视觉技术和深度学习模型，构建一个智能安防盗窃检测系统，实现对零售环境中可疑行为的自动识别和实时警报。

### 1.2 项目目标
- 实时检测视频流中的可疑行为（如藏匿商品）
- 提供高精度的盗窃行为识别能力
- 构建完整的Web应用界面，方便用户操作和管理
- 提供告警管理功能，支持人工复核和标记

### 1.3 核心功能
- 视频/图片上传与处理
- 基于YOLOv8的盗窃行为检测
- 实时可视化检测结果
- 告警管理与人工复核
- 任务历史记录查询
- 用户认证与权限管理

## 2. 系统架构

### 2.1 整体架构
本系统采用前后端分离的单体架构模式，后端基于Django框架，前端使用Vue3构建，通过RESTful API进行数据交互。

```
┌─────────────────┐    HTTP    ┌──────────────────┐
│   Vue3 前端     │ ──────────▶ │   Django 后端    │
│  (用户界面)     │ ◀────────── │  (业务逻辑)      │
└─────────────────┘    JSON    └──────────────────┘
                                      │
                                      ▼
                              ┌──────────────────┐
                              │  YOLOv8 模型     │
                              │  (行为检测)      │
                              └──────────────────┘
```

### 2.2 技术架构
- **前端**: Vue3 + Vite + Element Plus + Pinia
- **后端**: Django + Django REST Framework + Celery + Redis
- **数据库**: MySQL
- **AI模型**: YOLOv8 (Ultralytics)
- **计算机视觉**: OpenCV + NumPy + Imutils
- **部署**: Docker + Docker Compose

## 3. 技术栈

### 3.1 后端技术
| 技术 | 版本 | 用途 |
|------|------|------|
| Python | 3.x | 编程语言 |
| Django | 4.2.7 | Web框架 |
| Django REST Framework | 3.14.0 | REST API开发 |
| Celery | 5.3.4 | 异步任务处理 |
| Redis | 5.0.1 | 消息队列 |
| MySQL | - | 数据库 |
| YOLOv8 | 8.0.136 | 目标检测模型 |
| OpenCV | 4.8.0.74 | 图像处理 |
| NumPy | 1.24.3 | 数值计算 |

### 3.2 前端技术
| 技术 | 版本 | 用途 |
|------|------|------|
| Vue.js | 3.x | 前端框架 |
| Vite | - | 构建工具 |
| Pinia | - | 状态管理 |
| Element Plus | - | UI组件库 |
| Axios | - | HTTP客户端 |

## 4. 核心模块设计

### 4.1 盗窃检测模块

#### 4.1.1 检测逻辑
系统基于YOLOv8模型进行盗窃行为检测，核心检测逻辑如下：

1. **模型加载**: 加载预训练的YOLOv8模型文件
2. **图像预处理**: 调整图像尺寸，标准化处理
3. **目标检测**: 使用模型预测图像中的目标
4. **结果分析**: 分析检测结果，识别盗窃行为
5. **可视化**: 在图像上绘制边界框和置信度信息

#### 4.1.2 检测参数配置
- **置信度阈值**: 默认0.8，可配置
- **检测间隔**: 视频处理时每N帧检测一次，默认10帧
- **图像宽度**: 调整输入图像宽度，默认500像素

#### 4.1.3 检测结果处理
- 检测到盗窃行为的帧会自动保存为图片文件
- 检测结果会存储到数据库中，供后续查询和分析
- 提供告警管理界面，支持人工复核和标记

### 4.2 文件处理模块

#### 4.2.1 图片处理流程
1. 用户上传图片文件
2. 系统调用检测服务处理图片
3. 检测结果保存到数据库
4. 处理后的图片保存到文件系统
5. 更新任务状态和统计信息

#### 4.2.2 视频处理流程
1. 用户上传视频文件
2. 系统逐帧读取视频内容
3. 按配置间隔进行检测（默认每10帧检测一次）
4. 检测到可疑行为的帧保存为图片
5. 生成检测报告和统计信息
6. 处理后的视频和检测结果保存

### 4.3 用户认证模块

#### 4.3.1 认证机制
- 使用JWT (JSON Web Token) 进行用户认证
- 支持Token刷新机制
- 密码加密存储

#### 4.3.2 权限控制
- 用户只能访问自己创建的任务和告警
- 管理员用户具有更高权限

## 5. 数据库设计

### 5.1 数据库模型

#### 5.1.1 DetectionTask (检测任务)
```python
class DetectionTask(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.IntegerField(null=True, blank=True, verbose_name='用户ID')
    user_name = models.CharField(max_length=150, blank=True, verbose_name='用户名')
    task_name = models.CharField(max_length=255, verbose_name='任务名称')
    file_type = models.CharField(max_length=10, choices=[('image', '图片'), ('video', '视频')], verbose_name='文件类型')
    status = models.CharField(max_length=20, choices=[('pending', '等待中'), ('processing', '处理中'), ('completed', '已完成'), ('failed', '失败'), ('cancelled', '已取消')], default='pending', verbose_name='任务状态')
    progress = models.IntegerField(default=0, verbose_name='进度百分比')
    
    # 检测参数
    confidence_threshold = models.FloatField(default=0.8, verbose_name='置信度阈值')
    frame_interval = models.IntegerField(default=10, verbose_name='检测时间间隔(帧)')
    
    # 检测结果统计
    total_frames = models.IntegerField(default=0, verbose_name='总帧数')
    processed_frames = models.IntegerField(default=0, verbose_name='已处理帧数')
    shoplifting_detected_count = models.IntegerField(default=0, verbose_name='检测到盗窃行为次数')
    
    # 错误信息
    error_message = models.TextField(blank=True, null=True, verbose_name='错误信息')
    
    # 时间戳
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    started_at = models.DateTimeField(null=True, blank=True, verbose_name='开始时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
```

#### 5.1.2 UploadedFile (上传文件)
```python
class UploadedFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task_id = models.CharField(max_length=36, verbose_name='检测任务ID')
    file = models.FileField(upload_to=upload_file_path, verbose_name='上传文件')
    original_name = models.CharField(max_length=255, verbose_name='原始文件名')
    file_size = models.BigIntegerField(verbose_name='文件大小(字节)')
    
    # 视频/图片信息
    width = models.IntegerField(null=True, blank=True, verbose_name='宽度')
    height = models.IntegerField(null=True, blank=True, verbose_name='高度')
    duration = models.FloatField(null=True, blank=True, verbose_name='时长(秒)')
    fps = models.FloatField(null=True, blank=True, verbose_name='帧率')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='上传时间')
```

#### 5.1.3 DetectionResult (检测结果)
```python
class DetectionResult(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task_id = models.CharField(max_length=36, verbose_name='检测任务ID')
    frame_number = models.IntegerField(verbose_name='帧号', null=True, blank=True)
    timestamp = models.FloatField(verbose_name='时间戳(秒)', null=True, blank=True)
    
    # 检测结果
    has_shoplifting = models.BooleanField(default=False, verbose_name='是否检测到盗窃')
    confidence_score = models.FloatField(verbose_name='置信度分数')
    
    # 边界框信息 (JSON格式存储多个检测结果)
    bounding_boxes = models.JSONField(default=list, verbose_name='边界框信息')
    
    # 处理后的图片/视频帧
    processed_image = models.ImageField(upload_to='processed/', null=True, blank=True, verbose_name='处理后图片')
    
    # 告警状态和备注（用于告警管理）
    status = models.CharField(max_length=20, choices=[('unprocessed', '待处理'), ('confirmed', '已确认'), ('false_alarm', '误报')], default='unprocessed', verbose_name='告警状态')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='检测时间')
```

#### 5.1.4 OutputFile (输出文件)
```python
class OutputFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task_id = models.CharField(max_length=36, verbose_name='检测任务ID')
    file_type = models.CharField(max_length=20, choices=[('processed_video', '处理后视频'), ('processed_image', '处理后图片'), ('detection_report', '检测报告'), ('statistics_chart', '统计图表')], verbose_name='文件类型')
    file = models.FileField(upload_to=output_file_path, verbose_name='输出文件')
    file_size = models.BigIntegerField(verbose_name='文件大小(字节)')
    description = models.TextField(blank=True, verbose_name='文件描述')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
```

#### 5.1.5 TaskLog (任务日志)
```python
class TaskLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task_id = models.CharField(max_length=36, verbose_name='检测任务ID')
    level = models.CharField(max_length=10, choices=[('info', '信息'), ('warning', '警告'), ('error', '错误'), ('debug', '调试')], default='info', verbose_name='日志级别')
    message = models.TextField(verbose_name='日志消息')
    details = models.JSONField(default=dict, blank=True, verbose_name='详细信息')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
```

## 6. API接口设计

### 6.1 认证接口

#### 6.1.1 用户注册
- **URL**: `/api/auth/register/`
- **Method**: POST
- **Request**:
```json
{
  "username": "string",
  "email": "string",
  "password": "string",
  "password_confirm": "string"
}
```
- **Response**:
```json
{
  "message": "注册成功",
  "data": {
    "access": "JWT_ACCESS_TOKEN",
    "refresh": "JWT_REFRESH_TOKEN",
    "user": {
      "id": 1,
      "username": "string",
      "email": "string",
      "first_name": "string",
      "last_name": "string"
    }
  }
}
```

#### 6.1.2 用户登录
- **URL**: `/api/auth/login/`
- **Method**: POST
- **Request**:
```json
{
  "username": "string",
  "password": "string"
}
```
- **Response**:
```json
{
  "message": "登录成功",
  "data": {
    "access": "JWT_ACCESS_TOKEN",
    "refresh": "JWT_REFRESH_TOKEN",
    "user": {
      "id": 1,
      "username": "string",
      "email": "string",
      "first_name": "string",
      "last_name": "string"
    }
  }
}
```

#### 6.1.3 用户登出
- **URL**: `/api/auth/logout/`
- **Method**: POST
- **Request**:
```json
{
  "refresh": "JWT_REFRESH_TOKEN"
}
```
- **Response**:
```json
{
  "message": "登出成功"
}
```

### 6.2 任务管理接口

#### 6.2.1 创建检测任务
- **URL**: `/api/tasks/`
- **Method**: POST
- **Request** (multipart/form-data):
```
files: [文件对象]
task_name: "任务名称"
file_type: "image|video"
confidence_threshold: 0.8
frame_interval: 10 (仅视频)
```
- **Response**:
```json
{
  "id": "任务ID",
  "task_name": "任务名称",
  "status": "pending",
  "progress": 0,
  // ... 其他字段
}
```

#### 6.2.2 获取任务列表
- **URL**: `/api/tasks/`
- **Method**: GET
- **Query Parameters**:
  - `page`: 页码
  - `page_size`: 每页数量
  - `search`: 搜索关键词
  - `status`: 状态筛选
- **Response**:
```json
{
  "count": 100,
  "next": "下一页URL",
  "previous": "上一页URL",
  "results": [
    {
      "id": "任务ID",
      "task_name": "任务名称",
      "file_type": "image|video",
      "status": "completed",
      "created_at": "2023-01-01T00:00:00Z",
      // ... 其他字段
    }
  ]
}
```

#### 6.2.3 获取任务详情
- **URL**: `/api/tasks/{id}/`
- **Method**: GET
- **Response**:
```json
{
  "id": "任务ID",
  "task_name": "任务名称",
  "file_type": "image|video",
  "status": "completed",
  "progress": 100,
  "confidence_threshold": 0.8,
  "frame_interval": 10,
  "total_frames": 1000,
  "processed_frames": 1000,
  "shoplifting_detected_count": 5,
  "created_at": "2023-01-01T00:00:00Z",
  "updated_at": "2023-01-01T01:00:00Z",
  "started_at": "2023-01-01T00:00:00Z",
  "completed_at": "2023-01-01T01:00:00Z"
}
```

#### 6.2.4 获取任务进度
- **URL**: `/api/tasks/{id}/progress/`
- **Method**: GET
- **Response**:
```json
{
  "task_id": "任务ID",
  "status": "processing",
  "progress": 50,
  "total_frames": 1000,
  "processed_frames": 500,
  "shoplifting_detected_count": 2,
  "error_message": null,
  "started_at": "2023-01-01T00:00:00Z",
  "updated_at": "2023-01-01T00:30:00Z"
}
```

### 6.3 告警管理接口

#### 6.3.1 获取告警列表
- **URL**: `/api/alerts/`
- **Method**: GET
- **Query Parameters**:
  - `page`: 页码
  - `page_size`: 每页数量
  - `status`: 状态筛选
  - `task_id`: 任务ID筛选
  - `task_search`: 任务名称搜索
  - `confidence_min`: 最小置信度
  - `confidence_max`: 最大置信度
  - `start_date`: 开始日期
  - `end_date`: 结束日期
- **Response**:
```json
{
  "count": 100,
  "next": "下一页URL",
  "previous": "上一页URL",
  "results": [
    {
      "id": "告警ID",
      "task_id": "任务ID",
      "frame_number": 100,
      "timestamp": 5.5,
      "has_shoplifting": true,
      "confidence_score": 0.95,
      "status": "unprocessed",
      "created_at": "2023-01-01T00:05:00Z"
    }
  ]
}
```

#### 6.3.2 获取告警详情
- **URL**: `/api/alerts/{id}/`
- **Method**: GET
- **Response**:
```json
{
  "id": "告警ID",
  "task_id": "任务ID",
  "frame_number": 100,
  "timestamp": 5.5,
  "has_shoplifting": true,
  "confidence_score": 0.95,
  "bounding_boxes": [
    {
      "class": 1,
      "confidence": 0.95,
      "bbox": [100, 100, 200, 200],
      "size": [100, 100]
    }
  ],
  "status": "unprocessed",
  "notes": null,
  "created_at": "2023-01-01T00:05:00Z"
}
```

#### 6.3.3 更新告警状态
- **URL**: `/api/alerts/{id}/update_status/`
- **Method**: POST
- **Request**:
```json
{
  "status": "confirmed|false_alarm",
  "note": "备注信息"
}
```
- **Response**:
```json
{
  "message": "状态更新成功",
  "status": "confirmed"
}
```

#### 6.3.4 获取告警图片
- **URL**: `/api/alerts/{id}/image/`
- **Method**: GET
- **Response**: 图片文件

## 7. 部署说明

### 7.1 环境要求
- Python 3.8+
- MySQL 5.7+
- Redis 5.0+
- Node.js 16+ (前端构建)

### 7.2 安装步骤

#### 7.2.1 后端安装
1. 克隆项目代码
2. 创建虚拟环境: `python -m venv venv`
3. 激活虚拟环境: `source venv/bin/activate` (Linux/Mac) 或 `venv\Scripts\activate` (Windows)
4. 安装依赖: `pip install -r requirements.txt`
5. 配置数据库连接信息
6. 初始化数据库: 
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```
7. 创建超级用户: `python manage.py createsuperuser`
8. 启动服务: `python manage.py runserver`

#### 7.2.2 前端安装
1. 进入frontend目录: `cd frontend`
2. 安装依赖: `npm install`
3. 启动开发服务器: `npm run dev`

#### 7.2.3 Docker部署
1. 构建镜像: `docker-compose build`
2. 启动服务: `docker-compose up -d`

### 7.3 配置说明

#### 7.3.1 数据库配置
在 `shoplifting_system/settings.py` 中配置数据库连接信息:
```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': '数据库名',
        'USER': '用户名',
        'PASSWORD': '密码',
        'HOST': 'localhost',
        'PORT': '3306',
        'OPTIONS': {
            'charset': 'utf8mb4',
        },
    }
}
```

#### 7.3.2 Redis配置
在 `shoplifting_system/settings.py` 中配置Redis连接信息:
```python
CELERY_BROKER_URL = 'redis://localhost:6379/0'
CELERY_RESULT_BACKEND = 'redis://localhost:6379/0'
```

#### 7.3.3 模型文件配置
确保YOLOv8模型文件位于 `configs/shoplifting_wights.pt`

## 8. 性能优化

### 8.1 视频处理优化
- 采用间隔帧检测策略，减少计算量
- 默认每10帧检测一次，可配置间隔参数
- 根据测试，该策略可减少50%-90%的检测计算量

### 8.2 内存管理
- 及时释放OpenCV和PIL图像对象
- 使用生成器处理大文件
- 限制同时处理的任务数量

### 8.3 数据库优化
- 为常用查询字段添加索引
- 使用分页查询避免大量数据加载
- 定期清理过期任务和文件

## 9. 安全措施

### 9.1 用户认证
- 使用JWT进行用户认证
- 支持Token刷新机制
- 密码加密存储

### 9.2 权限控制
- 用户只能访问自己创建的任务和告警
- 管理员用户具有更高权限
- API接口进行权限验证

### 9.3 数据安全
- 敏感信息加密存储
- 文件上传类型限制
- SQL注入防护

## 10. 测试方案

### 10.1 单元测试
- 模型加载测试
- 图像处理测试
- API接口测试

### 10.2 集成测试
- 文件上传与处理流程测试
- 用户认证与权限测试
- 告警管理功能测试

### 10.3 性能测试
- 大文件处理性能测试
- 并发处理能力测试
- 响应时间测试

## 11. 维护与监控

### 11.1 日志记录
- 详细记录任务处理过程
- 错误信息记录与追踪
- 性能指标记录

### 11.2 监控告警
- 任务处理状态监控
- 系统资源使用监控
- 异常情况告警

### 11.3 定期维护
- 数据库定期备份
- 过期文件清理
- 系统性能优化

## 12. 扩展性设计

### 12.1 模型扩展
- 支持其他版本YOLO模型
- 支持其他类型检测模型
- 模型热更新机制

### 12.2 功能扩展
- 支持更多类型的检测任务
- 增加统计分析功能
- 支持多语言界面

### 12.3 架构扩展
- 支持微服务架构改造
- 支持云原生部署
- 支持负载均衡
