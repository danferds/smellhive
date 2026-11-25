from itertools import product
from math import nan

import pandas as pd
import pytest

from py_smell_agents.experiment.analysis import (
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
from py_smell_agents.experiment.measure import (
    METRIC_COLUMNS,
    OCCURRENCE_COLUMNS,
    SMELL_COLUMNS,
)
from py_smell_agents.experiment.metrics import NAMES
from py_smell_agents.experiment.tables import write_csv

LONG = "Long method:nightly_rate:12"
# Exemplo usado na conversa sobre as métricas da QP1: A, B, C e D em 3 execuções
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
# Exemplo do SRR: ocorrências-alvo e smells de cada tipo, antes e nas 3 execuções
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
    """Os CSVs de resultados guardam 6 algarismos significativos."""
    return pytest.approx(value, rel=1e-5)


def qp1_rows(condition, statuses):
    for name, runs in statuses.items():
        for run, status in enumerate(runs, 1):
            yield {
                "condicao": condition,
                "projeto": "hotel",
                "arquivo": "pricing.py",
                "run": run,
                "occurrence_id": f"Complex conditional:f:{name}",
                "tipo": "Complex conditional",
                "status": status,
                "sucesso": status in ("resolved", "skipped"),
                "removido_por": LONG if status == "skipped" else None,
            }


# QP3 por tipo: grupos de ocorrências de cada tipo, com o status das execuções
# no multiagente e no OpenCode
BY_TYPE = {
    "Long statement": [(12, "resolved", "unresolved")],
    "Magic number": [(6, "resolved", "unresolved"), (4, "resolved", "resolved")],
    "Long method": [(3, "resolved", "unresolved")],
}


def typed_rows(condition, runs=3):
    for tipo, groups in BY_TYPE.items():
        statuses = [(ours, theirs) for n, ours, theirs in groups for _ in range(n)]
        for i, (ours, theirs) in enumerate(statuses):
            status = ours if condition == "multiagente" else theirs
            for run in range(1, runs + 1):
                yield {
                    "condicao": condition,
                    "projeto": "hotel",
                    "arquivo": "pricing.py",
                    "run": run,
                    "occurrence_id": f"{tipo}:f:{i}",
                    "tipo": tipo,
                    "status": status,
                    "sucesso": status == "resolved",
                }


def target_rows(condition):
    for file, types in TARGETS.items():
        for tipo, n in types.items():
            for i, run in product(range(n), (1, 2, 3)):
                yield {
                    "condicao": condition,
                    "projeto": "hotel",
                    "arquivo": file,
                    "run": run,
                    "occurrence_id": f"{tipo}:f:{i}",
                    "tipo": tipo,
                    "status": "resolved",
                    "sucesso": True,
                }


def file_rows(condition, valid=lambda file, run: True, cc_change=-1.0):
    """As 6 métricas valem 10, 11, ... antes; depois, só a cc muda."""
    for file in SMELLS:
        for run in (1, 2, 3):
            metrics = {}
            for i, name in enumerate(NAMES):
                change = cc_change if name == "cc" else 0
                metrics[f"{name}_antes"] = 10.0 + i
                metrics[f"{name}_depois"] = 10.0 + i + change
            yield {
                "condicao": condition,
                "projeto": "hotel",
                "arquivo": file,
                "run": run,
                "compila_e_passa_nos_testes": valid(file, run),
                **metrics,
            }


def smell_rows(condition):
    for file, types in SMELLS.items():
        for run in (1, 2, 3):
            for tipo, (before, after) in types.items():
                yield {
                    "condicao": condition,
                    "projeto": "hotel",
                    "arquivo": file,
                    "run": run,
                    "tipo": tipo,
                    "antes": before,
                    "depois": after[run - 1],
                }


def analyzed(tmp_path, qp1):
    raw = tmp_path / "brutos" / "hotel"
    write_csv(raw / "ocorrencias.csv", OCCURRENCE_COLUMNS, qp1)
    write_csv(
        raw / "metricas.csv",
        METRIC_COLUMNS,
        [
            *file_rows("multiagente"),
            *file_rows("opencode", lambda f, r: f != "money.py", cc_change=0.5),
        ],
    )
    write_csv(
        raw / "smells.csv",
        SMELL_COLUMNS,
        [*smell_rows("multiagente"), *smell_rows("opencode")],
    )
    return {p.stem: pd.read_csv(p) for p in analyze(tmp_path)}


@pytest.fixture
def results(tmp_path):
    qp1 = [*qp1_rows("multiagente", MULTIAGENT), *qp1_rows("opencode", OPENCODE)]
    return analyzed(tmp_path, qp1)


@pytest.fixture
def srr(tmp_path):
    return analyzed(tmp_path, [*target_rows("multiagente"), *target_rows("opencode")])


def test_pass_at_k_and_pass_all():
    assert pass_at(3, 2, 3) == 1.0 and pass_at(3, 0, 3) == 0.0
    assert pass_at(5, 2, 3) == pytest.approx(1 - 1 / 10)
    assert pass_all(3, 3, 3) == 1.0 and pass_all(3, 2, 3) == 0.0
    assert pass_all(5, 4, 3) == pytest.approx(4 / 10)
    assert pass_at(2, 2, 3) != pass_at(2, 2, 3)  # nan: menos execuções que o k


def test_cliffs_delta_within_pairs_and_magnitude():
    assert cliffs_delta([-1, -2]) == -1.0
    assert cliffs_delta([2, 1, 0, -3]) == 0.25  # (2 aumentos - 1 queda) / 4 pares
    assert cliffs_delta([1, -1, 0]) == 0.0
    assert [magnitude(d) for d in (0.1, -0.2, 0.4, -0.9)] == [
        "desprezível",
        "pequeno",
        "médio",
        "grande",
    ]


def test_holm_adjusts_in_order_and_keeps_missing_values():
    adjusted = holm(pd.Series([0.01, 0.04, 0.03, nan]))
    assert list(adjusted.iloc[:3]) == pytest.approx([0.03, 0.06, 0.06])
    assert pd.isna(adjusted.iloc[3])


def test_mcnemar_uses_only_the_discordant_pairs():
    x, y = pd.Series([1, 1, 1, 1, 1, 1, 0]), pd.Series([0, 0, 0, 0, 0, 0, 0])
    assert mcnemar(x, y) == pytest.approx(2 / 2**6)
    assert mcnemar(x, x) == 1.0


def test_qp1_rates_match_the_worked_example(results):
    table = results["qp1_sucesso"].set_index("tipo")
    main = table.loc["todos"]
    assert (main["ocorrencias"], main["pass@1"]) == (4, pytest.approx(2.6667 / 4, 1e-3))
    assert (main["pass@3"], main["consistency"]) == (0.75, 0.5)
    assert sorted(table.index) == ["Complex conditional", "todos"]


def test_qp1_and_qp2_are_about_the_system_only(results):
    for name in ("qp1_sucesso", "qp1_sucesso_indireto", "qp2_metricas", "qp2_srr"):
        assert "condicao" not in results[name].columns
    assert len(results["qp2_srr"]) == 1


def test_indirect_successes_are_counted_by_who_removed_them(results):
    row = results["qp1_sucesso_indireto"].iloc[0]
    assert row["tipo"] == "Complex conditional"
    assert row["tipo_removedor"] == "Long method"
    assert (row["execucoes"], row["parte_dos_sucessos"]) == (1, 1 / 8)


def test_srr_divides_the_reduction_by_the_targets(srr):
    summary = srr["qp2_srr"].iloc[0]
    assert summary["alvos"] == 8
    assert summary["srr_medio"] == close((80 + 50 + 200 / 3) / 3)
    assert summary["srr_mediano"] == close(200 / 3)


def test_srr_per_type_is_calculated_in_the_files_with_targets_of_the_type(srr):
    # Long method: pricing.py (2 alvos, 2 → 1/3) e reports.py (1 alvo, 1 → 1/3)
    per_type = srr["qp2_srr_tipo"].set_index("tipo")
    method = per_type.loc["Long method"]
    assert (method["arquivos"], method["alvos"]) == (2, 3)
    assert method["srr_medio"] == close(((2 - 1 / 3) / 2 * 100 + (1 - 1 / 3) * 100) / 2)
    # Magic number: 77,8% no pricing.py, 33,3% no reports.py e 133,3% no money.py
    magic = per_type.loc["Magic number"]
    assert magic["srr_medio"] == close((700 / 9 + 100 / 3 + 400 / 3) / 3)
    assert magic["srr_mediano"] == close(700 / 9)
    assert pd.isna(magic["p_wilcoxon"]) and pd.isna(magic["direcao"])  # 3 arquivos
    # o Long identifier criado no money.py não tem alvo: não entra por tipo
    assert "Long identifier" not in per_type.index


def test_qp3_counts_an_invalid_run_as_a_discarded_refactoring(srr):
    # O OpenCode não tem execução válida no money.py: lá, o depois é o antes e a
    # SRR é 0%. Nos outros dois arquivos, as contagens são as mesmas.
    row = srr["qp3_srr"].iloc[0]
    assert (row["arquivos"], row["arquivos_fora"]) == (3, 0)
    for condition in ("multiagente", "opencode"):
        assert row[f"{condition}_alvos"] == 5 + 2 + 1
        assert row[f"{condition}_smells_antes"] == close(12 + 5 + 8)
    assert row["multiagente_srr_medio"] == close((80 + 50 + 200 / 3) / 3)
    assert row["opencode_srr_medio"] == close((80 + 50 + 0) / 3)
    assert row["multiagente_smells_depois"] == close(8 + 4 + 22 / 3)
    assert row["opencode_smells_depois"] == close(8 + 4 + 8)
    assert row["cliffs_delta"] == close(1 / 3)
    assert "srr" not in set(srr["qp3_qualidade"]["metrica"])


def test_qp3_puts_the_srr_per_type_side_by_side(srr):
    # o money.py do OpenCode conta como refatoração descartada: SRR 0%
    magic = srr["qp3_srr_tipo"].set_index("tipo").loc["Magic number"]
    assert (magic["arquivos"], magic["alvos"]) == (3, 5)
    assert magic["multiagente_srr_medio"] == close((700 / 9 + 100 / 3 + 400 / 3) / 3)
    assert magic["opencode_srr_medio"] == close((700 / 9 + 100 / 3 + 0) / 3)
    assert pd.isna(magic["p_wilcoxon"])  # menos de 10 arquivos


def type_files(condition, after, tipo="Magic number", n=10):
    """n arquivos com 1 alvo do tipo e 2 smells dele antes."""
    return [
        {
            "condicao": condition,
            "projeto": "hotel",
            "arquivo": f"m{i}.py",
            "tipo": tipo,
            "antes": 2.0,
            "depois": after,
            "alvos": 1,
            "srr": (2.0 - after) * 100,
        }
        for i in range(n)
    ]


def test_srr_per_type_is_tested_from_10_files():
    files = pd.DataFrame(
        [
            *type_files("multiagente", 1.0),
            *type_files("multiagente", 1.0, "Long method", n=9),
            *type_files("opencode", 2.0),
            *type_files("opencode", 2.0, "Long method", n=9),
        ]
    )
    qp2 = srr_type_changes(files[files["condicao"] == "multiagente"]).set_index("tipo")
    magic = qp2.loc["Magic number"]
    assert (magic["arquivos"], magic["srr_medio"]) == (10, 100.0)
    assert magic["p_holm"] < 0.05 and magic["direcao"] == "diminui"
    assert (magic["cliffs_delta"], magic["magnitude"]) == (-1.0, "grande")
    few = qp2.loc["Long method"]
    assert pd.isna(few["p_wilcoxon"]) and (few["direcao"], few["magnitude"]) == ("", "")

    qp3 = compare_srr_per_type(files).set_index("tipo")
    magic = qp3.loc["Magic number"]
    assert (magic["multiagente_srr_medio"], magic["opencode_srr_medio"]) == (100.0, 0.0)
    assert magic["p_holm"] < 0.05 and magic["direcao"] == "multiagente maior"
    assert magic["cliffs_delta"] == 1.0
    assert qp3.loc["Long method", "direcao"] == ""


def test_metric_change_reports_direction_and_effect(results):
    table = results["qp2_metricas"].set_index("metrica")
    cc = table.loc["cc"]
    assert (cc["arquivos"], cc["delta_medio"]) == (3, -1.0)
    assert cc["cliffs_delta"] == -1.0 and cc["magnitude"] == "grande"
    loc = table.loc["loc"]
    assert (loc["delta_medio"], loc["p_wilcoxon"]) == (0, 1.0)
    assert loc["direcao"] == "nenhuma"
    # o Holm junta as 6 métricas e o SRR, na QP2 e na QP3
    assert (table["p_holm"] >= table["p_wilcoxon"]).all()
    assert (
        results["qp2_srr"].loc[0, "p_holm"] >= results["qp2_srr"].loc[0, "p_wilcoxon"]
    )
    assert results["qp3_qualidade"]["p_holm"].notna().all()
    assert results["qp3_srr"]["p_holm"].notna().all()


def test_direction_needs_the_adjusted_test():
    before = pd.Series([10.0] * 6)
    # 5 quedas: unilateral p = 1/32, bilateral p = 2/32, acima de 0,05
    (five,) = holm_family(
        pd.DataFrame([paired_change(before[:5], before[:5] - [1, 2, 3, 4, 5])])
    )
    assert five.loc[0, "p_wilcoxon"] == pytest.approx(2 / 32)
    assert five.loc[0, "direcao"] == "nenhuma"
    assert (five.loc[0, "cliffs_delta"], five.loc[0, "magnitude"]) == (-1.0, "grande")
    six = pd.DataFrame([paired_change(before, before - [1, 2, 3, 4, 5, 6])])
    (alone,) = holm_family(six)
    assert alone.loc[0, "p_holm"] == pytest.approx(2 / 64)
    assert alone.loc[0, "direcao"] == "diminui"
    # na mesma família que o de 5 quedas, o 2/64 vira 2 × 2/64 e perde a direção
    adjusted, _ = holm_family(six, five)
    assert adjusted.loc[0, "p_holm"] == pytest.approx(2 * 2 / 64)
    assert adjusted.loc[0, "direcao"] == "nenhuma"


def test_qp3_pairs_the_conditions_and_discards_invalid_runs(results):
    success = results["qp3_sucesso"].query("tipo == 'todos'").set_index("metrica")
    assert success.loc["pass@1", "opencode"] == pytest.approx((1 / 3 + 1) / 4)
    assert pd.notna(success.loc["pass@3", "p_mcnemar"])
    assert pd.isna(success.loc["pass@3", "p_wilcoxon"])
    assert pd.notna(success.loc["pass@1", "p_wilcoxon"])
    assert pd.isna(success.loc["pass@1", "p_mcnemar"])
    # δ por ocorrência: no pass@1, A e B favorecem o multiagente, C e D empatam
    assert success.loc["pass@1", "cliffs_delta"] == 0.5
    assert success.loc["pass@1", "magnitude"] == "grande"
    assert success.loc["pass@3", "cliffs_delta"] == 0.25

    # o money.py do OpenCode é inválido: entra com variação zero
    quality = results["qp3_qualidade"].set_index("metrica")
    assert (quality.loc["cc", "arquivos"], quality.loc["cc", "arquivos_fora"]) == (3, 0)
    assert quality.loc["cc", "multiagente_medio"] == -1.0
    assert quality.loc["cc", "opencode_medio"] == pytest.approx((0.5 + 0.5 + 0) / 3)


def test_qp3_compares_each_type_and_adjusts_with_holm(tmp_path):
    qp1 = [*typed_rows("multiagente"), *typed_rows("opencode")]
    success = analyzed(tmp_path, qp1)["qp3_sucesso"].set_index(["tipo", "metrica"])
    overall = success.loc[("todos", "pass@3")]
    assert overall["ocorrencias"] == 25 and pd.isna(overall["p_holm"])
    statement = success.loc[("Long statement", "pass@3")]
    assert statement["p_mcnemar"] == close(2 / 2**12)
    assert pd.isna(statement["p_wilcoxon"])
    assert statement["p_holm"] == close(2 * 2 / 2**12)
    assert (statement["cliffs_delta"], statement["magnitude"]) == (1.0, "grande")
    magic = success.loc[("Magic number", "pass@3")]
    assert (magic["p_mcnemar"], magic["p_holm"]) == (close(2 / 2**6), close(2 / 2**6))
    assert magic["cliffs_delta"] == close(6 / 10)
    assert pd.notna(success.loc[("Long statement", "pass@1"), "p_wilcoxon"])
    few = success.loc[("Long method", "pass@1")]
    assert few["ocorrencias"] == 3
    assert pd.isna(few["p_wilcoxon"]) and pd.isna(few["p_mcnemar"])
    assert pd.isna(few["cliffs_delta"]) and pd.isna(few["magnitude"])


def test_metric_without_enough_runs_has_no_test(tmp_path):
    qp1 = [*typed_rows("multiagente"), *typed_rows("opencode", runs=1)]
    success = analyzed(tmp_path, qp1)["qp3_sucesso"].set_index(["tipo", "metrica"])
    assert pd.notna(success.loc[("todos", "pass@1"), "p_wilcoxon"])
    overall = success.loc[("todos", "pass@3")]
    assert pd.isna(overall["p_wilcoxon"]) and pd.isna(overall["p_mcnemar"])
