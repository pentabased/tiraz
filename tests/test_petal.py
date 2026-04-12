"""tests for tiraz.petal — ported from charkha with additions"""

from tiraz.petal import (
    Bloom,
    Word,
    count_glyph,
    count_value,
    petal_order,
    petal_value,
)


class TestPetalTables:
    def test_order_length(self) -> None:
        assert len(petal_order) == 32

    def test_value_length(self) -> None:
        assert len(petal_value) == 32

    def test_round_trip(self) -> None:
        for i, glyph in enumerate(petal_order):
            assert petal_value[glyph] == i

    def test_all_values_unique(self) -> None:
        assert len(set(petal_value.values())) == 32


class TestCountGlyph:
    def test_count_1_through_31(self) -> None:
        for n in range(1, 32):
            g = count_glyph(n)
            assert count_value(g) == n

    def test_count_32_is_null(self) -> None:
        g = count_glyph(32)
        assert g == "-"
        assert count_value(g) == 32

    def test_count_zero_raises(self) -> None:
        try:
            count_glyph(0)
            assert False, "should have raised"
        except ValueError:
            pass

    def test_count_33_raises(self) -> None:
        try:
            count_glyph(33)
            assert False, "should have raised"
        except ValueError:
            pass


class TestBloom:
    def test_from_int_round_trip(self) -> None:
        b = Bloom.from_int(42, 3)
        assert b.as_int == 42

    def test_petals(self) -> None:
        b = Bloom(("-", "*", "2"))
        assert list(b) == ["-", "*", "2"]
        assert len(b) == 3

    def test_comparison(self) -> None:
        """bloom comparison is lexicographic by utf-8 glyph character"""
        a = Bloom(("-", "*"))
        b = Bloom(("-", "-"))
        # "*" (U+002A) < "-" (U+002D) in utf-8
        assert a < b
        assert b > a
        assert a != b


class TestWord:
    def test_from_int(self) -> None:
        w = Word(0)
        assert w.as_int == 0
        assert len(w.as_bloom) == 13

    def test_positive_round_trip(self) -> None:
        w = Word(123456789)
        assert Word(w.as_bloom).as_int == 123456789

    def test_negative_round_trip(self) -> None:
        w = Word(-1)
        b = w.as_bloom
        w2 = Word(b)
        assert w2.as_int == -1

    def test_max_positive(self) -> None:
        w = Word(2**63 - 1)
        assert w.as_int == 2**63 - 1

    def test_min_negative(self) -> None:
        w = Word(-(2**63))
        assert w.as_int == -(2**63)

    def test_overflow_raises(self) -> None:
        try:
            Word(2**63)
            assert False, "should have raised"
        except ValueError:
            pass

    def test_equality_and_hash(self) -> None:
        a = Word(42)
        b = Word(42)
        assert a == b
        assert hash(a) == hash(b)
        assert a != Word(43)
