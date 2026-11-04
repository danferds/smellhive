"""Aplicação FastAPI"""

import argparse
from contextlib import asynccontextmanager

from fastapi import FastAPI

from py_smell_agents.api.jobs import JobQueue, Runner, run_request
from py_smell_agents.api.routes import create_router


def create_app(runner: Runner = run_request) -> FastAPI:
    queue = JobQueue(runner)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        queue.shutdown()

    app = FastAPI(title="py-smell-agents", lifespan=lifespan)
    app.include_router(create_router(queue))
    return app


app = create_app()


def main() -> None:
    """uv run py-smell-agents-api: sobe a API em http://127.0.0.1:8000."""
    import uvicorn

    from py_smell_agents.config import get_llm

    parser = argparse.ArgumentParser(
        prog="py-smell-agents-api",
        description="API para refatorar os implementation smells de arquivos Python.",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    get_llm()  # falha logo se o .env não define o LLM
    uvicorn.run(app, host=args.host, port=args.port)
