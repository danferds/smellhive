# Imagem do py-smell-agents: o sistema, o DPy para Linux e as ferramentas para
# instalar as dependências dos projetos alvo. As chaves do LLM entram só na
# hora de rodar (--env-file .env); nunca ficam na imagem.
FROM python:3.12-slim-bookworm

COPY --from=ghcr.io/astral-sh/uv:0.11.14 /uv /uvx /bin/

RUN apt-get update \
    && apt-get install -y --no-install-recommends git build-essential \
    && rm -rf /var/lib/apt/lists/*

# Identidade dos commits dos branches de refatoração; safe.directory porque os
# projetos montados de fora do contêiner pertencem a outro usuário.
RUN git config --system user.name "py-smell-agents" \
    && git config --system user.email "py-smell-agents@localhost" \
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
CMD ["py-smell-agents-api", "--host", "0.0.0.0"]
