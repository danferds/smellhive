"""Subcomando analisar: junta os CSVs brutos de todos os projetos
(brutos/<projeto>/) e gera os CSVs de resultados, em resultados/."""

from math import comb, nan
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest, wilcoxon

from py_smell_agents.experiment.measure import (
    METRIC_COLUMNS,
    OCCURRENCE_COLUMNS,
    SMELL_COLUMNS,
)
from py_smell_agents.experiment.metrics import NAMES

ALPHA = 0.05
K = 3
SYSTEM, BASELINE = "multiagente", "opencode"
FILE = ["condicao", "projeto", "arquivo"]
VALID = "compila_e_passa_nos_testes"
OCCURRENCE = ["projeto", "arquivo", "occurrence_id"]
MAGNITUDES = ((0.147, "desprezível"), (0.33, "pequeno"), (0.474, "médio"))
MIN_TESTED = 10
SUCCESS_COLUMNS = [
    "tipo",
    "metrica",
    "ocorrencias",
    "multiagente",
    "opencode",
    "diferenca",
    "teste",
    "p",
    "p_holm",
]


def analyze(output: str | Path, k: int = K) -> list[Path]:
    """Junta os CSVs brutos de todos os projetos (brutos/<projeto>/) e grava os
    de resultados em resultados/."""
    raw, folder = Path(output) / "brutos", Path(output) / "resultados"
    folder.mkdir(parents=True, exist_ok=True)
    qp1 = read_raw(raw, "ocorrencias.csv", OCCURRENCE_COLUMNS)
    qp2 = read_raw(raw, "metricas.csv", METRIC_COLUMNS)
    smells = read_raw(raw, "smells.csv", SMELL_COLUMNS)

    occurrences = per_occurrence(qp1, k)
    deltas = metric_deltas(qp2)
    srr = srr_per_file(smells, qp2, qp1)
    srr_types = srr_per_type(smells, qp2, qp1)
    tables = {
        "qp1_resultados": system_only(success_rates(occurrences, k)),
        "qp1_indiretas": system_only(indirect_successes(qp1)),
        "qp2_metricas": system_only(metric_changes(deltas)),
        "qp2_srr": system_only(srr_summary(srr)),
        "qp2_srr_tipo": system_only(srr_types),
        "qp3_sucesso": compare_success(occurrences, k),
        "qp3_qualidade": compare_quality(deltas, srr),
        "qp3_srr_tipo": compare_srr_per_type(srr_types),
    }
    paths = []
    for name, table in tables.items():
        path = folder / f"{name}.csv"
        table.to_csv(path, index=False, float_format="%.6g", encoding="utf-8-sig")
        paths.append(path)
    return paths


def system_only(table: pd.DataFrame) -> pd.DataFrame:
    rows = table[table["condicao"] == SYSTEM]
    return rows.drop(columns="condicao").reset_index(drop=True)


def read_raw(raw: Path, name: str, columns) -> pd.DataFrame:
    frames = [pd.read_csv(path) for path in sorted(raw.glob(f"*/{name}"))]
    frames = [frame for frame in frames if not frame.empty]
    if not frames:
        return pd.DataFrame(columns=list(columns))
    return pd.concat(frames, ignore_index=True)


# QP1


def pass_at(n: int, c: int, k: int) -> float:
    """Chance de ao menos um sucesso em k execuções."""
    if n < k:
        return nan
    if n - c < k:
        return 1.0
    return 1 - comb(n - c, k) / comb(n, k)


def pass_all(n: int, c: int, k: int) -> float:
    """pass^k: chance de a ocorrência ser resolvida em todas as k execuções.
    Com k = n, o pass^k vira a Consistency: 1 se ela foi
    resolvida em todas as execuções, 0 se não."""
    return comb(c, k) / comb(n, k) if n >= k else nan


def per_occurrence(qp1: pd.DataFrame, k: int) -> pd.DataFrame:
    occ = (
        qp1.groupby(["condicao", "tipo", *OCCURRENCE])
        .agg(n=("sucesso", "size"), c=("sucesso", "sum"))
        .reset_index()
    )
    counts = list(zip(occ["n"], occ["c"], strict=True))
    occ["pass@1"] = occ["c"] / occ["n"]
    occ[f"pass@{k}"] = [pass_at(n, c, k) for n, c in counts]
    occ["consistency"] = [pass_all(n, c, k) for n, c in counts]
    return occ


