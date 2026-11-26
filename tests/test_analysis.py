from itertools import product
from math import nan

import pandas as pd
import pytest

from smellhive.experiment.analysis import (
    analyze,
    cliffs_delta,
    compare_srr_per_type,
    holm,
    holm_family,
    magnitude,
    mcnemar,
    paired_change,
    pass_all,
    pass_at,
    srr_type_changes,
)
from smellhive.experiment.measure import (
    METRIC_COLUMNS,
    OCCURRENCE_COLUMNS,
    SMELL_COLUMNS,
)
from smellhive.experiment.metrics import NAMES
from smellhive.experiment.tables import write_csv

LONG = "Long method:nightly_rate:12"
# Example used in the discussion of the RQ1 metrics: A, B, C and D in 3 runs
MULTIAGENT = {
    "A": ("resolved", "resolved", "unresolved"),
    "B": ("skipped", "resolved", "resolved"),
    "C": ("resolved", "resolved", "resolved"),
    "D": ("unresolved", "unresolved", "unresolved"),
}
OPENCODE = {
    "A": ("unresolved",) * 3,
    "B": ("resolved", "unresolved", "unresolved"),
    "C": ("resolved",) * 3,
    "D": ("unresolved",) * 3,
}
# SRR example: target occurrences and smells of each type, before and in the 3 runs
TARGETS = {
    "pricing.py": {"Long method": 2, "Magic number": 3},
    "reports.py": {"Long method": 1, "Magic number": 1},
    "money.py": {"Magic number": 1},
}
SMELLS = {
    "pricing.py": {"Long method": (2, [0, 1, 0]), "Magic number": (10, [7, 7, 9])},
    "reports.py": {"Long method": (1, [1, 0, 0]), "Magic number": (4, [3, 5, 3])},
    "money.py": {
        "Long method": (0, [0, 0, 1]),
        "Magic number": (8, [8, 6, 6]),
        "Long identifier": (0, [0, 1, 0]),
    },
}


def close(value):
    """The results CSVs keep 6 significant digits."""
    return pytest.approx(value, rel=1e-5)


def rq1_rows(condition, statuses):
    for name, runs in statuses.items():
        for run, status in enumerate(runs, 1):
            yield {
                "condition": condition,
                "project": "hotel",
                "file": "pricing.py",
                "run": run,
                "occurrence_id": f"Complex conditional:f:{name}",
                "smell_type": "Complex conditional",
                "status": status,
                "success": status in ("resolved", "skipped"),
                "removed_by": LONG if status == "skipped" else None,
            }


# RQ3 by type: groups of occurrences of each type, with the status of the runs
# in the multi-agent system and in OpenCode
BY_TYPE = {
    "Long statement": [(12, "resolved", "unresolved")],
    "Magic number": [(6, "resolved", "unresolved"), (4, "resolved", "resolved")],
    "Long method": [(3, "resolved", "unresolved")],
}


def typed_rows(condition, runs=3):
    for smell_type, groups in BY_TYPE.items():
        statuses = [(ours, theirs) for n, ours, theirs in groups for _ in range(n)]
        for i, (ours, theirs) in enumerate(statuses):
            status = ours if condition == "multiagent" else theirs
            for run in range(1, runs + 1):
                yield {
                    "condition": condition,
                    "project": "hotel",
                    "file": "pricing.py",
                    "run": run,
                    "occurrence_id": f"{smell_type}:f:{i}",
                    "smell_type": smell_type,
                    "status": status,
                    "success": status == "resolved",
                }


def target_rows(condition):
    for file, types in TARGETS.items():
        for smell_type, n in types.items():
            for i, run in product(range(n), (1, 2, 3)):
                yield {
                    "condition": condition,
                    "project": "hotel",
                    "file": file,
                    "run": run,
                    "occurrence_id": f"{smell_type}:f:{i}",
                    "smell_type": smell_type,
                    "status": "resolved",
                    "success": True,
                }


def file_rows(condition, valid=lambda file, run: True, cc_change=-1.0):
    """The 6 metrics are 10, 11, ... before; after, only cc changes."""
    for file in SMELLS:
        for run in (1, 2, 3):
            metrics = {}
            for i, name in enumerate(NAMES):
                change = cc_change if name == "cc" else 0
                metrics[f"{name}_before"] = 10.0 + i
                metrics[f"{name}_after"] = 10.0 + i + change
            yield {
                "condition": condition,
                "project": "hotel",
                "file": file,
                "run": run,
                "compiles_and_passes_tests": valid(file, run),
                **metrics,
            }


