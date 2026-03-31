"""
URL configuration for shoplifting_system project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse
from django.shortcuts import render
import os


def api_root(request):
    """API根路径，返回系统信息"""
    return JsonResponse({
        'message': '智能安防盗窃检测系统 API',
        'version': '1.0.0',
        'status': 'running',
        'endpoints': {
            'auth': '/api/auth/',
            'tasks': '/api/tasks/',
            'files': '/api/files/',
            'results': '/api/results/',
            'outputs': '/api/outputs/',
            'logs': '/api/logs/',
            'admin': '/admin/',
            'api_docs': '/api-docs/'
        },
        'description': '基于YOLOv8的智能安防盗窃检测系统后端API'
    })


def api_docs(request):
    """API文档页面"""
    return render(request, 'api_docs.html')


def system_status(request):
    """系统状态页面"""
    return JsonResponse({
        'system': '智能安防盗窃检测系统',
        'status': 'healthy',
        'django_version': '4.2.7',
        'features': [
            '文件上传检测',
            '异步任务处理',
            '实时进度跟踪',
            '检测结果管理',
            '统计分析报告'
        ]
    })

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('detection.urls')),
    path('api/auth/', include('authentication.urls')),
    path('', api_root, name='api_root'),
    path('status/', system_status, name='system_status'),
    path('api-docs/', api_docs, name='api_docs'),
]

# Serve media files during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    # 为 reports 目录添加访问支持
    urlpatterns += static('/reports/', document_root=os.path.join(settings.BASE_DIR, 'reports'))
