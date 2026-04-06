# 统一错误处理模块
# 定义自定义异常类和错误响应生成器

from typing import Tuple, Dict, Any, Optional
from flask import jsonify


# ========== 自定义异常类 ==========

class AppError(Exception):
    """应用基础异常类"""
    
    def __init__(self, message: str, code: int = 500, details: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details


class NotFoundError(AppError):
    """资源不存在异常"""
    
    def __init__(self, resource: str, identifier: str = ''):
        msg = f"{resource}不存在" if not identifier else f"{resource} '{identifier}' 不存在"
        super().__init__(msg, code=404)


class ValidationError(AppError):
    """请求参数验证异常"""
    
    def __init__(self, message: str):
        super().__init__(message, code=400)


class ExternalAPIError(AppError):
    """外部 API 调用异常"""
    
    def __init__(self, api_name: str, original_error: str = ''):
        msg = f"{api_name}请求失败"
        details = original_error[:100] if original_error else None
        super().__init__(msg, code=502, details=details)


# ========== 错误响应生成 ==========

def error_response(
    message: str,
    code: int = 500,
    details: Optional[str] = None
) -> Tuple[Dict[str, Any], int]:
    """
    生成统一的错误响应
    
    Args:
        message: 错误消息
        code: HTTP 状态码
        details: 详细错误信息（可选）
    
    Returns:
        (响应体字典, HTTP 状态码)
    """
    response = {
        'error': message,
        'code': code,
    }
    if details:
        response['details'] = details
    return jsonify(response), code


def handle_app_error(error: AppError) -> Tuple[Dict[str, Any], int]:
    """处理应用自定义异常"""
    return error_response(error.message, error.code, error.details)


# ========== 错误消息常量 ==========

class ErrorMessages:
    """错误消息常量"""
    
    FILE_NOT_FOUND = "文件不存在"
    INVALID_FORMAT = "文件格式不支持"
    NO_LYRICS = "暂无歌词"
    LYRICS_PARSE_ERROR = "歌词解析失败"
    EMPTY_REQUEST = "请求参数为空"
    EMPTY_SONG_NAME = "歌名为空"
    DOWNLOAD_FAILED = "下载失败"
    NETWORK_ERROR = "网络请求失败"
    INTERNAL_ERROR = "服务器内部错误"


# ========== 安全的异常信息提取 ==========

def safe_error_message(error: Exception, max_length: int = 100) -> str:
    """
    安全地提取异常信息（限制长度，避免敏感信息泄露）
    
    Args:
        error: 异常对象
        max_length: 最大消息长度
    
    Returns:
        安全的错误消息字符串
    """
    msg = getattr(error, 'message', None) or str(error)
    if len(msg) > max_length:
        msg = msg[:max_length] + '...'
    return msg
