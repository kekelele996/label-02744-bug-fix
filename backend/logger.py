# 统一日志配置模块
# 提供结构化日志记录，支持不同级别和格式

import logging
import sys
from datetime import datetime
from typing import Optional


class ColoredFormatter(logging.Formatter):
    """带颜色的日志格式化器（仅终端输出）"""
    
    # ANSI 颜色代码
    COLORS = {
        'DEBUG': '\033[36m',     # 青色
        'INFO': '\033[32m',      # 绿色
        'WARNING': '\033[33m',   # 黄色
        'ERROR': '\033[31m',     # 红色
        'CRITICAL': '\033[35m',  # 紫色
    }
    RESET = '\033[0m'

    def format(self, record):
        # 添加颜色
        color = self.COLORS.get(record.levelname, '')
        record.levelname_colored = f"{color}{record.levelname}{self.RESET}"
        return super().format(record)


def setup_logger(
    name: str = 'lrc-player',
    level: int = logging.INFO,
    log_file: Optional[str] = None
) -> logging.Logger:
    """
    配置并返回日志记录器
    
    Args:
        name: 日志记录器名称
        level: 日志级别
        log_file: 可选的日志文件路径
    
    Returns:
        配置好的 Logger 实例
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # 避免重复添加处理器
    if logger.handlers:
        return logger
    
    # 控制台处理器（带颜色）
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_format = ColoredFormatter(
        '%(asctime)s | %(levelname_colored)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    console_handler.setFormatter(console_format)
    logger.addHandler(console_handler)
    
    # 文件处理器（如果指定）
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(level)
        file_format = logging.Formatter(
            '%(asctime)s | %(levelname)s | %(name)s | %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(file_format)
        logger.addHandler(file_handler)
    
    return logger


# 默认日志记录器实例
logger = setup_logger()


def log_request(method: str, path: str, status: int, duration_ms: float):
    """记录 HTTP 请求日志"""
    level = logging.INFO if status < 400 else logging.WARNING
    logger.log(level, f"{method} {path} -> {status} ({duration_ms:.1f}ms)")


def log_error(error: Exception, context: str = ''):
    """记录错误日志"""
    msg = f"{context}: {type(error).__name__}: {str(error)}" if context else f"{type(error).__name__}: {str(error)}"
    logger.error(msg)


def log_download(keyword: str, success: bool, source: str = '', message: str = ''):
    """记录歌词下载日志"""
    if success:
        logger.info(f"歌词下载成功: '{keyword}' (来源: {source})")
    else:
        logger.warning(f"歌词下载失败: '{keyword}' - {message}")
