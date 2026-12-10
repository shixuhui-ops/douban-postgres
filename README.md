\# 基于 PostgreSQL 的“新豆瓣”系统



这是一个使用 PostgreSQL、FastAPI 和原生 HTML/CSS/JavaScript 实现的简化版影视与阅读兴趣社区，支持作品浏览、检索、评分、短评、状态、片单、点赞、关注和动态查询。



\## 1. 项目结构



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



\## 2. 环境要求



\- Python 3.11+

\- PostgreSQL 14+

\- Windows PowerShell

\- Docker 不是必需条件



本项目已在 Python 3.13.12 和 PostgreSQL 14.24 环境验证。



\## 3. 创建数据库



使用 PostgreSQL 管理员账户执行：



```sql

CREATE USER douban\_app WITH PASSWORD 'your\_database\_password';

CREATE DATABASE douban\_system OWNER douban\_app;

```



执行数据库结构：



```powershell

psql -U douban\_app -d douban\_system -f .\\sql\\schema.sql

```



已有数据库执行迁移：



```powershell

psql -U douban\_app -d douban\_system -f .\\sql\\migrations\\001\_source\_reviews.sql

```



\## 4. 配置环境变量



复制配置模板：



```powershell

Copy-Item .\\.env.example .\\.env

```



编辑 `.env`：



```dotenv

DATABASE\_HOST=localhost

DATABASE\_PORT=5432

DATABASE\_NAME=douban\_system

DATABASE\_USER=douban\_app

DATABASE\_PASSWORD=your\_database\_password



JWT\_SECRET\_KEY=your\_long\_random\_secret\_at\_least\_32\_characters

JWT\_ALGORITHM=HS256

ACCESS\_TOKEN\_EXPIRE\_MINUTES=60

```



`.env` 包含敏感信息，不应提交到 Git 仓库。



\## 5. 安装依赖



```powershell

py -3 -m venv .venv

.\\.venv\\Scripts\\Activate.ps1

python -m pip install --upgrade pip

pip install -r .\\backend\\requirements.txt

```



如果无法激活虚拟环境：



```powershell

\& .\\.venv\\Scripts\\python.exe -m pip install -r .\\backend\\requirements.txt

```



\## 6. 导入示例数据



将浏览器保存的豆瓣详情页放入：



```text

data/raw/html/

```



然后执行：



```powershell

\& .\\.venv\\Scripts\\python.exe .\\scripts\\parse\_saved\_douban.py

\& .\\.venv\\Scripts\\python.exe .\\scripts\\clean\_douban\_data.py

\& .\\.venv\\Scripts\\python.exe .\\scripts\\import\_douban\_data.py

```



也可以尝试在线采集：



```powershell

\& .\\.venv\\Scripts\\python.exe .\\scripts\\scrape\_douban.py

```



如果豆瓣返回安全验证页，应使用本地 HTML 解析流程。



检查数据库：



```powershell

\& .\\.venv\\Scripts\\python.exe .\\scripts\\check\_database.py

\& .\\.venv\\Scripts\\python.exe .\\scripts\\check\_catalog.py

```



当前示例数据包括 5 部作品、7 个标签、12 条作品标签关系、5 条作品署名和 15 条来源短评。



\## 7. 启动后端



```powershell

$env:PYTHONPATH = (Resolve-Path .\\backend).Path

\& .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

```



访问地址：



\- 网页：http://127.0.0.1:8000/

\- Swagger 文档：http://127.0.0.1:8000/docs

\- 健康检查：http://127.0.0.1:8000/health



\## 8. 主要 API



\### 认证



\- `POST /api/v1/auth/register`

\- `POST /api/v1/auth/login`

\- `GET /api/v1/auth/me`



\### 作品



\- `GET /api/v1/works`

\- `GET /api/v1/works/{work\_id}`

\- `GET /api/v1/works/rankings/top-rated`



作品列表支持 `q`、`tag`、`kind`、`limit` 和 `offset` 参数。



\### 用户行为



\- `PUT /api/v1/works/{work\_id}/status`

\- `GET /api/v1/me/statuses`

\- `PUT /api/v1/works/{work\_id}/rating`

\- `DELETE /api/v1/works/{work\_id}/rating`

\- `POST /api/v1/works/{work\_id}/reviews`

\- `PATCH /api/v1/reviews/{review\_id}`

\- `DELETE /api/v1/reviews/{review\_id}`



\### 片单



\- `POST /api/v1/lists`

\- `GET /api/v1/me/lists`

\- `GET /api/v1/users/{user\_id}/lists`

\- `GET /api/v1/lists/{list\_id}`

\- `PATCH /api/v1/lists/{list\_id}`

\- `DELETE /api/v1/lists/{list\_id}`

\- `POST /api/v1/lists/{list\_id}/items`

\- `PATCH /api/v1/lists/{list\_id}/items/{work\_id}`

\- `DELETE /api/v1/lists/{list\_id}/items/{work\_id}`



\### 社区互动



\- `POST /api/v1/reviews/{review\_id}/like`

\- `DELETE /api/v1/reviews/{review\_id}/like`

\- `POST /api/v1/users/{user\_id}/follow`

\- `DELETE /api/v1/users/{user\_id}/follow`

\- `GET /api/v1/me/following`

\- `GET /api/v1/users/{user\_id}/followers`

\- `GET /api/v1/me/feed`



除作品查询和健康检查外，接口使用 Bearer JWT 认证：



```text

Authorization: Bearer <access\_token>

```



\## 9. 数据库设计重点



\- 作品、用户、标签、评分、短评、片单和社区关系分别建表。

\- `work\_tags` 和 `list\_items` 表达多对多关系。

\- `ratings` 的 `(user\_id, work\_id)` 唯一约束保证同一用户对同一作品只有一条评分。

\- `review\_likes` 和 `user\_follows` 的复合主键防止重复点赞和重复关注。

\- `user\_follows` 的检查约束禁止关注自己。

\- `work\_rating\_stats` 视图实时计算平均分、评分人数和各星级分布。

\- 详细设计见 `docs/database-design.md`。



\## 10. 测试和 AI 文档



\- 数据库设计：`docs/database-design.md`

\- AI 使用日志：`docs/ai-usage-log.md`

\- 手工测试记录：`tests/manual-test-cases.md`



测试文档区分了已经执行的测试和待执行的边界测试。



\## 11. 注意事项



\- 不要提交 `.env`、数据库密码或访问令牌。

\- 所有业务数据均存储在 PostgreSQL 中。

\- PowerShell 默认显示中文响应时可能出现乱码，应以 UTF-8 原始响应或浏览器显示为准。

\- 豆瓣安全验证可能阻止自动采集，可使用浏览器保存详情页后再解析。

