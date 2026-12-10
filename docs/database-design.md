\# “新豆瓣”数据库设计文档



\## 1. 设计目标与业务实体



本项目使用 PostgreSQL 保存用户、电影或图书、标签、演职人员、用户状态、评分、短评、片单、点赞和关注关系。设计目标是让实体职责清楚、关系可由主外键表达，并由约束阻止重复和非法数据。



主要实体：



\- 用户：注册账号并产生状态、评分、短评、片单、点赞和关注关系。

\- 作品：统一表示电影和图书，由 `kind` 区分类型。

\- 标签和作品标签关系：支持作品与标签的多对多关系。

\- 作品人员：保存导演、作者、演员、译者等署名信息。

\- 状态、评分、短评：保存用户对作品的个人记录。

\- 片单和片单条目：组织作品，并可为条目添加推荐语和顺序。

\- 短评点赞和用户关注：保存社区互动关系。

\- 评分统计视图：实时汇总每部作品的用户评分。



\## 2. ER 关系图



```mermaid

erDiagram

&#x20;   USERS ||--o{ WORK\_STATUSES : marks

&#x20;   WORKS ||--o{ WORK\_STATUSES : has

&#x20;   USERS ||--o{ RATINGS : gives

&#x20;   WORKS ||--o{ RATINGS : receives

&#x20;   USERS ||--o{ REVIEWS : writes

&#x20;   WORKS ||--o{ REVIEWS : has

&#x20;   WORKS ||--o{ WORK\_CREDITS : credits

&#x20;   WORKS ||--o{ WORK\_TAGS : tagged

&#x20;   TAGS ||--o{ WORK\_TAGS : classifies

&#x20;   USERS ||--o{ LISTS : creates

&#x20;   LISTS ||--o{ LIST\_ITEMS : contains

&#x20;   WORKS ||--o{ LIST\_ITEMS : included

&#x20;   USERS ||--o{ REVIEW\_LIKES : likes

&#x20;   REVIEWS ||--o{ REVIEW\_LIKES : receives

&#x20;   USERS ||--o{ USER\_FOLLOWS : follower

&#x20;   USERS ||--o{ USER\_FOLLOWS : followed

&#x20;   WORKS ||--o| WORK\_RATING\_STATS : aggregates

```



`work\_rating\_stats` 是视图，不单独存储汇总数据。`user\_follows` 中两个用户外键分别表示关注者和被关注者。



\## 3. 表结构说明



以下表结构以 `sql/schema.sql` 为准。所有 ID 均为 `BIGINT GENERATED ALWAYS AS IDENTITY`，除复合主键表外均以 `id` 为主键。



\### 3.1 `users`：用户



| 字段 | 类型 | 必填 | 说明 |

|---|---|---:|---|

| `id` | BIGINT | 是 | 主键，自动生成 |

| `username` | VARCHAR(32) | 是 | 登录用户名 |

| `password\_hash` | VARCHAR(255) | 是 | 密码哈希，不保存明文密码 |

| `nickname` | VARCHAR(64) | 是 | 页面展示昵称 |

| `created\_at` | TIMESTAMPTZ | 是 | 注册时间，默认 `now()` |



约束：用户名须符合 3 至 32 位字母、数字、点、下划线或短横线格式；昵称去除首尾空格后不得为空。用户名通过 `uq\_users\_username\_lower` 唯一索引实现大小写不敏感的唯一性。



\### 3.2 `works`：作品



| 字段 | 类型 | 必填 | 说明 |

|---|---|---:|---|

| `id` | BIGINT | 是 | 主键 |

| `kind` | VARCHAR(10) | 是 | `movie` 或 `book` |

| `title` | VARCHAR(255) | 是 | 作品名称 |

| `original\_title` | VARCHAR(255) | 否 | 原名 |

| `release\_date` | DATE | 否 | 发行或出版日期 |

| `release\_year` | SMALLINT | 否 | 年代 |

