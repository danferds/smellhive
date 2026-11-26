import pytest
from radon.metrics import h_visit
from radon.raw import analyze

from smellhive.experiment.metrics import (
    function_complexities,
    function_lengths,
    measure,
)

EXAMPLE = '''"""Sample module."""


# loose comment
def total(items, discount=0):
    """Sums the items."""
    amount = 0
    for item in items:
        if item > 0:
            amount += item

    def round_off(value):
        return round(value, 2)

    return round_off(amount - discount)


class Register:
    def open(self, value):
        if value < 0:
            raise ValueError("negative")  # invalid value
        return value
'''

ACCOUNT = """class Account:
    def a(self, x):
        if x:
            return 1
        return 0

    def b(self, x, y):
        if x and y:
            return 1
        for i in range(3):
            if i:
                pass
        return 2


def standalone():
    return 1
"""

BEFORE_PARAMETER_OBJECT = """def book(name, email, room, check_in, check_out, guests):
    if guests > 2:
        return room * 2
    return room


def cancel(code):
    if code:
        return True
    return False
"""

AFTER_PARAMETER_OBJECT = """from dataclasses import dataclass


@dataclass
class Booking:
    name: str
    room: int
    guests: int


def book(booking):
    if booking.guests > 2:
        return booking.room * 2
    return booking.room


def cancel(code):
    if code:
        return True
    return False
"""


def test_complexity_is_averaged_over_functions_methods_and_nested_functions():
    assert sorted(function_complexities(EXAMPLE)) == [1, 2, 3]
    assert measure([EXAMPLE]).cc == 2.0
    assert measure([ACCOUNT]).cc == pytest.approx(8 / 3)


def test_a_new_class_does_not_lower_the_average_complexity():
    before = measure([BEFORE_PARAMETER_OBJECT])
    after = measure([AFTER_PARAMETER_OBJECT])
    assert before.cc == after.cc == 2.0


def test_function_length_skips_blank_lines_comments_and_docstrings():
    assert sorted(function_lengths(EXAMPLE)) == [2, 4, 8]
    assert measure([EXAMPLE]).func_len == pytest.approx(14 / 3)
    assert sorted(function_lengths(ACCOUNT)) == [2, 4, 7]


def test_one_line_functions_and_long_return_annotations_count_whole():
    one_liners = "def a(x): return x + 1\n\n\ndef c(x): ...\n"
    annotated = (
        "def select(\n    a,\n) -> tuple[\n    int,\n    str,\n]:\n"
        "    x = a\n    return x\n"
    )
    assert function_lengths(one_liners) == [1, 1]
    assert function_complexities(one_liners) == [1, 1]
    assert function_lengths(annotated) == [8]


def test_loc_is_the_sloc_of_radon():
    assert measure([EXAMPLE]).loc == analyze(EXAMPLE).sloc == 13


def test_halstead_of_several_files_sums_volume_and_effort():
    a, b = h_visit(EXAMPLE).total, h_visit(ACCOUNT).total
    both = measure([EXAMPLE, ACCOUNT])
    assert both.hal_vol == pytest.approx(a.volume + b.volume)
    assert both.hal_eff == pytest.approx(a.effort + b.effort)
    assert both.hal_diff == pytest.approx(both.hal_eff / both.hal_vol)
    assert measure([EXAMPLE]).hal_diff == pytest.approx(a.difficulty)


def test_several_files_average_their_functions_together():
    both = measure([EXAMPLE, ACCOUNT])
    assert both.cc == pytest.approx((1 + 2 + 3 + 2 + 5 + 1) / 6)
    assert both.loc == measure([EXAMPLE]).loc + measure([ACCOUNT]).loc


def test_code_that_does_not_compile_has_no_metrics():
    assert measure([EXAMPLE, "def broken(:\n"]) is None


def test_code_without_functions_has_no_averages():
    metrics = measure(["X = 1\n"])
    assert (metrics.cc, metrics.func_len, metrics.loc) == (None, None, 1)
    assert measure([]).hal_vol == 0.0
