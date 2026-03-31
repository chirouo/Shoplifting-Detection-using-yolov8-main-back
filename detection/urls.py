from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from .alert_views import AlertViewSet

router = DefaultRouter()
router.register(r'tasks', views.DetectionTaskViewSet)
router.register(r'files', views.UploadedFileViewSet)
router.register(r'results', views.DetectionResultViewSet)
router.register(r'outputs', views.OutputFileViewSet)
router.register(r'logs', views.TaskLogViewSet)
router.register(r'alerts', AlertViewSet, basename='alerts')

urlpatterns = [
    path('', include(router.urls)),
]
