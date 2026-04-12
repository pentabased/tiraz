"""
wire protocol for wheel ↔ loom communication over WebTransport

bends are sent as 2-byte datagrams (one petal per byte, low 5 bits)

displays are sent as petal glyph streams — the same encoding approach
as weft ASTs but for display state instead of document content

the display encoding uses counted integers (count glyph + value petals)
for numeric values like dimensions and positions, and Words (13 petals)
for IDs — everything is petals
"""

from collections.abc import Sequence

from tiraz.bend import Bend
from tiraz.display import Display, Frame, Highlight, Panel
from tiraz.petal import (
    Petal,
    Word,
    decode_int,
    encode_int,
    petal_order,
    petal_value,
)
from tiraz.plaza import ShuttleScope

# --- bend datagrams (2 bytes) ---


def encode_bend(bend: Bend) -> bytes:
    """encode a bend as a 2-byte datagram

    each byte carries one petal glyph in its low 5 bits
    """
    return bytes([petal_value[bend.kind], petal_value[bend.glyph]])


def decode_bend(data: bytes) -> Bend:
    """decode a 2-byte datagram into a Bend"""
    if len(data) != 2:
        raise ValueError(f"bend datagram must be 2 bytes, got {len(data)}")
    kind_val = data[0] & 0x1F
    glyph_val = data[1] & 0x1F
    if kind_val >= 32 or glyph_val >= 32:
        raise ValueError("petal values must be 0-31")
    return Bend(kind=petal_order[kind_val], glyph=petal_order[glyph_val])


# --- display petal encoding ---

# kind glyphs for display wire format (chosen to avoid collision with
# weft AST kinds where practical)

DISPLAY_KIND: Petal = "6"  # D
PANEL_KIND: Petal = "p"
FRAME_KIND: Petal = "f"
HIGHLIGHT_KIND: Petal = "h"
WORD_KIND: Petal = "w"  # introduces a present Word
NULL: Petal = "-"

# scope encoding: one petal per scope level
SCOPE_GLYPHS: dict[ShuttleScope, Petal] = {
    ShuttleScope.PETAL: "*",
    ShuttleScope.NEEM: "N",
    ShuttleScope.PHRASE: "p",
    ShuttleScope.VERSE: "v",
}
GLYPH_SCOPES: dict[Petal, ShuttleScope] = {
    v: k for k, v in SCOPE_GLYPHS.items()
}


# --- encoder ---


def _encode_word(word: Word) -> list[Petal]:
    """encode a Word as 13 petals"""
    return list(word.as_bloom)


def _encode_optional_word(word: Word | None) -> list[Petal]:
    """encode an optional Word: `-` if absent, or `w` + 13 petals"""
    if word is None:
        return [NULL]
    return [WORD_KIND, *_encode_word(word)]


def _encode_line(line: str) -> list[Petal]:
    """encode a rendered text line as counted integer length + raw bytes

    rendered lines may contain non-petal characters (spaces), so we
    encode the line as a counted byte length followed by utf-8 bytes
    packed into petal pairs (high 4 bits + low 4 bits? no...)

    actually: encode line length as a counted integer, then each
    character as a single petal. spaces between neems are encoded as
    the beat glyph `-` (value 0).
    """
    petals: list[Petal] = []
    mapped: list[Petal] = []
    for ch in line:
        if ch == " ":
            mapped.append("-")  # beat glyph as space
        elif ch in petal_value:
            mapped.append(ch)  # type: ignore[arg-type]
        else:
            mapped.append("-")  # fallback for unexpected chars
    petals.extend(encode_int(len(mapped)))
    petals.extend(mapped)
    return petals


def _encode_highlight(highlight: Highlight | None) -> list[Petal]:
    """encode highlight: `-` if absent, or kind + scope + segments"""
    if highlight is None:
        return [NULL]
    glyphs: list[Petal] = [HIGHLIGHT_KIND]
    glyphs.append(SCOPE_GLYPHS[highlight.scope])
    glyphs.extend(encode_int(len(highlight.segments)))
    for line, start_col, end_col in highlight.segments:
        glyphs.extend(encode_int(line))
        glyphs.extend(encode_int(start_col))
        glyphs.extend(encode_int(end_col))
    return glyphs


def _encode_frame(frame: Frame) -> list[Petal]:
    """encode a frame as a petal glyph stream"""
    glyphs: list[Petal] = [FRAME_KIND]
    glyphs.extend(_encode_word(frame.screed_id))
    glyphs.extend(_encode_word(frame.warp_id))
    glyphs.extend(encode_int(frame.width))
    glyphs.extend(encode_int(len(frame.lines)))
    for line in frame.lines:
        glyphs.extend(_encode_line(line))
    glyphs.extend(_encode_highlight(frame.highlight))
    return glyphs


