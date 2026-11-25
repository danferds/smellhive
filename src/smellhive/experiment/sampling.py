"""Os sorteios do experimento, com semente fixa: a ordem em que os projetos
candidatos são tentados e as ocorrências que entram nas
execuções."""

import random
from collections import Counter, defaultdict
from collections.abc import Callable

SEED = 42
TOTAL = 250
PROJECTS = 12
LIST_COLUMNS = ("name", "url", "last_commit_sha", "stars", "forks", "loc")
CANDIDATE_COLUMNS = (
    "ordem",
    "projeto",
    "repositorio",
    "commit",
    "estrelas",
    "forks",
    "loc",
    "dominio",
    "situacao",
    "motivo",
)
INCLUDED = "incluído"
EXCLUDED = "excluído"
NOT_TRIED = "não tentado"
NOT_TRIED_REASON = f"a seleção chegou a {PROJECTS} projetos antes dele"


def order_candidates(
    rows: list[dict], left_out: dict[str, str] | None = None, seed: int = SEED
) -> list[dict]:
    left_out = left_out or {}
    if unknown := set(left_out) - {r["name"] for r in rows}:
        raise ValueError(f"Não estão na lista: {', '.join(sorted(unknown))}")
    repos = Counter(_repo(r["name"]).lower() for r in rows)
    candidates = [
        {
            "name": r["name"],
            "projeto": _project(r["name"], repos),
            "repositorio": r["url"],
            "commit": r["last_commit_sha"],
            "estrelas": r["stars"],
            "forks": r["forks"],
            "loc": r["loc"],
            "dominio": r.get("dominio", ""),
        }
        for r in rows
    ]
    drawn = sorted(
        (c for c in candidates if c["name"] not in left_out),
        key=lambda c: c["repositorio"].lower(),
    )
    random.Random(seed).shuffle(drawn)
    out = [
        {**c, "ordem": i, "situacao": NOT_TRIED, "motivo": NOT_TRIED_REASON}
        for i, c in enumerate(drawn, 1)
    ]
    for c in candidates:
        if c["name"] in left_out:
            out.append({**c, "situacao": EXCLUDED, "motivo": left_out[c["name"]]})
    return out


def quotas(available: dict[str, int], total: int, rng: random.Random) -> dict[str, int]:
    quota, open_types, budget = {}, sorted(available), total
    while open_types:
        share = budget // len(open_types)
        whole = [t for t in open_types if available[t] <= share]
        if not whole:
            break
        for t in whole:
            quota[t] = available[t]
            budget -= available[t]
        open_types = [t for t in open_types if t not in whole]
    if open_types:
        share, extra = divmod(budget, len(open_types))
        lucky = set(rng.sample(open_types, extra))
        quota |= {t: share + (t in lucky) for t in open_types}
    return quota


def draw_sample(
    rows: list[dict],
    included: set[str],
    total: int = TOTAL,
    seed: int = SEED,
    log: Callable[[str], None] = print,
) -> list[dict]:
    """As linhas do dataset com a coluna amostra: 1 nas sorteadas e 0 nas outras."""
    if outside := sorted({r["projeto"] for r in rows} - included):
        raise ValueError(
            "Estão no dataset, mas não como incluídos no candidatos.csv: "
            + ", ".join(outside)
        )
    rng = random.Random(seed)
    pools: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for row in sorted(rows, key=_order):
        pools[row["tipo"]][row["projeto"]].append(row)
    available = {
        t: sum(map(len, by_project.values())) for t, by_project in pools.items()
    }
    quota = quotas(available, total, rng)

    chosen = set()
    for smell in sorted(pools):
        queues = {
            p: rng.sample(occ, len(occ)) for p, occ in sorted(pools[smell].items())
        }
        turns = rng.sample(sorted(queues), len(queues))
        picked = 0
        while picked < quota[smell]:
            for project in turns:
                if queues[project] and picked < quota[smell]:
                    chosen.add(_key(queues[project].pop()))
                    picked += 1

    marked = [{**r, "amostra": int(_key(r) in chosen)} for r in rows]
    sampled = [r for r in marked if r["amostra"]]
    files = {(r["projeto"], r["arquivo"]) for r in sampled}
    log(
        f"Amostra: {len(sampled)} de {len(rows)} ocorrências cobertas, em "
        f"{len(files)} arquivos; semente {seed}"
    )
    if total > len(rows):
        log(f"O total pedido ({total}) passa das cobertas: entram todas.")
    by_type = Counter(r["tipo"] for r in sampled)
    log("Por tipo (sorteadas de cobertas):")
    for smell in sorted(available):
        log(f"  {smell}: {by_type[smell]} de {available[smell]}")
    covered = Counter(r["projeto"] for r in rows)
    by_project = Counter(r["projeto"] for r in sampled)
    log("Por projeto (sorteadas de cobertas):")
    for project in sorted(covered):
        log(f"  {project}: {by_project[project]} de {covered[project]}")
    return marked


def _repo(name: str) -> str:
    return name.split("/", 1)[1]


def _project(name: str, repos: Counter) -> str:
    repo = _repo(name)
    return name.replace("/", "-", 1) if repos[repo.lower()] > 1 else repo


def _order(row: dict) -> tuple:
    return (
        row["projeto"],
        row["arquivo"],
        int(row["linha_inicio"] or 0),
        row["occurrence_id"],
    )


def _key(row: dict) -> tuple:
    return row["projeto"], row["arquivo"], row["occurrence_id"]
