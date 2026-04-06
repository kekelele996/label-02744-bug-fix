# LRC 解析：将 LRC 文本解析为时间轴列表，供前端同步高亮
import re
from typing import List, Dict, Any

def parse_lrc(lrc_text: str) -> List[Dict[str, Any]]:
    """
    解析 LRC 文本，返回按时间排序的列表 [{ "time": 秒数, "text": "歌词" }, ...]
    支持 [mm:ss.xx] 或 [mm:ss] 格式；忽略 [ar:xxx] 等元数据行（或合并到第一句时间）
    """
    if not lrc_text or not lrc_text.strip():
        return []
    lines = []
    # 单行可能含多个时间标签，如 [00:12.00][00:45.00] 歌词
    time_tag = re.compile(r"\[(\d{1,2}):(\d{2})(?:\.(\d{2,3}))?\]")
    for raw in lrc_text.strip().splitlines():
        raw = raw.strip()
        if not raw:
            continue
        rest = raw
        times = []
        while True:
            m = time_tag.match(rest)
            if not m:
                break
            minu, sec, cent = m.group(1), m.group(2), m.group(3) or "0"
            if len(cent) == 2:
                cent = cent + "0"
            elif len(cent) > 3:
                cent = cent[:3]
            t = int(minu) * 60 + int(sec) + int(cent) / 1000.0
            times.append(t)
            rest = rest[m.end() :]
        if not times:
            # 元数据行 [ar:xxx]、[ti:xxx] 等，跳过或附到 0
            if rest.startswith("["):
                continue
        text = rest.strip()
        for t in times:
            lines.append({"time": round(t, 2), "text": text})
    lines.sort(key=lambda x: x["time"])
    return lines
