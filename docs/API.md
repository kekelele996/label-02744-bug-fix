# API 接口文档

## 概述

本文档描述 LRC 播放器后端提供的 RESTful API 接口。

- **基础 URL**: `http://localhost:5001/api`（Docker 部署）或 `http://localhost:5000/api`（本地开发）
- **数据格式**: JSON
- **字符编码**: UTF-8

## 通用响应格式

### 成功响应

```json
{
  "data": { ... },
  "message": "操作成功"
}
```

### 错误响应

```json
{
  "error": "错误描述",
  "message": "详细信息"
}
```

---

## 接口列表

### 1. 获取歌曲列表

获取音乐目录下所有支持的音频文件列表。

**请求**

```
GET /api/tracks
```

**响应**

```json
{
  "tracks": [
    {
      "id": "稻香.mp3",
      "name": "稻香",
      "filename": "稻香.mp3",
      "hasLrc": true,
      "hasCover": true
    },
    {
      "id": "夜曲.mp3",
      "name": "夜曲",
      "filename": "夜曲.mp3",
      "hasLrc": false,
      "hasCover": false
    }
  ]
}
```

**字段说明**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | string | 文件标识（即文件名） |
| name | string | 歌曲名（文件名去除扩展名） |
| filename | string | 完整文件名 |
| hasLrc | boolean | 是否存在对应的 LRC 歌词文件 |
| hasCover | boolean | 是否存在对应的封面图片 |

---

### 2. 获取音频流

获取指定音频文件的流数据，供前端 `<audio>` 标签播放。

**请求**

```
GET /api/audio/{filename}
```

**参数**

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| filename | path | string | 音频文件名（需 URL 编码） |

**响应**

- **成功**: 返回音频文件流，Content-Type 根据文件类型自动设置
- **失败**: 返回 404 错误

```json
{
  "error": "文件不存在或格式不支持"
}
```

**支持格式**

- MP3 (`.mp3`)
- WAV (`.wav`)
- FLAC (`.flac`)
- M4A (`.m4a`)
- OGG (`.ogg`)

---

### 3. 获取封面图片

获取指定歌曲的封面图片。

**请求**

```
GET /api/cover/{filename}
```

**参数**

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| filename | path | string | 音频文件名或基础名称 |

**响应**

- **成功**: 返回图片文件流（JPEG 或 PNG）
- **失败**: 返回 404 错误

```json
{
  "error": "暂无封面"
}
```

**查找逻辑**

系统按以下顺序查找封面：
1. `{歌曲名}.jpg`
2. `{歌曲名}.jpeg`
3. `{歌曲名}.png`

---

### 4. 获取歌词

获取指定歌曲的 LRC 歌词，解析为时间轴格式。

**请求**

```
GET /api/lyric/{filename}
```

**参数**

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| filename | path | string | 音频文件名 |

**响应**

```json
{
  "lines": [
    { "time": 5.0, "text": "第一句歌词" },
    { "time": 10.5, "text": "第二句歌词" },
    { "time": 15.0, "text": "第三句歌词" }
  ],
  "message": null
}
```

**无歌词时的响应**

```json
{
  "lines": [],
  "message": "暂无歌词"
}
```

**字段说明**

| 字段 | 类型 | 说明 |
|------|------|------|
| lines | array | 歌词行数组 |
| lines[].time | number | 该行歌词的开始时间（秒） |
| lines[].text | string | 歌词文本 |
| message | string/null | 提示信息（无歌词或解析失败时） |

---

### 5. 批量下载歌词与封面

根据歌曲名从网络获取 LRC 歌词和封面图片，保存到本地。

**请求**

```
POST /api/lyrics/download
Content-Type: application/json
```

**请求体**

```json
{
  "items": [
    {
      "name": "稻香",
      "artist": "周杰伦",
      "trackId": "稻香.mp3"
    },
    {
      "name": "夜曲",
      "artist": "",
      "trackId": "夜曲.mp3"
    }
  ]
}
```

**参数说明**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| items | array | 是 | 待下载歌曲列表 |
| items[].name | string | 是 | 歌曲名 |
| items[].artist | string | 否 | 歌手名（可选，用于提高匹配准确度） |
| items[].trackId | string | 否 | 关联的本地音频文件名 |

**响应**

```json
{
  "results": [
    {
      "keyword": "稻香 周杰伦",
      "success": true,
      "path": "稻香.lrc",
      "message": "已保存"
    },
    {
      "keyword": "夜曲",
      "success": false,
      "message": "未获取到歌词"
    }
  ]
}
```

**结果字段说明**

| 字段 | 类型 | 说明 |
|------|------|------|
| keyword | string | 搜索关键词 |
| success | boolean | 是否成功 |
| path | string | 保存的文件路径（成功时） |
| message | string | 结果消息 |

**歌词来源**

系统按以下顺序尝试获取歌词：
1. 网易云音乐官方 API
2. 52vmy 歌词接口
3. Meting API（多实例）

---

## CORS 支持

所有 API 接口均支持跨域请求（CORS），响应头包含：

```
Access-Control-Allow-Origin: *
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Content-Type
```

---

## 错误码说明

| HTTP 状态码 | 说明 |
|-------------|------|
| 200 | 请求成功 |
| 204 | 请求成功，无内容返回（OPTIONS 预检） |
| 400 | 请求参数错误 |
| 404 | 资源不存在 |
| 500 | 服务器内部错误 |

---

## 使用示例

### JavaScript Fetch

```javascript
// 获取歌曲列表
fetch('/api/tracks')
  .then(res => res.json())
  .then(data => console.log(data.tracks));

// 批量下载歌词
fetch('/api/lyrics/download', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    items: [{ name: '稻香', artist: '周杰伦', trackId: '稻香.mp3' }]
  })
})
  .then(res => res.json())
  .then(data => console.log(data.results));
```

### cURL

```bash
# 获取歌曲列表
curl http://localhost:5001/api/tracks

# 获取歌词
curl http://localhost:5001/api/lyric/%E7%A8%BB%E9%A6%99.mp3

# 批量下载
curl -X POST http://localhost:5001/api/lyrics/download \
  -H "Content-Type: application/json" \
  -d '{"items":[{"name":"稻香","artist":"周杰伦","trackId":"稻香.mp3"}]}'
```

---

*文档版本：1.0 | 最后更新：2026-02-09*
