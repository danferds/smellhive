"""uv run py-smell-agents-experiment <subcomando>: os scripts do experimento.

O candidatos sorteia a ordem em que os projetos são tentados; o dataset grava as
ocorrências cobertas de cada projeto em dataset/dataset.csv; o sortear marca as
que entram no experimento,o executar roda as duas condições em todos os projetos, um de cada vez.
"""

import argparse
import sys
from pathlib import Path

from py_smell_agents.contracts import utc_now
from py_smell_agents.experiment.opencode import DEFAULT_TIMEOUT
from py_smell_agents.experiment.sampling import SEED, TOTAL
from py_smell_agents.experiment.selection import (
    CANDIDATES,
    DATASET,
    DEFAULT_OUTPUT,
    REPETITIONS,
    dataset_projects,
    open_project,
    read_dataset,
)
from py_smell_agents.experiment.tables import read_csv, write_csv


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="py-smell-agents-experiment",
        description="Scripts do experimento: dataset, execução das duas condições, "
        "medição e análise.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    candidatos = commands.add_parser(
        "candidatos",
        help="sorteia a ordem em que os projetos candidatos são tentados e grava "
        "dataset/candidatos.csv",
    )
    candidatos.add_argument(
        "lista",
        type=Path,
        help="CSV dos candidatos, com as colunas name, url, last_commit_sha, stars, "
        "forks e loc",
    )
    candidatos.add_argument(
        "--fora",
        type=_left_out,
        action="append",
        default=[],
        metavar="NOME=MOTIVO",
        help="candidato que fica fora do sorteio, com o motivo; pode repetir",
    )
    _seed(candidatos)
    _output(candidatos)
    candidatos.set_defaults(func=_candidatos)

    dataset = commands.add_parser(
        "dataset",
        help="grava no dataset as ocorrências do projeto que os testes relacionados "
        "que passam executam",
    )
    dataset.add_argument("--projeto", required=True, metavar="NOME")
    _projects(dataset)
    dataset.add_argument(
        "--instalacao",
        required=True,
        metavar="COMANDO",
        help="como as dependências do projeto foram instaladas; vai para o dataset",
    )
    _output(dataset)
    dataset.set_defaults(func=_dataset)

    sortear = commands.add_parser(
        "sortear",
        help="sorteia as ocorrências do experimento entre as cobertas e marca a "
        "coluna amostra do dataset",
    )
    sortear.add_argument(
        "--total",
        type=int,
        default=TOTAL,
        help=f"ocorrências na amostra (padrão: {TOTAL})",
    )
    _seed(sortear)
    _output(sortear)
    sortear.set_defaults(func=_sortear)

    modelo = commands.add_parser(
        "modelo",
        help="grava em <saída>/modelo.json a foto dos metadados do modelo (LLM_MODEL) "
        "e dos provedores no OpenRouter, e confere o LLM_PROVIDER",
    )
    _output(modelo)
    modelo.set_defaults(func=_modelo)

    multiagente = commands.add_parser(
        "multiagente", help="roda o sistema nas ocorrências do projeto no dataset"
    )
    _runs(multiagente)
    multiagente.add_argument("--temperatura", type=float, default=0.0)
    multiagente.set_defaults(func=_multiagente)

    opencode = commands.add_parser(
        "opencode",
        help="roda o OpenCode nas ocorrências do projeto no dataset (condição da QP3)",
    )
    _runs(opencode)
    opencode.add_argument("--temperatura", type=float, default=0.0)
    opencode.add_argument(
        "--modelo",
        help="provedor/modelo do OpenCode (padrão: openrouter/<LLM_MODEL do .env>)",
    )
    opencode.add_argument(
        "--tempo-maximo",
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f"segundos por execução (padrão: {DEFAULT_TIMEOUT})",
    )
    opencode.add_argument("--comando", default="opencode", help="executável")
    opencode.set_defaults(func=_opencode)

    executar = commands.add_parser(
        "executar",
        help="roda o multiagente e depois o OpenCode em cada projeto da amostra, "
        "um projeto de cada vez, até cada arquivo ter as execuções completas; "
        "rodar de novo continua de onde parou",
    )
    _projects(executar, required=False)
    executar.add_argument(
        "--projeto",
        nargs="+",
        metavar="NOME",
        help="só esses projetos (padrão: todos os do dataset, na ordem dos "
        "candidatos)",
    )
    executar.add_argument(
        "--repeticoes",
        type=int,
        default=REPETITIONS,
        help=f"execuções completas por arquivo (padrão: {REPETITIONS})",
    )
    executar.add_argument(
        "--situacao",
        action="store_true",
        help="só mostra quantos arquivos de cada projeto já têm as execuções "
        "completas, sem rodar nada",
    )
    _output(executar)
    executar.set_defaults(func=_executar)

    medir = commands.add_parser(
        "medir", help="gera os CSVs brutos em <saída>/brutos/<projeto>/"
    )
    _projects(medir)
    medir.add_argument(
        "--projeto",
        nargs="+",
        metavar="NOME",
        help="só esses projetos (padrão: todos os do dataset)",
    )
    _output(medir)
    medir.set_defaults(func=_medir)

    analisar = commands.add_parser(
        "analisar",
        help="junta os brutos de todos os projetos e gera os CSVs de resultados "
        "em <saída>/resultados",
    )
    _output(analisar)
    analisar.add_argument(
        "--k",
        type=int,
        default=REPETITIONS,
        help=f"o k do pass@k e da Consistency (padrão: {REPETITIONS})",
    )
    analisar.set_defaults(func=_analisar)

    args = parser.parse_args(argv)
    sys.exit(args.func(args))