def smell_rows(condition):
    for file, types in SMELLS.items():
        for run in (1, 2, 3):
            for smell_type, (before, after) in types.items():
                yield {
                    "condition": condition,
                    "project": "hotel",
                    "file": file,
                    "run": run,
                    "smell_type": smell_type,
                    "before": before,
                    "after": after[run - 1],
                }


def analyzed(tmp_path, rq1):
    raw = tmp_path / "raw" / "hotel"
    write_csv(raw / "occurrences.csv", OCCURRENCE_COLUMNS, rq1)
    write_csv(
        raw / "metrics.csv",
        METRIC_COLUMNS,
        [
            *file_rows("multiagent"),
            *file_rows("opencode", lambda f, r: f != "money.py", cc_change=0.5),
        ],
    )
    write_csv(
        raw / "smells.csv",
        SMELL_COLUMNS,
        [*smell_rows("multiagent"), *smell_rows("opencode")],
    )
    return {p.stem: pd.read_csv(p) for p in analyze(tmp_path)}


@pytest.fixture
def results(tmp_path):
    rq1 = [*rq1_rows("multiagent", MULTIAGENT), *rq1_rows("opencode", OPENCODE)]
    return analyzed(tmp_path, rq1)


@pytest.fixture
def srr(tmp_path):
    return analyzed(tmp_path, [*target_rows("multiagent"), *target_rows("opencode")])


def test_pass_at_k_and_pass_all():
    assert pass_at(3, 2, 3) == 1.0 and pass_at(3, 0, 3) == 0.0
    assert pass_at(5, 2, 3) == pytest.approx(1 - 1 / 10)
    assert pass_all(3, 3, 3) == 1.0 and pass_all(3, 2, 3) == 0.0
    assert pass_all(5, 4, 3) == pytest.approx(4 / 10)
    assert pass_at(2, 2, 3) != pass_at(2, 2, 3)  # nan: fewer runs than k


def test_cliffs_delta_within_pairs_and_magnitude():
    assert cliffs_delta([-1, -2]) == -1.0
    assert cliffs_delta([2, 1, 0, -3]) == 0.25  # (2 increases - 1 decrease) / 4 pairs
    assert cliffs_delta([1, -1, 0]) == 0.0
    assert [magnitude(d) for d in (0.1, -0.2, 0.4, -0.9)] == [
        "negligible",
        "small",
        "medium",
        "large",
    ]


def test_holm_adjusts_in_order_and_keeps_missing_values():
    adjusted = holm(pd.Series([0.01, 0.04, 0.03, nan]))
    assert list(adjusted.iloc[:3]) == pytest.approx([0.03, 0.06, 0.06])
    assert pd.isna(adjusted.iloc[3])


def test_mcnemar_uses_only_the_discordant_pairs():
    x, y = pd.Series([1, 1, 1, 1, 1, 1, 0]), pd.Series([0, 0, 0, 0, 0, 0, 0])
    assert mcnemar(x, y) == pytest.approx(2 / 2**6)
    assert mcnemar(x, x) == 1.0


def test_rq1_rates_match_the_worked_example(results):
    table = results["rq1_success"].set_index("smell_type")
    main = table.loc["all"]
    assert (main["occurrences"], main["pass@1"]) == (4, pytest.approx(2.6667 / 4, 1e-3))
    assert (main["pass@3"], main["consistency"]) == (0.75, 0.5)
    assert sorted(table.index) == ["Complex conditional", "all"]


def test_rq1_and_rq2_are_about_the_system_only(results):
    for name in ("rq1_success", "rq1_indirect_success", "rq2_metrics", "rq2_srr"):
        assert "condition" not in results[name].columns
    assert len(results["rq2_srr"]) == 1


def test_indirect_successes_are_counted_by_who_removed_them(results):
    row = results["rq1_indirect_success"].iloc[0]
    assert row["smell_type"] == "Complex conditional"
    assert row["removing_type"] == "Long method"
    assert (row["runs"], row["share_of_successes"]) == (1, 1 / 8)


def test_srr_divides_the_reduction_by_the_targets(srr):
    summary = srr["rq2_srr"].iloc[0]
    assert summary["targets"] == 8
    assert summary["mean_srr"] == close((80 + 50 + 200 / 3) / 3)
    assert summary["median_srr"] == close(200 / 3)


