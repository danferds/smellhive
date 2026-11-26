"""uv run smellhive-experiment <subcommand>: the experiment scripts.

candidates draws the order in which the projects are tried; dataset writes the
covered occurrences of each project to dataset/dataset.csv; sample marks the ones
that enter the experiment; run runs the two conditions on all the projects, one at
a time.
"""

import argparse
import sys
from pathlib import Path

from smellhive.contracts import utc_now
from smellhive.experiment.opencode import DEFAULT_TIMEOUT
from smellhive.experiment.sampling import SEED, TOTAL
from smellhive.experiment.selection import (
    CANDIDATES,
    DATASET,
    DEFAULT_OUTPUT,
    REPETITIONS,
    dataset_projects,
    open_project,
    read_dataset,
)
from smellhive.experiment.tables import read_csv, write_csv


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="smellhive-experiment",
        description="Experiment scripts: dataset, runs of the two conditions, "
        "measurement and analysis.",
    )
    commands = parser.add_subparsers(dest="subcommand", required=True)

    candidates = commands.add_parser(
        "candidates",
        help="draws the order in which the candidate projects are tried and writes "
        "dataset/candidates.csv",
    )
    candidates.add_argument(
        "listing",
        type=Path,
        help="CSV of the candidates, with the columns name, url, last_commit_sha, "
        "stars, forks and loc",
    )
    candidates.add_argument(
        "--exclude",
        type=_excluded,
        action="append",
        default=[],
        metavar="NAME=REASON",
        help="candidate left out of the draw, with the reason; can be repeated",
    )
    _seed(candidates)
    _output(candidates)
    candidates.set_defaults(func=_candidates)

    dataset = commands.add_parser(
        "dataset",
        help="writes to the dataset the occurrences of the project that the passing "
        "related tests run",
    )
    dataset.add_argument("--project", required=True, metavar="NAME")
    _projects(dataset)
    dataset.add_argument(
        "--installation",
        required=True,
        metavar="COMMAND",
        help="how the project's dependencies were installed; it goes into the dataset",
    )
    _output(dataset)
    dataset.set_defaults(func=_dataset)

    sample = commands.add_parser(
        "sample",
        help="draws the experiment's occurrences among the covered ones and marks "
        "the sampled column of the dataset",
    )
    sample.add_argument(
        "--total",
        type=int,
        default=TOTAL,
        help=f"occurrences in the sample (default: {TOTAL})",
    )
    _seed(sample)
    _output(sample)
    sample.set_defaults(func=_sample)

    model = commands.add_parser(
        "model",
        help="writes to <output>/model.json a snapshot of the metadata of the model "
        "(LLM_MODEL) and of its providers on OpenRouter, and checks LLM_PROVIDER",
    )
    _output(model)
    model.set_defaults(func=_model)

    multiagent = commands.add_parser(
        "multiagent", help="runs the system on the project's occurrences in the dataset"
    )
    _run_options(multiagent)
    multiagent.add_argument("--temperature", type=float, default=0.0)
    multiagent.set_defaults(func=_multiagent)

    opencode = commands.add_parser(
        "opencode",
        help="runs OpenCode on the project's occurrences in the dataset (condition of "
        "RQ3)",
    )
    _run_options(opencode)
    opencode.add_argument("--temperature", type=float, default=0.0)
    opencode.add_argument(
        "--model",
        help="provider/model for OpenCode (default: openrouter/<LLM_MODEL in .env>)",
    )
    opencode.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f"seconds per run (default: {DEFAULT_TIMEOUT})",
    )
    opencode.add_argument("--command", default="opencode", help="executable")
    opencode.set_defaults(func=_opencode)

    run = commands.add_parser(
        "run",
        help="runs the multi-agent system and then OpenCode on each project of the "
        "sample, one project at a time, until each file has its complete runs; "
        "running it again resumes where it stopped",
    )
    _projects(run, required=False)
    run.add_argument(
        "--project",
        nargs="+",
        metavar="NAME",
        help="only these projects (default: all in the dataset, in the order of the "
        "candidates)",
    )
    run.add_argument(
        "--repetitions",
        type=int,
        default=REPETITIONS,
        help=f"complete runs per file (default: {REPETITIONS})",
    )
    run.add_argument(
        "--status",
        action="store_true",
        help="only shows how many files of each project already have their complete "
        "runs, without running anything",
    )
    _output(run)
    run.set_defaults(func=_run)

    measure = commands.add_parser(
        "measure", help="writes the raw CSVs to <output>/raw/<project>/"
    )
    _projects(measure)
    measure.add_argument(
        "--project",
        nargs="+",
        metavar="NAME",
        help="only these projects (default: all in the dataset)",
    )
    _output(measure)
    measure.set_defaults(func=_measure)

    analyze = commands.add_parser(
        "analyze",
        help="joins the raw CSVs of all the projects and writes the results CSVs to "
        "<output>/results",
    )
    _output(analyze)
    analyze.add_argument(
        "--k",
        type=int,
        default=REPETITIONS,
        help=f"the k of pass@k and Consistency (default: {REPETITIONS})",
    )
    analyze.set_defaults(func=_analyze)

    args = parser.parse_args(argv)
    sys.exit(args.func(args))


