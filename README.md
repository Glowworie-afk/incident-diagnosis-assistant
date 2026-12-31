# IncidentDiagnosisAssistant

面向 Grafana 的按需故障调查工具。目标是把请求、指标、日志和链路关联到可复查的诊断依据。

目前提供两个原生 Grafana 页面、调查受理、任务执行与版本管理及报告引用校验。仅限隔离合成数据，未接入 AI 或真实业务。权限风险与开发顺序见 [TASKS.md](docs/TASKS.md)。

## 启动 T05 实验环境

需要 Docker Compose v2、Python 3.12 和空闲本机端口 3000、8080。首次在项目根目录的 Bash 终端运行以下命令，保持该终端打开。四个密码仅供本机使用。重新进入终端时需恢复相同的环境变量。

```bash
export GRAFANA_PASSWORD="$(openssl rand -hex 16)"
export POSTGRES_PASSWORD="$(openssl rand -hex 16)"
export IDA_DB_PASSWORD="$(openssl rand -hex 16)"
export REPORT_PASSWORD="$(openssl rand -hex 16)"
export COMPOSE_PROJECT_NAME=ida-t05
docker compose config -q
docker compose up -d --build
docker compose ps
```

打开 [Grafana](http://127.0.0.1:3000)，用户名为 `admin`。在本机用 `printf '%s\n' "$GRAFANA_PASSWORD"` 查看随机密码，勿分享终端内容。等 Grafana 和 Loki 启动后，在同一终端执行：

```bash
python3 tests/integration/check_lab.py
```

脚本分别请求测试应用的 `/fail` 和 `/ok`。Alloy 读取结构化日志，转发给 Loki。脚本经 Grafana 数据源代理检查两个 ID 的状态码并验证随机 ID 无匹配。若冷启动尚未结束，查看 `docker compose logs --tail 30 alloy loki grafana`，待就绪后重试。PostgreSQL 保存调查和版本，不参与日志查询。

1. [Application Overview](http://127.0.0.1:3000/d/ida-overview) 展示所选时间窗内的日志条数、每分钟滚动请求量与失败记录。仅统计本实验应用记录的请求。零条记录可能是未产生流量或尚未采集。
2. 复制日志中的 32 位 request_id，点击 **Investigate**，也可直接打开 [Incident Investigation](http://127.0.0.1:3000/d/ida-investigation)。在 Request ID 中粘贴并按回车。上方只展示该请求，下方展示同期全部失败作为参照。实测 Grafana 11.6.0 即使设置 skipUrlSync，仍会将 ID 写入地址栏。只输入随机合成 ID，切勿粘贴日志、令牌或业务标识。
3. 停止实验用 `docker compose stop`。再次启动用 `docker compose start`。该环境可丢弃，容器重建可能清除数据。不要导入真实日志或复用生产密码。

![应用概览](docs/screenshots/IDA-Overview.png)

![请求调查](docs/screenshots/IDA-Investigation.png)

## 提交一次调查

仅用于新建的隔离实验。若已有旧版数据，请停用旧项目并使用独立的 Compose 项目名。数据库初始化只对空卷生效，不要删除旧库。保留首次生成的密码，重复启动时仍需使用原值。

1. 登录实验 Grafana，在 **Administration → Users and access → Service accounts** 创建 Viewer 服务账号，生成短期令牌。不要使用管理员令牌。
2. 在同一 Bash 终端执行以下命令。输入令牌时终端不回显。

```bash
read -rs -p "Viewer token: " IDA_VIEWER_TOKEN
export IDA_VIEWER_TOKEN
docker compose --profile intake up -d --build
docker compose --profile intake ps
```

3. 打开应用概览，在标题含 **Ctrl + drag** 的时间序列面板中按 Ctrl（Mac 可试 Cmd）拖选过去 24 小时内、不超过 60 分钟的区间。输入简短测试说明，添加唯一标签 `ida-start`，按 Enter 确认标签并保存。只用合成文本，原始注释对同工作区读者可见。
4. 轮询间隔约 5 秒，仪表盘每 10 秒刷新。在 **Investigation inbox** 核对编号和时间窗。Queued 表示等待执行，Completed 表示演练完成，尚未调用 AI。Rejected 表示未受理。请检查面板、区间、标签及 500 字限制，新建注释后重试。同一注释不会重复建单。
5. 可在完成下方 uv 依赖安装后执行 `uv run --locked python tests/integration/check_intake.py`。脚本在本机实验实例写入四条合成注释，检查一个受理、两个拒绝和一个忽略。停止环境用 `docker compose --profile intake stop`。

![T04 的受理记录，T05 启动执行进程后会继续处理排队任务](docs/screenshots/IDA-Intake.png)

实验版本每轮查找过去 48 小时至未来 24 小时内的候选注释，超出该范围不产生回执。超过 1,000 条时停止该轮并记错，分页待实现。排查连接或令牌问题可查看 `docker compose --profile intake logs --tail 30 intake`。服务只接受合成数据配置，未实现按提交人授权。

## 补充调查信息

等首次调查显示 Completed 后，在同一面板新建区间注释。只添加标签 `ida-revise`，说明填写 `IDA-1 v1 mount=ro`，将编号和版本替换为页面上的实际值。刷新后核对同一编号下的两行记录。v2 沿用首次调查的时间窗。若提示 Version conflict，请先阅读最新版本，再决定是否补充。

![同一调查的两个版本及过期提交](docs/screenshots/IDA-Revisions.png)

**核对修订结果**　再次用 v1 新建一条修订注释，检查回执是否提示 Version conflict。刷新页面后，原有两版应保持不变。如果出现 Failed 且提示执行结果未知，先核实执行状态，再决定是否通过新注释重试。

### 已有 T04 数据库

新库自动迁移。旧库先停止写入、备份并在隔离副本上验证。仅当旧库结构与 infrastructure/intake.sql 一致且没有 Alembic 版本表时，使用对应副本的项目名和原凭据执行以下命令。结构不一致时请先核对差异。启动 worker 后会处理原有排队任务。若升级失败，停止服务并在独立数据库中恢复备份。保留原卷和升级后的历史记录。

```bash
docker compose build migrate
docker compose run --rm migrate /app/.venv/bin/alembic stamp t04
docker compose run --rm migrate
```

## 本地验证

安装 uv 和 Python 3.12 后，在项目根目录运行以下命令。

```bash
uv sync --locked
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked mypy src
uv run --locked pytest -q tests/unit
```

## 文档

- [产品需求](docs/PRD.md) · [技术架构](docs/ARCHITECTURE.md) · [事故调研](docs/INCIDENT_RESEARCH.md)
- [开发规范](CONTRIBUTING.md) · [AI 协作指南](AGENTS.md)

下载包只含项目文件，解压后如需本地版本控制，可执行 `git init -b main`。报告单元测试不需要 Grafana、Docker 或模型凭据。