def _projects(parser, required: bool = True) -> None:
    parser.add_argument(
        "--projetos",
        required=required,
        type=Path,
        help="pasta com um subdiretório por projeto (<pasta>/<projeto>/.venv)",
    )


def _output(parser) -> None:
    parser.add_argument(
        "--saida",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"pasta dos resultados e dos logs (padrão: {DEFAULT_OUTPUT})",
    )


def _seed(parser) -> None:
    parser.add_argument(
        "--semente",
        type=int,
        default=SEED,
        help=f"semente do sorteio (padrão: {SEED})",
    )


def _left_out(text: str) -> tuple[str, str]:
    name, _, reason = (part.strip() for part in text.partition("="))
    if not name or not reason:
        raise argparse.ArgumentTypeError("use NOME=MOTIVO, como em dono/repo=motivo")
    return name, reason


def _runs(parser) -> None:
    parser.add_argument("--projeto", required=True, metavar="NOME")
    _projects(parser)
    _output(parser)
    parser.add_argument(
        "--repeticoes",
        type=int,
        default=REPETITIONS,
        help=f"execuções completas por arquivo (padrão: {REPETITIONS})",
    )


def _require_dataset() -> None:
    if not DATASET.is_file():
        raise SystemExit(
            f"Falta o dataset ({DATASET}); rode antes o subcomando dataset."
        )


def _targets(project: str):
    _require_dataset()
    try:
        targets = read_dataset(DATASET, project)
    except ValueError as e:
        raise SystemExit(str(e)) from None
    if not targets:
        raise SystemExit(
            f"{project} não tem ocorrências na amostra do dataset ({DATASET}); rode "
            "antes os subcomandos dataset e sortear."
        )
    return targets


def _logger(args, name: str):
    path = Path(args.saida) / "log" / f"{name}.log"
    path.parent.mkdir(parents=True, exist_ok=True)

    def log(message: str) -> None:
        line = f"{utc_now()} {message}"
        print(line, flush=True)
        with path.open("a", encoding="utf-8") as f:
            print(line, file=f)

    return log


def _candidatos(args) -> int:
    from py_smell_agents.experiment.sampling import (
        CANDIDATE_COLUMNS,
        LIST_COLUMNS,
        order_candidates,
    )

    if CANDIDATES.exists():
        raise SystemExit(
            f"{CANDIDATES} já existe: a ordem é sorteada uma vez só. Para sortear "
            "de novo, apague o arquivo."
        )
    left_out = dict(args.fora)
    try:
        rows = order_candidates(
            read_csv(args.lista, LIST_COLUMNS), left_out, args.semente
        )
    except ValueError as e:
        raise SystemExit(str(e)) from None
    log = _logger(args, "candidatos")
    log(
        f"{len(rows) - len(left_out)} candidatos sorteados com a semente "
        f"{args.semente}; {len(left_out)} fora do sorteio"
    )
    log(f"Gravado: {write_csv(CANDIDATES, CANDIDATE_COLUMNS, rows)}")
    return 0


def _sortear(args) -> int:
    from py_smell_agents.experiment.dataset import COLUMNS
    from py_smell_agents.experiment.sampling import INCLUDED, draw_sample

    _require_dataset()
    if not CANDIDATES.is_file():
        raise SystemExit(f"Falta o {CANDIDATES}; rode antes o subcomando candidatos.")
    candidates = read_csv(CANDIDATES, ("projeto", "situacao"))
    included = {r["projeto"] for r in candidates if r["situacao"] == INCLUDED}
    log = _logger(args, "sortear")
    try:
        rows = draw_sample(
            read_csv(DATASET, COLUMNS), included, args.total, args.semente, log
        )
    except ValueError as e:
        raise SystemExit(str(e)) from None
    log(f"Gravado: {write_csv(DATASET, COLUMNS, rows)}")
    return 0


