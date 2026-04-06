# LRC 播放器前端 - Nginx 静态服务
FROM nginx:alpine

# 复制 Nginx 配置
COPY nginx.conf /etc/nginx/conf.d/default.conf

# 复制静态文件
COPY index.html /usr/share/nginx/html/
COPY css/ /usr/share/nginx/html/css/
COPY js/ /usr/share/nginx/html/js/

# 复制启动脚本
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# 健康检查所需工具（alpine 默认有 wget）
RUN apk add --no-cache wget

EXPOSE 80
ENTRYPOINT ["/entrypoint.sh"]
