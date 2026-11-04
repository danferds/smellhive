from helpers import LONG_PARAMS, MAGIC_10, SERVICE, occurrence, refactoring

from py_smell_agents.transformation.apply_refactoring import apply_refactoring

TEST_SERVICE = "tests/test_service.py"


def read(project, file=SERVICE):
    return (project / file).read_text("utf-8")


def test_applies_exact_edits(smelly_copy):
    output = refactoring(
        (SERVICE, "CENTS = 2\n", "CENTS = 2\nBASE_SHIPPING = 10\n"),
        (SERVICE, "weight * 2.5 + 10", "weight * 2.5 + BASE_SHIPPING"),
    )
    result = apply_refactoring(smelly_copy, output, MAGIC_10)
    assert result.applied
    assert result.files_changed == [SERVICE]
    assert "BASE_SHIPPING = 10\n" in read(smelly_copy)
    assert "    return weight * 2.5 + BASE_SHIPPING\n" in read(smelly_copy)


def test_tolerates_different_indentation(smelly_copy):
    old = "if weight <= 0:\n    return 0.0\nreturn weight * 2.5 + 10\n"
    new = "if weight <= 0:\n    return 0.0\nreturn weight * 2.5 + BASE_SHIPPING\n"
    result = apply_refactoring(smelly_copy, refactoring((SERVICE, old, new)), MAGIC_10)
    assert result.applied
    lines = read(smelly_copy).splitlines()
    assert lines[29:32] == [
        "    if weight <= 0:",
        "        return 0.0",
        "    return weight * 2.5 + BASE_SHIPPING",
    ]


def test_ignores_line_numbers_copied_from_the_listings(smelly_copy):
    output = refactoring(
        (SERVICE, "10 | CENTS = 2", "10 | CENTS = 2\n11 | BASE_SHIPPING = 10"),
        (
            SERVICE,
            "  31 |         return 0.0\n  32 |     return weight * 2.5 + 10",
            "  31 |         return 0.0\n  32 |     return weight * 2.5 + BASE_SHIPPING",
        ),
    )
    assert apply_refactoring(smelly_copy, output, MAGIC_10).applied
    lines = read(smelly_copy).splitlines()
    assert lines[9:11] == ["CENTS = 2", "BASE_SHIPPING = 10"]
    assert lines[32] == "    return weight * 2.5 + BASE_SHIPPING"


def test_repeated_snippet_is_resolved_by_occurrence_function(smelly_copy):
    empty_catch = occurrence(
        "Empty catch block", "parse_quantity", 38, "Empty catch block found."
    )
    output = refactoring((SERVICE, "return 0", "return DEFAULT_QUANTITY"))
    assert apply_refactoring(smelly_copy, output, empty_catch).applied
    lines = read(smelly_copy).splitlines()
    assert lines[30] == "        return 0.0"
    assert lines[39] == "    return DEFAULT_QUANTITY"


def test_ambiguous_snippet_is_rejected(smelly_copy):
    complex_method = occurrence(
        "Complex method", "discount_rate", 74, "Complex method found."
    )
    output = refactoring((SERVICE, "rate = 0.0", "rate = NO_DISCOUNT"))
    result = apply_refactoring(smelly_copy, output, complex_method)
    assert result.reason == "snippet_not_found"
    assert "matches 2 places (lines 75, 87)" in result.error


def test_snippet_not_found_changes_nothing_and_shows_closest_code(smelly_copy):
    before = read(smelly_copy)
    output = refactoring(
        (SERVICE, "CENTS = 2\n", "CENTS = 2\nBASE_SHIPPING = 10\n"),
        (SERVICE, "return weight * 2.6 + 10", "return weight * 2.6 + BASE_SHIPPING"),
    )
    result = apply_refactoring(smelly_copy, output, MAGIC_10)
    assert result.reason == "snippet_not_found"
    assert result.error.startswith("Edit 2 (orders/service.py): old_code was not found")
    assert "  32 |     return weight * 2.5 + 10" in result.error
    assert read(smelly_copy) == before


def test_empty_old_code_explains_how_to_insert(smelly_copy):
    before = read(smelly_copy)
    output = refactoring(
        (SERVICE, "", "from dataclasses import dataclass\n"),
        (SERVICE, "return weight * 2.5 + 10", "return weight * 2.5 + BASE_SHIPPING"),
    )
    result = apply_refactoring(smelly_copy, output, MAGIC_10)
    assert result.reason == "snippet_not_found"
    assert result.error.startswith("Edit 1 (orders/service.py): old_code is empty")
    assert "for an import, the last import or the module docstring" in result.error
    assert read(smelly_copy) == before


def test_rejects_files_outside_the_repository(smelly_copy):
    output = refactoring(("../outside.py", "x", "y"))
    result = apply_refactoring(smelly_copy, output, MAGIC_10)
    assert result.reason == "snippet_not_found"
    assert "outside the repository" in result.error


def test_preserves_crlf_line_endings(smelly_copy):
    path = smelly_copy / SERVICE
    path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    output = refactoring((SERVICE, "weight * 2.5 + 10", "weight * 2.5 + BASE"))
    assert apply_refactoring(smelly_copy, output, MAGIC_10).applied
    data = path.read_bytes()
    assert b"return weight * 2.5 + BASE\r\n" in data
    assert b"\n" not in data.replace(b"\r\n", b"")


def test_updating_calls_in_tests_is_allowed(smelly_copy):
    output = refactoring(
        (
            TEST_SERVICE,
            'create_invoice("P1", "Ana", items, 0.1, 0.2, "BRL")',
            'create_invoice(InvoiceData("P1", "Ana", items, 0.1, 0.2, "BRL"))',
        )
    )
    result = apply_refactoring(smelly_copy, output, LONG_PARAMS)
    assert result.applied
    assert result.files_changed == [TEST_SERVICE]


def test_weakening_tests_is_rejected(smelly_copy):
    before = read(smelly_copy, TEST_SERVICE)
    output = refactoring(
        (TEST_SERVICE, '        "total": 21.6,\n', '        "total": 22.0,\n'),
        (TEST_SERVICE, '    assert status_label("lost") is None\n', ""),
    )
    result = apply_refactoring(smelly_copy, output, LONG_PARAMS)
    assert result.reason == "tests_weakened"
    assert "test_create_invoice lost or changed the values 21.6" in result.error
    assert "test_status_label has fewer assertions (4 -> 3)" in result.error
    assert read(smelly_copy, TEST_SERVICE) == before