def success_rates(occ: pd.DataFrame, k: int) -> pd.DataFrame:
    """As ocorrências skipped (removidas pela refatoração de outra) contam como
    sucesso."""
    rows = []
    for condition, group in occ.groupby("condicao"):
        for tipo in ["todos", *sorted(group["tipo"].unique())]:
            part = group if tipo == "todos" else group[group["tipo"] == tipo]
            rows.append(
                {
                    "condicao": condition,
                    "tipo": tipo,
                    "ocorrencias": len(part),
                    "pass@1": part["pass@1"].mean(),
                    f"pass@{k}": part[f"pass@{k}"].mean(),
                    "consistency": part["consistency"].mean(),
                }
            )
    columns = ["condicao", "tipo", "ocorrencias"]
    return pd.DataFrame(rows, columns=[*columns, "pass@1", f"pass@{k}", "consistency"])


def indirect_successes(qp1: pd.DataFrame) -> pd.DataFrame:
    skipped = qp1[qp1["status"] == "skipped"].copy()
    removers = skipped["removido_por"].astype(str).str.split(":").str[0]
    skipped["tipo_removedor"] = removers
    table = (
        skipped.groupby(["condicao", "tipo", "tipo_removedor"])
        .agg(
            execucoes=("run", "size"),
            ocorrencias=("occurrence_id", lambda s: s.nunique()),
        )
        .reset_index()
    )
    total = qp1[qp1["sucesso"] == 1].groupby("condicao").size()
    table["parte_dos_sucessos"] = table["execucoes"] / table["condicao"].map(total)
    return table


# QP2


