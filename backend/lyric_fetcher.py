"""
网络歌词与封面获取模块

支持多源获取：
1. 网易云音乐官方 API（最稳定）
2. 52vmy 歌词接口
3. Meting API（多实例备用）

特性：
- 自动重试与降级
- 严格 LRC 格式校验
- 封面 URL 提取
"""

import re
import requests
from typing import Optional, Tuple, List

# ========== 常量配置 ==========

# 请求头配置
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
NETEASE_HEADERS = {
    "User-Agent": USER_AGENT,
    "Referer": "https://music.163.com/",
}

# 请求超时配置（秒）
DEFAULT_TIMEOUT = 10
COVER_TIMEOUT = 8

# LRC 时间轴正则：匹配 [mm:ss] 或 [mm:ss.xx] 或 [mm:ss.xxx]
_LRC_TIME_TAG = re.compile(r"\[\d{1,2}:\d{2}(?:\.\d{2,3})?\]")

# Meting API 实例列表（按稳定性排序）
METING_BASES = [
    "https://metingapi.mo-app.cn",
    "https://api.injahow.cn/meting",
    "https://api.qijieya.cn/meting",
]


# ========== 辅助函数 ==========

def _is_lrc_content(text: str) -> bool:
    """
    判断文本是否为有效的 LRC 歌词内容。
    
    有效 LRC 必须：
    1. 非空
    2. 非 JSON 格式
    3. 包含时间轴标签 [mm:ss.xx]
    
    Args:
        text: 待检测的文本内容
    
    Returns:
        True 如果是有效 LRC，否则 False
    """
    if not text or not text.strip():
        return False
    
    t = text.strip()
    
    # 排除 JSON 响应
    if t.startswith("{"):
        return False
    
    # 排除纯数组响应（如 ["item1", "item2"]）
    if t.startswith("[") and ":" not in t[:80]:
        return False
    
    # 必须包含时间轴标签
    return bool(_LRC_TIME_TAG.search(text))


def _safe_request(
    url: str,
    params: dict = None,
    headers: dict = None,
    timeout: int = DEFAULT_TIMEOUT
) -> Optional[requests.Response]:
    """
    安全发送 HTTP GET 请求。
    
    Args:
        url: 请求 URL
        params: 查询参数
        headers: 请求头
        timeout: 超时时间
    
    Returns:
        Response 对象，失败返回 None
    """
    try:
        resp = requests.get(
            url,
            params=params,
            headers=headers or {"User-Agent": USER_AGENT},
            timeout=timeout
        )
        resp.raise_for_status()
        return resp
    except requests.exceptions.RequestException:
        return None


def _extract_cover_url(data: dict, keys: List[str] = None) -> Optional[str]:
    """
    从数据字典中提取封面 URL。
    
    Args:
        data: 包含封面信息的字典
        keys: 要尝试的键名列表
    
    Returns:
        有效的封面 URL，找不到返回 None
    """
    if keys is None:
        keys = ["picUrl", "pic", "picture"]
    
    for key in keys:
        url = data.get(key)
        if isinstance(url, str) and url.startswith("http"):
            return url
    
    # 尝试从嵌套的 album 中获取
    album = data.get("album", {})
    if isinstance(album, dict):
        for key in keys:
            url = album.get(key)
            if isinstance(url, str) and url.startswith("http"):
                return url
    
    return None


# ========== 歌词源实现 ==========

