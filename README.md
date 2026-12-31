# IncidentDiagnosisAssistant

面向 Grafana 的按需故障调查工具。目标是把请求、指标、日志和链路关联到可复查的诊断依据。

当前代码只实现了报告结构和证据引用范围校验。尚无可启动的调查服务。只使用合成数据，权限风险与开发顺序见 [TASKS.md](docs/TASKS.md)。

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

下载包只含项目文件，解压后如需本地版本控制，可执行 `git init -b main`。本地测试不需要 Grafana、Docker 或模型凭据。