def _projects(parser, required: bool = True) -> None:
    parser.add_argument(
        "--projects-dir",
        required=required,
        type=Path,
        help="folder with one subfolder per project (<folder>/<project>/.venv)",
    )


def _output(parser) -> None:
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"folder of the results and the logs (default: {DEFAULT_OUTPUT})",
    )


def _seed(parser) -> None:
    parser.add_argument(
        "--seed",
        type=int,
        default=SEED,
        help=f"seed of the draw (default: {SEED})",
    )


def _excluded(text: str) -> tuple[str, str]:
    name, _, reason = (part.strip() for part in text.partition("="))
    if not name or not reason:
        raise argparse.ArgumentTypeError("use NAME=REASON, as in owner/repo=reason")
    return name, reason


def _run_options(parser) -> None:
    parser.add_argument("--project", required=True, metavar="NAME")
    _projects(parser)
    _output(parser)
    parser.add_argument(
        "--repetitions",
        type=int,
        default=REPETITIONS,
        help=f"complete runs per file (default: {REPETITIONS})",
    )


def _require_dataset() -> None:
    if not DATASET.is_file():
        raise SystemExit(
            f"The dataset is missing ({DATASET}); run the dataset subcommand first."
        )


def _targets(project: str):
    _require_dataset()
    try:
        targets = read_dataset(DATASET, project)
    except ValueError as e:
        raise SystemExit(str(e)) from None
    if not targets:
        raise SystemExit(
            f"{project} has no occurrences in the dataset sample ({DATASET}); run "
            "the dataset and sample subcommands first."
        )
    return targets


def _logger(args, name: str):
    path = Path(args.output) / "log" / f"{name}.log"
    path.parent.mkdir(parents=True, exist_ok=True)

    def log(message: str) -> None:
        line = f"{utc_now()} {message}"
        print(line, flush=True)
        with path.open("a", encoding="utf-8") as f:
            print(line, file=f)

    return log


def _candidates(args) -> int:
    from smellhive.experiment.sampling import (
        CANDIDATE_COLUMNS,
        LIST_COLUMNS,
        order_candidates,
    )

    if CANDIDATES.exists():
        raise SystemExit(
            f"{CANDIDATES} already exists: the order is drawn only once. To draw it "
            "again, delete the file."
        )
    left_out = dict(args.exclude)
    try:
        rows = order_candidates(
            read_csv(args.listing, LIST_COLUMNS), left_out, args.seed
        )
    except ValueError as e:
        raise SystemExit(str(e)) from None
    log = _logger(args, "candidates")
    log(
        f"{len(rows) - len(left_out)} candidates drawn with seed "
        f"{args.seed}; {len(left_out)} left out of the draw"
    )
    log(f"Written: {write_csv(CANDIDATES, CANDIDATE_COLUMNS, rows)}")
    return 0


def _sample(args) -> int:
    from smellhive.experiment.dataset import COLUMNS
    from smellhive.experiment.sampling import INCLUDED, draw_sample

    _require_dataset()
    if not CANDIDATES.is_file():
        raise SystemExit(
            f"{CANDIDATES} is missing; run the candidates subcommand first."
        )
    candidates = read_csv(CANDIDATES, ("project", "status"))
    included = {r["project"] for r in candidates if r["status"] == INCLUDED}
    log = _logger(args, "sample")
    try:
        rows = draw_sample(
            read_csv(DATASET, COLUMNS), included, args.total, args.seed, log
        )
    except ValueError as e:
        raise SystemExit(str(e)) from None
    log(f"Written: {write_csv(DATASET, COLUMNS, rows)}")
    return 0


