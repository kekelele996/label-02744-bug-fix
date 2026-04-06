# 歌词获取模块单元测试
import pytest
import sys
import os

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lyric_fetcher import (
    _is_lrc_content,
    sanitize_filename,
    fetch_lyric_and_cover,
    fetch_cover_only,
)


class TestIsLrcContent:
    """LRC 内容校验测试"""

    def test_empty_content(self):
        """测试空内容"""
        assert _is_lrc_content("") == False
        assert _is_lrc_content(None) == False
        assert _is_lrc_content("   ") == False

    def test_valid_lrc(self):
        """测试有效 LRC 内容"""
        valid_lrc = "[00:05.00]这是歌词"
        assert _is_lrc_content(valid_lrc) == True

    def test_multiple_timestamps(self):
        """测试多时间标签"""
        lrc = """[00:05.00]第一句
[00:10.00]第二句"""
        assert _is_lrc_content(lrc) == True

    def test_json_content_rejected(self):
        """测试 JSON 内容被拒绝"""
        json_content = '{"error": "not found"}'
        assert _is_lrc_content(json_content) == False

    def test_array_json_rejected(self):
        """测试数组 JSON 被拒绝"""
        array_json = '["item1", "item2"]'
        assert _is_lrc_content(array_json) == False

    def test_metadata_only_rejected(self):
        """测试纯元数据被拒绝（无时间轴）"""
        metadata = "[ar:歌手]\n[ti:歌名]"
        assert _is_lrc_content(metadata) == False

    def test_different_timestamp_formats(self):
        """测试不同时间戳格式"""
        # [mm:ss.xx]
        assert _is_lrc_content("[01:30.50]歌词") == True
        # [mm:ss]
        assert _is_lrc_content("[01:30]歌词") == True
        # [m:ss.xxx]
        assert _is_lrc_content("[1:30.500]歌词") == True


class TestSanitizeFilename:
    """文件名清理测试"""

    def test_normal_filename(self):
        """测试正常文件名"""
        assert sanitize_filename("正常歌名") == "正常歌名"

    def test_special_characters(self):
        """测试特殊字符被替换"""
        assert "<" not in sanitize_filename("歌名<非法>")
        assert ">" not in sanitize_filename("歌名<非法>")
        assert "/" not in sanitize_filename("歌名/斜杠")
        assert "\\" not in sanitize_filename("歌名\\反斜杠")
        assert ":" not in sanitize_filename("歌名:冒号")
        assert '"' not in sanitize_filename('歌名"引号')
        assert "?" not in sanitize_filename("歌名?问号")
        assert "*" not in sanitize_filename("歌名*星号")
        assert "|" not in sanitize_filename("歌名|竖线")

    def test_empty_returns_empty(self):
        """测试空名称返回空字符串"""
        assert sanitize_filename("") == ""
        assert sanitize_filename(None) == ""

    def test_length_limit(self):
        """测试长度限制（200字符）"""
        long_name = "a" * 300
        result = sanitize_filename(long_name)
        assert len(result) <= 200


class TestFetchLyricAndCover:
    """歌词和封面获取测试（网络依赖，可选跳过）"""

    @pytest.mark.skip(reason="网络测试，手动运行")
    def test_fetch_known_song(self):
        """测试获取已知歌曲（需要网络）"""
        lrc, cover, err = fetch_lyric_and_cover("稻香 周杰伦")
        # 至少应该有歌词或错误信息
        assert lrc is not None or err is not None

    def test_fetch_empty_keyword(self):
        """测试空关键词"""
        lrc, cover, err = fetch_lyric_and_cover("")
        assert lrc is None
        assert err == "歌名为空"

    def test_fetch_whitespace_keyword(self):
        """测试纯空白关键词"""
        lrc, cover, err = fetch_lyric_and_cover("   ")
        assert lrc is None
        assert err == "歌名为空"


class TestFetchCoverOnly:
    """封面获取测试"""

    def test_empty_keyword(self):
        """测试空关键词"""
        result = fetch_cover_only("")
        assert result is None

    def test_whitespace_keyword(self):
        """测试纯空白关键词"""
        result = fetch_cover_only("   ")
        assert result is None

    @pytest.mark.skip(reason="网络测试，手动运行")
    def test_fetch_known_cover(self):
        """测试获取已知歌曲封面（需要网络）"""
        url = fetch_cover_only("稻香 周杰伦")
        # 可能成功也可能失败，取决于网络
        if url:
            assert url.startswith("http")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
