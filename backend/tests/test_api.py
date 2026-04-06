# API 集成测试
import pytest
import json
import sys
import os
import tempfile
import shutil

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(scope="module")
def temp_dirs():
    """创建临时测试目录"""
    base = tempfile.mkdtemp()
    music_dir = os.path.join(base, "music")
    lrc_dir = os.path.join(base, "lyrics")
    cover_dir = os.path.join(base, "covers")
    os.makedirs(music_dir)
    os.makedirs(lrc_dir)
    os.makedirs(cover_dir)
    
    yield {
        "base": base,
        "music": music_dir,
        "lrc": lrc_dir,
        "cover": cover_dir
    }
    
    # 清理
    shutil.rmtree(base, ignore_errors=True)


@pytest.fixture(scope="module")
def app_client(temp_dirs):
    """创建测试客户端"""
    # 设置环境变量
    os.environ["MUSIC_DIR"] = temp_dirs["music"]
    os.environ["LRC_DIR"] = temp_dirs["lrc"]
    os.environ["COVER_DIR"] = temp_dirs["cover"]
    
    # 重新导入以应用新配置
    import importlib
    import config
    importlib.reload(config)
    
    from app import app
    app.config["TESTING"] = True
    
    with app.test_client() as client:
        yield client


class TestTracksAPI:
    """歌曲列表 API 测试"""

    def test_empty_tracks(self, app_client):
        """测试空歌单返回"""
        response = app_client.get("/api/tracks")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert "tracks" in data
        assert isinstance(data["tracks"], list)

    def test_tracks_with_files(self, app_client, temp_dirs):
        """测试有音频文件时的歌单"""
        # 创建测试音频文件（空文件模拟）
        test_mp3 = os.path.join(temp_dirs["music"], "测试歌曲.mp3")
        with open(test_mp3, "wb") as f:
            f.write(b"fake mp3 content")
        
        response = app_client.get("/api/tracks")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert len(data["tracks"]) >= 1
        
        track = data["tracks"][0]
        assert "id" in track
        assert "name" in track
        assert "filename" in track
        assert "hasLrc" in track
        assert "hasCover" in track

    def test_tracks_with_lrc(self, app_client, temp_dirs):
        """测试歌曲关联 LRC 文件检测"""
        # 创建对应的 LRC 文件
        lrc_file = os.path.join(temp_dirs["lrc"], "测试歌曲.lrc")
        with open(lrc_file, "w", encoding="utf-8") as f:
            f.write("[00:05.00]测试歌词")
        
        response = app_client.get("/api/tracks")
        data = json.loads(response.data)
        
        # 查找测试歌曲
        test_track = None
        for t in data["tracks"]:
            if t["name"] == "测试歌曲":
                test_track = t
                break
        
        assert test_track is not None
        assert test_track["hasLrc"] == True


class TestLyricAPI:
    """歌词 API 测试"""

    def test_lyric_not_found(self, app_client):
        """测试歌词不存在时的响应"""
        response = app_client.get("/api/lyric/不存在的歌曲.mp3")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["lines"] == []
        assert "message" in data

    def test_lyric_exists(self, app_client, temp_dirs):
        """测试歌词存在时的解析"""
        # 创建 LRC 文件
        lrc_content = """[00:05.00]第一句歌词
[00:10.00]第二句歌词
[00:15.00]第三句歌词"""
        lrc_file = os.path.join(temp_dirs["lrc"], "有歌词的歌.lrc")
        with open(lrc_file, "w", encoding="utf-8") as f:
            f.write(lrc_content)
        
        response = app_client.get("/api/lyric/有歌词的歌.mp3")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert len(data["lines"]) == 3
        assert data["lines"][0]["time"] == 5.0
        assert data["lines"][0]["text"] == "第一句歌词"


class TestAudioAPI:
    """音频流 API 测试"""

    def test_audio_not_found(self, app_client):
        """测试音频文件不存在"""
        response = app_client.get("/api/audio/不存在.mp3")
        assert response.status_code == 404

    def test_audio_invalid_format(self, app_client, temp_dirs):
        """测试非音频格式被拒绝"""
        # 创建非音频文件
        txt_file = os.path.join(temp_dirs["music"], "test.txt")
        with open(txt_file, "w") as f:
            f.write("not audio")
        
        response = app_client.get("/api/audio/test.txt")
        assert response.status_code == 404


