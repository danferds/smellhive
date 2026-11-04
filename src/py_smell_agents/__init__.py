import argparse
import sys


def main() -> None:
    """uv run py-smell-agents <repo> <arquivo>: uma execução sobre o arquivo."""
    from py_smell_agents.config import get_llm
    from py_smell_agents.graph import RunConfig, run_file
    from py_smell_agents.refactor_supervisor import AGENTS

    parser = argparse.ArgumentParser(
        prog="py-smell-agents",
        description="Refatora os implementation smells de um arquivo Python.",
    )
    parser.add_argument("repo", help="raiz do repositório git do projeto alvo")
    parser.add_argument("file", help="arquivo a refatorar, relativo à raiz")
    parser.add_argument(
        "--smells",
        nargs="+",
        choices=list(AGENTS),
        metavar="TIPO",
        help=f"tipos de smell a processar (padrão: todos com agente: {list(AGENTS)})",
    )
    parser.add_argument(
        "--occurrences",
        nargs="+",
        metavar="ID",
        help="occurrence_ids a processar (padrão: todas as dos tipos escolhidos)",
    )
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument(
        "--python",
        default=sys.executable,
        help="interpretador do projeto alvo, usado para rodar os testes dele",
    )
    args = parser.parse_args()

    get_llm()  # falha logo se o .env não define o LLM
    config = RunConfig(temperature=args.temperature, python=args.python)
    summary = run_file(
        args.repo, args.file, args.smells, config, occurrence_ids=args.occurrences
    )
    print(summary.model_dump_json(indent=2))
    sys.exit(0 if summary.status == "complete" else 1)
