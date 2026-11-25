# SmellHive image: the system, DPy for Linux and the tools to install the
# dependencies of the target projects.
FROM python:3.12-slim-bookworm

COPY --from=ghcr.io/astral-sh/uv:0.11.14 /uv /uvx /bin/

RUN apt-get update \
    && apt-get install -y --no-install-recommends git build-essential ripgrep \
    && rm -rf /var/lib/apt/lists/*

# OpenCode, the comparison condition of RQ3, at a fixed version: the Linux binary
# of the official npm package, so Node is not needed.
ARG OPENCODE_VERSION=1.19.5
ADD https://registry.npmjs.org/opencode-linux-x64/-/opencode-linux-x64-${OPENCODE_VERSION}.tgz /tmp/opencode.tgz
RUN tar -xzf /tmp/opencode.tgz -C /tmp \
    && install -m 755 /tmp/package/bin/opencode /usr/local/bin/opencode \
    && rm -rf /tmp/package /tmp/opencode.tgz

# Identity of the commits on the refactoring branches; safe.directory because the
# projects mounted from outside the container belong to another user.
RUN git config --system user.name "smellhive" \
    && git config --system user.email "smellhive@localhost" \
    && git config --system --add safe.directory "*"

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1
WORKDIR /app

COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-install-project

COPY scripts scripts
RUN .venv/bin/python scripts/install_dpy.py

COPY config config
COPY src src
COPY tests tests
RUN uv sync --frozen

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
CMD ["smellhive-api", "--host", "0.0.0.0"]