| `summary` | TEXT | 否 | 简介 |

| `cover\_url` | TEXT | 否 | 封面地址 |

| `douban\_url` | TEXT | 否 | 豆瓣来源地址 |

| `source\_rating` | NUMERIC(3,1) | 否 | 来源网站评分 |

| `source\_rating\_count` | INTEGER | 否 | 来源网站评分人数 |

| `created\_at` | TIMESTAMPTZ | 是 | 创建时间，默认 `now()` |

| `updated\_at` | TIMESTAMPTZ | 是 | 更新时间，默认 `now()` |



约束：类型限于电影和图书；名称不得为空；年份须在 1800 至 2200 之间；来源评分须在 0 至 10 之间；来源评分人数不得为负数。非空豆瓣地址由部分唯一索引 `uq\_works\_douban\_url` 保证不重复。



\### 3.3 `tags`：标签



| 字段 | 类型 | 必填 | 说明 |

|---|---|---:|---|

| `id` | BIGINT | 是 | 主键 |

| `name` | VARCHAR(64) | 是 | 标签名称 |

| `created\_at` | TIMESTAMPTZ | 是 | 创建时间，默认 `now()` |



标签名去除首尾空格后不得为空；`uq\_tags\_name\_lower` 保证标签名大小写不敏感唯一。



\### 3.4 `work\_tags`：作品标签关联



| 字段 | 类型 | 必填 | 说明 |

|---|---|---:|---|

| `work\_id` | BIGINT | 是 | 外键，关联 `works.id` |

| `tag\_id` | BIGINT | 是 | 外键，关联 `tags.id` |



`(work\_id, tag\_id)` 为复合主键，防止同一作品重复关联同一标签。删除作品或标签时级联删除关联。`ix\_work\_tags\_tag\_work` 支持按标签筛选作品。



\### 3.5 `work\_credits`：作品人员署名



| 字段 | 类型 | 必填 | 说明 |

|---|---|---:|---|

| `id` | BIGINT | 是 | 主键 |

| `work\_id` | BIGINT | 是 | 外键，关联 `works.id` |

| `person\_name` | VARCHAR(128) | 是 | 人员姓名 |

| `role` | VARCHAR(16) | 是 | 导演、作者、演员、译者或其他角色 |

| `sort\_order` | SMALLINT | 是 | 显示顺序，默认 0 |



角色限于 `director`、`author`、`actor`、`translator`、`other`；人员姓名不得为空。同一作品、同一人员、同一角色由唯一约束防止重复。`ix\_work\_credits\_work\_role` 支持按作品和角色读取人员。



\### 3.6 `work\_statuses`：用户作品状态



| 字段 | 类型 | 必填 | 说明 |

|---|---|---:|---|

| `user\_id` | BIGINT | 是 | 外键，关联 `users.id` |

| `work\_id` | BIGINT | 是 | 外键，关联 `works.id` |

| `status` | VARCHAR(16) | 是 | `wish`、`in\_progress`、`done` 或 `dropped` |

| `created\_at` | TIMESTAMPTZ | 是 | 创建时间 |

| `updated\_at` | TIMESTAMPTZ | 是 | 更新时间 |



`(user\_id, work\_id)` 为复合主键，确保每位用户对每部作品仅有一个当前状态。`ix\_work\_statuses\_work\_status` 支持按作品状态查询。



\### 3.7 `ratings`：用户评分



| 字段 | 类型 | 必填 | 说明 |

|---|---|---:|---|

| `id` | BIGINT | 是 | 主键 |

| `user\_id` | BIGINT | 是 | 外键，关联 `users.id` |

| `work\_id` | BIGINT | 是 | 外键，关联 `works.id` |

| `score` | SMALLINT | 是 | 1 至 5 的整数评分 |

| `created\_at` | TIMESTAMPTZ | 是 | 创建时间 |

| `updated\_at` | TIMESTAMPTZ | 是 | 更新时间 |