class TestCoverAPI:
    """封面 API 测试"""

    def test_cover_not_found(self, app_client):
        """测试封面不存在"""
        response = app_client.get("/api/cover/不存在.mp3")
        assert response.status_code == 404

    def test_cover_exists(self, app_client, temp_dirs):
        """测试封面存在时的返回"""
        # 创建测试封面（1x1 像素的 JPEG）
        cover_file = os.path.join(temp_dirs["cover"], "有封面的歌.jpg")
        # 最小有效 JPEG
        jpeg_bytes = bytes([
            0xFF, 0xD8, 0xFF, 0xE0, 0x00, 0x10, 0x4A, 0x46, 0x49, 0x46, 0x00, 0x01,
            0x01, 0x00, 0x00, 0x01, 0x00, 0x01, 0x00, 0x00, 0xFF, 0xDB, 0x00, 0x43,
            0x00, 0x08, 0x06, 0x06, 0x07, 0x06, 0x05, 0x08, 0x07, 0x07, 0x07, 0x09,
            0x09, 0x08, 0x0A, 0x0C, 0x14, 0x0D, 0x0C, 0x0B, 0x0B, 0x0C, 0x19, 0x12,
            0x13, 0x0F, 0x14, 0x1D, 0x1A, 0x1F, 0x1E, 0x1D, 0x1A, 0x1C, 0x1C, 0x20,
            0x24, 0x2E, 0x27, 0x20, 0x22, 0x2C, 0x23, 0x1C, 0x1C, 0x28, 0x37, 0x29,
            0x2C, 0x30, 0x31, 0x34, 0x34, 0x34, 0x1F, 0x27, 0x39, 0x3D, 0x38, 0x32,
            0x3C, 0x2E, 0x33, 0x34, 0x32, 0xFF, 0xC0, 0x00, 0x0B, 0x08, 0x00, 0x01,
            0x00, 0x01, 0x01, 0x01, 0x11, 0x00, 0xFF, 0xC4, 0x00, 0x1F, 0x00, 0x00,
            0x01, 0x05, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x00, 0x00, 0x00, 0x00,
            0x00, 0x00, 0x00, 0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08,
            0x09, 0x0A, 0x0B, 0xFF, 0xC4, 0x00, 0xB5, 0x10, 0x00, 0x02, 0x01, 0x03,
            0x03, 0x02, 0x04, 0x03, 0x05, 0x05, 0x04, 0x04, 0x00, 0x00, 0x01, 0x7D,
            0xFF, 0xD9
        ])
        with open(cover_file, "wb") as f:
            f.write(jpeg_bytes)
        
        response = app_client.get("/api/cover/有封面的歌.mp3")
        assert response.status_code == 200
        assert "image" in response.content_type


class TestBatchDownloadAPI:
    """批量下载 API 测试"""

    def test_empty_items(self, app_client):
        """测试空请求"""
        response = app_client.post(
            "/api/lyrics/download",
            data=json.dumps({"items": []}),
            content_type="application/json"
        )
        assert response.status_code == 400

    def test_missing_items(self, app_client):
        """测试缺少 items 字段"""
        response = app_client.post(
            "/api/lyrics/download",
            data=json.dumps({}),
            content_type="application/json"
        )
        assert response.status_code == 400

    def test_empty_name(self, app_client):
        """测试歌名为空"""
        response = app_client.post(
            "/api/lyrics/download",
            data=json.dumps({"items": [{"name": "", "artist": ""}]}),
            content_type="application/json"
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert len(data["results"]) == 1
        assert data["results"][0]["success"] == False


class TestCORS:
    """CORS 跨域测试"""

    def test_cors_headers(self, app_client):
        """测试 CORS 响应头"""
        response = app_client.get("/api/tracks")
        assert "Access-Control-Allow-Origin" in response.headers

    def test_options_preflight(self, app_client):
        """测试 OPTIONS 预检请求"""
        response = app_client.options("/api/tracks")
        assert response.status_code == 204
        assert "Access-Control-Allow-Methods" in response.headers


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
