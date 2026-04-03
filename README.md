# AI_CTF：网络攻防训练平台（基础实现）

本项目提供一个可运行的 **网络攻防训练平台基础版本**，覆盖以下能力：

- 教师/学生双角色。
- 多题型支持：`web`、`misc`、`crypto`、`re`、`pwn`。
- 训练提交、结果统计与可视化数据接口。
- 模拟竞赛创建、参赛与排行榜。
- AI 解题提示（按钮触发，最多 3 次，每次扣 10 分，逐次增强）。
- AI 训练报告（详细多维分析）。
- Web 题 Docker 部署样例（含 `docker-compose`）。

---

## 1. 技术栈

- 后端：FastAPI
- 运行：Uvicorn
- 测试：Pytest + FastAPI TestClient
- 容器化：Docker / Docker Compose
- Web 题样例：Flask + SQLite（故意脆弱，用于教学演练）

---

## 2. 项目结构

```text
AI_CTF/
├─ app/
│  └─ main.py                        # 平台核心 API（角色/题目/训练/竞赛/AI）
├─ challenges/
│  └─ web/
│     └─ sqli-basic/
│        ├─ app.py                   # Web 题示例（SQL 注入教学题）
│        ├─ Dockerfile
│        └─ requirements.txt
├─ tests/
│  └─ test_platform.py               # 核心规则测试
├─ docker-compose.yml                # 平台 + Web 题样例一键编排
├─ requirements.txt
└─ README.md
```

---

## 3. 快速启动

### 3.1 本地运行 API

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

访问：`http://127.0.0.1:8000/docs`

### 3.2 Docker Compose 启动

```bash
docker compose up --build
```

- 平台 API：`http://127.0.0.1:8000/docs`
- Web 题示例：`http://127.0.0.1:8080`

---

## 4. 关键业务规则（已实现）

### 4.1 角色控制

- 教师可：创建用户、创建题目、创建竞赛、查看全局分析。
- 学生可：提交题目、请求 AI 提示、参加竞赛、查看个人报告。

### 4.2 AI 解题提示

- 接口：`POST /train/hint/{challenge_id}`（按钮触发语义）。
- 每题每位学生最多触发 3 次。
- 每次扣 10 分。
- 提示按 1/2/3 级逐步增强。

### 4.3 AI 报告

接口：`GET /reports/{user_id}`，输出：

- 基本信息
- 成绩分析
- 行为分析（含提示使用）
- 能力画像（按题型准确率）
- 个性化建议

### 4.4 模拟竞赛

- 教师创建竞赛：`POST /competitions`
- 学生参赛：`POST /competitions/{id}/join`
- 排行榜：`GET /competitions/{id}/leaderboard`

---

## 5. API 示例流程

1. 用教师账号（`X-User-Id: 1`）创建题目。
2. 学生账号（`X-User-Id: 2`）提交答案。
3. 学生点击 AI 提示按钮（最多 3 次，每次扣 10）。
4. 教师创建竞赛并让学生参赛。
5. 学生完成后查看排行榜与 AI 报告。

> 默认种子用户：
>
> - `1`：teacher_demo（teacher）
> - `2`：student_demo（student, 初始 100 分）

---

## 6. 测试

```bash
pytest -q
```

测试覆盖：

- AI 提示三次上限。
- 每次提示扣 10 分与逐次增强。
- 第四次提示被拒绝。
- 比赛排行榜流程可用。

