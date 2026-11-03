from helpers import occurrence

from py_smell_agents.refactor_supervisor import (
    TrackedOccurrence,
    follow,
    line_mapper,
    processing_order,
    renamed_functions,
)


def magic(number, line, function="f"):
    details = f"Magic number {number} used in {function}."
    return occurrence("Magic number", function, line, details)


def tracked(o):
    return TrackedOccurrence(original=o, current=o)


def test_method_extraction_smells_come_last():
    long_method = occurrence("Long method", "f", 1, "Method 'f' is too long.")
    complex_method = occurrence("Complex method", "g", 60, "Method 'g' is complex.")
    order = processing_order([complex_method, magic(10, 70), long_method, magic(2, 5)])
    assert [(o.smell_type, o.line_start) for o in order] == [
        ("Magic number", 5),
        ("Magic number", 70),
        ("Long method", 1),
        ("Complex method", 60),
    ]


def test_line_mapper_follows_inserted_and_removed_lines():
    new_line = line_mapper("a\nb\nc\nd\n", "a\nNEW\nb\nd\n")  # insere NEW, tira c
    assert [new_line(n) for n in (1, 2, 3, 4)] == [1, 3, 4, 4]


def test_follow_finds_shifted_occurrences_and_the_removed_ones():
    pending = [tracked(magic(2.5, 32, "shipping_cost")), tracked(magic(3, 40, "g"))]
    detection = [magic(2.5, 33, "shipping_cost"), magic(7, 41, "g")]
    kept, removed = follow(pending, detection, lambda line: line + 1)
    assert [(t.original.line_start, t.current.line_start) for t in kept] == [(32, 33)]
    assert [t.original.occurrence_id for t in removed] == ["Magic number:g:40"]


def test_follow_tells_equal_occurrences_apart_by_line():
    first, second = magic(10, 5), magic(10, 9)
    kept, removed = follow(
        [tracked(first), tracked(second)], [magic(10, 10)], lambda line: line + 1
    )
    assert [t.original.line_start for t in kept] == [9]
    assert [t.original.line_start for t in removed] == [5]


def test_renamed_function_keeps_its_pending_occurrences():
    before = "def average_temperature_of_the_readings(xs):\n    return xs * 2.5\n"
    after = "def average_temperature(xs):\n    return xs * 2.5\n"
    new_line = line_mapper(before, after)
    renames = renamed_functions(before, after, new_line)
    assert renames == {"average_temperature_of_the_readings": "average_temperature"}

    pending = [tracked(magic(2.5, 2, "average_temperature_of_the_readings"))]
    detection = [magic(2.5, 2, "average_temperature")]
    kept, removed = follow(pending, detection, new_line, renames)
    assert [t.current.function_name for t in kept] == ["average_temperature"]
    assert removed == []


def test_extracted_function_is_not_a_rename():
    before = "def f(x):\n    return x * 2\n"
    after = "def _double(x):\n    return x * 2\n\n\ndef f(x):\n    return _double(x)\n"
    assert renamed_functions(before, after, line_mapper(before, after)) == {}