def metric_deltas(qp2: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Por métrica: antes e depois de cada arquivo, como média das execuções
    válidas."""
    valid = qp2[qp2[VALID] == 1]
    result = {}
    for name in NAMES:
        before, after = f"{name}_antes", f"{name}_depois"
        runs = valid[[*FILE, before, after]].dropna()
        files = runs.groupby(FILE)[[before, after]].mean().reset_index()
        files.columns = [*FILE, "antes", "depois"]
        files["delta"] = files["depois"] - files["antes"]
        result[name] = files
    return result


def metric_changes(deltas: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for name, files in deltas.items():
        for condition, group in files.groupby("condicao"):
            rows.append(
                {
                    "condicao": condition,
                    "metrica": name,
                    **paired_change(group["antes"], group["depois"]),
                }
            )
    return pd.DataFrame(rows, columns=["condicao", "metrica", *CHANGE_COLUMNS])


def targets(qp1: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """Número de ocorrências-alvo por chave (arquivo, ou arquivo e tipo)."""
    return qp1.groupby(keys)["occurrence_id"].nunique().rename("alvos").reset_index()


def srr_per_file(
    smells: pd.DataFrame, qp2: pd.DataFrame, qp1: pd.DataFrame
) -> pd.DataFrame:
    """SRR = (smells antes - smells depois) / ocorrências-alvo x 100, contando
    todos os smells dos arquivos medidos: 100% é remover todos os alvos sem
    criar smells."""
    runs = smells.groupby([*FILE, "run"])[["antes", "depois"]].sum().reset_index()
    valid = qp2.loc[qp2[VALID] == 1, [*FILE, "run"]]
    runs = runs.merge(valid, on=[*FILE, "run"]).merge(targets(qp1, FILE), on=FILE)
    runs["srr"] = (runs["antes"] - runs["depois"]) / runs["alvos"] * 100
    columns = ["antes", "depois", "alvos", "srr"]
    return runs.groupby(FILE)[columns].mean().reset_index()


def srr_summary(files: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for condition, group in files.groupby("condicao"):
        change = paired_change(group["antes"], group["depois"])
        rows.append(
            {
                "condicao": condition,
                "arquivos": len(group),
                "alvos": group["alvos"].sum(),
                "srr_medio": group["srr"].mean(),
                "srr_mediano": group["srr"].median(),
                "smells_antes": group["antes"].sum(),
                "smells_depois": group["depois"].sum(),
                **{
                    c: change[c]
                    for c in ("p_wilcoxon", "direcao", "cliffs_delta", "magnitude")
                },
            }
        )
    columns = ["condicao", "arquivos", "alvos", "srr_medio", "srr_mediano"]
    extra = ["smells_antes", "smells_depois", "p_wilcoxon", "direcao"]
    return pd.DataFrame(rows, columns=[*columns, *extra, "cliffs_delta", "magnitude"])


def srr_per_type(
    smells: pd.DataFrame, qp2: pd.DataFrame, qp1: pd.DataFrame
) -> pd.DataFrame:
    """SRR de cada tipo somando os arquivos. Um tipo sem alvos fica sem SRR, e as
    contagens mostram os smells dele criados pelas refatorações."""
    valid = qp2.loc[qp2[VALID] == 1, [*FILE, "run"]]
    runs = smells.merge(valid, on=[*FILE, "run"])
    keys = [*FILE, "tipo"]
    files = runs.groupby(keys)[["antes", "depois"]].mean().reset_index()
    files = files.merge(targets(qp1, keys), on=keys, how="left").fillna({"alvos": 0})
    columns = ["alvos", "antes", "depois"]
    table = files.groupby(["condicao", "tipo"])[columns].sum().reset_index()
    table.columns = ["condicao", "tipo", "alvos", "smells_antes", "smells_depois"]
    reduction = table["smells_antes"] - table["smells_depois"]
    table["srr_total"] = (reduction / table["alvos"] * 100).where(table["alvos"] > 0)
    return table


# QP3


def compare_srr_per_type(per_type: pd.DataFrame) -> pd.DataFrame:
    """O SRR por tipo das duas condições lado a lado."""
    columns = ["alvos", "smells_antes", "smells_depois", "srr_total"]
    wide = per_type.pivot(index="tipo", columns="condicao", values=columns)
    wide.columns = [f"{condition}_{column}" for column, condition in wide.columns]
    ordered = [f"{c}_{column}" for c in (SYSTEM, BASELINE) for column in columns]
    table = wide.reindex(columns=ordered).reset_index()
    table["diferenca"] = table[f"{SYSTEM}_srr_total"] - table[f"{BASELINE}_srr_total"]
    return table


def compare_success(occ: pd.DataFrame, k: int) -> pd.DataFrame:
    """Multiagente x OpenCode nas métricas da QP1, no geral ("todos") e por
    tipo."""
    metrics = ["pass@1", f"pass@{k}", "consistency"]
    rows = _success_rows("todos", occ, metrics, 1)
    for tipo, group in occ.groupby("tipo"):
        rows += _success_rows(tipo, group, metrics, MIN_TESTED)
    table = pd.DataFrame(rows, columns=SUCCESS_COLUMNS)
    for metric in metrics:
        per_type = (table["tipo"] != "todos") & (table["metrica"] == metric)
        table.loc[per_type, "p_holm"] = holm(table.loc[per_type, "p"])
    return table


def _success_rows(tipo: str, occ: pd.DataFrame, metrics: list[str], min_pairs: int):
    pairs = _pairs(occ, OCCURRENCE, metrics)
    if pairs is None:
        return []
    rows = []
    for metric in metrics:
        ours, theirs = pairs[f"{metric}_ma"], pairs[f"{metric}_oc"]
        both = ours.notna() & theirs.notna()
        test, p = "", nan
        if both.sum() >= min_pairs:
            x, y = ours[both], theirs[both]
            binary = metric != "pass@1" and set(x) | set(y) <= {0.0, 1.0}
            test = "McNemar" if binary else "Wilcoxon"
            p = mcnemar(x, y) if binary else _wilcoxon(x - y)
        rows.append(
            {
                "tipo": tipo,
                "metrica": metric,
                "ocorrencias": len(pairs),
                "multiagente": ours.mean(),
                "opencode": theirs.mean(),
                "diferenca": ours.mean() - theirs.mean(),
                "teste": test,
                "p": p,
                "p_holm": nan,
            }
        )
    return rows


def compare_quality(deltas: dict[str, pd.DataFrame], srr: pd.DataFrame) -> pd.DataFrame:
    """Compara, arquivo a arquivo, a variação de cada métrica (e o SRR) nas duas
    condições."""
    values = {
        name: files.rename(columns={"delta": "valor"}) for name, files in deltas.items()
    }
    values["srr"] = srr.rename(columns={"srr": "valor"})
    rows = []
    for name, files in values.items():
        pairs = _pairs(files, ["projeto", "arquivo"], ["valor"])
        if pairs is None:
            continue
        files_total = files.groupby(["projeto", "arquivo"]).ngroups
        ours, theirs = pairs["valor_ma"], pairs["valor_oc"]
        diff = ours - theirs
        delta = cliffs_delta(diff)
        rows.append(
            {
                "metrica": name,
                "arquivos": len(pairs),
                "arquivos_fora": files_total - len(pairs),
                "multiagente_medio": ours.mean(),
                "multiagente_mediano": ours.median(),
                "opencode_medio": theirs.mean(),
                "opencode_mediano": theirs.median(),
                "p_wilcoxon": _wilcoxon(diff),
                "direcao": _direction(diff, "multiagente menor", "multiagente maior"),
                "cliffs_delta": delta,
                "magnitude": magnitude(delta),
            }
        )
    columns = ["metrica", "arquivos", "arquivos_fora"]
    columns += ["multiagente_medio", "multiagente_mediano"]
    columns += ["opencode_medio", "opencode_mediano"]
    return pd.DataFrame(
        rows, columns=[*columns, "p_wilcoxon", "direcao", "cliffs_delta", "magnitude"]
    )


# Testes estatísticos

CHANGE_COLUMNS = [
    "arquivos",
    "media_antes",
    "media_depois",
    "delta_medio",
    "delta_mediano",
    "p_wilcoxon",
    "direcao",
    "cliffs_delta",
    "magnitude",
]


def paired_change(before: pd.Series, after: pd.Series) -> dict:
    """Antes x depois dos mesmos arquivos: Wilcoxon pareado (bilateral), a
    direção e o Cliff's delta dentro dos pares."""
    diff = after - before
    delta = cliffs_delta(diff)
    return {
        "arquivos": len(diff),
        "media_antes": before.mean(),
        "media_depois": after.mean(),
        "delta_medio": diff.mean(),
        "delta_mediano": diff.median(),
        "p_wilcoxon": _wilcoxon(diff),
        "direcao": _direction(diff, "diminui", "aumenta"),
        "cliffs_delta": delta,
        "magnitude": magnitude(delta),
    }


def cliffs_delta(diff) -> float:
    """δ dentro dos pares (Cliff, 1996): a proporção de pares em que o valor
    aumentou menos a dos que diminuíram; os empates entram no total."""
    diff = np.asarray(diff, dtype=float)
    return float(np.sign(diff).mean()) if len(diff) else nan


def magnitude(delta: float) -> str:
    """Limiares de Romano et al. (2006)."""
    if np.isnan(delta):
        return ""
    for limit, name in MAGNITUDES:
        if abs(delta) < limit:
            return name
    return "grande"


def holm(pvalues: pd.Series) -> pd.Series:
    """Correção de Holm-Bonferroni: o menor p é multiplicado pelo número de
    testes, o seguinte por um a menos, e assim por diante, sem deixar um p
    ajustado menor que o anterior. Os p vazios continuam vazios."""
    ordered = pvalues.dropna().astype(float).sort_values()
    factors = np.arange(len(ordered), 0, -1)
    adjusted = (ordered * factors).cummax().clip(upper=1.0)
    return adjusted.reindex(pvalues.index)


def mcnemar(x: pd.Series, y: pd.Series) -> float:
    """Teste exato de McNemar: binomial nos pares discordantes."""
    only_x = int(((x == 1) & (y == 0)).sum())
    only_y = int(((x == 0) & (y == 1)).sum())
    if not only_x + only_y:
        return 1.0
    return binomtest(only_x, only_x + only_y, 0.5).pvalue


def _wilcoxon(diff: pd.Series, alternative: str = "two-sided") -> float:
    """Wilcoxon pareado sobre as diferenças; as diferenças zero são descartadas,
    e sem nenhuma diferença o p é 1."""
    diff = np.asarray(diff, dtype=float)
    if not len(diff):
        return nan
    if not np.any(diff):
        return 1.0
    try:
        return float(wilcoxon(diff, alternative=alternative).pvalue)
    except ValueError:
        return nan


def _direction(diff: pd.Series, lower: str, higher: str) -> str:
    """Só há direção com o Wilcoxon bilateral significativo; ela é a do teste
    unilateral de menor p. Dois unilaterais a α cada equivaleriam a 2α."""
    if not _wilcoxon(diff) < ALPHA:
        return "nenhuma"
    return lower if _wilcoxon(diff, "less") < _wilcoxon(diff, "greater") else higher


def _pairs(table: pd.DataFrame, keys: list[str], columns: list[str]):
    """As linhas das duas condições lado a lado (sufixos _ma e _oc); None se
    falta uma das condições."""
    ours = table[table["condicao"] == SYSTEM][[*keys, *columns]]
    theirs = table[table["condicao"] == BASELINE][[*keys, *columns]]
    if ours.empty or theirs.empty:
        return None
    return ours.merge(theirs, on=keys, suffixes=("_ma", "_oc"))