def test_srr_per_type_is_calculated_in_the_files_with_targets_of_the_type(srr):
    # Long method: pricing.py (2 targets, 2 → 1/3) and reports.py (1 target, 1 → 1/3)
    per_type = srr["rq2_srr_by_type"].set_index("smell_type")
    method = per_type.loc["Long method"]
    assert (method["files"], method["targets"]) == (2, 3)
    assert method["mean_srr"] == close(((2 - 1 / 3) / 2 * 100 + (1 - 1 / 3) * 100) / 2)
    # Magic number: 77.8% in pricing.py, 33.3% in reports.py and 133.3% in money.py
    magic = per_type.loc["Magic number"]
    assert magic["mean_srr"] == close((700 / 9 + 100 / 3 + 400 / 3) / 3)
    assert magic["median_srr"] == close(700 / 9)
    assert pd.isna(magic["p_wilcoxon"]) and pd.isna(magic["direction"])  # 3 files
    # the Long identifier created in money.py has no target: it is not counted by type
    assert "Long identifier" not in per_type.index


def test_rq3_counts_an_invalid_run_as_a_discarded_refactoring(srr):
    # OpenCode has no valid run in money.py: there, the after is the before and the
    # SRR is 0%. In the other two files, the counts are the same.
    row = srr["rq3_srr"].iloc[0]
    assert (row["files"], row["files_left_out"]) == (3, 0)
    for condition in ("multiagent", "opencode"):
        assert row[f"{condition}_targets"] == 5 + 2 + 1
        assert row[f"{condition}_smells_before"] == close(12 + 5 + 8)
    assert row["multiagent_mean_srr"] == close((80 + 50 + 200 / 3) / 3)
    assert row["opencode_mean_srr"] == close((80 + 50 + 0) / 3)
    assert row["multiagent_smells_after"] == close(8 + 4 + 22 / 3)
    assert row["opencode_smells_after"] == close(8 + 4 + 8)
    assert row["cliffs_delta"] == close(1 / 3)
    assert "srr" not in set(srr["rq3_quality"]["metric"])


def test_rq3_puts_the_srr_per_type_side_by_side(srr):
    # OpenCode's money.py counts as a discarded refactoring: SRR 0%
    magic = srr["rq3_srr_by_type"].set_index("smell_type").loc["Magic number"]
    assert (magic["files"], magic["targets"]) == (3, 5)
    assert magic["multiagent_mean_srr"] == close((700 / 9 + 100 / 3 + 400 / 3) / 3)
    assert magic["opencode_mean_srr"] == close((700 / 9 + 100 / 3 + 0) / 3)
    assert pd.isna(magic["p_wilcoxon"])  # fewer than 10 files


def type_files(condition, after, smell_type="Magic number", n=10):
    """n files with 1 target of the type and 2 smells of it before."""
    return [
        {
            "condition": condition,
            "project": "hotel",
            "file": f"m{i}.py",
            "smell_type": smell_type,
            "before": 2.0,
            "after": after,
            "targets": 1,
            "srr": (2.0 - after) * 100,
        }
        for i in range(n)
    ]


def test_srr_per_type_is_tested_from_10_files():
    files = pd.DataFrame(
        [
            *type_files("multiagent", 1.0),
            *type_files("multiagent", 1.0, "Long method", n=9),
            *type_files("opencode", 2.0),
            *type_files("opencode", 2.0, "Long method", n=9),
        ]
    )
    rq2 = srr_type_changes(files[files["condition"] == "multiagent"]).set_index(
        "smell_type"
    )
    magic = rq2.loc["Magic number"]
    assert (magic["files"], magic["mean_srr"]) == (10, 100.0)
    assert magic["p_holm"] < 0.05 and magic["direction"] == "decreases"
    assert (magic["cliffs_delta"], magic["magnitude"]) == (-1.0, "large")
    few = rq2.loc["Long method"]
    assert pd.isna(few["p_wilcoxon"]) and (few["direction"], few["magnitude"]) == (
        "",
        "",
    )

    rq3 = compare_srr_per_type(files).set_index("smell_type")
    magic = rq3.loc["Magic number"]
    assert (magic["multiagent_mean_srr"], magic["opencode_mean_srr"]) == (100.0, 0.0)
    assert magic["p_holm"] < 0.05 and magic["direction"] == "multiagent higher"
    assert magic["cliffs_delta"] == 1.0
    assert rq3.loc["Long method", "direction"] == ""


def test_metric_change_reports_direction_and_effect(results):
    table = results["rq2_metrics"].set_index("metric")
    cc = table.loc["cc"]
    assert (cc["files"], cc["mean_delta"]) == (3, -1.0)
    assert cc["cliffs_delta"] == -1.0 and cc["magnitude"] == "large"
    loc = table.loc["loc"]
    assert (loc["mean_delta"], loc["p_wilcoxon"]) == (0, 1.0)
    assert loc["direction"] == "not significant"
    # Holm joins the 6 metrics and the SRR, in RQ2 and in RQ3
    assert (table["p_holm"] >= table["p_wilcoxon"]).all()
    assert (
        results["rq2_srr"].loc[0, "p_holm"] >= results["rq2_srr"].loc[0, "p_wilcoxon"]
    )
    assert results["rq3_quality"]["p_holm"].notna().all()
    assert results["rq3_srr"]["p_holm"].notna().all()


