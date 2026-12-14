# syntax=docker/dockerfile:1
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /usr/local/bin/uv
ENV PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv PATH="/opt/venv/bin:$PATH" SERVICE_DATA_DIR=/data SERVICE_HOST=0.0.0.0 SERVICE_PORT=29400
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml uv.lock ./
ARG BUILTIN=1
RUN if [ "$BUILTIN" = "1" ]; then \
    uv sync --frozen --no-dev --no-cache --no-install-project --extra builtin --extra service; \
  else \
    uv sync --frozen --no-dev --no-cache --no-install-project --extra service; \
  fi
COPY src ./src
RUN if [ "$BUILTIN" = "1" ]; then \
    uv sync --frozen --no-dev --no-cache --no-editable --extra builtin --extra service; \
  else \
    uv sync --frozen --no-dev --no-cache --no-editable --extra service; \
  fi

EXPOSE 29400
# No weights in the image: download the built-in model from the admin page (kept in /data).
CMD ["python", "-m", "scuti_bard.service"]
