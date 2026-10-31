# Arquivo com code smells propositais, usado pelos testes do detector.


def process(a, b, c, d, e, f, g):
    if a > 1 and b < 2 and c == 3 or d != 4:
        try:
            x = a * 3.14159 + 42
        except Exception:
            pass
    this_is_a_very_long_identifier_name_that_goes_on_and_on = 1
    y = lambda q: q + 1 if q > 0 else q - 1 if q < -10 else q * 2 + 100 - 7
    z = a.b.c.d.e.f
    return x + y(1) + this_is_a_very_long_identifier_name_that_goes_on_and_on + process(1, 2, 3, 4, 5, 6, 7) + process(1, 2, 3, 4, 5, 6, 7)


class Base:
    pass


class Child(Base):
    pass
