# 基于 PostgreSQL 的“新豆瓣”系统



这是一个使用 PostgreSQL、FastAPI 和原生 HTML/CSS/JavaScript 实现的简化版影视与阅读兴趣社区，支持作品浏览、检索、评分、短评、状态、片单、点赞、关注和动态查询。



## 1. 项目结构



```text

backend/                 FastAPI 后端和网页

scripts/                 豆瓣数据解析、清洗、导入脚本

sql/schema.sql           全量建表、索引和统计视图

sql/migrations/          增量迁移

data/raw/                原始数据

data/processed/          清洗后数据

docs/                    数据库设计和 AI 使用文档

tests/                   测试记录

reports/                 项目报告目录

```



## 2. 环境要求



- Python 3.11+

- PostgreSQL 14+

- Windows PowerShell

- Docker 不是必需条件



本项目已在 Python 3.13.12 和 PostgreSQL 14.24 环境验证。



## 3. 创建数据库



使用 PostgreSQL 管理员账户执行：



```sql

CREATE USER douban_app WITH PASSWORD 'your_database_password';

CREATE DATABASE douban_system OWNER douban_app;

```



执行数据库结构：



```powershell

psql -U douban_app -d douban_system -f .\sql\schema.sql

```



旧版本数据库仅执行尚未应用的迁移。全新执行 `schema.sql` 后不要再执行历史迁移；迁移 001 用于尚无来源短评字段的旧表，迁移 002 用于修正已存在来源字段的表：



```powershell

psql -U douban_app -d douban_system -f .\sql\migrations\001_source_reviews.sql

# 仅在尚未修正来源短评约束的已有数据库上执行：
psql -U douban_app -d douban_system -f .\sql\migrations\002_require_source_key.sql

```



## 4. 配置环境变量



复制配置模板：



```powershell

Copy-Item .\.env.example .\.env

```



编辑 `.env`：



```dotenv

DATABASE_HOST=localhost

DATABASE_PORT=5432

DATABASE_NAME=douban_system

DATABASE_USER=douban_app

DATABASE_PASSWORD=your_database_password



JWT_SECRET_KEY=your_long_random_secret_at_least_32_characters

JWT_ALGORITHM=HS256

ACCESS_TOKEN_EXPIRE_MINUTES=60

```



`.env` 包含敏感信息，不应提交到 Git 仓库。



## 5. 安装依赖



```powershell

py -3 -m venv .venv

.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip

pip install -r .\backend\requirements.txt

```



如果无法激活虚拟环境：



```powershell

& .\.venv\Scripts\python.exe -m pip install -r .\backend\requirements.txt

```



## 6. 导入示例数据

仓库已包含清洗后的示例数据 `data/processed/douban_movies.cleaned.json`。克隆仓库、配置 `.env` 并执行数据库建表后，可直接导入：

```powershell
& .\.venv\Scripts\python.exe .\scripts\import_douban_data.py
```

如需从自己保存的豆瓣详情页重新生成数据，把 HTML 文件放入本地目录 `data/raw/html/`，再运行解析、清洗和导入流程。该目录被 Git 忽略，不随仓库克隆提供：

```powershell
New-Item -ItemType Directory -Force -Path .\data\raw\html | Out-Null
# 将已保存的豆瓣详情页复制到 data/raw/html/ 后执行：
& .\.venv\Scripts\python.exe .\scripts\parse_saved_douban.py
& .\.venv\Scripts\python.exe .\scripts\clean_douban_data.py
& .\.venv\Scripts\python.exe .\scripts\import_douban_data.py
```

也可以尝试在线采集：

```powershell
& .\.venv\Scripts\python.exe .\scripts\scrape_douban.py
```

如果豆瓣返回安全验证页，应使用本地 HTML 解析流程。

检查数据库：

```powershell
& .\.venv\Scripts\python.exe .\scripts\check_database.py
& .\.venv\Scripts\python.exe .\scripts\check_catalog.py
```

当前示例数据包括 5 部作品、7 个标签、12 条作品标签关系、5 条作品署名和 15 条来源短评。

5 部作品均包含简介；简介解析直接匹配 `property="v:summary"`，兼容当前保存页面的容器结构。

## 7. 启动后端



```powershell

$env:PYTHONPATH = (Resolve-Path .\backend).Path

& .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

```



访问地址：



- 网页：http://127.0.0.1:8000/

- Swagger 文档：http://127.0.0.1:8000/docs

- 健康检查：http://127.0.0.1:8000/health



## 8. 主要 API



### 认证



- `POST /api/v1/auth/register`

- `POST /api/v1/auth/login`

- `GET /api/v1/auth/me`



### 作品



- `GET /api/v1/works`

- `GET /api/v1/works/{work_id}`

- `GET /api/v1/works/rankings/top-rated`



作品列表支持 `q`、`tag`、`kind`、`limit` 和 `offset` 参数。



### 用户行为



- `PUT /api/v1/works/{work_id}/status`

- `GET /api/v1/me/statuses`

- `GET /api/v1/me/ratings`

- `GET /api/v1/me/reviews`

- `PUT /api/v1/works/{work_id}/rating`

- `DELETE /api/v1/works/{work_id}/rating`

- `POST /api/v1/works/{work_id}/reviews`

- `PATCH /api/v1/reviews/{review_id}`

- `DELETE /api/v1/reviews/{review_id}`

网页“我的记录”可分页查看个人状态、评分和短评，并修改或删除这些记录；创建的片单与条目见“我的书单”。评分列表按更新时间排序，短评列表按创建时间排序，两者均支持 `limit`（1–100）、`offset`（非负）。查询身份取自 JWT。

