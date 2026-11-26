"""analyze subcommand: joins the raw CSVs of all the projects (raw/<project>/) and
writes the results CSVs, in results/."""

from math import comb, nan
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest, wilcoxon

from smellhive.experiment.measure import (
    METRIC_COLUMNS,
    OCCURRENCE_COLUMNS,
    SMELL_COLUMNS,
)
from smellhive.experiment.metrics import NAMES

ALPHA = 0.05
K = 3
SYSTEM, BASELINE = "multiagent", "opencode"
FILE = ["condition", "project", "file"]
VALID = "compiles_and_passes_tests"
OCCURRENCE = ["project", "file", "occurrence_id"]
MAGNITUDES = ((0.147, "negligible"), (0.33, "small"), (0.474, "medium"))
MIN_TESTED = 10
TEST_COLUMNS = ["p_wilcoxon", "p_holm", "direction", "cliffs_delta", "magnitude"]
SUCCESS_COLUMNS = [
    "smell_type",
    "metric",
    "occurrences",
    "multiagent",
    "opencode",
    "difference",
    "p_wilcoxon",
    "p_mcnemar",
    "p_holm",
    "cliffs_delta",
    "magnitude",
]


def analyze(output: str | Path, k: int = K) -> list[Path]:
    """Join the raw CSVs of all the projects (raw/<project>/) and write the results
    CSVs to results/."""
    raw, folder = Path(output) / "raw", Path(output) / "results"
    folder.mkdir(parents=True, exist_ok=True)
    rq1 = read_raw(raw, "occurrences.csv", OCCURRENCE_COLUMNS)
    rq2 = read_raw(raw, "metrics.csv", METRIC_COLUMNS)
    smells = read_raw(raw, "smells.csv", SMELL_COLUMNS)
    rq2, smells = discard_invalid(rq2, smells)

    occurrences = per_occurrence(rq1, k)
    deltas = metric_deltas(rq2)
    srr = srr_per_file(smells, rq1)
    srr_types = srr_per_type(smells, rq1)
    rq2_metrics, rq2_srr = holm_family(
        system_only(metric_changes(deltas)), system_only(srr_summary(srr))
    )
    rq3_quality, rq3_srr = holm_family(compare_quality(deltas), compare_srr(srr))
    tables = {
        "rq1_success": system_only(success_rates(occurrences, k)),
        "rq1_indirect_success": system_only(indirect_successes(rq1)),
        "rq2_metrics": rq2_metrics,
        "rq2_srr": rq2_srr,
        "rq2_srr_by_type": srr_type_changes(
            srr_types[srr_types["condition"] == SYSTEM]
        ),
        "rq3_success": compare_success(occurrences, k),
        "rq3_quality": rq3_quality,
        "rq3_srr": rq3_srr,
        "rq3_srr_by_type": compare_srr_per_type(srr_types),
    }
    paths = []
    for name, table in tables.items():
        path = folder / f"{name}.csv"
        table.to_csv(path, index=False, float_format="%.6g", encoding="utf-8-sig")
        paths.append(path)
    return paths


def system_only(table: pd.DataFrame) -> pd.DataFrame:
    rows = table[table["condition"] == SYSTEM]
    return rows.drop(columns="condition").reset_index(drop=True)


def read_raw(raw: Path, name: str, columns) -> pd.DataFrame:
    frames = [pd.read_csv(path) for path in sorted(raw.glob(f"*/{name}"))]
    frames = [frame for frame in frames if not frame.empty]
    if not frames:
        return pd.DataFrame(columns=list(columns))
    return pd.concat(frames, ignore_index=True)


# RQ1


def pass_at(n: int, c: int, k: int) -> float:
    """Chance of at least one success in k runs."""
    if n < k:
        return nan
    if n - c < k:
        return 1.0
    return 1 - comb(n - c, k) / comb(n, k)


def pass_all(n: int, c: int, k: int) -> float:
    """pass^k: chance that the occurrence is resolved in all the k runs. With k = n,
    pass^k becomes the Consistency: 1 if it was resolved in all the runs, 0 if not."""
    return comb(c, k) / comb(n, k) if n >= k else nan


def per_occurrence(rq1: pd.DataFrame, k: int) -> pd.DataFrame:
    occ = (
        rq1.groupby(["condition", "smell_type", *OCCURRENCE])
        .agg(n=("success", "size"), c=("success", "sum"))
        .reset_index()
    )
    counts = list(zip(occ["n"], occ["c"], strict=True))
    occ["pass@1"] = occ["c"] / occ["n"]
    occ[f"pass@{k}"] = [pass_at(n, c, k) for n, c in counts]
    occ["consistency"] = [pass_all(n, c, k) for n, c in counts]
    return occ


