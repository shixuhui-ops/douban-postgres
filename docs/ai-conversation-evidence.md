# AI 对话证据节选

整理日期：2026-12-11。配套说明见 [AI 使用日志](ai-usage-log.md)。

## 来源及整理规则

来源为本人提供的《数据库》大作业二---1 对话导出，原文件名为 pasted-text.txt，UTF-8 编码，共 11,370 行、778,617 字节。原始附件由本人本地保留，本仓库提交以下可核对节选，不包含完整对话或原始附件副本。

原文件 SHA-256：`C64011748E88BB54707BF23EBE2F369A27FA76E970D27FA5E1BAAA7681819861`。该指纹用于标识本次整理所用文件，不是对对话内容真实性的第三方认证。

每个文本块注明原始文件的行号（从 1 开始），块内逐行保留对应文字，行尾统一为 LF。块间省略内容不拼接成连续发言。原导出中的 `>` 与 `<details>` 是导出格式，引用角色须结合上下文判断，不能仅凭 `>` 推定为本人发言。

只选择与提示、代码产出、错误修正和验证结果直接相关的片段；其余长代码、重复输出和涉及凭据、令牌或验证页面参数的内容未选入。不补造对话，不把 AI 指引视为本人原创，也不把建议视为已执行。

本附件覆盖所提供导出的早期开发及后期文档整理阶段；日志中 2026-12-10 的其他直接修复记录单独注明来源范围。以下阶段说明为本次整理，文本块内才是导出原文。

## E01：早期协作方式与实际 Prompt

本人明确要求逐步开发，由 AI 给代码与命令、本人创建文件和执行。不是将任务摘要反推成原始提示词。

原始行号：29–32。

````text
> 全部按最高标准完成，争取最高分数
> 开始完成吧，每次一步一步来，只给出一步
> 你负责给出代码和终端命令
> 我负责创建文件、粘贴代码和执行终端命令
````

## E02：SQL 注释编码错误与替换要求

本人要求明确替换内容；AI 给出英文视图注释补丁，随后本人返回 COMMENT 和 COMMIT。修正方式是替换注释，不声称本步骤设置了 UTF-8 客户端。

原始行号：461–471。

````text
> psql:./sql/schema.sql:175: 错误:  编码"GBK"的字符0x0x80 0xbb在编码"UTF8"没有相对应值

报错来自 SQL 文件里的中文视图注释：当前 `psql` 客户端使用 GBK 编码，无法把该注释转换后写入 UTF-8 数据库。由于脚本使用了事务，执行失败后前面的建表操作也会回滚。

## 第 9 步：替换注释并重新执行建表脚本

打开 `sql\schema.sql`，找到文件末尾的 `COMMENT ON VIEW work_rating_stats` 语句，把它替换为下面这段英文，然后保存：

```sql
COMMENT ON VIEW work_rating_stats IS
    'Live aggregates of user ratings; source ratings are stored separately.';
```
````

原始行号：484–500。

````text
> 具体替换的内容写清楚

在 `sql\schema.sql` 文件末尾，找到并删除这三行：

```sql
COMMENT ON VIEW work_rating_stats IS
    '实时汇总用户评分；作品初始来源评分单独保存在 works.source_rating';
```

在原位置粘贴下面三行：

```sql
COMMENT ON VIEW work_rating_stats IS
    'Live aggregates of user ratings; source ratings are stored separately.';
```

保存文件后，重新运行上一条 `psql` 命令。
````

原始行号：531–535。

````text
> CREATE VIEW
> COMMENT
> COMMIT

数据库结构脚本已成功执行并提交事务。下一步准备 Python 后端所需的依赖。
````

## E03：在线采集受阻后保存公开详情页

安全验证的诊断结论由 AI 提出；本人确认浏览器能打开详情并保存 5 个文件。省略验证页面的查询参数及隐藏字段。

原始行号：1532–1532。

````text
诊断确认豆瓣把自动请求重定向到了 `sec.douban.com` 的安全验证页。当前脚本拿到的是验证页，不是电影资料页；我不会尝试自动绕过验证。
````

原始行号：1544–1546。

````text
> 电影详情页

普通浏览器能打开详情页，说明页面本身可访问。下一步把少量公开页面保存到本地，让采集脚本解析这些页面，避免脚本直接访问时遇到验证页。
````

原始行号：1556–1556。

````text
然后在浏览器中依次打开下面 5 个页面，按 `Ctrl+S`，选择“仅 HTML”保存到 `douban-postgres\data\raw\html`，文件名使用对应编号：
````

原始行号：1575–1583。

````text
> Name          Length
> ----          ------
> 1291546.html 1697435
> 1291561.html 1721747
> 1292001.html 1722476
> 1292052.html 1719121
> 1292720.html 1742639

5 个页面已保存到本地。下一步从这些 HTML 快照提取作品信息和少量短评，写入原始 JSON 数据文件。
````

