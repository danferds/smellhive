import random
from collections import Counter

import pytest

from smellhive.experiment import cli
from smellhive.experiment.cli import main
from smellhive.experiment.dataset import COLUMNS, write_dataset
from smellhive.experiment.sampling import (
    CANDIDATE_COLUMNS,
    EXCLUDED,
    INCLUDED,
    LIST_COLUMNS,
    NOT_TRIED,
    NOT_TRIED_REASON,
    draw_sample,
    order_candidates,
    quotas,
)
from smellhive.experiment.selection import read_dataset
from smellhive.experiment.tables import read_csv, write_csv

NAMES = ("a/mcp", "b/mcp", "c/tool", "d/lib", "e/app", "f/web", "k/pilot")
PILOT = {"k/pilot": "used in the pilot"}


def candidate(name):
    return {
        "name": name,
        "url": f"https://github.com/{name}",
        "last_commit_sha": f"sha-{name}",
        "stars": 100,
        "forks": 50,
        "loc": 1000,
        "domain": name.split("/")[1],
    }


CANDIDATES = [candidate(n) for n in NAMES]


def occurrences(project, smell, n):
    return [
        {
            "project": project,
            "commit": "abc",
            "file": f"{project}/m{i % 3}.py",
            "smell_type": smell,
            "line_start": str(i + 1),
            "occurrence_id": f"{smell}:f:{i + 1}",
        }
        for i in range(n)
    ]


ROWS = [
    *occurrences("p1", "Long statement", 10),
    *occurrences("p2", "Long statement", 2),
    *occurrences("p3", "Long statement", 10),
    *occurrences("p1", "Magic number", 1),
]
PROJECTS = {"p1", "p2", "p3"}


def projects_of(rows):
    return [r["project"] for r in rows]


def test_candidates_order_depends_only_on_the_list_and_the_seed():
    rows = order_candidates(CANDIDATES, PILOT)
    shuffled = random.Random(1).sample(CANDIDATES, len(CANDIDATES))
    assert order_candidates(shuffled, PILOT) == rows
    assert [r.get("order") for r in rows] == [1, 2, 3, 4, 5, 6, None]
    assert sorted(projects_of(rows)) == [
        "a-mcp",
        "app",
        "b-mcp",
        "lib",
        "pilot",
        "tool",
        "web",
    ]
    pilot = rows[-1]
    assert (pilot["project"], pilot["status"], pilot["reason"]) == (
        "pilot",
        EXCLUDED,
        "used in the pilot",
    )
    drawn = {(r["status"], r["reason"]) for r in rows[:-1]}
    assert drawn == {(NOT_TRIED, NOT_TRIED_REASON)}
    other_seed = order_candidates(CANDIDATES, PILOT, seed=7)
    assert projects_of(other_seed) != projects_of(rows)
    with pytest.raises(ValueError, match="x/y"):
        order_candidates(CANDIDATES, {"x/y": "?"})


def test_cli_draws_the_candidates_only_once(tmp_path, monkeypatch):
    listing = tmp_path / "v1.csv"
    write_csv(listing, (*LIST_COLUMNS, "domain"), CANDIDATES)
    path = tmp_path / "dataset" / "candidates.csv"
    monkeypatch.setattr(cli, "CANDIDATES", path)
    output = ["--output", str(tmp_path / "output")]
    args = [
        "candidates",
        str(listing),
        "--exclude",
        "k/pilot = used in the pilot",
        *output,
    ]

    with pytest.raises(SystemExit) as finished:
        main(args)
    assert finished.value.code == 0
    rows = read_csv(path, CANDIDATE_COLUMNS)
    assert [r["order"] for r in rows] == ["1", "2", "3", "4", "5", "6", ""]
    assert (rows[-1]["status"], rows[-1]["reason"]) == (EXCLUDED, "used in the pilot")
    assert (rows[0]["status"], rows[0]["reason"]) == (NOT_TRIED, NOT_TRIED_REASON)
    assert rows[0]["commit"].startswith("sha-") and rows[0]["stars"] == "100"
    domains = {r["domain"] for r in rows}
    assert domains == {"mcp", "tool", "lib", "app", "web", "pilot"}

    with pytest.raises(SystemExit, match="already exists"):
        main(args)
    with pytest.raises(SystemExit) as invalid:
        main(["candidates", str(listing), "--exclude", "k/pilot", *output])
    assert invalid.value.code == 2


def test_quotas_take_the_rare_types_whole_and_split_the_rest():
    rng = random.Random(0)
    quota = quotas({"A": 2, "B": 5, "C": 30, "D": 40}, 30, rng)
    assert (quota["A"], quota["B"]) == (2, 5)
    assert sorted((quota["C"], quota["D"])) == [11, 12]
    # B only fits in the second round, when what is left from A raises the quota
    assert quotas({"A": 3, "B": 12, "C": 50}, 30, rng) == {"A": 3, "B": 12, "C": 15}
    assert quotas({"A": 2, "B": 5}, 30, rng) == {"A": 2, "B": 5}


def test_sample_alternates_the_projects_within_each_type():
    log = []
    rows = draw_sample(ROWS, PROJECTS, total=8, log=log.append)
    sampled = [r for r in rows if r["sampled"] == 1]
    assert len(rows) == len(ROWS) and len(sampled) == 8
    statements = Counter(
        r["project"] for r in sampled if r["smell_type"] == "Long statement"
    )
    assert statements["p2"] == 2
    assert sorted((statements["p1"], statements["p3"])) == [2, 3]
    assert any(r["smell_type"] == "Magic number" for r in sampled)

    assert draw_sample(ROWS, PROJECTS, total=8, log=[].append) == rows
    assert draw_sample(ROWS, PROJECTS, total=8, seed=7, log=[].append) != rows
    assert log[0].startswith("Sample: 8 of 23 covered occurrences, in ")
    assert log[0].endswith("files; seed 42")
    assert "  Long statement: 7 of 22" in log and "  Magic number: 1 of 1" in log
    assert "  p2: 2 of 2" in log


def test_sample_only_takes_projects_included_in_the_candidates():
    with pytest.raises(ValueError, match="not as included in candidates.csv: p3"):
        draw_sample(ROWS, {"p1", "p2"})


def test_cli_marks_the_sample_that_the_runs_read(tmp_path, monkeypatch):
    dataset = tmp_path / "dataset" / "dataset.csv"
    candidates = dataset.with_name("candidates.csv")
    monkeypatch.setattr(cli, "DATASET", dataset)
    monkeypatch.setattr(cli, "CANDIDATES", candidates)
    write_csv(dataset, COLUMNS, ROWS)
    included = [{"project": p, "status": INCLUDED} for p in sorted(PROJECTS)]
    write_csv(candidates, CANDIDATE_COLUMNS, included)

    with pytest.raises(SystemExit) as finished:
        main(["sample", "--total", "8", "--output", str(tmp_path / "output")])
    assert finished.value.code == 0
    marked = read_csv(dataset, COLUMNS)
    assert sum(r["sampled"] == "1" for r in marked) == 8
    targets = read_dataset(dataset, "p2")
    assert sorted(t.occurrence_ids for t in targets) == [
        ("Long statement:f:1",),
        ("Long statement:f:2",),
    ]
    log = (tmp_path / "output" / "log" / "sample.log").read_text("utf-8")
    assert "Sample: 8 of 23 covered occurrences" in log

    write_dataset(dataset, "p2", occurrences("p2", "Long statement", 2))
    with pytest.raises(ValueError, match="run the sample subcommand"):
        read_dataset(dataset, "p1")
