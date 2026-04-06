# Flask 入口：歌单、音频流、封面、LRC 解析、批量下载歌词+封面 API
import os
import time
import requests
from flask import Flask, send_file, jsonify, request, make_response
from config import MUSIC_DIR, LRC_DIR, COVER_DIR, AUDIO_EXTENSIONS, ensure_dirs
from lrc_parser import parse_lrc
from lyric_fetcher import fetch_lyric_and_cover, fetch_cover_only, sanitize_filename, NETEASE_HEADERS
from logger import logger, log_request, log_error, log_download
from errors import (
    AppError, NotFoundError, ValidationError, ExternalAPIError,
    error_response, handle_app_error, ErrorMessages, safe_error_message
)

app = Flask(__name__)


# ========== 请求日志中间件 ==========
@app.before_request
def before_request_handler():
    """请求前处理：记录开始时间，处理 CORS 预检"""
    request.start_time = time.time()
    
    # CORS 预检请求处理
    if request.method == "OPTIONS":
        resp = make_response("", 204)
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
        return resp


@app.after_request
def after_request_handler(resp):
    """请求后处理：添加 CORS 头，记录请求日志"""
    # CORS 响应头
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    
    # 记录请求日志
    if hasattr(request, 'start_time'):
        duration_ms = (time.time() - request.start_time) * 1000
        log_request(request.method, request.path, resp.status_code, duration_ms)
    
    return resp


# ========== 全局错误处理器 ==========
@app.errorhandler(AppError)
def handle_custom_error(error):
    """处理自定义应用异常"""
    log_error(error, f"API {request.path}")
    return handle_app_error(error)


@app.errorhandler(404)
def handle_not_found(error):
    """处理 404 错误"""
    return error_response(ErrorMessages.FILE_NOT_FOUND, 404)


@app.errorhandler(500)
def handle_internal_error(error):
    """处理 500 错误"""
    log_error(error, "Internal Server Error")
    return error_response(ErrorMessages.INTERNAL_ERROR, 500)


# 确保目录存在
ensure_dirs()
logger.info(f"服务初始化完成 | 音乐目录: {MUSIC_DIR} | 歌词目录: {LRC_DIR} | 封面目录: {COVER_DIR}")

def _scan_tracks():
    """扫描 MUSIC_DIR 下音频文件，在 LRC_DIR 查同名 .lrc、在 COVER_DIR 查同名封面，返回列表。"""
    tracks = []
    if not os.path.isdir(MUSIC_DIR):
        return tracks
    for name in sorted(os.listdir(MUSIC_DIR)):
        base, ext = os.path.splitext(name)
        if ext.lower() not in AUDIO_EXTENSIONS:
            continue
        lrc_name = base + ".lrc"
        lrc_path = os.path.join(LRC_DIR, lrc_name)
        has_lrc = os.path.isfile(lrc_path)
        # 封面支持 .jpg / .png
        has_cover = (
            os.path.isfile(os.path.join(COVER_DIR, base + ".jpg"))
            or os.path.isfile(os.path.join(COVER_DIR, base + ".png"))
        )
        rel = name
        tracks.append({
            "id": rel,
            "name": base,
            "filename": name,
            "hasLrc": has_lrc,
            "hasCover": has_cover,
        })
    return tracks

@app.route("/api/tracks", methods=["GET"])
def api_tracks():
    """歌单/文件列表：扫描音乐与 LRC 是否存在。"""
    try:
        tracks = _scan_tracks()
        logger.info(f"歌单扫描完成，共 {len(tracks)} 首曲目")
        return jsonify({"tracks": tracks})
    except Exception as e:
        log_error(e, "扫描歌单失败")
        return jsonify({"error": safe_error_message(e), "tracks": []}), 500

@app.route("/api/audio/<path:filename>", methods=["GET"])
def api_audio(filename):
    """音频流或下载：供前端 <audio src> 使用。"""
    path = os.path.join(MUSIC_DIR, filename)
    ext = os.path.splitext(filename)[1].lower()
    
    if not os.path.isfile(path):
        logger.warning(f"音频文件不存在: {filename}")
        return jsonify({"error": ErrorMessages.FILE_NOT_FOUND}), 404
    
    if ext not in AUDIO_EXTENSIONS:
        logger.warning(f"不支持的音频格式: {ext}")
        return jsonify({"error": ErrorMessages.INVALID_FORMAT}), 404
    
    return send_file(path, as_attachment=False, download_name=filename)


