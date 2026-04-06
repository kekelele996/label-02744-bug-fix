# LRC 播放器后端 - Python Flask API
FROM python:3.11-slim

# 元数据
LABEL maintainer="LRC Player"
LABEL description="Local Music LRC Player Backend API"
LABEL version="1.0"

# 设置工作目录
WORKDIR /app

# 设置环境变量
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# 安装依赖（先复制 requirements.txt 利用 Docker 缓存）
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 创建数据目录
RUN mkdir -p /data/music /data/lyrics /data/covers

# 暴露端口
EXPOSE 5000

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/api/tracks', timeout=5)" || exit 1

# 启动命令
CMD ["python", "app.py"]
