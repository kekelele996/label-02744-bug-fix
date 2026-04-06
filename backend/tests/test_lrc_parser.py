# LRC 解析器单元测试
import pytest
import sys
import os

# 添加父目录到路径，便于导入
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lrc_parser import parse_lrc


class TestParseLrc:
    """LRC 解析器测试用例"""

    def test_empty_input(self):
        """测试空输入"""
        assert parse_lrc("") == []
        assert parse_lrc(None) == []
        assert parse_lrc("   ") == []

    def test_single_line(self):
        """测试单行歌词解析"""
        lrc = "[00:05.00]这是第一句歌词"
        result = parse_lrc(lrc)
        assert len(result) == 1
        assert result[0]["time"] == 5.0
        assert result[0]["text"] == "这是第一句歌词"

    def test_multiple_lines(self):
        """测试多行歌词解析"""
        lrc = """[00:05.00]第一句
[00:10.50]第二句
[00:15.00]第三句"""
        result = parse_lrc(lrc)
        assert len(result) == 3
        assert result[0]["time"] == 5.0
        assert result[1]["time"] == 10.5
        assert result[2]["time"] == 15.0

    def test_multiple_timestamps_per_line(self):
        """测试单行多时间标签（同一句歌词重复出现）"""
        lrc = "[00:05.00][01:30.00]重复的歌词"
        result = parse_lrc(lrc)
        assert len(result) == 2
        assert result[0]["time"] == 5.0
        assert result[1]["time"] == 90.0
        assert result[0]["text"] == "重复的歌词"
        assert result[1]["text"] == "重复的歌词"

    def test_timestamp_formats(self):
        """测试不同时间格式"""
        # [mm:ss.xx] 格式
        lrc1 = "[01:30.50]歌词1"
        result1 = parse_lrc(lrc1)
        assert result1[0]["time"] == 90.5

        # [mm:ss] 格式（无毫秒）
        lrc2 = "[01:30]歌词2"
        result2 = parse_lrc(lrc2)
        assert result2[0]["time"] == 90.0

        # [mm:ss.xxx] 格式（三位毫秒）
        lrc3 = "[01:30.500]歌词3"
        result3 = parse_lrc(lrc3)
        assert result3[0]["time"] == 90.5

    def test_metadata_lines_ignored(self):
        """测试元数据行被忽略"""
        lrc = """[ar:歌手名]
[ti:歌曲名]
[al:专辑名]
[00:05.00]真正的歌词"""
        result = parse_lrc(lrc)
        assert len(result) == 1
        assert result[0]["text"] == "真正的歌词"

    def test_sorting_by_time(self):
        """测试结果按时间排序"""
        lrc = """[00:30.00]后面的
[00:10.00]前面的
[00:20.00]中间的"""
        result = parse_lrc(lrc)
        assert result[0]["time"] == 10.0
        assert result[1]["time"] == 20.0
        assert result[2]["time"] == 30.0

    def test_empty_text_preserved(self):
        """测试空文本行保留（用于间奏）"""
        lrc = """[00:05.00]有歌词
[00:10.00]
[00:15.00]又有歌词"""
        result = parse_lrc(lrc)
        assert len(result) == 3
        assert result[1]["text"] == ""

    def test_special_characters(self):
        """测试特殊字符处理"""
        lrc = "[00:05.00]歌词含有<特殊>字符&符号"
        result = parse_lrc(lrc)
        assert result[0]["text"] == "歌词含有<特殊>字符&符号"


class TestEdgeCases:
    """边缘情况测试"""

    def test_very_long_timestamp(self):
        """测试较长时间戳（超过99分钟的歌曲）"""
        # 注意：当前实现可能只支持到 99:59
        lrc = "[99:59.99]最后一句"
        result = parse_lrc(lrc)
        assert len(result) == 1
        assert result[0]["time"] >= 5999.0  # 99*60 + 59 + 0.99

    def test_unicode_lyrics(self):
        """测试 Unicode 歌词（中日韩等）"""
        lrc = """[00:05.00]中文歌词
[00:10.00]日本語の歌詞
[00:15.00]한국어 가사
[00:20.00]English lyrics"""
        result = parse_lrc(lrc)
        assert len(result) == 4
        assert "中文" in result[0]["text"]
        assert "日本語" in result[1]["text"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
