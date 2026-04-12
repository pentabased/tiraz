"""tests for tiraz.display — display/panel/frame hierarchy"""

from tiraz.display import Display, Frame, Highlight, Panel
from tiraz.petal import Word
from tiraz.plaza import ShuttleScope


class TestFrame:
    def test_basic_frame(self) -> None:
        frame = Frame(
            screed_id=Word(1),
            warp_id=Word(2),
            width=40,
            lines=("a7 ma6", "ce6 3µ kat"),
            highlight=None,
        )
        assert len(frame.lines) == 2
        assert frame.highlight is None

    def test_frame_with_highlight(self) -> None:
        hl = Highlight(
            segments=((0, 3, 6),),
            scope=ShuttleScope.NEEM,
        )
        frame = Frame(
            screed_id=Word(1),
            warp_id=Word(2),
            width=40,
            lines=("a7 ma6",),
            highlight=hl,
        )
        assert frame.highlight is not None
        assert frame.highlight.scope == ShuttleScope.NEEM
        assert frame.highlight.segments == ((0, 3, 6),)


class TestPanel:
    def test_single_frame_panel(self) -> None:
        frame = Frame(
            screed_id=Word(1),
            warp_id=Word(2),
            width=40,
            lines=("h57 w4r76",),
            highlight=None,
        )
        panel = Panel(
            x=0,
            y=0,
            width=40,
            height=24,
            frames=(frame,),
        )
        assert len(panel.frames) == 1
        assert panel.scroll_offset == 0

    def test_stream_panel(self) -> None:
        """a chat stream panel with multiple verse frames"""
        frames = tuple(
            Frame(
                screed_id=Word(i),
                warp_id=Word(100 + i),
                width=40,
                lines=(f"message {i}",),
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
        )
        assert len(panel.frames) == 5


class TestDisplay:
    def test_single_panel_display(self) -> None:
        """the initial prototype layout: one panel filling the display"""
        frame = Frame(
            screed_id=Word(1),
            warp_id=Word(2),
            width=80,
            lines=("a7 ma6 h54",),
            highlight=None,
        )
        panel = Panel(
            x=0,
            y=0,
            width=80,
            height=24,
            frames=(frame,),
        )
        display = Display(
            width=80,
            height=24,
            panels=(panel,),
            skein_id=Word(42),
        )
        assert len(display.panels) == 1
        assert display.skein_id == Word(42)

    def test_display_no_skein(self) -> None:
        """display before any editing has happened"""
        panel = Panel(
            x=0,
            y=0,
            width=80,
            height=24,
            frames=(),
        )
        display = Display(
            width=80,
            height=24,
            panels=(panel,),
            skein_id=None,
        )
        assert display.skein_id is None
