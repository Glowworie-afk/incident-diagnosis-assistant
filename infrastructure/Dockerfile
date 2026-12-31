FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev
COPY alembic.ini ./
COPY migrations/ migrations/
COPY infrastructure/intake.sql infrastructure/intake.sql
COPY src/ src/
ENV PYTHONPATH=/app/src
USER 65534
CMD ["/app/.venv/bin/python","-B","-m","ida.intake"]