`(user\_id, work\_id)` 唯一，保证同一用户对同一作品只保留一条评分；评分检查约束限制在 1 至 5。`ix\_ratings\_work\_score` 支持作品评分分布统计；`ix\_ratings\_user\_updated` 支持读取用户最近评分。



\### 3.8 `reviews`：用户短评与来源短评



| 字段 | 类型 | 必填 | 说明 |

|---|---|---:|---|

| `id` | BIGINT | 是 | 主键 |

| `user\_id` | BIGINT | 否 | 用户短评作者；来源短评为空 |

| `work\_id` | BIGINT | 是 | 外键，关联 `works.id` |

| `content` | VARCHAR(1000) | 是 | 短评内容 |

| `source\_name` | VARCHAR(64) | 否 | 来源名称 |

| `source\_url` | TEXT | 否 | 来源页面 |

| `source\_key` | VARCHAR(64) | 否 | 来源短评稳定标识 |

| `created\_at` | TIMESTAMPTZ | 是 | 创建时间 |

| `updated\_at` | TIMESTAMPTZ | 是 | 更新时间 |



内容去除首尾空格后长度须为 1 至 1000。所有权约束要求记录必须且只能属于以下一种类型：



1\. 用户短评：`user\_id` 非空，所有来源字段为空。

2\. 来源短评：`user\_id` 为空，来源名称和地址非空，`source\_key` 为 64 位小写十六进制值。



`(user\_id, work\_id)` 唯一，使每个用户对同一作品至多有一条短评。来源标识使用部分唯一索引 `uq\_reviews\_source\_key` 防重复导入。`ix\_reviews\_work\_created` 支持作品短评列表；`ix\_reviews\_user\_created` 支持用户短评和动态查询。



\### 3.9 `lists`：用户片单或书单



| 字段 | 类型 | 必填 | 说明 |

|---|---|---:|---|

| `id` | BIGINT | 是 | 主键 |

| `user\_id` | BIGINT | 是 | 外键，关联 `users.id` |

| `name` | VARCHAR(100) | 是 | 列表名称 |

| `description` | VARCHAR(1000) | 否 | 列表简介 |

| `created\_at` | TIMESTAMPTZ | 是 | 创建时间 |

| `updated\_at` | TIMESTAMPTZ | 是 | 更新时间 |



列表名称去除首尾空格后不得为空；同一用户下列表名唯一。删除用户时级联删除其列表。`ix\_lists\_user\_created` 支持按用户和创建时间读取列表。



\### 3.10 `list\_items`：列表作品



| 字段 | 类型 | 必填 | 说明 |

|---|---|---:|---|

| `list\_id` | BIGINT | 是 | 外键，关联 `lists.id` |

| `work\_id` | BIGINT | 是 | 外键，关联 `works.id` |

| `recommendation` | VARCHAR(500) | 否 | 推荐语 |

| `position` | INTEGER | 是 | 列表内顺序，默认 0 |

| `added\_at` | TIMESTAMPTZ | 是 | 添加时间 |



`(list\_id, work\_id)` 为复合主键，防止同一作品重复加入同一列表。位置不得小于 0。删除列表或作品时级联删除关联。`ix\_list\_items\_work` 支持查询包含某作品的列表。



\### 3.11 `review\_likes`：短评点赞



| 字段 | 类型 | 必填 | 说明 |

|---|---|---:|---|

| `user\_id` | BIGINT | 是 | 外键，关联 `users.id` |

| `review\_id` | BIGINT | 是 | 外键，关联 `reviews.id` |

| `created\_at` | TIMESTAMPTZ | 是 | 点赞时间 |



`(user\_id, review\_id)` 为复合主键，确保同一用户不能重复点赞同一短评。删除用户或短评时级联删除点赞。`ix\_review\_likes\_review` 支持按短评统计点赞数。



\### 3.12 `user\_follows`：用户关注



| 字段 | 类型 | 必填 | 说明 |