def success_rates(occ: pd.DataFrame, k: int) -> pd.DataFrame:
    """The skipped occurrences (removed by the refactoring of another one) count as
    successes."""
    rows = []
    for condition, group in occ.groupby("condition"):
        for smell_type in ["all", *sorted(group["smell_type"].unique())]:
            part = (
                group
                if smell_type == "all"
                else group[group["smell_type"] == smell_type]
            )
            rows.append(
                {
                    "condition": condition,
                    "smell_type": smell_type,
                    "occurrences": len(part),
                    "pass@1": part["pass@1"].mean(),
                    f"pass@{k}": part[f"pass@{k}"].mean(),
                    "consistency": part["consistency"].mean(),
                }
            )
    columns = ["condition", "smell_type", "occurrences"]
    return pd.DataFrame(rows, columns=[*columns, "pass@1", f"pass@{k}", "consistency"])


def indirect_successes(rq1: pd.DataFrame) -> pd.DataFrame:
    skipped = rq1[rq1["status"] == "skipped"].copy()
    removers = skipped["removed_by"].astype(str).str.split(":").str[0]
    skipped["removing_type"] = removers
    table = (
        skipped.groupby(["condition", "smell_type", "removing_type"])
        .agg(
            runs=("run", "size"),
            occurrences=("occurrence_id", lambda s: s.nunique()),
        )
        .reset_index()
    )
    total = rq1[rq1["success"] == 1].groupby("condition").size()
    table["share_of_successes"] = table["runs"] / table["condition"].map(total)
    return table


# RQ2


