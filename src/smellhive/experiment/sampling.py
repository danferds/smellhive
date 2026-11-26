"""The experiment's draws, with a fixed seed: the order in which the candidate
projects are tried and the occurrences that go into the runs."""

import random
from collections import Counter, defaultdict
from collections.abc import Callable

SEED = 42
TOTAL = 250
PROJECTS = 12
LIST_COLUMNS = ("name", "url", "last_commit_sha", "stars", "forks", "loc")
CANDIDATE_COLUMNS = (
    "order",
    "project",
    "repository",
    "commit",
    "stars",
    "forks",
    "loc",
    "domain",
    "status",
    "reason",
)
INCLUDED = "included"
EXCLUDED = "excluded"
NOT_TRIED = "not tried"
NOT_TRIED_REASON = f"the selection reached {PROJECTS} projects before it"


def order_candidates(
    rows: list[dict], left_out: dict[str, str] | None = None, seed: int = SEED
) -> list[dict]:
    left_out = left_out or {}
    if unknown := set(left_out) - {r["name"] for r in rows}:
        raise ValueError(f"Not in the list: {', '.join(sorted(unknown))}")
    repos = Counter(_repo(r["name"]).lower() for r in rows)
    candidates = [
        {
            "name": r["name"],
            "project": _project(r["name"], repos),
            "repository": r["url"],
            "commit": r["last_commit_sha"],
            "stars": r["stars"],
            "forks": r["forks"],
            "loc": r["loc"],
            "domain": r.get("domain", ""),
        }
        for r in rows
    ]
    drawn = sorted(
        (c for c in candidates if c["name"] not in left_out),
        key=lambda c: c["repository"].lower(),
    )
    random.Random(seed).shuffle(drawn)
    out = [
        {**c, "order": i, "status": NOT_TRIED, "reason": NOT_TRIED_REASON}
        for i, c in enumerate(drawn, 1)
    ]
    for c in candidates:
        if c["name"] in left_out:
            out.append({**c, "status": EXCLUDED, "reason": left_out[c["name"]]})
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
    """The dataset rows with the sampled column: 1 if drawn, 0 if not."""
    if outside := sorted({r["project"] for r in rows} - included):
        raise ValueError(
            "In the dataset, but not as included in candidates.csv: "
            + ", ".join(outside)
        )
    rng = random.Random(seed)
    pools: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for row in sorted(rows, key=_order):
        pools[row["smell_type"]][row["project"]].append(row)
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

    marked = [{**r, "sampled": int(_key(r) in chosen)} for r in rows]
    sampled = [r for r in marked if r["sampled"]]
    files = {(r["project"], r["file"]) for r in sampled}
    log(
        f"Sample: {len(sampled)} of {len(rows)} covered occurrences, in "
        f"{len(files)} files; seed {seed}"
    )
    if total > len(rows):
        log(f"The requested total ({total}) exceeds the covered ones: all go in.")
    by_type = Counter(r["smell_type"] for r in sampled)
    log("By type (sampled of covered):")
    for smell in sorted(available):
        log(f"  {smell}: {by_type[smell]} of {available[smell]}")
    covered = Counter(r["project"] for r in rows)
    by_project = Counter(r["project"] for r in sampled)
    log("By project (sampled of covered):")
    for project in sorted(covered):
        log(f"  {project}: {by_project[project]} of {covered[project]}")
    return marked


def _repo(name: str) -> str:
    return name.split("/", 1)[1]


def _project(name: str, repos: Counter) -> str:
    repo = _repo(name)
    return name.replace("/", "-", 1) if repos[repo.lower()] > 1 else repo


def _order(row: dict) -> tuple:
    return (
        row["project"],
        row["file"],
        int(row["line_start"] or 0),
        row["occurrence_id"],
    )


def _key(row: dict) -> tuple:
    return row["project"], row["file"], row["occurrence_id"]
