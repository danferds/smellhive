from helpers import occurrence

from py_smell_agents.experiment.removal import removed_occurrences


def magic(function, line, number):
    o = occurrence("Magic number", function, line, f"Magic number {number} used in x.")
    return o.model_copy(update={"occurrence_id": f"{o.occurrence_id}:{number}"})


def statement(function, line):
    return occurrence("Long statement", function, line, "Long statement.")


def test_smell_that_disappeared_is_removed():
    ten = magic("f", 5, 10)
    assert removed_occurrences([ten], [ten, magic("f", 8, 3)], [magic("f", 9, 3)]) == {
        ten.occurrence_id
    }


def test_smell_moved_to_another_function_is_not_removed():
    ten = magic("f", 5, 10)
    assert removed_occurrences([ten], [ten], [magic("g", 20, 10)]) == set()


def test_same_key_twice_counts_how_many_disappeared_in_line_order():
    first, second = statement("f", 3), statement("f", 9)
    removed = removed_occurrences([second, first], [first, second], [statement("f", 7)])
    assert removed == {first.occurrence_id}


def test_new_smell_of_the_type_limits_the_removals():
    a, b = magic("f", 5, 10), magic("f", 6, 20)
    removed = removed_occurrences([a, b], [a, b], [magic("g", 30, 99)])
    assert removed == {a.occurrence_id}


def test_method_of_the_same_name_in_another_class_does_not_count():
    def in_class(name, line):
        o = statement("update", line)
        return o.model_copy(update={"class_name": name})

    chosen, other = in_class("Language", 10), in_class("Languages", 20)
    assert removed_occurrences([chosen], [chosen, other], [chosen]) == set()


def test_only_the_chosen_occurrences_are_reported():
    a, b = magic("f", 5, 10), magic("f", 6, 20)
    assert removed_occurrences([a], [a, b], [a]) == set()