## E04：导演解析两次调整与真实导入结果

AI 第一轮选择器修正后仍为 0；本人要求带缩进的补丁，按第二轮代码执行后新增 5 条署名。此处修订的是 parse_saved_douban.py，不证明在线 scrape_douban.py 同步修复。

原始行号：2200–2200。

````text
导入了 5 部电影、12 个标签关联和 15 条短评，但没有导入导演。这说明页面解析器没有匹配到豆瓣 HTML 中的导演链接；我会修正选择器并重新解析、清洗和导入。导入脚本是幂等的，不会重复添加作品或短评。
````

原始行号：2206–2214。

````text
```python
info.select('span[property="v:directedBy"]')
```

替换为：

```python
info.select('[property="v:directedBy"]')
```
````

原始行号：2237–2245。

````text
> works_created: 0
> works_updated: 5
> tags_linked: 0
> credits_added: 0
> reviews_added: 0

导演仍未导入。上次的选择器只匹配 `property` 属性，而豆瓣页面也可能把导演标记在 `rel` 属性上。下一步同时匹配两种写法，再重跑导入。

## 第 33 步：补充导演标记匹配
````

原始行号：2249–2259。

````text
```python
for element in info.select('[property="v:directedBy"]')
```

替换为：

```python
for element in info.select(
    '[rel="v:directedBy"], [property="v:directedBy"]'
)
```
````

原始行号：2271–2273。

````text
> 给出的替换内容把缩进加上

请在 `scripts\parse_saved_douban.py` 中找到整个 `directors` 代码块，并完整替换。
````

原始行号：2284–2295。

````text
替换为：

```python
        directors = [
            clean_text(element.get_text(" ", strip=True))
            for element in info.select(
                '[rel="v:directedBy"], [property="v:directedBy"]'
            )
        ]
```

保留这里显示的缩进，保存后再运行上一步的三条命令。
````

原始行号：2307–2314。

````text
> (.venv) (base) PS D:\Users\师旭辉\Desktop\2\douban-postgres> & .\.venv\Scripts\python.exe .\scripts\import_douban_data.py
> works_created: 0
> works_updated: 5
> tags_linked: 0
> credits_added: 5
> reviews_added: 0

导演已成功导入 5 条，重复运行没有重复添加作品或短评。下一步添加公开作品列表 API，支持关键词、标签和类别筛选，并返回来源评分与用户评分统计。
````

## E05：本人反馈结构化错误及 AI 补丁

AI 根据本人反馈修改错误处理代码。后续文字确认注册成功，本人反馈正常；不将其扩大为对所有认证边界的验收。

原始行号：7351–7355。

````text
> [object Object]
>
> 点登录后显示这个

`[object Object]` 是页面把后端的校验错误对象直接当成文字显示了。先修正错误提示，让它显示具体原因。
````

原始行号：7374–7407。

````text
完整替换为：

```javascript
    if (!response.ok) {
        const detail = data && typeof data === "object"
            ? data.detail
            : null;
        let message = "";

        if (Array.isArray(detail)) {
            message = detail.map((item) => {
                if (item && typeof item === "object") {
                    const location = Array.isArray(item.loc)
                        ? `${item.loc.join(".")}: `
                        : "";
                    return `${location}${item.msg || JSON.stringify(item)}`;
                }
                return String(item);
            }).join("；");
        } else if (typeof detail === "string") {
            message = detail;
        } else if (detail !== null && detail !== undefined) {
            message = JSON.stringify(detail);
        }

        throw new Error(message || `请求失败（HTTP ${response.status}）`);
    }
```

保存后在浏览器按 `Ctrl+F5` 强制刷新，再试一次；把页面显示的具体错误发给我。

注册成功，页面已显示登录账号。下一步向下滚动到“发现作品”，点击任意作品的“查看详情”，确认中文标题、标签和评论能正常显示；若有错误或界面异常，请发截图。

> 正常
````

## E06：评分、状态和社区操作的人工反馈

保留本人贴出的评分页面文字和简短反馈。这些是历史操作反馈，不等同于浏览器截图，也不证明刷新后点赞状态等未测试场景正确。

原始行号：7446–7492。

````text
作品已加入书单。下一步在详情页“我的评分”中选择 5 星并提交，确认页面显示“评分已保存”。另外，这条评分会保留在测试账号的数据中。

> 作品详情
> 收起
> 阿甘正传
> Forrest Gump
> 电影
> 1994
> 社区 ★ 5.0 · 1 人评分
> 豆瓣 9.5（2473497）
> 爱情
> 剧情
> 查看来源页面
>
> 这样算ok吗

可以，评分已经生效：社区评分为 5.0，共 1 人评分。下一步在详情页把“观看 / 阅读状态”设为“已看 / 已读”，点击“保存状态”，确认提示“观看 / 阅读状态已保存”。