def discard_invalid(
    rq2: pd.DataFrame, smells: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """A run whose final state does not compile or does not pass the tests counts as
    a discarded refactoring."""
    rq2, smells = rq2.copy(), smells.copy()
    invalid = rq2[VALID] != 1
    for name in NAMES:
        rq2.loc[invalid, f"{name}_after"] = rq2.loc[invalid, f"{name}_before"]
    runs = rq2.loc[invalid, [*FILE, "run"]].assign(discarded=True)
    marked = smells.merge(runs, on=[*FILE, "run"], how="left")["discarded"]
    discarded = marked.notna().to_numpy()
    smells.loc[discarded, "after"] = smells.loc[discarded, "before"]
    return rq2, smells


def metric_deltas(rq2: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """By metric: before and after of each file, as the mean of the runs."""
    result = {}
    for name in NAMES:
        before, after = f"{name}_before", f"{name}_after"
        runs = rq2[[*FILE, before, after]].dropna()
        files = runs.groupby(FILE)[[before, after]].mean().reset_index()
        files.columns = [*FILE, "before", "after"]
        files["delta"] = files["after"] - files["before"]
        result[name] = files
    return result


def metric_changes(deltas: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for name, files in deltas.items():
        for condition, group in files.groupby("condition"):
            rows.append(
                {
                    "condition": condition,
                    "metric": name,
                    **paired_change(group["before"], group["after"]),
                }
            )
    return pd.DataFrame(rows, columns=["condition", "metric", *CHANGE_COLUMNS])


def targets(rq1: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """Number of target occurrences by key (file, or file and type)."""
    return rq1.groupby(keys)["occurrence_id"].nunique().rename("targets").reset_index()


def srr_per_file(smells: pd.DataFrame, rq1: pd.DataFrame) -> pd.DataFrame:
    """SRR = (smells before - smells after) / target occurrences x 100, counting all
    the smells of the measured files: 100% is removing all the targets without
    creating smells."""
    runs = smells.groupby([*FILE, "run"])[["before", "after"]].sum().reset_index()
    runs = runs.merge(targets(rq1, FILE), on=FILE)
    runs["srr"] = (runs["before"] - runs["after"]) / runs["targets"] * 100
    columns = ["before", "after", "targets", "srr"]
    return runs.groupby(FILE)[columns].mean().reset_index()


def srr_summary(files: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for condition, group in files.groupby("condition"):
        change = paired_change(group["before"], group["after"])
        rows.append(
            {
                "condition": condition,
                "files": len(group),
                "targets": group["targets"].sum(),
                "mean_srr": group["srr"].mean(),
                "median_srr": group["srr"].median(),
                "smells_before": group["before"].sum(),
                "smells_after": group["after"].sum(),
                **{
                    c: change[c]
                    for c in (
                        "p_wilcoxon",
                        "p_holm",
                        "direction",
                        "cliffs_delta",
                        "magnitude",
                    )
                },
            }
        )
    columns = ["condition", "files", "targets", "mean_srr", "median_srr"]
    extra = ["smells_before", "smells_after", "p_wilcoxon", "p_holm", "direction"]
    return pd.DataFrame(rows, columns=[*columns, *extra, "cliffs_delta", "magnitude"])


def srr_per_type(smells: pd.DataFrame, rq1: pd.DataFrame) -> pd.DataFrame:
    """SRR of each type in each file with targets of that type: (smells of the type
    before - after) / targets of the type x 100, with the mean of the runs."""
    keys = [*FILE, "smell_type"]
    files = smells.groupby(keys)[["before", "after"]].mean().reset_index()
    files = files.merge(targets(rq1, keys), on=keys)
    files["srr"] = (files["before"] - files["after"]) / files["targets"] * 100
    return files


def srr_type_changes(files: pd.DataFrame) -> pd.DataFrame:
    """RQ2 by type: before x after of the smells of the type, in the files with
    targets of it. Only the types with MIN_TESTED files or more are tested."""
    untested = dict.fromkeys(TEST_COLUMNS, nan) | {"direction": "", "magnitude": ""}
    rows = []
    for smell_type, group in files.groupby("smell_type"):
        tested = len(group) >= MIN_TESTED
        change = paired_change(group["before"], group["after"]) if tested else untested
        rows.append(
            {
                "smell_type": smell_type,
                "files": len(group),
                "targets": group["targets"].sum(),
                "mean_srr": group["srr"].mean(),
                "median_srr": group["srr"].median(),
                **{c: change[c] for c in TEST_COLUMNS},
            }
        )
    columns = ["smell_type", "files", "targets", "mean_srr", "median_srr"]
    return _holm_types(pd.DataFrame(rows, columns=[*columns, *TEST_COLUMNS]))


# RQ3


def compare_srr_per_type(files: pd.DataFrame) -> pd.DataFrame:
    """RQ3 by type: the SRR of the type in both conditions, file by file, in the
    files with targets of it. Only the types with MIN_TESTED files or more are
    tested."""
    sides = [
        f"{c}_{name}" for c in (SYSTEM, BASELINE) for name in ("mean_srr", "median_srr")
    ]
    columns = ["smell_type", "files", "targets", *sides, *TEST_COLUMNS]
    pairs = _pairs(files, ["project", "file", "smell_type"], ["srr", "targets"])
    if pairs is None:
        return pd.DataFrame(columns=columns)
    rows = []
    for smell_type, group in pairs.groupby("smell_type"):
        ours, theirs = group["srr_ma"], group["srr_oc"]
        diff = ours - theirs
        tested = len(group) >= MIN_TESTED
        delta = cliffs_delta(diff) if tested else nan
        rows.append(
            {
                "smell_type": smell_type,
                "files": len(group),
                "targets": group["targets_ma"].sum(),
                f"{SYSTEM}_mean_srr": ours.mean(),
                f"{SYSTEM}_median_srr": ours.median(),
                f"{BASELINE}_mean_srr": theirs.mean(),
                f"{BASELINE}_median_srr": theirs.median(),
                "p_wilcoxon": _wilcoxon(diff) if tested else nan,
                "p_holm": nan,
                "direction": _side(diff, "multiagent lower", "multiagent higher"),
                "cliffs_delta": delta,
                "magnitude": magnitude(delta),
            }
        )
    return _holm_types(pd.DataFrame(rows, columns=columns))


def _holm_types(table: pd.DataFrame) -> pd.DataFrame:
    """Holm among the tested types. The direction is only kept with a significant
    adjusted p, and the types that were not tested get no direction."""
    (table,) = holm_family(table)
    table["direction"] = table["direction"].where(table["p_wilcoxon"].notna(), "")
    return table


def compare_success(occ: pd.DataFrame, k: int) -> pd.DataFrame:
    """Multi-agent system x OpenCode in the RQ1 metrics, overall ("all") and by
    type."""
    metrics = ["pass@1", f"pass@{k}", "consistency"]
    rows = _success_rows("all", occ, metrics, 1)
    for smell_type, group in occ.groupby("smell_type"):
        rows += _success_rows(smell_type, group, metrics, MIN_TESTED)
    table = pd.DataFrame(rows, columns=SUCCESS_COLUMNS)
    tested = table["p_wilcoxon"].fillna(table["p_mcnemar"])
    for metric in metrics:
        per_type = (table["smell_type"] != "all") & (table["metric"] == metric)
        table.loc[per_type, "p_holm"] = holm(tested[per_type])
    return table


def _success_rows(
    smell_type: str, occ: pd.DataFrame, metrics: list[str], min_pairs: int
):
    pairs = _pairs(occ, OCCURRENCE, metrics)
    if pairs is None:
        return []
    rows = []
    for metric in metrics:
        ours, theirs = pairs[f"{metric}_ma"], pairs[f"{metric}_oc"]
        both = ours.notna() & theirs.notna()
        p_wilcoxon = p_mcnemar = delta = nan
        if both.sum() >= min_pairs:
            x, y = ours[both], theirs[both]
            delta = cliffs_delta(x - y)
            if metric != "pass@1" and set(x) | set(y) <= {0.0, 1.0}:
                p_mcnemar = mcnemar(x, y)
            else:
                p_wilcoxon = _wilcoxon(x - y)
        rows.append(
            {
                "smell_type": smell_type,
                "metric": metric,
                "occurrences": len(pairs),
                "multiagent": ours.mean(),
                "opencode": theirs.mean(),
                "difference": ours.mean() - theirs.mean(),
                "p_wilcoxon": p_wilcoxon,
                "p_mcnemar": p_mcnemar,
                "p_holm": nan,
                "cliffs_delta": delta,
                "magnitude": magnitude(delta),
            }
        )
    return rows


def compare_srr(srr: pd.DataFrame) -> pd.DataFrame:
    columns = ["targets", "before", "after", "srr"]
    sides = [
        f"{c}_{name}"
        for c in (SYSTEM, BASELINE)
        for name in (
            "targets",
            "mean_srr",
            "median_srr",
            "smells_before",
            "smells_after",
        )
    ]
    test = ["p_wilcoxon", "p_holm", "direction", "cliffs_delta", "magnitude"]
    header = ["files", "files_left_out", *sides, *test]
    pairs = _pairs(srr, ["project", "file"], columns)
    if pairs is None:
        return pd.DataFrame(columns=header)
    row = {
        "files": len(pairs),
        "files_left_out": srr.groupby(["project", "file"]).ngroups - len(pairs),
    }
    for condition, suffix in ((SYSTEM, "_ma"), (BASELINE, "_oc")):
        row[f"{condition}_targets"] = pairs[f"targets{suffix}"].sum()
        row[f"{condition}_mean_srr"] = pairs[f"srr{suffix}"].mean()
        row[f"{condition}_median_srr"] = pairs[f"srr{suffix}"].median()
        row[f"{condition}_smells_before"] = pairs[f"before{suffix}"].sum()
        row[f"{condition}_smells_after"] = pairs[f"after{suffix}"].sum()
    diff = pairs["srr_ma"] - pairs["srr_oc"]
    delta = cliffs_delta(diff)
    row |= {
        "p_wilcoxon": _wilcoxon(diff),
        "p_holm": nan,
        "direction": _side(diff, "multiagent lower", "multiagent higher"),
        "cliffs_delta": delta,
        "magnitude": magnitude(delta),
    }
    return pd.DataFrame([row], columns=header)


def compare_quality(deltas: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Compare, file by file, the change of each metric in both conditions."""
    values = {
        name: files.rename(columns={"delta": "value"}) for name, files in deltas.items()
    }
    rows = []
    for name, files in values.items():
        pairs = _pairs(files, ["project", "file"], ["value"])
        if pairs is None:
            continue
        files_total = files.groupby(["project", "file"]).ngroups
        ours, theirs = pairs["value_ma"], pairs["value_oc"]
        diff = ours - theirs
        delta = cliffs_delta(diff)
        rows.append(
            {
                "metric": name,
                "files": len(pairs),
                "files_left_out": files_total - len(pairs),
                "multiagent_mean": ours.mean(),
                "multiagent_median": ours.median(),
                "opencode_mean": theirs.mean(),
                "opencode_median": theirs.median(),
                "p_wilcoxon": _wilcoxon(diff),
                "p_holm": nan,
                "direction": _side(diff, "multiagent lower", "multiagent higher"),
                "cliffs_delta": delta,
                "magnitude": magnitude(delta),
            }
        )
    columns = ["metric", "files", "files_left_out"]
    columns += ["multiagent_mean", "multiagent_median"]
    columns += ["opencode_mean", "opencode_median"]
    columns += ["p_wilcoxon", "p_holm", "direction", "cliffs_delta", "magnitude"]
    return pd.DataFrame(rows, columns=columns)


def holm_family(*tables: pd.DataFrame) -> list[pd.DataFrame]:
    """Holm among all the Wilcoxon tests of the tables, which answer the same RQ
    (the 6 metrics and the SRR). The direction is only kept when the adjusted p is
    significant."""
    adjusted = holm(pd.concat([t["p_wilcoxon"] for t in tables], ignore_index=True))
    result, start = [], 0
    for table in tables:
        table = table.copy()
        table["p_holm"] = adjusted.iloc[start : start + len(table)].to_numpy()
        table["direction"] = table["direction"].where(
            table["p_holm"] < ALPHA, "not significant"
        )
        result.append(table)
        start += len(table)
    return result


# Statistical tests

CHANGE_COLUMNS = [
    "files",
    "mean_before",
    "mean_after",
    "mean_delta",
    "median_delta",
    *TEST_COLUMNS,
]


def paired_change(before: pd.Series, after: pd.Series) -> dict:
    """Before x after of the same files: paired Wilcoxon (two-sided), the side of
    the change and Cliff's delta within the pairs. p_holm and the final direction
    come from holm_family."""
    diff = after - before
    delta = cliffs_delta(diff)
    return {
        "files": len(diff),
        "mean_before": before.mean(),
        "mean_after": after.mean(),
        "mean_delta": diff.mean(),
        "median_delta": diff.median(),
        "p_wilcoxon": _wilcoxon(diff),
        "p_holm": nan,
        "direction": _side(diff, "decreases", "increases"),
        "cliffs_delta": delta,
        "magnitude": magnitude(delta),
    }


def cliffs_delta(diff) -> float:
    """δ within the pairs (Cliff, 1996): the proportion of pairs in which the value
    increased minus that of the ones in which it decreased; ties count in the
    total."""
    diff = np.asarray(diff, dtype=float)
    return float(np.sign(diff).mean()) if len(diff) else nan


def magnitude(delta: float) -> str:
    """Thresholds of Romano et al. (2006)."""
    if np.isnan(delta):
        return ""
    for limit, name in MAGNITUDES:
        if abs(delta) < limit:
            return name
    return "large"


def holm(pvalues: pd.Series) -> pd.Series:
    """Holm-Bonferroni correction: the smallest p is multiplied by the number of
    tests, the next one by one less, and so on, without letting an adjusted p be
    smaller than the previous one. Empty p values stay empty."""
    ordered = pvalues.dropna().astype(float).sort_values()
    factors = np.arange(len(ordered), 0, -1)
    adjusted = (ordered * factors).cummax().clip(upper=1.0)
    return adjusted.reindex(pvalues.index)


def mcnemar(x: pd.Series, y: pd.Series) -> float:
    """Exact McNemar test: binomial on the discordant pairs."""
    only_x = int(((x == 1) & (y == 0)).sum())
    only_y = int(((x == 0) & (y == 1)).sum())
    if not only_x + only_y:
        return 1.0
    return binomtest(only_x, only_x + only_y, 0.5).pvalue


def _wilcoxon(diff: pd.Series, alternative: str = "two-sided") -> float:
    """Paired Wilcoxon on the differences; zero differences are discarded, and
    without any difference p is 1."""
    diff = np.asarray(diff, dtype=float)
    if not len(diff):
        return nan
    if not np.any(diff):
        return 1.0
    try:
        return float(wilcoxon(diff, alternative=alternative).pvalue)
    except ValueError:
        return nan


def _side(diff: pd.Series, lower: str, higher: str) -> str:
    """The side of the change: that of the one-sided test with the smaller p. It
    only becomes the direction when the adjusted p is significant; two one-sided
    tests at α each would amount to 2α."""
    return lower if _wilcoxon(diff, "less") < _wilcoxon(diff, "greater") else higher


def _pairs(table: pd.DataFrame, keys: list[str], columns: list[str]):
    """The rows of both conditions side by side (suffixes _ma and _oc); None if one
    of the conditions is missing."""
    ours = table[table["condition"] == SYSTEM][[*keys, *columns]]
    theirs = table[table["condition"] == BASELINE][[*keys, *columns]]
    if ours.empty or theirs.empty:
        return None
    return ours.merge(theirs, on=keys, suffixes=("_ma", "_oc"))
