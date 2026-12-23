# Build the UI and Python environment separately. No Node daemon in the runtime.
FROM node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e AS web
WORKDIR /build
ENV NEXT_TELEMETRY_DISABLED=1
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --ignore-scripts --no-audit --no-fund
COPY next.config.ts tsconfig.json ./
COPY src ./src
COPY public ./public
RUN npm run build && test -s out/index.html && test -s out/app/index.html \
    && test -s out/docs/index.html && test -s out/gallery/index.html

FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f AS python-base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /opt/reachly

FROM python-base AS dependencies
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
RUN python -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: uv==0.12.2
COPY pyproject.toml uv.lock ./
ARG DATABASE=sqlite
RUN --mount=type=cache,target=/root/.cache/uv \
    case "$DATABASE" in \
      sqlite) uv sync --locked --no-dev --no-install-project ;; \
      postgres) uv sync --locked --no-dev --no-install-project --extra postgres ;; \
      *) echo "Choose sqlite or postgres" >&2 && exit 1 ;; \
    esac

# This target is useful for headless API and worker testing, without building Next.
FROM python-base AS runtime
LABEL org.opencontainers.image.title="Reachly"
ENV PATH="/opt/reachly/.venv/bin:$PATH" REACHLY_DATA=/var/lib/reachly
RUN groupadd -g 10001 reachly \
    && useradd -g 10001 -u 10001 -M -d /var/lib/reachly -s /usr/sbin/nologin reachly \
    && install -d -o 10001 -g 10001 -m 0700 /var/lib/reachly
COPY --from=dependencies /opt/reachly/.venv ./.venv
COPY docker/entry.py docker/health.py docker/snapshot.py ./docker/
COPY LICENSE docs/research/THIRD_PARTY_NOTICES.txt ./
COPY engine ./engine
USER 10001:10001
EXPOSE 7788
HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=4 CMD ["python", "docker/health.py"]
ENTRYPOINT ["python", "docker/entry.py"]
CMD ["python", "-m", "engine", "serve", "--host", "0.0.0.0", "--port", "7788"]

FROM runtime AS release
COPY --from=web /build/out ./out