def _dataset(args) -> int:
    from smellhive.experiment.dataset import build_dataset, write_dataset

    try:
        project = open_project(args.projects_dir, args.project)
    except ValueError as e:
        raise SystemExit(str(e)) from None
    log = _logger(args, f"dataset-{args.project}")
    rows = build_dataset(project, args.installation, log=log)
    log(f"Written: {write_dataset(DATASET, args.project, rows)}")
    return 0


def _model(args) -> int:
    import json
    import os

    from dotenv import load_dotenv

    from smellhive.experiment.model_info import check_providers, model_snapshot

    load_dotenv()
    model = os.getenv("LLM_MODEL")
    if not model:
        raise SystemExit("Set LLM_MODEL in .env.")
    try:
        snapshot = model_snapshot(model, os.getenv("LLM_PROVIDER") or None)
    except ValueError as e:
        raise SystemExit(str(e)) from None
    path = Path(args.output) / "model.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    log = _logger(args, "model")
    ok, message = check_providers(snapshot)
    log(f"{model}: {message}")
    log(f"Written: {path}")
    return 0 if ok else 1


def _multiagent(args) -> int:
    from smellhive.config import get_llm
    from smellhive.experiment.multiagent import run_multiagent

    get_llm()  # fails early if .env does not set the LLM
    failures = run_multiagent(
        _targets(args.project),
        args.projects_dir,
        args.output,
        args.repetitions,
        args.temperature,
        log=_logger(args, f"multiagente-{args.project}"),
    )
    return 1 if failures else 0


def _opencode(args) -> int:
    from dotenv import load_dotenv

    from smellhive.experiment.opencode import default_model, run_opencode

    load_dotenv()
    model = args.model or default_model()
    if not model:
        print("Pass --model or set LLM_MODEL in .env.")
        return 2
    failures = run_opencode(
        _targets(args.project),
        args.projects_dir,
        args.output,
        model,
        args.repetitions,
        args.temperature,
        args.timeout,
        (args.command,),
        log=_logger(args, f"opencode-{args.project}"),
    )
    return 1 if failures else 0


def _run(args) -> int:
    import os

    from dotenv import load_dotenv

    from smellhive.experiment import execute

    _require_dataset()
    try:
        projects = dataset_projects(DATASET)
    except ValueError as e:
        raise SystemExit(str(e)) from None
    if unknown := set(args.project or ()) - set(projects):
        raise SystemExit(f"Not in the dataset sample: {', '.join(sorted(unknown))}.")
    candidates = (
        read_csv(CANDIDATES, ("order", "project")) if CANDIDATES.is_file() else []
    )
    order = execute.project_order(args.project or projects, candidates)
    targets = {p: _targets(p) for p in order}
    if args.status:
        print("\n".join(execute.progress_table(targets, args.output, args.repetitions)))
        return 0
    if args.projects_dir is None:
        raise SystemExit("Pass the projects folder in --projects-dir.")

    load_dotenv()
    if not os.getenv("LLM_PROVIDER"):
        raise SystemExit(
            "Set LLM_PROVIDER in .env (e.g. mistral): without it, OpenRouter may send "
            "the calls to any provider of the model."
        )
    key = os.getenv("LLM_API_KEY") or ""
    try:
        status = execute.key_status(key)
    except Exception as e:
        raise SystemExit(
            f"OpenRouter did not accept the LLM_API_KEY in .env ({type(e).__name__}: "
            f"{e})."
        ) from None
    if not (Path(args.output) / "model.json").is_file() and execute.subcommand(
        ["model", "--output", str(args.output)]
    ):
        raise SystemExit("The model subcommand failed; see the message above.")

    log = _logger(args, "run")
    log(f"Start: {len(order)} projects ({', '.join(order)})")
    log(execute.describe_credit(status))
    finished = execute.run_all(
        targets,
        args.projects_dir,
        args.output,
        args.repetitions,
        credit=lambda: execute.key_status(key),
        command=execute.subcommand,
        log=log,
    )
    return 0 if finished else 1


def _measure(args) -> int:
    from smellhive.experiment.measure import measure_experiment

    _require_dataset()
    try:
        projects = args.project or dataset_projects(DATASET)
    except ValueError as e:
        raise SystemExit(str(e)) from None
    log = _logger(args, "measure")
    targets = [t for p in projects for t in _targets(p)]
    for path in measure_experiment(targets, args.projects_dir, args.output, log=log):
        log(f"Written: {path}")
    return 0


def _analyze(args) -> int:
    from smellhive.experiment.analysis import analyze

    log = _logger(args, "analyze")
    for path in analyze(args.output, args.k):
        log(f"Written: {path}")
    return 0


if __name__ == "__main__":
    main()
