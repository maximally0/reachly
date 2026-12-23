# Build for Linux/amd64. The final target contains only smoke-tested packages and reports.
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f AS build-base
ENV DEBIAN_FRONTEND=noninteractive UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONHASHSEED=0
WORKDIR /project
RUN --mount=type=cache,target=/var/lib/apt/lists,id=reachly-trixie-build,sharing=locked \
    apt-get -o Acquire::Retries=3 update -qq \
    && apt-get install -y --no-install-recommends binutils=2.44-3 \
    && python -m pip install --no-cache-dir --disable-pip-version-check --only-binary=:all: uv==0.12.2
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv,sharing=locked \
    uv sync --locked --no-dev --no-install-project --extra desktop

# Keep the exact GI bridge as an ordinary package. Native GTK/WebKit and typelibs
# must stay on the user's distribution, where they receive security updates.
FROM build-base AS bridge
ARG GI_BINARY=3.50.0-4+b1
ARG GI_SOURCE=3.50.0-4
WORKDIR /bridge
RUN --mount=type=cache,target=/var/lib/apt/lists,id=reachly-trixie-build,sharing=locked \
    sed -i 's/^Types: deb$/Types: deb deb-src/' /etc/apt/sources.list.d/debian.sources \
    && apt-get -o Acquire::Retries=3 update -qq \
    && chown _apt /bridge \
    && apt-get download "python3-gi=$GI_BINARY" \
    && dpkg-deb -x python3-gi_*.deb /bridge/unpacked \
    && install -d -o _apt /bridge/source \
    && cd /bridge/source \
    && apt-get -o Acquire::Retries=3 source --download-only "pygobject=$GI_SOURCE" \
    && test -f ../unpacked/usr/lib/python3/dist-packages/gi/_gi.cpython-313-x86_64-linux-gnu.so

# The release test has no Python installation, build tools or desktop environment.
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS smoke-base
ENV DEBIAN_FRONTEND=noninteractive
RUN --mount=type=cache,target=/var/lib/apt/lists,id=reachly-trixie-test,sharing=locked \
    apt-get -o Acquire::Retries=3 update -qq \
    && apt-get install -y --no-install-recommends \
        gir1.2-gtk-3.0 gir1.2-webkit2-4.1 gir1.2-girepository-2.0 libgirepository-1.0-1 \
        libsqlite3-0 libssl3t64 libreadline8t64 libbz2-1.0 liblzma5 libexpat1 libffi8 zlib1g \
        ca-certificates fonts-dejavu-core dbus-daemon xvfb xauth \
    && ! command -v python3 \
    && groupadd -g 10001 reachly && useradd -m -u 10001 -g 10001 reachly
# The native window uses the same SVG icon as the compiled application.
RUN --mount=type=cache,target=/var/lib/apt/lists,id=reachly-trixie-test,sharing=locked \
    apt-get -o Acquire::Retries=3 update -qq \
    && apt-get install -y --no-install-recommends librsvg2-common

FROM build-base AS frozen
ENV PATH="/project/.venv/bin:$PATH"
COPY engine ./engine
COPY desktop/launcher.py ./desktop/
COPY desktop/linux/Reachly.spec ./desktop/linux/
RUN --network=none python -m PyInstaller --noconfirm --log-level WARN desktop/linux/Reachly.spec \
    && test -x dist/Reachly/Reachly

FROM build-base AS package
ENV PATH="/project/.venv/bin:$PATH"
COPY engine/__init__.py ./engine/
COPY desktop/linux/package.py desktop/linux/START_HERE.txt desktop/linux/org.reachly.Reachly.desktop ./desktop/linux/
COPY LICENSE ./
COPY docs/research/THIRD_PARTY_NOTICES.txt ./docs/research/
COPY src/app/icon.svg ./src/app/
COPY out ./out
RUN --network=none \
    --mount=type=bind,from=frozen,source=/project/dist/Reachly,target=/frozen \
    --mount=type=bind,from=bridge,source=/bridge,target=/bridge \
    --mount=type=tmpfs,target=/payload \
    python desktop/linux/package.py

FROM smoke-base AS tested
RUN --network=none --mount=type=bind,from=package,source=/packages,target=/packages \
    dpkg -i /packages/Reachly-*-linux-amd64.deb
COPY desktop/linux/smoke.sh /opt/linux-smoke.sh
USER 10001:10001
ENV HOME=/home/reachly
WORKDIR /home/reachly
RUN --network=none --mount=type=bind,from=package,source=/packages,target=/packages \
    tr -d '\r' < /opt/linux-smoke.sh > ./check.sh && sh ./check.sh

FROM scratch AS artifacts
COPY --from=package /packages/ /
COPY --from=tested /home/reachly/checks/ /checks/
