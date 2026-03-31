FROM python:3.9-slim

LABEL maintainer="shoplifting-detection-system"
LABEL description="基于YOLOv8的智能安防盗窃检测系统"

# 设置工作目录
WORKDIR /app

# 设置环境变量
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV DEBIAN_FRONTEND=noninteractive

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    libgstreamer1.0-0 \
    libgstreamer-plugins-base1.0-0 \
    libgtk-3-0 \
    default-libmysqlclient-dev \
    pkg-config \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirments.txt .

# 安装Python依赖
RUN pip install --no-cache-dir -r requirments.txt

# 复制项目文件
COPY . .

# 创建媒体和静态文件目录
RUN mkdir -p media static

# 设置文件权限
RUN chmod +x start.sh

# 暴露端口
EXPOSE 8000

# 健康检查
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD python manage.py check --database || exit 1

# 启动命令
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