网页同时提供片单名称/简介编辑、片单删除、条目推荐语/排序修改及移除，按用户 ID 查询其他用户公开片单，以及自己的粉丝列表。作品详情显示 1–5 星人数；列表与详情分别标注社区 `/5` 和豆瓣 `/10`。详情带登录令牌时返回当前用户的 `liked_by_me`，重新打开后可直接取消原有点赞。



### 片单



- `POST /api/v1/lists`

- `GET /api/v1/me/lists`

- `GET /api/v1/users/{user_id}/lists`

- `GET /api/v1/lists/{list_id}`

- `PATCH /api/v1/lists/{list_id}`

- `DELETE /api/v1/lists/{list_id}`

- `POST /api/v1/lists/{list_id}/items`

- `PATCH /api/v1/lists/{list_id}/items/{work_id}`

- `DELETE /api/v1/lists/{list_id}/items/{work_id}`



### 社区互动



- `POST /api/v1/reviews/{review_id}/like`

- `DELETE /api/v1/reviews/{review_id}/like`

- `POST /api/v1/users/{user_id}/follow`

- `DELETE /api/v1/users/{user_id}/follow`

- `GET /api/v1/me/following`

- `GET /api/v1/users/{user_id}/followers`

- `GET /api/v1/me/feed`



注册、登录、作品查询、健康检查及 `GET /api/v1/users/{user_id}/lists` 无需登录；个人记录和需要操作权限的接口使用 Bearer JWT 认证：



```text

Authorization: Bearer <access_token>

```



## 9. 数据库设计重点



- 作品、用户、标签、评分、短评、片单和社区关系分别建表。

- `work_tags` 和 `list_items` 表达多对多关系。

- `ratings` 的 `(user_id, work_id)` 唯一约束保证同一用户对同一作品只有一条评分。

- `review_likes` 和 `user_follows` 的复合主键防止重复点赞和重复关注。

- `user_follows` 的检查约束禁止关注自己。

- `work_rating_stats` 视图实时计算平均分、评分人数和各星级分布。

- 详细设计见 `docs/database-design.md`。



## 10. 测试和 AI 文档



- 数据库设计：`docs/database-design.md`

- AI 使用日志：[工具、真实提示词、产出与分工](docs/ai-usage-log.md)

- AI 对话证据：[原文节选、出处行号与原件指纹](docs/ai-conversation-evidence.md)（2026-12-11 依据本人补充的早期对话整理，非完整对话）

- 手工测试记录：`tests/manual-test-cases.md`



测试文档列出了已执行项目及其实际结果；边界测试部分仅包含已记录输出的验证。

### 本次补充验收

配置 `.env` 并确保 PostgreSQL 可连接后，在项目根目录运行：

```powershell
$env:DEBUG = 'false'
& .\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider .\tests\test_personal_records.py .\tests\test_community_acceptance.py
node .\tests\frontend-regression.cjs
```

第一条命令执行 47 项 PostgreSQL/API 和解析器测试，新增片单 PATCH 空值/重名、完整所有权检查、点赞状态恢复、关注/粉丝/双类型动态、搜索/多作品榜单及两种导演属性解析。数据库账户须能创建 schema；数据库测试在随机命名的独立 schema 中执行并自动回滚，不保留测试业务数据。第二条命令需要 Node.js，使用模拟 DOM 验证前端事件、个人记录管理和登录退出行为。

真实 Chromium 验收另使用 Playwright。已有可用安装时可以直接传入模块路径；首次配置可执行以下命令（仅测试工具依赖，服务运行不需要）：

```powershell
npm install --no-save --package-lock=false playwright-core@1.64.1
npx playwright-core install chromium
& .\.venv\Scripts\python.exe -B .\scripts\run_browser_acceptance.py
# 使用已有安装：追加 --playwright-module '实际路径\node_modules\playwright-core'
```

该脚本在临时 schema 中启动随机端口服务，使用虚构账号完成桌面/手机尺寸验收并保存 `tests/artifacts/community-desktop.png`、`community-mobile.png`，结束后删除本次 schema。它覆盖评分尺度、星级分布、刷新后取消点赞、两部作品的片单完整管理、公开片单、粉丝/动态及跨会话延迟响应。具体断言和限制见 [验收记录](tests/manual-test-cases.md)。

需求核查：`docs/requirements-checklist.md`。

### 更新最终 PDF

本机已安装 Pandoc 和 Microsoft Edge 时可运行：

```powershell
& .\.venv\Scripts\python.exe .\scripts\build_report.py
```

脚本使用本地 Markdown 和打印样式生成同名 PDF，网页程序本身不依赖这两个报告工具。

最新验收版 PDF 位于 [reports/2026autumn_ECNU_PJ2_10245501467_师旭辉.pdf](reports/2026autumn_ECNU_PJ2_10245501467_师旭辉.pdf)，保持作业规定的文件名，仅保留这一份最终 PDF。



## 11. 注意事项



- 不要提交 `.env`、数据库密码或访问令牌。

- 所有业务数据均存储在 PostgreSQL 中。

- PowerShell 默认显示中文响应时可能出现乱码，应以 UTF-8 原始响应或浏览器显示为准。

- 豆瓣安全验证可能阻止自动采集，可使用浏览器保存详情页后再解析。

- 若环境变量 `DEBUG` 已被其他程序设为 `release` 等非布尔值，会覆盖 `.env`；启动前用 `$env:DEBUG = 'false'` 临时设置有效值即可。