> 点“保存状态”后好像没啥变化

这是正常的：保存状态只更新记录，不会改变作品详情内容；成功提示显示在页面上方，当前视口里可能看不到。请先滚动到页面顶部，看看是否有“观看 / 阅读状态已保存”的提示。

> 有，看到了

状态已保存成功。页面端的登录、作品搜索与详情、评分、状态、书单和关注动态都已完成基本验证。下一步请刷新页面，确认登录状态仍保留，作品和书单也能正常加载。

> 正常

刷新后登录状态和页面加载都正常。下一步在作品详情的“写一条评论”中提交一条测试评论，例如 `UI review verification.`，确认页面显示“评论已发布”并在评论列表中看到它。

> 正常

评论已发布并出现在列表中。下一步点击这条评论旁边的“点赞”，确认点赞数增加且按钮变为“取消点赞”。

> 正常

点赞交互正常。下一步点击“取消点赞”，确认点赞数减回原值、按钮恢复为“点赞”。

> 正常

取消点赞后计数恢复，评论点赞功能验证通过。下一步在右侧“关注动态”的“关注用户 ID”中输入 `1` 并点击“关注”，确认出现“已关注该用户”的提示。

> 正常

关注成功。下一步确认“正在关注”列表中出现该用户，然后点击“取消关注”，恢复测试前的关注关系。

> 正常
````

## E07：重复评分约束的 SQL 与实际报错

包含测试命令、实际重复键错误和测试记录更新说明；SQL 由 AI 提供，本人执行并反馈。

原始行号：9842–9860。

````text
在项目根目录运行下面命令。它尝试为用户 3 对作品 5 插入一条重复评分，然后回滚事务；预期会看到 `uq_ratings_user_work` 唯一约束冲突：

```powershell
& 'D:\PostgreSQL\14\bin\psql.exe' -U douban_app -d douban_system -c "BEGIN; INSERT INTO ratings (user_id, work_id, score) VALUES (3, 5, 4); ROLLBACK;"
```

> 错误:  重复键违反唯一约束"uq_ratings_user_work"
> 描述:  键值"(user_id, work_id)=(3, 5)" 已经存在

重复评分被数据库唯一约束 `uq_ratings_user_work` 拒绝，测试通过。请打开测试记录：

```powershell
notepad .\tests\manual-test-cases.md
```

找到 P03 行，将最后一列的“待执行”替换为：

```text
通过：为已存在的用户 3、作品 5 评分再次插入时，PostgreSQL 拒绝写入并报告唯一约束 uq_ratings_user_work 冲突
````

## E08：本人指定报告交付方式

本人明确选择 Markdown 转 PDF，AI 据此组织报告。记录中的历史测试数量不用于替代后续验收结果。

原始行号：10963–10971。

````text
现在开始整理最终报告。请在 Word 新建空白文档，先保存到项目的 `reports` 文件夹，文件名设为：

```text
2026autumn_ECNU_PJ2_10245501467_师旭辉.docx
```

保存好后告诉我，我给你报告正文；正文第一项会放仓库链接。

> 用md转pdf的方式
````

原始行号：10978–10983。

````text
我核对了数据库设计、AI 使用日志和测试记录。报告按实测内容整理；豆瓣初始数据是 5 部电影，记录的 28 项测试均有实际结果。

先运行命令打开报告 Markdown 文件：

```powershell
notepad .\reports\2026autumn_ECNU_PJ2_10245501467_师旭辉.md
````

## E09：本人提出文档修订及证据范围要求

本人授权具体文档修订，AI 直接修改。历史回复中的“早期对话未完整留存”反映当时可用材料；2026-12-11 补充导出后已在当前日志更正。

原始行号：11231–11231。

````text
> 修正文档的 Markdown 格式。让测试记录与实际验证范围一致。补充 AI 日志中的代表性原始提示词。确认 README 可支持克隆后的数据导入。
````

原始行号：11251–11259。

````text
已完成文档修订：

- 修复数据库设计、AI 日志、测试记录和 README 中的 Markdown 转义与排版问题。
- 调整 P02、P03–P07 的测试步骤和预期，使其贴合实际执行的 SQL/API 操作；测试结果标题也改为“已执行”。
- 在 [AI 使用日志](./douban-postgres/docs/ai-usage-log.md) 加入可核对的提示词摘录，并说明早期对话未完整留存，没有把整理内容冒充逐字原文。
- 在 [README](./douban-postgres/README.md) 增加克隆后直接导入仓库所含清洗数据的步骤，并说明本地网页目录不随仓库提供。
- 同步清理了 [数据库设计文档](./douban-postgres/docs/database-design.md) 和 [手工测试记录](./douban-postgres/tests/manual-test-cases.md)。

确认清洗后的 JSON 已纳入 Git，`git diff --check` 通过。未运行项目测试；本次只核对和修订了文档。
````