|---|---|---:|---|

| `follower\_id` | BIGINT | 是 | 外键，关注者 |

| `followed\_id` | BIGINT | 是 | 外键，被关注者 |

| `created\_at` | TIMESTAMPTZ | 是 | 关注时间 |



`(follower\_id, followed\_id)` 为复合主键，阻止重复关注；检查约束禁止用户关注自己。删除任一用户时级联删除相关关系。`ix\_user\_follows\_followed` 支持查询某用户的粉丝。



\## 4. 关系与拆表理由



\- \*\*用户与评分、状态、短评、列表：一对多。\*\* 每条记录保存所属用户的外键，用户与作品本身不塞入同一张宽表。

\- \*\*作品与评分、状态、短评：一对多。\*\* 用户行为独立保存，便于验证权限、查询个人记录和统计评分。

\- \*\*作品与标签：多对多。\*\* 使用 `work\_tags` 关联表拆解，避免在作品行保存逗号分隔标签，并可复用标签实体。

\- \*\*作品与人员：一对多。\*\* 使用 `work\_credits` 保存多位人员和角色，避免为导演、作者等不断增加作品表字段。

\- \*\*用户与列表：一对多；列表与作品：多对多。\*\* `list\_items` 承载推荐语、顺序和添加时间等关系属性。

\- \*\*用户与短评：点赞多对多。\*\* `review\_likes` 使用复合主键表达唯一点赞。

\- \*\*用户与用户：自关联多对多。\*\* `user\_follows` 的两列分别引用用户表，表达关注方向。



拆表使重复信息可以复用，并让主外键、唯一约束和删除规则直接表达业务规则。



\## 5. 约束与索引设计



约束负责数据正确性，不只依赖应用层检查：



\- `NOT NULL` 保证用户、作品、评分、短评和关系的必要字段存在。

\- 主键唯一标识每行；关联表使用复合主键阻止重复关系。

\- 外键确保评分、短评、状态、列表项、点赞和关注指向有效实体。

\- `ON DELETE CASCADE` 清理不再有效的从属数据。

\- `CHECK` 限制作品类型、评分范围、状态枚举、年份、来源评分、非空名称以及关注关系。

\- 唯一约束保证用户名、来源作品地址、评分、用户短评、列表名和关系记录不重复。



索引围绕实际读取路径建立：



\- 作品标题小写索引支持不区分大小写的标题检索。

\- 作品类型和年份索引支持按类型与年代筛选。

\- 标签名小写唯一索引支持标签去重和名称查找。

\- 关联表两种方向的索引分别支持按作品查标签和按标签查作品。

\- 评分索引支持作品评分分布、用户评分记录查询。

\- 短评索引支持作品短评时间线、用户短评时间线和来源短评去重。

\- 列表、点赞、关注索引支持用户列表、短评点赞数、关注列表和粉丝列表查询。



\## 6. 评分统计与一致性



作品的用户平均分、评分人数和 1 至 5 星分布由 `work\_rating\_stats` 视图实时计算：



\- `rating\_count`：该作品评分行数。

\- `average\_score`：评分算术平均值，四舍五入到两位小数。

\- `score\_1\_count` 至 `score\_5\_count`：各评分档的行数。



统计以 `ratings` 为唯一事实来源，不把平均分和评分人数冗余写入 `works`。新增、修改或删除评分后，下一次查询视图会根据当前评分表得到最新结果，因此不会发生应用更新统计字段失败导致的数据不一致。来源网站的评分另存在 `works.source\_rating` 和 `works.source\_rating\_count`，与本系统用户评分分开统计。



\## 7. 初始化与迁移



全新数据库可执行 `sql/schema.sql` 创建表、索引和统计视图。增量变更保存在 `sql/migrations/`，部署已有数据库时按顺序执行尚未应用的迁移。爬取数据经清洗后保存于 `data/processed/`，由导入脚本写入 PostgreSQL。