def test_direction_needs_the_adjusted_test():
    before = pd.Series([10.0] * 6)
    # 5 decreases: one-sided p = 1/32, two-sided p = 2/32, above 0.05
    (five,) = holm_family(
        pd.DataFrame([paired_change(before[:5], before[:5] - [1, 2, 3, 4, 5])])
    )
    assert five.loc[0, "p_wilcoxon"] == pytest.approx(2 / 32)
    assert five.loc[0, "direction"] == "not significant"
    assert (five.loc[0, "cliffs_delta"], five.loc[0, "magnitude"]) == (-1.0, "large")
    six = pd.DataFrame([paired_change(before, before - [1, 2, 3, 4, 5, 6])])
    (alone,) = holm_family(six)
    assert alone.loc[0, "p_holm"] == pytest.approx(2 / 64)
    assert alone.loc[0, "direction"] == "decreases"
    # in the same family as the 5 decreases, 2/64 becomes 2 × 2/64 and loses the
    # direction
    adjusted, _ = holm_family(six, five)
    assert adjusted.loc[0, "p_holm"] == pytest.approx(2 * 2 / 64)
    assert adjusted.loc[0, "direction"] == "not significant"


def test_rq3_pairs_the_conditions_and_discards_invalid_runs(results):
    success = results["rq3_success"].query("smell_type == 'all'").set_index("metric")
    assert success.loc["pass@1", "opencode"] == pytest.approx((1 / 3 + 1) / 4)
    assert pd.notna(success.loc["pass@3", "p_mcnemar"])
    assert pd.isna(success.loc["pass@3", "p_wilcoxon"])
    assert pd.notna(success.loc["pass@1", "p_wilcoxon"])
    assert pd.isna(success.loc["pass@1", "p_mcnemar"])
    # δ per occurrence: in pass@1, A and B favor the multi-agent system, C and D tie
    assert success.loc["pass@1", "cliffs_delta"] == 0.5
    assert success.loc["pass@1", "magnitude"] == "large"
    assert success.loc["pass@3", "cliffs_delta"] == 0.25

    # OpenCode's money.py is invalid: it counts with zero change
    quality = results["rq3_quality"].set_index("metric")
    assert (quality.loc["cc", "files"], quality.loc["cc", "files_left_out"]) == (3, 0)
    assert quality.loc["cc", "multiagent_mean"] == -1.0
    assert quality.loc["cc", "opencode_mean"] == pytest.approx((0.5 + 0.5 + 0) / 3)


def test_rq3_compares_each_type_and_adjusts_with_holm(tmp_path):
    rq1 = [*typed_rows("multiagent"), *typed_rows("opencode")]
    success = analyzed(tmp_path, rq1)["rq3_success"].set_index(["smell_type", "metric"])
    overall = success.loc[("all", "pass@3")]
    assert overall["occurrences"] == 25 and pd.isna(overall["p_holm"])
    statement = success.loc[("Long statement", "pass@3")]
    assert statement["p_mcnemar"] == close(2 / 2**12)
    assert pd.isna(statement["p_wilcoxon"])
    assert statement["p_holm"] == close(2 * 2 / 2**12)
    assert (statement["cliffs_delta"], statement["magnitude"]) == (1.0, "large")
    magic = success.loc[("Magic number", "pass@3")]
    assert (magic["p_mcnemar"], magic["p_holm"]) == (close(2 / 2**6), close(2 / 2**6))
    assert magic["cliffs_delta"] == close(6 / 10)
    assert pd.notna(success.loc[("Long statement", "pass@1"), "p_wilcoxon"])
    few = success.loc[("Long method", "pass@1")]
    assert few["occurrences"] == 3
    assert pd.isna(few["p_wilcoxon"]) and pd.isna(few["p_mcnemar"])
    assert pd.isna(few["cliffs_delta"]) and pd.isna(few["magnitude"])


def test_metric_without_enough_runs_has_no_test(tmp_path):
    rq1 = [*typed_rows("multiagent"), *typed_rows("opencode", runs=1)]
    success = analyzed(tmp_path, rq1)["rq3_success"].set_index(["smell_type", "metric"])
    assert pd.notna(success.loc[("all", "pass@1"), "p_wilcoxon"])
    overall = success.loc[("all", "pass@3")]
    assert pd.isna(overall["p_wilcoxon"]) and pd.isna(overall["p_mcnemar"])
