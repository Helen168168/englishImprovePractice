# EchoStep · 每日英语成长

本地优先的英语听力与口语训练系统，覆盖材料朗读、听写纠错、句式语法分析、复述复盘和间隔复习。

## 启动前端

```bash
npm install
npm run dev
```

## 启动分析与评分服务

```bash
cd backend
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn main:app --reload
```

访问 `http://localhost:5173`。练习数据保存在浏览器 IndexedDB 中；FastAPI 提供语法初步分析和听写评分。
