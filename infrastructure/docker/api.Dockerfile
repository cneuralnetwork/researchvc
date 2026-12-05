# Production image for the API server and the background worker (same image, different command).
FROM python:3.12-slim AS build
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
RUN pip install --no-cache-dir uv
WORKDIR /src
COPY pyproject.toml uv.lock* README.md* ./
COPY packages ./packages
COPY apps/api ./apps/api
COPY apps/worker ./apps/worker
RUN uv build --all-packages --wheel -o /wheels \
 && uv venv --python /usr/local/bin/python3 /opt/venv \
 && VIRTUAL_ENV=/opt/venv uv pip install --no-cache /wheels/*.whl

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/* \
    && useradd --system --uid 10001 --home /srv rvc
COPY --from=build /opt/venv /opt/venv
COPY alembic.ini /srv/alembic.ini
COPY infrastructure/migrations /srv/infrastructure/migrations
COPY --chmod=755 infrastructure/docker/start-api.sh /srv/start-api.sh
ENV PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1 RVC_ENV=production RVC_STORAGE_PATH=/data/storage
WORKDIR /srv
RUN mkdir -p /data/storage && chown -R rvc /data
USER rvc
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["rvc-api"]
