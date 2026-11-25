from shop.pricing import total


def test_total():
    assert total([10, 20]) == 30


def test_total_with_discount():
    assert total([100], discount=0.1) == 90


def test_known_bug():
    # Failure that already existed before any refactoring.
    assert total([]) == 1
