"""
display model — the hierarchy of rendered output sent from loom to wheel

display > panel > frame

a display is the full screen for one wheel
a panel is a rectangular region within the display
a frame is a single rendered screed within a panel

see design/display.md for the full design
"""

from dataclasses import dataclass

from tiraz.petal import Word
from tiraz.plaza import ShuttleScope

# --- highlight ---


@dataclass(frozen=True)
class Highlight:
    """a contiguous highlighted region within rendered text

    each segment is (line, start_col, end_col) where start_col == end_col
    means a zero-width cursor
    """

    segments: tuple[tuple[int, int, int], ...]
    scope: ShuttleScope


# --- frame ---


@dataclass(frozen=True)
class Frame:
    """a single screed rendered as character cells

    this is the atomic unit of display — one screed's content rendered
    to a fixed-width block of text lines with optional shuttle highlight
    """

    screed_id: Word
    warp_id: Word
    width: int
    lines: tuple[str, ...]
    highlight: Highlight | None  # present if this wheel is editing this screed


# --- panel ---


@dataclass(frozen=True)
class Panel:
    """a rectangular region within a display containing stacked frames

    for the initial prototype: one panel per display, containing a
    stream of verse frames (chat thread)
    """

    x: int  # position within the display
    y: int
    width: int
    height: int
    frames: tuple[Frame, ...]
    scroll_offset: int = 0  # how many lines scrolled from the bottom


# --- display ---


@dataclass(frozen=True)
class Display:
    """the full screen layout sent to a connected wheel

    contains one or more panels arranged within the display area

    for the initial prototype: one panel filling the whole display
    """

    width: int
    height: int
    panels: tuple[Panel, ...]
    skein_id: Word | None  # current position in the skein/pass timeline
