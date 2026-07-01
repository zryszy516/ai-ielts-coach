# AI 雅思教练

这是一个面向雅思备考场景的 AI 语言学习教练平台 MVP。

第一阶段先不直接堆复杂 AI 能力，而是把可运行的学习闭环做完整：

- React + TypeScript + Vite 前端
- FastAPI 后端
- SQLAlchemy + SQLite 本地数据库
- 用户画像编辑
- 基于预设训练模板的每日任务生成
- 任务状态流转与完成提交
- 学习记录沉淀
- 成长分析图表
- 基于画像、任务和学习记录的 AI 教练模拟回复

## 启动后端

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

SQLite 数据库会自动创建在 `backend/data/ai_ielts_coach.db`。

## 启动前端

```bash
cd frontend
npm install
npm run dev
```

打开 http://localhost:5173。如果该端口已被占用，可以运行 `npm run dev -- --port 5174 --strictPort`，然后打开 http://localhost:5174。

## 后续迭代

1. 将 `backend/app/services/coach.py` 替换为 LangChain Prompt 服务。
2. 添加本地雅思策略知识库，并接入 Chroma 或 FAISS RAG 检索。
3. 将任务规划和反馈生成迁移到 LangGraph 状态工作流。
4. 增加 MCP 工具适配器，扩展外部词典、题库、文件检索和学习资料能力。
