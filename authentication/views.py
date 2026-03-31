from rest_framework import status, viewsets
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
import logging

from .serializers import (
    UserRegistrationSerializer, UserLoginSerializer, UserProfileSerializer,
    ChangePasswordSerializer, TokenSerializer
)

logger = logging.getLogger(__name__)


class UserRegistrationView(APIView):
    """用户注册视图"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        """用户注册"""
        try:
            serializer = UserRegistrationSerializer(data=request.data)
            if serializer.is_valid():
                # 创建用户
                user = serializer.save()
                
                # 生成JWT token
                refresh = RefreshToken.for_user(user)
                token_data = {
                    'access': str(refresh.access_token),
                    'refresh': str(refresh),
                    'user': UserProfileSerializer(user).data
                }
                
                logger.info(f"新用户注册成功: {user.username}")
                return Response({
                    'message': '注册成功',
                    'data': token_data
                }, status=status.HTTP_201_CREATED)
            
            else:
                # 序列化器验证失败
                logger.warning(f"用户注册数据验证失败: {serializer.errors}")
                return Response({
                    'error': '注册数据验证失败',
                    'details': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            # 捕获所有异常并记录详细信息
            import traceback
            error_detail = traceback.format_exc()
            logger.error(f"用户注册过程中发生异常: {str(e)}")
            logger.error(f"异常详情: {error_detail}")
            
            return Response({
                'error': '注册失败，服务器内部错误',
                'detail': str(e) if request.user.is_staff else '请联系管理员'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class UserLoginView(APIView):
    """用户登录视图"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        """用户登录"""
        try:
            serializer = UserLoginSerializer(data=request.data)
            if serializer.is_valid():
                user = serializer.validated_data['user']
                
                # 生成JWT token
                refresh = RefreshToken.for_user(user)
                token_data = {
                    'access': str(refresh.access_token),
                    'refresh': str(refresh),
                    'user': UserProfileSerializer(user).data
                }
                
                logger.info(f"用户登录成功: {user.username}")
                return Response({
                    'message': '登录成功',
                    'data': token_data
                }, status=status.HTTP_200_OK)
            
            else:
                # 序列化器验证失败
                logger.warning(f"用户登录数据验证失败: {serializer.errors}")
                return Response({
                    'error': '登录数据验证失败',
                    'details': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            # 捕获所有异常并记录详细信息
            import traceback
            error_detail = traceback.format_exc()
            logger.error(f"用户登录过程中发生异常: {str(e)}")
            logger.error(f"异常详情: {error_detail}")
            
            return Response({
                'error': '登录失败，服务器内部错误',
                'detail': str(e) if request.user.is_staff else '请联系管理员'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class UserLogoutView(APIView):
    """用户登出视图"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        """用户登出"""
        try:
            refresh_token = request.data.get('refresh')
            if refresh_token:
                token = RefreshToken(refresh_token)
                token.blacklist()
            
            logger.info(f"用户登出成功: {request.user.username}")
            return Response({
                'message': '登出成功'
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.error(f"用户登出失败: {e}")
            return Response({
                'error': '登出失败'
            }, status=status.HTTP_400_BAD_REQUEST)


class UserProfileView(APIView):
    """用户资料视图"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """获取用户资料"""
        serializer = UserProfileSerializer(request.user)
        return Response({
            'data': serializer.data
        }, status=status.HTTP_200_OK)
    
    def put(self, request):
        """更新用户资料"""
        serializer = UserProfileSerializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            logger.info(f"用户资料更新成功: {request.user.username}")
            return Response({
                'message': '资料更新成功',
                'data': serializer.data
            }, status=status.HTTP_200_OK)
        
        return Response({
            'error': '资料更新失败',
            'details': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class ChangePasswordView(APIView):
    """修改密码视图"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        """修改密码"""
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            try:
                user = request.user
                user.set_password(serializer.validated_data['new_password'])
                user.save()
                
                logger.info(f"用户密码修改成功: {user.username}")
                return Response({
                    'message': '密码修改成功'
                }, status=status.HTTP_200_OK)
                
            except Exception as e:
                logger.error(f"密码修改失败: {e}")
                return Response({
                    'error': '密码修改失败，请稍后重试'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        return Response({
            'error': '密码修改数据验证失败',
            'details': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def verify_token(request):
    """验证Token有效性"""
    return Response({
        'message': 'Token有效',
        'user': UserProfileSerializer(request.user).data
    }, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([AllowAny])
def auth_status(request):
    """获取认证状态"""
    if request.user.is_authenticated:
        return Response({
            'authenticated': True,
            'user': UserProfileSerializer(request.user).data
        }, status=status.HTTP_200_OK)
    else:
        return Response({
            'authenticated': False,
            'user': None
        }, status=status.HTTP_200_OK)
