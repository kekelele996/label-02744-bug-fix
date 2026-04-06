# 后端配置：从环境变量读取，供挂载目录与歌词/封面下载使用
import os

MUSIC_DIR = os.environ.get("MUSIC_DIR", "/data/music")
LRC_DIR = os.environ.get("LRC_DIR", "/data/lyrics")
COVER_DIR = os.environ.get("COVER_DIR", "/data/covers")
# 允许的音频扩展名
AUDIO_EXTENSIONS = {".mp3", ".wav", ".flac", ".m4a", ".ogg"}

def ensure_dirs():
    os.makedirs(MUSIC_DIR, exist_ok=True)
    os.makedirs(LRC_DIR, exist_ok=True)
    os.makedirs(COVER_DIR, exist_ok=True)
