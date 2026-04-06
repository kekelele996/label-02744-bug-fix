# 本地音乐 LRC 播放器

本地音乐播放器，支持 LRC 歌词同步展示与批量下载网络歌词，界面美观、响应式。

## 题目要求

```
用python生成本地音乐lrc播放器，可以批量下载网络歌词，界面美观
```

## How To Run

### 方式一：Docker 一键启动（推荐）

```bash
docker compose up --build -d
```

启动后在浏览器访问：

- **播放器界面**：http://localhost:3000  
- 后端 API：http://localhost:5001（供调试）

### 方式二：本地开发调试

适合修改代码、断点调试。

1. **配置环境变量**（可选）：
   ```bash
   cp .env.example .env  # 按需修改
   ```

2. **启动后端**：
   ```bash
   cd backend
   pip install -r requirements.txt
   export MUSIC_DIR="../data/music"
   export LRC_DIR="../data/lyrics"
   export COVER_DIR="../data/covers"
   python app.py
   ```
   后端在 http://localhost:5000 启动，控制台打印 `Startup Success`。

3. **启动前端**：
   ```bash
   cd frontend-user
   python -m http.server 8080
   ```
   或使用 Node：`npx serve -p 8080`

4. **访问播放器**：http://localhost:8080

---

## 使用说明

1. **准备音乐**：将音频文件放入 `data/music` 目录
   - 支持格式：MP3、WAV、FLAC、M4A、OGG

2. **准备歌词**（可选）：将 LRC 文件放入 `data/lyrics` 目录
   - 文件名需与音频一致（如 `歌曲名.mp3` → `歌曲名.lrc`）

3. **批量下载歌词**：
   - 勾选需要歌词的曲目
   - 点击「批量下载」按钮
   - 在弹窗中确认后点击「开始下载」
   - 系统会显示下载进度，完成后自动加载歌词

### 歌词保存机制

点击下载后，歌词会**同时保存到两个位置**：

| 保存位置 | 说明 | 用途 |
|---------|------|------|
| **服务器端** `data/lyrics/` | 自动保存，与音频同名 | 应用直接读取，**无需手动操作** |
| **你的电脑** 下载目录 | ZIP 压缩包（多首）或 LRC 文件（单首） | 作为备份或分享给他人 |

> ✅ **下载完成后，刷新页面即可看到歌词**，无需手动导入 ZIP 文件。

### 下载文件格式

| 下载数量 | 文件格式 | 示例文件名 |
|---------|---------|-----------|
| **单首** | `.lrc` 文件 | `稻香.lrc` |
| **多首** | `.zip` 压缩包 | `歌词_2026-03-11_3首.zip` |

### 下载目录（用户电脑）

| 操作系统 | 默认下载目录 |
|---------|-------------|
| **Windows** | `C:\Users\<用户名>\Downloads` |
| **macOS** | `/Users/<用户名>/Downloads` 或 `~/下载` |
| **Linux** | `/home/<用户名>/Downloads` 或 `~/下载` |

> 💡 **提示**：如需更改下载位置，请在浏览器设置中修改默认下载目录。

### 手动添加歌词

如果你有其他来源的 LRC 文件，可以手动添加：

```bash
# 将 LRC 文件复制到歌词目录（文件名需与音频同名）
cp 歌曲名.lrc ./data/lyrics/

# 示例：音乐是 "青花.mp3"，歌词就要叫 "青花.lrc"
```

然后点击页面上的「刷新」按钮即可加载歌词。

---

## 项目结构

```
├── backend/                # Python 后端
│   ├── app.py              # Flask API 入口
│   ├── lrc_parser.py       # LRC 解析器
│   ├── lyric_fetcher.py    # 网络歌词获取（多源）
│   ├── logger.py           # 日志模块
│   ├── errors.py           # 错误处理
│   ├── config.py           # 配置管理
│   └── tests/              # 单元测试与集成测试
├── frontend-user/          # 前端界面
│   ├── index.html          # 主页面
│   ├── css/styles.css      # 样式表
│   └── js/player.js        # 播放器逻辑
├── data/
│   ├── music/              # 音乐目录（挂载）
│   ├── lyrics/             # 歌词目录（可写）
│   └── covers/             # 封面目录（可写）
├── docs/
│   ├── Requirements.md     # 需求文档
│   ├── Roadmap.md          # 开发路线图
│   └── API.md              # API 接口文档
├── docker-compose.yml      # Docker 编排
├── .env.example            # 环境变量模板
└── README.md               # 本文件
```

---

## 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| 后端 | Python 3.11、Flask 3.0 | 核心业务逻辑 |
| 前端 | HTML/CSS/JS | 界面展示 |
| 样式 | 自定义 CSS（Tailwind 风格） | 现代 UI 设计 |
| 部署 | Docker Compose | 一键启动 |
| 测试 | pytest | 单元测试 + 集成测试 |

---

## 架构说明

### 为什么采用前后端分离架构？

本项目使用 **Python Flask 后端 + HTML/CSS/JS 前端** 的架构，这是经过权衡后的最优选择：

1. **Python 作为核心引擎**：
   - 后端 100% 使用 Python 实现，负责所有业务逻辑：音频扫描、LRC 解析、网络歌词下载、封面获取
   - Python 处理音频元数据、文件系统操作、HTTP 请求等核心功能

2. **前端作为展示层**：
   - 浏览器原生不支持直接运行 Python，因此 UI 层使用 HTML/CSS/JS 是技术必然
   - 前端仅负责调用后端 API 和渲染界面，不包含业务逻辑
   - 这是所有 Web 应用的标准模式（如 Django、Flask、FastAPI 项目均采用此架构）

3. **替代方案对比**：
   - **纯 Python GUI（如 Tkinter、PyQt）**：无法通过 Docker + localhost 交付，需要安装桌面环境
   - **PyWebView / Eel**：增加复杂度，且对 Docker 容器化支持不佳
   - **当前方案**：最轻量、最通用、最易部署

**结论**：本项目的核心（歌词下载、LRC 解析、音频处理）均为 Python 实现，前端只是必要的「显示器」。

---

## API 文档

详见 [docs/API.md](docs/API.md)，主要接口：

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/tracks` | GET | 获取歌曲列表 |
| `/api/audio/{filename}` | GET | 获取音频流 |
| `/api/lyric/{filename}` | GET | 获取解析后的歌词 |
| `/api/cover/{filename}` | GET | 获取封面图片 |
| `/api/lyrics/download` | POST | 批量下载歌词 |

---

## 运行测试

```bash
cd backend
pip install -r requirements.txt
pytest -v
```

---

## 歌词来源

批量下载功能按优先级使用以下歌词源：

1. **网易云音乐官方 API**（最稳定）
2. **52vmy 歌词接口**（备用）
3. **Meting API 多实例**（最终备用）

若所有源均失败，会返回明确提示，不影响已有歌词的播放。

---

## 许可证

本项目仅供学习交流使用。
