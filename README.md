# 寻根溯源 - 族谱管理系统

这是按数据库实验 PPTX 要求整理的完整项目骨架，包含 PostgreSQL 数据库设计、Flask 图形化界面、10 万级模拟数据生成、COPY 导入导出、Recursive CTE 查询、索引优化和实验报告草稿。

## 一、技术选型

- 后端界面：Python Flask
- 数据库：PostgreSQL 16
- 主要数据库能力：外键、CHECK、触发器、Recursive CTE、GIN/trigram 模糊索引、COPY 批量导入导出

## 二、目录说明

```text
genealogy_management_system/
  app/                      Flask Web 应用
  data/                     CSV 模拟数据输出目录
  docs/                     实验报告、ER 图、验收清单
  scripts/                  数据生成和检查脚本
  sql/                      建表、核心查询、导入导出、索引性能 SQL
  docker-compose.yml        PostgreSQL 运行环境
  requirements.txt          Python 依赖
```

## 三、快速运行

1. 安装依赖

```powershell
cd D:\vscode\genealogy_management_system
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

2. 启动 PostgreSQL

如果你已经安装并启动了本机 PostgreSQL，且 `pg_hba.conf` 已将 `127.0.0.1/32` 设置为 `trust`，可以直接跳到下一步。注意本机 `localhost` 可能优先解析到 IPv6 `::1`，本项目命令统一使用 `127.0.0.1`。

如果希望使用 Docker，则运行：

```powershell
docker compose up -d
```

3. 生成 10 万成员模拟数据

```powershell
python scripts\generate_data.py --output data --total 100000
```

4. 创建数据库并导入数据

如果数据库不存在，先创建：

```powershell
createdb -h 127.0.0.1 -U postgres -w genealogy_db
```

重建表结构：

```powershell
psql -h 127.0.0.1 -U postgres -d genealogy_db -w -f sql\01_schema.sql
```

导入 CSV：

```powershell
psql -h 127.0.0.1 -U postgres -d genealogy_db -w -f sql\03_import_copy.sql
```

5. 启动应用

```powershell
$env:FLASK_APP="app\app.py"
$env:DATABASE_URL="postgresql://postgres@127.0.0.1:5432/genealogy_db"
.\.venv\Scripts\flask.exe run
```

如果用 `cmd.exe` 启动，请使用带引号的 `set` 语法，避免把空格写进环境变量：

```cmd
cd /d D:\vscode\genealogy_management_system
set "FLASK_APP=app\app.py"
set "DATABASE_URL=postgresql://postgres@127.0.0.1:5432/genealogy_db"
.venv\Scripts\python.exe -m flask run --host 127.0.0.1 --port 5000
```

访问 `http://127.0.0.1:5000`。

导入模拟数据后可用 `user1` 到 `user20` 登录，密码均为 `123456`。

当前已验证的演示 ID：

- 第 1 个族谱总人数：50000。
- 祖先查询成员 ID：`48335`。
- 亲缘链路查询成员 ID：`1669` 与 `2503`。
- 分支导出文件：`data/branch_backup.csv`。
- 完整数据库备份：`data/genealogy_db_backup.sql`。

## 四、满足的实验功能

- 用户注册、登录。
- 用户只能看到自己创建或受邀协作的族谱。
- 族谱创建、协作者邀请。
- Dashboard 显示总人数、男女数量、代数。
- 成员新增、编辑、删除、姓名模糊查询。
- 分支树形预览。
- 输入成员 ID 查询祖先。
- 输入两个成员 ID 查询亲缘链路。
- 10 个族谱、总计 100000 名成员，其中 1 个族谱 50000 人。
- 每个族谱模拟 30 代传承。
- PostgreSQL COPY 导入，分支 CSV 导出。
- 核心 SQL 和 EXPLAIN 性能分析脚本。

## 五、提交建议

建议提交以下内容：

- 整个 `genealogy_management_system` 文件夹。
- `docs/实验报告.md` 作为报告主体。
- `docs/er_diagram.mmd` 可粘贴到 Mermaid 或 draw.io 转成图片。
- `data/*.csv` 作为模拟数据和导出文件。
- 数据库导出文件可用：

```powershell
pg_dump -h 127.0.0.1 -U postgres -d genealogy_db -w -f data\genealogy_db_backup.sql
```

演示时请重点展示：登录权限、Dashboard、成员管理、树形预览、祖先 Recursive CTE 查询、亲缘链路查询、索引前后 EXPLAIN 对比。
