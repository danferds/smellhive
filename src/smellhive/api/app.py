"""Aplicação FastAPI"""

import argparse
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from smellhive.api.jobs import JobQueue, Runner, run_request
from smellhive.api.routes import create_router
from smellhive.run_output import RUNS_DIR

UI = Path(__file__).parent / "ui"


class Interface(StaticFiles):
    """Sem o cache do navegador: ao recarregar a página, ele confere
    se a interface mudou."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


def create_app(runner: Runner = run_request, runs_dir: Path = RUNS_DIR) -> FastAPI:
    queue = JobQueue(runner)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        queue.shutdown()

    app = FastAPI(title="SmellHive", lifespan=lifespan)
    app.include_router(create_router(queue, runs_dir))
    app.mount("/", Interface(directory=UI, html=True), name="ui")
    return app


app = create_app()


def main() -> None:
    """uv run smellhive-api: API e interface em http://127.0.0.1:8000."""
    import uvicorn

    from smellhive.config import get_llm

    parser = argparse.ArgumentParser(
        prog="smellhive-api",
        description="API para refatorar os implementation smells de arquivos Python.",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    get_llm()  # falha logo se o .env não define o LLM
    uvicorn.run(app, host=args.host, port=args.port)
