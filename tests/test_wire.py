"""tests for tiraz.wire — petal-native wire protocol"""

from tiraz.bend import Bend, BendKind, LoopKind, SwerveKind
from tiraz.display import Display, Frame, Highlight, Panel
from tiraz.petal import Word, decode_int, encode_int, int_petals
from tiraz.plaza import ShuttleScope
from tiraz.wire import (
    decode_bend,
    decode_display,
    deserialize_display,
    encode_bend,
    encode_display,
    serialize_display,
)

# --- counted integer encoding ---


class TestCountedInt:
    def test_zero(self) -> None:
        petals = encode_int(0)
        val, end = decode_int(petals)
        assert val == 0
        assert end == len(petals)

    def test_small_values(self) -> None:
        for n in range(32):
            petals = encode_int(n)
            assert len(petals) == 2  # 1 count glyph + 1 value petal
            val, _ = decode_int(petals)
            assert val == n

    def test_medium_values(self) -> None:
        for n in [32, 42, 80, 100, 255, 1023]:
            petals = encode_int(n)
            assert len(petals) == 3  # 1 count + 2 value petals
            val, _ = decode_int(petals)
            assert val == n

    def test_large_values(self) -> None:
        for n in [1024, 65535, 100000]:
            petals = encode_int(n)
            val, _ = decode_int(petals)
            assert val == n

    def test_int_petals_count(self) -> None:
        assert int_petals(0) == 1
        assert int_petals(31) == 1
        assert int_petals(32) == 2
        assert int_petals(1023) == 2
        assert int_petals(1024) == 3

    def test_negative_raises(self) -> None:
        try:
            encode_int(-1)
            assert False, "should have raised"
        except ValueError:
            pass

    def test_decode_at_offset(self) -> None:
        """decode_int works at arbitrary positions in a stream"""
        stream = encode_int(42) + encode_int(80) + encode_int(7)
        val1, pos = decode_int(stream, 0)
        val2, pos = decode_int(stream, pos)
        val3, pos = decode_int(stream, pos)
        assert val1 == 42
        assert val2 == 80
        assert val3 == 7
        assert pos == len(stream)


# --- bend datagrams ---


class TestBendWire:
    def test_bloom_round_trip(self) -> None:
        bend = Bend(BendKind.BLOOM.value, "k")
        data = encode_bend(bend)
        assert len(data) == 2
        assert decode_bend(data) == bend

    def test_swerve_round_trip(self) -> None:
        bend = Bend(BendKind.SWERVE.value, SwerveKind.BACK.value)
        assert decode_bend(encode_bend(bend)) == bend

    def test_loop_round_trip(self) -> None:
        bend = Bend(BendKind.LOOP.value, LoopKind.PHRASE.value)
        assert decode_bend(encode_bend(bend)) == bend

    def test_all_petals(self) -> None:
        from tiraz.petal import petal_order

        for p in petal_order:
            bend = Bend(BendKind.BLOOM.value, p)
            assert decode_bend(encode_bend(bend)) == bend

    def test_wrong_length_raises(self) -> None:
        try:
            decode_bend(b"\x00")
            assert False, "should have raised"
        except ValueError:
            pass


# --- display petal encoding ---


class TestDisplayPetalEncoding:
    def test_empty_display(self) -> None:
        display = Display(
            width=80,
            height=24,
            panels=(Panel(x=0, y=0, width=80, height=24, frames=()),),
            skein_id=None,
        )
        glyphs = encode_display(display)
        result = decode_display(glyphs)
        assert result.width == 80
        assert result.height == 24
        assert result.skein_id is None
        assert len(result.panels) == 1
        assert len(result.panels[0].frames) == 0

    def test_display_with_frame(self) -> None:
        frame = Frame(
            screed_id=Word(1),
            warp_id=Word(2),
            width=40,
            lines=("a7 ma6", "ce6 3µ kat"),
            highlight=Highlight(
                segments=((0, 3, 6),),
                scope=ShuttleScope.NEEM,
            ),
        )
        panel = Panel(
            x=0,
            y=0,
            width=40,
            height=10,
            frames=(frame,),
        )
        display = Display(
            width=40,
            height=10,
            panels=(panel,),
            skein_id=Word(42),
        )
        glyphs = encode_display(display)
        result = decode_display(glyphs)

        assert result.skein_id == Word(42)
        rf = result.panels[0].frames[0]
        assert rf.screed_id == Word(1)
        assert rf.lines == ("a7 ma6", "ce6 3µ kat")
        assert rf.highlight is not None
        assert rf.highlight.scope == ShuttleScope.NEEM
        assert rf.highlight.segments == ((0, 3, 6),)

    def test_null_highlight(self) -> None:
        frame = Frame(
            screed_id=Word(1),
            warp_id=Word(2),
            width=40,
            lines=("hello",),
            highlight=None,
        )
        panel = Panel(
            x=0,
            y=0,
            width=40,
            height=10,
            frames=(frame,),
        )
        display = Display(
            width=40,
            height=10,
            panels=(panel,),
            skein_id=None,
        )
        result = decode_display(encode_display(display))
        assert result.panels[0].frames[0].highlight is None

    def test_multi_frame_stream(self) -> None:
        frames = tuple(
            Frame(
                screed_id=Word(i),
                warp_id=Word(100 + i),
                width=40,
                lines=(f"msg {i}".replace(" ", "-"),),
                highlight=None,
            )
            for i in range(5)
        )
        panel = Panel(
            x=0,
            y=0,
            width=40,
            height=24,
            frames=frames,
            scroll_offset=3,
        )
        display = Display(
            width=40,
            height=24,
            panels=(panel,),
            skein_id=Word(99),
        )
        result = decode_display(encode_display(display))
        assert len(result.panels[0].frames) == 5
        assert result.panels[0].scroll_offset == 3

    def test_space_round_trips_as_beat(self) -> None:
        """spaces in rendered text survive round-trip via beat glyph"""
        frame = Frame(
            screed_id=Word(1),
            warp_id=Word(2),
            width=40,
            lines=("a7 ma6 h54",),
            highlight=None,
        )
        panel = Panel(x=0, y=0, width=40, height=10, frames=(frame,))
        display = Display(width=40, height=10, panels=(panel,), skein_id=None)
        result = decode_display(encode_display(display))
        assert result.panels[0].frames[0].lines == ("a7 ma6 h54",)


# --- bytes serialization (for WebTransport) ---


class TestBytesSerialization:
    def test_round_trip(self) -> None:
        display = Display(
            width=80,
            height=24,
            panels=(Panel(x=0, y=0, width=80, height=24, frames=()),),
            skein_id=Word(42),
        )
        data = serialize_display(display)
        assert isinstance(data, bytes)
        result = deserialize_display(data)
        assert result.width == 80
        assert result.skein_id == Word(42)