def _try_netease(keyword: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    源1：网易云音乐官方 API
    
    流程：搜索歌曲 -> 获取歌曲ID -> 获取歌词
    
    Args:
        keyword: 搜索关键词（歌名 或 歌名+歌手）
    
    Returns:
        (lrc_text, cover_url, error_message) 三元组
    """
    try:
        # Step 1: 搜索歌曲
        search_resp = _safe_request(
            "https://music.163.com/api/search/get/web",
            params={"s": keyword, "type": "1", "offset": "0", "limit": "10", "total": "true"},
            headers=NETEASE_HEADERS
        )
        if not search_resp:
            return None, None, "网易搜索请求失败"
        
        data = search_resp.json()
        songs = (data.get("result") or {}).get("songs")
        
        if not songs or not isinstance(songs, list):
            return None, None, "网易搜索无结果"
        
        first_song = songs[0]
        song_id = first_song.get("id")
        if not song_id:
            return None, None, "网易无歌曲ID"
        
        # Step 2: 提取封面 URL
        cover_url = _extract_cover_url(first_song)
        
        # Step 3: 获取歌词
        lyric_resp = _safe_request(
            "https://music.163.com/api/song/lyric",
            params={"id": str(song_id), "lv": "-1", "tv": "-1"},
            headers=NETEASE_HEADERS
        )
        if not lyric_resp:
            return None, cover_url, "网易歌词请求失败"
        
        lyric_data = lyric_resp.json()
        lrc_obj = lyric_data.get("lrc") or {}
        lrc = lrc_obj.get("lyric") if isinstance(lrc_obj, dict) else None
        
        if not lrc or not _is_lrc_content(lrc):
            return None, cover_url, "网易歌词为空或格式不符"
        
        return (lrc, cover_url, None)
        
    except requests.exceptions.RequestException as e:
        return None, None, f"网易请求失败: {str(e)[:80]}"
    except Exception as e:
        return None, None, f"网易解析异常: {str(e)[:80]}"


def _try_52vmy(keyword: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    源2：52vmy 歌词 API
    
    特点：
    - 直接返回 LRC 文本
    - 不提供封面
    - 支持 n=0/1 参数选择结果
    
    Args:
        keyword: 搜索关键词
    
    Returns:
        (lrc_text, None, error_message) - 此源不返回封面
    """
    for n in ("1", "0"):  # 尝试两种结果选择
        resp = _safe_request(
            "https://api.52vmy.cn/api/music/lrc",
            params={"msg": keyword, "n": n}
        )
        
        if not resp:
            continue
        
        text = (resp.text or "").strip()
        
        # 跳过空响应或 JSON 响应
        if not text or text.startswith("{") or text.startswith("["):
            continue
        
        # 校验是否为有效 LRC
        if _is_lrc_content(text):
            return (text, None, None)
    
    return None, None, "52vmy 无有效歌词"


def _try_meting(keyword: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    源3：Meting API（多实例）
    
    特点：
    - 支持多个 API 实例自动切换
    - 可返回歌词和封面
    - 基于网易云音乐数据
    - 遍历多个搜索结果以找到有效 LRC
    
    Args:
        keyword: 搜索关键词
    
    Returns:
        (lrc_text, cover_url, error_message) 三元组
    """
    for base_url in METING_BASES:
        base = base_url.rstrip("/") + "/"
        
        try:
            # Step 1: 搜索歌曲
            search_resp = _safe_request(
                base,
                params={"server": "netease", "type": "search", "id": "0", "keyword": keyword},
                timeout=12
            )
            
            if not search_resp:
                continue
            
            data = search_resp.json()
            if not isinstance(data, list) or len(data) == 0:
                continue
            
            # Step 2: 遍历前 10 个搜索结果，尝试获取有效 LRC
            for song in data[:10]:
                cover_url = song.get("pic")
                lrc_url = song.get("lrc")
                
                if not lrc_url:
                    continue
                
                # Step 3: 获取歌词内容
                lyric_resp = _safe_request(lrc_url, timeout=8)
                
                if not lyric_resp:
                    continue
                
                lrc_text = (lyric_resp.text or "").strip()
                
                # 跳过错误响应
                if lrc_text.startswith("{"):
                    continue
                
                # 找到有效 LRC 时间标签的歌词
                if _is_lrc_content(lrc_text):
                    return (lrc_text, cover_url, None)
                
        except Exception:
            continue
    
    return None, None, "Meting 无有效歌词"


# ========== 主入口函数 ==========

def fetch_lyric_and_cover(
    keyword: str,
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    根据关键词获取 LRC 歌词与封面 URL。
    
    按以下顺序尝试多个歌词源，直到成功为止：
    1. 网易云音乐官方 API（最稳定，推荐）
    2. 52vmy 歌词接口（备用，无封面）
    3. Meting API 多实例（最终备用）
    
    Args:
        keyword: 搜索关键词，建议格式为 "歌名 歌手"
    
    Returns:
        (lrc_text, cover_url, error_message) 三元组
        - 成功时：(歌词文本, 封面URL或None, None)
        - 失败时：(None, None, 错误信息)
    
    Example:
        >>> lrc, cover, err = fetch_lyric_and_cover("稻香 周杰伦")
        >>> if lrc:
        ...     print(f"获取成功，封面: {cover or '无'}")
    """
    keyword = (keyword or "").strip()
    if not keyword:
        return None, None, "歌名为空"

    last_error = "未找到歌词或网络不可用"
    
    # 定义歌词源及其处理函数
    sources = [
        ("网易云音乐", _try_netease),
        ("52vmy", _try_52vmy),
        ("Meting", _try_meting),
    ]

    for source_name, fetch_func in sources:
        lrc, cover, err = fetch_func(keyword)
        if lrc:
            return (lrc, cover, None)
        if err:
            last_error = f"[{source_name}] {err}"

    return None, None, last_error


def fetch_cover_only(keyword: str) -> Optional[str]:
    """
    仅获取封面 URL（不获取歌词）。
    
    用于歌词来自无封面源（如 52vmy）时的补充获取。
    
    Args:
        keyword: 搜索关键词
    
    Returns:
        封面图片 URL，失败返回 None
    """
    keyword = (keyword or "").strip()
    if not keyword:
        return None
    
    # 优先使用网易云音乐
    resp = _safe_request(
        "https://music.163.com/api/search/get/web",
        params={"s": keyword, "type": "1", "offset": "0", "limit": "5", "total": "true"},
        headers=NETEASE_HEADERS,
        timeout=COVER_TIMEOUT
    )
    
    if resp:
        try:
            songs = (resp.json().get("result") or {}).get("songs")
            if songs and isinstance(songs, list):
                cover_url = _extract_cover_url(songs[0])
                if cover_url:
                    return cover_url
        except Exception:
            pass
    
    # 备用：Meting API
    for base_url in METING_BASES:
        base = base_url.rstrip("/") + "/"
        resp = _safe_request(
            base,
            params={"server": "netease", "type": "search", "id": "0", "keyword": keyword},
            timeout=COVER_TIMEOUT
        )
        
        if not resp:
            continue
        
        try:
            data = resp.json()
            if not isinstance(data, list) or len(data) == 0:
                continue
            
            first = data[0]
            cover_url = _extract_cover_url(first, ["pic", "picture", "picUrl"])
            
            # 备用：从 pic_str 构造
            if not cover_url and first.get("pic_str"):
                cover_url = f"https://p4.music.126.net/{first['pic_str']}/default.jpg"
            
            if cover_url:
                return cover_url
        except Exception:
            continue
    
    return None


# ========== 兼容性接口 ==========

def fetch_lrc_by_keyword(keyword: str) -> Tuple[Optional[str], Optional[str]]:
    """
    兼容旧接口：仅返回歌词（不返回封面）。
    
    Args:
        keyword: 搜索关键词
    
    Returns:
        (lrc_text, error_message) 二元组
    """
    lrc, _, err = fetch_lyric_and_cover(keyword)
    return (lrc, err)


# ========== 工具函数 ==========

def sanitize_filename(name: str) -> str:
    """
    清理文件名，移除非法字符。
    
    移除的字符：< > : " / \\ | ? *
    
    Args:
        name: 原始文件名
    
    Returns:
        安全的文件名（最长 200 字符），如果输入为空则返回空字符串
    """
    if not name:
        return ""
    
    # 替换非法字符为下划线
    safe_name = re.sub(r'[<>:"/\\|?*]', "_", name)
    
    # 限制长度
    return safe_name[:200]