def _dataset(args) -> int:
    from py_smell_agents.experiment.dataset import build_dataset, write_dataset

    try:
        project = open_project(args.projetos, args.projeto)
    except ValueError as e:
        raise SystemExit(str(e)) from None
    log = _logger(args, f"dataset-{args.projeto}")
    rows = build_dataset(project, args.instalacao, log=log)
    log(f"Gravado: {write_dataset(DATASET, args.projeto, rows)}")
    return 0


def _modelo(args) -> int:
    import json
    import os

    from dotenv import load_dotenv

    from py_smell_agents.experiment.model_info import check_providers, model_snapshot

    load_dotenv()
    model = os.getenv("LLM_MODEL")
    if not model:
        raise SystemExit("Defina LLM_MODEL no .env.")
    try:
        snapshot = model_snapshot(model, os.getenv("LLM_PROVIDER") or None)
    except ValueError as e:
        raise SystemExit(str(e)) from None
    path = Path(args.saida) / "modelo.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    log = _logger(args, "modelo")
    ok, message = check_providers(snapshot)
    log(f"{model}: {message}")
    log(f"Gravado: {path}")
    return 0 if ok else 1


def _multiagente(args) -> int:
    from py_smell_agents.config import get_llm
    from py_smell_agents.experiment.multiagent import run_multiagent

    get_llm()  # falha logo se o .env não define o LLM
    failures = run_multiagent(
        _targets(args.projeto),
        args.projetos,
        args.saida,
        args.repeticoes,
        args.temperatura,
        log=_logger(args, f"multiagente-{args.projeto}"),
    )
    return 1 if failures else 0


def _opencode(args) -> int:
    from dotenv import load_dotenv

    from py_smell_agents.experiment.opencode import default_model, run_opencode

    load_dotenv()
    model = args.modelo or default_model()
    if not model:
        print("Informe --modelo ou defina LLM_MODEL no .env.")
        return 2
    failures = run_opencode(
        _targets(args.projeto),
        args.projetos,
        args.saida,
        model,
        args.repeticoes,
        args.temperatura,
        args.tempo_maximo,
        (args.comando,),
        log=_logger(args, f"opencode-{args.projeto}"),
    )
    return 1 if failures else 0


def _executar(args) -> int:
    import os

    from dotenv import load_dotenv

    from py_smell_agents.experiment import execute

    _require_dataset()
    try:
        projects = dataset_projects(DATASET)
    except ValueError as e:
        raise SystemExit(str(e)) from None
    if unknown := set(args.projeto or ()) - set(projects):
        raise SystemExit(f"Fora da amostra do dataset: {', '.join(sorted(unknown))}.")
    candidates = (
        read_csv(CANDIDATES, ("ordem", "projeto")) if CANDIDATES.is_file() else []
    )
    order = execute.project_order(args.projeto or projects, candidates)
    targets = {p: _targets(p) for p in order}
    if args.situacao:
        print("\n".join(execute.progress_table(targets, args.saida, args.repeticoes)))
        return 0
    if args.projetos is None:
        raise SystemExit("Informe a pasta dos projetos em --projetos.")

    load_dotenv()
    if not os.getenv("LLM_PROVIDER"):
        raise SystemExit(
            "Defina LLM_PROVIDER no .env (ex.: mistral): sem ele, o OpenRouter pode "
            "mandar as chamadas a qualquer provedor do modelo."
        )
    key = os.getenv("LLM_API_KEY") or ""
    try:
        status = execute.key_status(key)
    except Exception as e:
        raise SystemExit(
            f"O OpenRouter não aceitou a LLM_API_KEY do .env ({type(e).__name__}: "
            f"{e})."
        ) from None
    if not (Path(args.saida) / "modelo.json").is_file() and execute.subcommand(
        ["modelo", "--saida", str(args.saida)]
    ):
        raise SystemExit("O subcomando modelo falhou; veja a mensagem acima.")

    log = _logger(args, "executar")
    log(f"Início: {len(order)} projetos ({', '.join(order)})")
    log(execute.describe_credit(status))
    finished = execute.run_all(
        targets,
        args.projetos,
        args.saida,
        args.repeticoes,
        credit=lambda: execute.key_status(key),
        command=execute.subcommand,
        log=log,
    )
    return 0 if finished else 1


def _medir(args) -> int:
    from py_smell_agents.experiment.measure import measure_experiment

    _require_dataset()
    try:
        projects = args.projeto or dataset_projects(DATASET)
    except ValueError as e:
        raise SystemExit(str(e)) from None
    log = _logger(args, "medir")
    targets = [t for p in projects for t in _targets(p)]
    for path in measure_experiment(targets, args.projetos, args.saida, log=log):
        log(f"Gravado: {path}")
    return 0


def _analisar(args) -> int:
    from py_smell_agents.experiment.analysis import analyze

    log = _logger(args, "analisar")
    for path in analyze(args.saida, args.k):
        log(f"Gravado: {path}")
    return 0


if __name__ == "__main__":
    main()
