import argparse
import sys


def main() -> None:
    """uv run smellhive <repo> <file>: one run over the file."""
    from smellhive.config import get_llm
    from smellhive.graph import RunConfig, run_file
    from smellhive.refactor_supervisor import AGENTS

    parser = argparse.ArgumentParser(
        prog="smellhive",
        description="Refactors the implementation smells of a Python file.",
    )
    parser.add_argument("repo", help="root of the target project's git repository")
    parser.add_argument("file", help="file to refactor, relative to the root")
    parser.add_argument(
        "--smells",
        nargs="+",
        choices=list(AGENTS),
        metavar="TYPE",
        help=f"smell types to process (default: all with an agent: {list(AGENTS)})",
    )
    parser.add_argument(
        "--occurrences",
        nargs="+",
        metavar="ID",
        help="occurrence_ids to process (default: all of the chosen types)",
    )
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument(
        "--python",
        default=sys.executable,
        help="interpreter of the target project, used to run its tests",
    )
    args = parser.parse_args()

    get_llm()  # fails early if .env does not set the LLM
    config = RunConfig(temperature=args.temperature, python=args.python)
    summary = run_file(
        args.repo, args.file, args.smells, config, occurrence_ids=args.occurrences
    )
    print(summary.model_dump_json(indent=2))
    sys.exit(0 if summary.status == "complete" else 1)
