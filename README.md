# EchoStep · 每日英语成长

EchoStep 是一个本地优先的英语听力与口语训练工具，围绕“材料朗读 → 听写纠错 → 句式分析 → 口述复盘 → 间隔复习”组织每日练习。练习记录保存在浏览器本地，文本分析由 FastAPI 后端调用兼容 OpenAI 接口的模型完成。

## 主要功能

- 英文材料朗读：使用 Edge TTS 生成美式英语语音，支持语速调节和音频缓存。
- 听写与影子跟读：听写时隐藏原文，跟读时显示原文，并可随时切换模式。
- 听写评分：对比原文与听写稿，给出分数、漏写词、多写词和问题说明。
- 句式分析：按项目内置规则提取实用短语、可复用结构、中文释义和语法要点。
- 口述复盘：记录英文复述，并从内容长度、句子组织、重复用词等方面生成反馈。
- 复习中心：按日期、掌握状态和下次复习时间管理练习记录。
- 学习分享：生成小红书学习笔记及听写成绩、原文对照图片。
- 本地存储：练习数据保存在浏览器 IndexedDB，不依赖独立数据库。

## 技术栈

- 前端：Vue 3、TypeScript、Vite、Pinia、Vue Router、Element Plus
- 后端：Python、FastAPI、Pydantic
- 文本分析：兼容 OpenAI Chat Completions 的接口（默认配置为硅基流动）
- 语音合成：Edge TTS
- 数据存储：IndexedDB

## 环境要求

- Node.js 18 或更高版本
- npm
- Python 3.10 或更高版本
- 可访问文本模型接口和 Edge TTS 服务的网络环境

可以先检查本机版本：

```powershell
node --version
npm --version
python --version
```

## 快速开始

### 1. 安装前端依赖

在项目根目录执行：

```powershell
npm install
```

### 2. 安装后端依赖

Windows PowerShell：

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd ..
```

macOS 或 Linux：

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd ..
```

### 3. 配置文本分析服务

复制 `backend/.env.example` 为 `backend/.env`，然后填写自己的密钥：

```env
OPENAI_BASE_URL=https://api.siliconflow.cn/v1
OPENAI_API_KEY=your-api-key
OPENAI_TEXT_MODEL=Qwen/Qwen3-8B
```

也可以改用其他兼容 OpenAI Chat Completions 的服务和模型。请勿将真实 API Key 提交到版本库或分享给他人。

### 4. 启动后端

打开一个终端窗口。

Windows PowerShell：

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn main:app --host 127.0.0.1 --port 8000
```

macOS 或 Linux：

```bash
cd backend
source .venv/bin/activate
uvicorn main:app --host 127.0.0.1 --port 8000
```

后端启动后可访问：

- 健康检查：<http://127.0.0.1:8000/api/health>
- API 文档：<http://127.0.0.1:8000/docs>

### 5. 启动前端

保持后端运行，在项目根目录打开另一个终端窗口：

```powershell
npm run dev
```

浏览器访问 <http://127.0.0.1:5173/>。开发服务器会把 `/api` 请求代理到 `http://localhost:8000`。

## 使用流程

1. 填写打卡标题和英文原文，使用朗读功能熟悉材料。
2. 切换到“听写”模式，播放音频并写下听到的内容，然后点击“听写评分”。
3. 切换到“句式分析”，自动提取短语和语法结构。
4. 完成英文口述或复述，点击“自动分析口述”生成学习复盘。
5. 设置下次复习日期和掌握状态，点击“保存练习”。
6. 在“复习中心”搜索历史记录，处理待复习内容。
7. 如需分享，可生成小红书文案和轮播图片。

## 常用命令

```bash
# 启动前端开发服务器
npm run dev

# 执行类型检查并构建生产版本
npm run build

# 本地预览生产构建
npm run preview
```

后端开发模式可使用自动重载：

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

## 项目结构

```text
englishImprovePractice/
├─ backend/
│  ├─ main.py               # FastAPI 接口、评分、分析和语音生成
│  ├─ requirements.txt      # Python 依赖
│  └─ .env.example          # 后端环境变量示例
├─ docs/                    # 产品、分析规则和启动说明
├─ src/
│  ├─ components/           # 语音播放器、听写封面等组件
│  ├─ stores/               # Pinia 练习状态
│  ├─ views/                # 练习编辑页和复习中心
│  ├─ api.ts                # 前端 API 封装
│  ├─ db.ts                 # IndexedDB 封装
│  ├─ router.ts             # 页面路由
│  └─ types.ts              # 数据类型
├─ package.json
└─ vite.config.ts
```

运行期间生成的语音和分析缓存保存在 `.runtime/` 下，不是练习记录的持久化数据库。

## 后端接口

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `GET` | `/api/health` | 服务健康检查 |
| `POST` | `/api/speech` | 生成英文朗读音频 |
| `POST` | `/api/dictation/score` | 对听写稿评分并诊断差异 |
| `POST` | `/api/analyze` | 提取短语并分析句式 |
| `POST` | `/api/speaking/analyze` | 分析英文口述文本 |
| `POST` | `/api/xiaohongshu/generate` | 生成小红书学习记录 |

具体请求结构和在线调试入口见 <http://127.0.0.1:8000/docs>。

## 数据与隐私

- 练习记录存放在当前浏览器的 IndexedDB（数据库名为 `english-practice-db`）。
- 清除站点数据、更换浏览器或使用不同浏览器配置后，原有记录可能不可见。
- 句式分析会把英文原文发送到所配置的文本模型服务。
- 语音生成需要调用 Edge TTS；生成结果会缓存在本机 `.runtime/speech-cache`。

## 常见问题

### 页面能打开，但分析或评分不可用

确认后端正在监听 `127.0.0.1:8000`，然后访问健康检查或 API 文档。评分接口在本地运行；句式分析还需要有效的模型地址、API Key 和模型名称。

### PowerShell 不允许激活虚拟环境

可以不激活环境，直接调用虚拟环境中的 Python：

```powershell
.\backend\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

### 端口已被占用

在 PowerShell 中检查占用进程：

```powershell
Get-NetTCPConnection -LocalPort 5173,8000 -ErrorAction SilentlyContinue
```

如果服务已经启动，可直接使用；否则停止占用端口的旧服务后重试。

### 朗读功能失败

Edge TTS 需要网络连接。请检查网络后重试，同时查看后端终端中的错误信息。

### 保存后找不到练习记录

请使用保存记录时的同一浏览器和同一站点地址访问。例如 `localhost:5173` 与 `127.0.0.1:5173` 会被浏览器视为不同站点，其 IndexedDB 数据不互通。

更详细的 Windows 启动步骤可参阅 [`docs/系统启动说明.md`](docs/系统启动说明.md)。