@app.route("/api/cover/<path:filename>", methods=["GET"])
def api_cover(filename):
    """封面图：按曲目文件名取同名 .jpg/.png（如 歌名.mp3 -> 歌名.jpg）。"""
    base, ext = os.path.splitext(filename)
    if ext.lower() in AUDIO_EXTENSIONS:
        pass  # base 已是曲目名
    else:
        base = filename
    for suf in (".jpg", ".jpeg", ".png"):
        path = os.path.join(COVER_DIR, base + suf)
        if os.path.isfile(path):
            return send_file(path, as_attachment=False, mimetype="image/jpeg" if "jpeg" in suf or "jpg" in suf else "image/png")
    return jsonify({"error": "暂无封面"}), 404

@app.route("/api/lyric/<path:filename>", methods=["GET"])
def api_lyric(filename):
    """LRC 解析接口：按曲目 id（文件名）取同名的 .lrc，返回时间轴列表。"""
    base, ext = os.path.splitext(filename)
    if ext.lower() in AUDIO_EXTENSIONS:
        lrc_name = base + ".lrc"
    else:
        lrc_name = filename if filename.endswith(".lrc") else filename + ".lrc"
    lrc_path = os.path.join(LRC_DIR, lrc_name)
    
    if not os.path.isfile(lrc_path):
        logger.debug(f"歌词文件不存在: {lrc_name}")
        return jsonify({"lines": [], "message": ErrorMessages.NO_LYRICS}), 200
    
    try:
        with open(lrc_path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
        lines = parse_lrc(text)
        
        if lines:
            logger.debug(f"歌词解析成功: {lrc_name}，共 {len(lines)} 行")
            msg = None
        else:
            logger.warning(f"歌词文件无有效时间轴: {lrc_name}")
            msg = "歌词文件无有效时间轴，请重新下载歌词"
        
        return jsonify({"lines": lines, "message": msg})
    except Exception as e:
        log_error(e, f"歌词解析失败: {lrc_name}")
        return jsonify({
            "error": safe_error_message(e),
            "lines": [],
            "message": ErrorMessages.LYRICS_PARSE_ERROR
        }), 500

def _download_cover(url: str, save_path: str, retries: int = 2) -> bool:
    """
    将封面 URL 下载到本地路径。
    
    Args:
        url: 封面图片 URL
        save_path: 保存路径
        retries: 重试次数
    
    Returns:
        下载成功返回 True，否则 False
    """
    headers = dict(NETEASE_HEADERS)
    # 网易图床需带 Referer
    if "music.163.com" in url or "126.net" in url or "y.music.126.net" in url:
        headers.setdefault("Referer", "https://music.163.com/")
    
    for attempt in range(max(1, retries + 1)):
        try:
            r = requests.get(url, timeout=15, headers=headers, allow_redirects=True)
            r.raise_for_status()
            content = r.content
            
            # 验证内容有效性
            if not content or len(content) < 100:
                logger.debug(f"封面内容过小，跳过: {len(content) if content else 0} bytes")
                continue
            
            with open(save_path, "wb") as f:
                f.write(content)
            logger.debug(f"封面下载成功: {save_path}")
            return True
            
        except requests.exceptions.RequestException as e:
            logger.debug(f"封面下载失败 (尝试 {attempt + 1}/{retries + 1}): {safe_error_message(e)}")
            if attempt == retries:
                return False
        except Exception as e:
            log_error(e, "封面保存失败")
            return False
    return False


def _save_cover_for_track(keyword: str, cover_url: str, base_name: str) -> bool:
    """
    为指定曲目保存封面图片。
    
    Args:
        keyword: 搜索关键词（用于备用搜索）
        cover_url: 已获取的封面 URL（可为 None）
        base_name: 曲目基础名称（不含扩展名）
    
    Returns:
        保存成功返回 True
    """
    # 尝试使用已有的封面 URL
    if cover_url:
        for suffix in (".jpg", ".png"):
            save_path = os.path.join(COVER_DIR, base_name + suffix)
            if _download_cover(cover_url, save_path):
                return True
    
    # 备用：单独搜索封面
    fallback_url = fetch_cover_only(keyword)
    if fallback_url:
        for suffix in (".jpg", ".png"):
            save_path = os.path.join(COVER_DIR, base_name + suffix)
            if _download_cover(fallback_url, save_path):
                return True
    
    logger.debug(f"未能获取封面: {base_name}")
    return False


@app.route("/api/lyrics/download", methods=["POST"])
def api_lyrics_download():
    """
    批量下载网络歌词与封面。
    请求体: { 
        "items": [ { "name": "歌名", "artist": "歌手", "trackId": "音频文件名" }, ... ],
        "returnContent": true/false  // 是否返回歌词内容供前端下载到用户电脑
    }
    保存到 LRC_DIR 与 COVER_DIR；若提供 trackId，则以曲目同名保存 .lrc 和封面图。
    若 returnContent=true，则额外返回歌词内容和文件名供前端触发浏览器下载。
    """
    data = request.get_json(force=True, silent=True) or {}
    items = data.get("items") or []
    return_content = data.get("returnContent", False)
    
    if not items:
        logger.warning("批量下载请求：items 为空")
        return jsonify({"error": ErrorMessages.EMPTY_REQUEST, "results": []}), 400
    
    logger.info(f"开始批量下载，共 {len(items)} 首曲目，returnContent={return_content}")
    results = []
    success_count = 0
    fail_count = 0
    
    for item in items:
        name = (item.get("name") or "").strip()
        artist = (item.get("artist") or "").strip()
        track_id = (item.get("trackId") or "").strip()
        keyword = f"{name} {artist}".strip() if artist else name
        
        # 验证歌名
        if not keyword:
            results.append({
                "keyword": "",
                "success": False,
                "message": ErrorMessages.EMPTY_SONG_NAME
            })
            fail_count += 1
            continue
        
        # 获取歌词和封面
        lrc_text, cover_url, err = fetch_lyric_and_cover(keyword)
        
        if err or not lrc_text:
            log_download(keyword, False, message=err or "未获取到歌词")
            results.append({
                "keyword": keyword,
                "success": False,
                "message": err or "未获取到歌词"
            })
            fail_count += 1
            continue
        
        try:
            # 保存歌词文件到服务器
            base = None
            if track_id and os.path.splitext(track_id)[1].lower() in AUDIO_EXTENSIONS:
                base = os.path.splitext(track_id)[0]
                lrc_path = os.path.join(LRC_DIR, base + ".lrc")
                with open(lrc_path, "w", encoding="utf-8") as f:
                    f.write(lrc_text)
            
            # 同时保存一份以歌名命名的副本
            safe_name = sanitize_filename(name)
            safe_artist = sanitize_filename(artist)
            fname = f"{safe_name}-{safe_artist}.lrc" if safe_artist else f"{safe_name}.lrc"
            fpath = os.path.join(LRC_DIR, fname)
            with open(fpath, "w", encoding="utf-8") as f:
                f.write(lrc_text)
            
            # 下载封面
            if base:
                _save_cover_for_track(keyword, cover_url, base)
            
            log_download(keyword, True, source="网络")
            
            # 构建结果
            result = {
                "keyword": keyword,
                "success": True,
                "path": (base or "") + ".lrc",
                "filename": fname,
                "message": "已保存"
            }
            
            # 如果需要返回内容供前端下载
            if return_content:
                result["content"] = lrc_text
            
            results.append(result)
            success_count += 1
            
        except Exception as e:
            log_error(e, f"保存歌词失败: {keyword}")
            results.append({
                "keyword": keyword,
                "success": False,
                "message": safe_error_message(e)
            })
            fail_count += 1
    
    logger.info(f"批量下载完成: 成功 {success_count}，失败 {fail_count}")
    return jsonify({"results": results})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    
    # 启动日志
    logger.info("=" * 60)
    logger.info("Startup Success - LRC 播放器后端服务")
    logger.info("=" * 60)
    logger.info(f"Backend API: http://localhost:{port}")
    logger.info(f"Music dir:   {MUSIC_DIR}")
    logger.info(f"LRC dir:     {LRC_DIR}")
    logger.info(f"Cover dir:   {COVER_DIR}")
    logger.info(f"Debug mode:  {debug_mode}")
    logger.info("=" * 60)
    
    app.run(host="0.0.0.0", port=port, debug=debug_mode)