def _encode_panel(panel: Panel) -> list[Petal]:
    """encode a panel as a petal glyph stream"""
    glyphs: list[Petal] = [PANEL_KIND]
    glyphs.extend(encode_int(panel.x))
    glyphs.extend(encode_int(panel.y))
    glyphs.extend(encode_int(panel.width))
    glyphs.extend(encode_int(panel.height))
    glyphs.extend(encode_int(panel.scroll_offset))
    glyphs.extend(encode_int(len(panel.frames)))
    for frame in panel.frames:
        glyphs.extend(_encode_frame(frame))
    return glyphs


def encode_display(display: Display) -> list[Petal]:
    """encode a Display as a petal glyph stream"""
    glyphs: list[Petal] = [DISPLAY_KIND]
    glyphs.extend(encode_int(display.width))
    glyphs.extend(encode_int(display.height))
    glyphs.extend(_encode_optional_word(display.skein_id))
    glyphs.extend(encode_int(len(display.panels)))
    for panel in display.panels:
        glyphs.extend(_encode_panel(panel))
    return glyphs


# --- decoder ---


class DisplayParser:
    """parse a petal glyph stream into display structures"""

    def __init__(self, glyphs: Sequence[Petal]) -> None:
        self._glyphs = glyphs
        self._pos = 0

    def _next(self) -> Petal:
        g = self._glyphs[self._pos]
        self._pos += 1
        return g

    def _expect(self, expected: Petal) -> None:
        g = self._next()
        if g != expected:
            raise ValueError(
                f"expected '{expected}' at position {self._pos - 1}, got '{g}'"
            )

    def _read_int(self) -> int:
        value, self._pos = decode_int(self._glyphs, self._pos)
        return value

    def _read_word(self) -> Word:
        petals = [self._next() for _ in range(13)]
        from tiraz.petal import Bloom

        return Word(Bloom(petals))

    def _read_optional_word(self) -> Word | None:
        g = self._glyphs[self._pos]
        if g == NULL:
            self._pos += 1
            return None
        self._expect(WORD_KIND)
        return self._read_word()

    def _read_line(self) -> str:
        length = self._read_int()
        chars: list[str] = []
        for _ in range(length):
            p = self._next()
            if p == "-":
                chars.append(" ")  # beat glyph back to space
            else:
                chars.append(p)
        return "".join(chars)

    def parse_highlight(self) -> Highlight | None:
        g = self._glyphs[self._pos]
        if g == NULL:
            self._pos += 1
            return None
        self._expect(HIGHLIGHT_KIND)
        scope_glyph = self._next()
        scope = GLYPH_SCOPES[scope_glyph]
        seg_count = self._read_int()
        segments: list[tuple[int, int, int]] = []
        for _ in range(seg_count):
            line = self._read_int()
            start_col = self._read_int()
            end_col = self._read_int()
            segments.append((line, start_col, end_col))
        return Highlight(segments=tuple(segments), scope=scope)

    def parse_frame(self) -> Frame:
        self._expect(FRAME_KIND)
        screed_id = self._read_word()
        warp_id = self._read_word()
        width = self._read_int()
        line_count = self._read_int()
        lines = tuple(self._read_line() for _ in range(line_count))
        highlight = self.parse_highlight()
        return Frame(
            screed_id=screed_id,
            warp_id=warp_id,
            width=width,
            lines=lines,
            highlight=highlight,
        )

    def parse_panel(self) -> Panel:
        self._expect(PANEL_KIND)
        x = self._read_int()
        y = self._read_int()
        width = self._read_int()
        height = self._read_int()
        scroll_offset = self._read_int()
        frame_count = self._read_int()
        frames = tuple(self.parse_frame() for _ in range(frame_count))
        return Panel(
            x=x,
            y=y,
            width=width,
            height=height,
            frames=frames,
            scroll_offset=scroll_offset,
        )

    def parse_display(self) -> Display:
        self._expect(DISPLAY_KIND)
        width = self._read_int()
        height = self._read_int()
        skein_id = self._read_optional_word()
        panel_count = self._read_int()
        panels = tuple(self.parse_panel() for _ in range(panel_count))
        return Display(
            width=width,
            height=height,
            panels=panels,
            skein_id=skein_id,
        )


def decode_display(glyphs: Sequence[Petal]) -> Display:
    """decode a petal glyph stream into a Display"""
    parser = DisplayParser(glyphs)
    return parser.parse_display()


# --- petal stream ↔ bytes for WebTransport ---


def petals_to_bytes(glyphs: Sequence[Petal]) -> bytes:
    """pack petal glyphs into bytes (one petal per byte, low 5 bits)"""
    return bytes(petal_value[g] for g in glyphs)


def bytes_to_petals(data: bytes) -> tuple[Petal, ...]:
    """unpack bytes into petal glyphs (one petal per byte, low 5 bits)"""
    return tuple(petal_order[b & 0x1F] for b in data)


def serialize_display(display: Display) -> bytes:
    """encode a Display to bytes for WebTransport transmission"""
    return petals_to_bytes(encode_display(display))


def deserialize_display(data: bytes) -> Display:
    """decode bytes from WebTransport into a Display"""
    return decode_display(bytes_to_petals(data))
