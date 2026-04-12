"""
loom — the mutable document synthesizer

accepts bends from wheels, synthesizes them into document changes,
and commits those changes to the plaza as immutable skeins and passes

the main flow is async to support pywebtransport (asyncio-based)

see design/loom.md for the full synthesis model
"""

from dataclasses import dataclass, field

from tiraz.bend import Bend, BendKind, LoopKind, SwerveKind, YankKind
from tiraz.display import Display, Frame, Highlight, Panel
from tiraz.petal import Petal, Word
from tiraz.plaza import (
    Bobbin,
    Change,
    Pass,
    Plaza,
    ShuttleScope,
    Skein,
    Warp,
)
from tiraz.time import Clock, system_clock
from tiraz.weft import Link, Neem, Phrase, Tapestry, Verse, encode

# --- mutable working copy types ---

# these are the mutable counterparts to the frozen weft AST types
# used during editing, then frozen at commit time

type MutableNeem = list[Petal]
type MutablePhrase = list[MutableNeem]
type MutableVerse = list[MutablePhrase]


def freeze_verse(verse: MutableVerse) -> Verse:
    """convert mutable working copy to frozen weft AST"""
    phrases: list[Phrase] = []
    for mp in verse:
        neems: list[Neem] = []
        for mn in mp:
            if mn:  # skip empty neems
                neems.append(Neem(tuple(mn)))
        if neems:
            phrases.append(Phrase(tuple(neems)))
    if not phrases:
        # empty verse: one phrase with one single-petal neem
        phrases.append(Phrase((Neem(("-",)),)))
    return Verse(head=(), body=tuple(phrases))


def render_neem(neem: MutableNeem) -> str:
    """render a mutable neem as a string of utf-8 glyphs"""
    return "".join(neem)


def render_phrase(phrase: MutablePhrase) -> str:
    """render a mutable phrase as space-separated neems"""
    return " ".join(render_neem(n) for n in phrase if n)


# --- uncommitted node tracking ---


@dataclass
class UncommittedSkein:
    """accumulating skein — document bends not yet committed"""

    bends: list[tuple[Petal, Petal]]
    started_ms: float  # clock reading at first bend

    def __init__(self, clock: Clock = system_clock) -> None:
        self.bends = []
        self.started_ms = clock()


@dataclass
class UncommittedPass:
    """accumulating pass — shuttle bends not yet committed"""

    bends: list[tuple[Petal, Petal]]
    started_ms: float

    def __init__(self, clock: Clock = system_clock) -> None:
        self.bends = []
        self.started_ms = clock()


# --- document bends vs shuttle bends ---

DOCUMENT_BENDS: frozenset[str] = frozenset(
    {BendKind.BLOOM, BendKind.LOOP, BendKind.YANK}
)
SHUTTLE_BENDS: frozenset[str] = frozenset({BendKind.SWERVE})

# swerve glyphs that trigger history navigation (not regular shuttle bends)
TIME_SWERVES: frozenset[str] = frozenset(
    {
        SwerveKind.UNDO,
        SwerveKind.REDO_LEFT,
        SwerveKind.REDO_RIGHT,
        SwerveKind.FULL_UNDO,
        SwerveKind.FULL_REDO,
    }
)

MAX_BENDS_PER_NODE = 32


# --- loom ---


@dataclass
class Loom:
    """the mutable document synthesizer

    maintains a working copy (mutable verse), a live bobbin (shuttle
    state), and an uncommitted node (skein or pass) per wheel

    for the initial prototype: single wheel, chat stream of verse
    tapestries
    """

    plaza: Plaza
    author: str
    display_width: int
    display_height: int
    clock: Clock = system_clock

    # mutable working copy
    _verse: MutableVerse = field(init=False)

    # shuttle state (the live bobbin)
    _phrase_idx: int = field(default=0, init=False)
    _neem_idx: int = field(default=0, init=False)
    _petal_idx: int = field(default=0, init=False)
    _scope: ShuttleScope = field(default=ShuttleScope.NEEM, init=False)

    # current screed tracking
    _screed_id: Word | None = field(default=None, init=False)
    _warp_id: Word | None = field(default=None, init=False)

    # uncommitted node (skein or pass, not both)
    _uncommitted: UncommittedSkein | UncommittedPass | None = field(
        default=None, init=False
    )

    # committed timeline for the stream display
    _committed_tapestry_ids: list[Word] = field(
        default_factory=list, init=False
    )

    # parent tracking for the skein/pass chain
    _last_committed_id: Word | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self._verse = [[[]]]  # one phrase, one empty neem

    # --- public API ---

    async def push(self, bend: Bend) -> Display:
        """accept a bend and return the updated display"""
        if bend.kind in DOCUMENT_BENDS:
            await self._push_document_bend(bend)
        elif bend.kind == BendKind.SWERVE and bend.glyph in TIME_SWERVES:
            pass  # undo/redo: TODO
        elif bend.kind in SHUTTLE_BENDS:
            await self._push_shuttle_bend(bend)
        elif bend.kind == BendKind.CANT:
            await self._handle_cant(bend)

        return self._render()

    async def submit_verse(self) -> Word:
        """commit the current verse as a tapestry and start a new one

        returns the tapestry's screed-id
        """
        # flush whatever is accumulating
        await self._flush()

        # freeze and store the verse
        verse = freeze_verse(self._verse)
        verse_glyphs = encode(verse)
        verse_hash = self.plaza.put_weft(verse_glyphs)

        verse_screed_id = self.plaza.next_id()
        verse_warp = Warp(
            screed_id=verse_screed_id,
            weft_hash=verse_hash,
            children=(),
        )
        self.plaza.put_warp(verse_warp)

        # wrap in a tapestry
        tapestry = Tapestry(head=(), body=(Link("v"),))
        tap_glyphs = encode(tapestry)
        tap_hash = self.plaza.put_weft(tap_glyphs)

        tap_screed_id = self.plaza.next_id()
        tap_warp = Warp(
            screed_id=tap_screed_id,
            weft_hash=tap_hash,
            children=(verse_screed_id,),
        )
        self.plaza.put_warp(tap_warp)

        # register as a root
        self.plaza.put_root(tap_screed_id)
        self._committed_tapestry_ids.append(tap_screed_id)

        # reset for the next verse
        self._verse = [[[]]]
        self._phrase_idx = 0
        self._neem_idx = 0
        self._petal_idx = 0
        self._scope = ShuttleScope.NEEM
        self._screed_id = None
        self._warp_id = None
        self._uncommitted = None

        return tap_screed_id

    # --- bend classification and routing ---

    async def _push_document_bend(self, bend: Bend) -> None:
        """process a document-mutating bend (bloom, loop, yank)"""
        # flush pass if switching from navigate to edit
        if isinstance(self._uncommitted, UncommittedPass):
            await self._commit_pass()

        # ensure we have an uncommitted skein
        if self._uncommitted is None:
            self._uncommitted = UncommittedSkein(self.clock)

        skein = self._uncommitted
        assert isinstance(skein, UncommittedSkein)

        # check bend cap
        if len(skein.bends) >= MAX_BENDS_PER_NODE:
            await self._commit_skein()
            self._uncommitted = UncommittedSkein(self.clock)
            skein = self._uncommitted

        # apply the bend
        match bend.kind:
            case BendKind.BLOOM:
                self._bloom(bend.glyph)
            case BendKind.LOOP:
                self._loop(bend.glyph)
            case BendKind.YANK:
                self._yank(bend.glyph)

        # record
        skein.bends.append((bend.kind, bend.glyph))

    async def _push_shuttle_bend(self, bend: Bend) -> None:
        """process a shuttle bend (swerve, non-time-axis)"""
        # flush skein if switching from edit to navigate
        if isinstance(self._uncommitted, UncommittedSkein):
            await self._commit_skein()

        # ensure we have an uncommitted pass
        if self._uncommitted is None:
            self._uncommitted = UncommittedPass(self.clock)

        pas = self._uncommitted
        assert isinstance(pas, UncommittedPass)

        # check bend cap
        if len(pas.bends) >= MAX_BENDS_PER_NODE:
            await self._commit_pass()
            self._uncommitted = UncommittedPass(self.clock)
            pas = self._uncommitted

        # apply the swerve
        self._swerve(bend.glyph)

        # record
        pas.bends.append((bend.kind, bend.glyph))

    async def _handle_cant(self, bend: Bend) -> None:
        """handle cant (command) bends"""
        # cants are not recorded in skeins or passes
        pass

    # --- commit pipeline ---

    async def _flush(self) -> None:
        """commit whatever is accumulating"""
        if isinstance(self._uncommitted, UncommittedSkein):
            await self._commit_skein()
        elif isinstance(self._uncommitted, UncommittedPass):
            await self._commit_pass()

    async def _commit_skein(self) -> Word:
        """commit the uncommitted skein to the plaza"""
        us = self._uncommitted
        assert isinstance(us, UncommittedSkein)
        assert len(us.bends) > 0

        now_ms = self.clock()
        duration_ms = int(now_ms - us.started_ms)

        # lazy weft encoding: encode at commit time
        verse = freeze_verse(self._verse)
        verse_glyphs = encode(verse)
        verse_hash = self.plaza.put_weft(verse_glyphs)

        # create screed-id if we don't have one yet
        if self._screed_id is None:
            self._screed_id = self.plaza.next_id()

        # create warp
        warp = Warp(
            screed_id=self._screed_id,
            weft_hash=verse_hash,
            children=(),
        )
        warp_id = self.plaza.put_warp(warp)
        self._warp_id = warp_id

        # build change list
        change = Change(
            warp_id=warp_id,
            weft_hash=verse_hash,
            screed_id=self._screed_id,
        )

        # snapshot bobbin
        bobbin = Bobbin(
            screed_id=self._screed_id,
            warp_id=warp_id,
            phrase_idx=self._phrase_idx,
            neem_idx=self._neem_idx,
            petal_idx=self._petal_idx,
            scope=self._scope,
        )

        skein = Skein(
            parent_id=self._last_committed_id,
            author=self.author,
            duration_ms=duration_ms,
            bends=tuple(us.bends),
            changes=(change,),
            bobbin=bobbin,
        )
        skein_id = self.plaza.put_skein(skein)
        self._last_committed_id = skein_id
        self._uncommitted = None

        return skein_id

    async def _commit_pass(self) -> Word:
        """commit the uncommitted pass to the plaza"""
        up = self._uncommitted
        assert isinstance(up, UncommittedPass)
        assert len(up.bends) > 0

        now_ms = self.clock()
        duration_ms = int(now_ms - up.started_ms)

        # snapshot bobbin (warp_id may be None if no edits yet)
        bobbin = Bobbin(
            screed_id=self._screed_id or self.plaza.next_id(),
            warp_id=self._warp_id or Word(0),
            phrase_idx=self._phrase_idx,
            neem_idx=self._neem_idx,
            petal_idx=self._petal_idx,
            scope=self._scope,
        )

        pas = Pass(
            parent_id=self._last_committed_id,
            author=self.author,
            duration_ms=duration_ms,
            bends=tuple(up.bends),
            bobbin=bobbin,
        )
        pass_id = self.plaza.put_pass(pas)
        self._last_committed_id = pass_id
        self._uncommitted = None

        return pass_id

    # --- bend processing (ported from PocketLoom) ---

    @property
    def _current_neem(self) -> MutableNeem:
        return self._verse[self._phrase_idx][self._neem_idx]

    @property
    def _current_phrase(self) -> MutablePhrase:
        return self._verse[self._phrase_idx]

    def _bloom(self, glyph: Petal) -> None:
        """insert a petal at the shuttle position"""
        match self._scope:
            case ShuttleScope.PETAL:
                neem = self._current_neem
                pos = self._petal_idx + 1
                neem.insert(pos, glyph)
                self._petal_idx = pos

            case ShuttleScope.NEEM:
                neem = self._current_neem
                if neem:
                    neem.insert(0, glyph)
                else:
                    neem.append(glyph)
                self._petal_idx = 0
                self._scope = ShuttleScope.PETAL

            case ShuttleScope.PHRASE:
                phrase = self._current_phrase
                if len(phrase) == 1 and not phrase[0]:
                    phrase[0].append(glyph)
                    self._neem_idx = 0
                else:
                    phrase.insert(0, [glyph])
                    self._neem_idx = 0
                self._petal_idx = 0
                self._scope = ShuttleScope.PETAL

            case ShuttleScope.VERSE:
                self._phrase_idx = 0
                phrase = self._current_phrase
                if len(phrase) == 1 and not phrase[0]:
                    phrase[0].append(glyph)
                    self._neem_idx = 0
                else:
                    phrase.insert(0, [glyph])
                    self._neem_idx = 0
                self._petal_idx = 0
                self._scope = ShuttleScope.PETAL

    def _loop(self, glyph: Petal) -> None:
        """insert a new node (neem or phrase) based on scope"""
        match glyph:
            case LoopKind.NEEM:
                if self._scope in (ShuttleScope.PETAL, ShuttleScope.NEEM):
                    self._current_phrase.insert(self._neem_idx + 1, [])
                    self._neem_idx += 1
                elif self._scope == ShuttleScope.PHRASE:
                    self._current_phrase.insert(0, [])
                    self._neem_idx = 0
                else:
                    self._phrase_idx = 0
                    self._current_phrase.insert(0, [])
                    self._neem_idx = 0
                self._scope = ShuttleScope.NEEM

            case LoopKind.PHRASE:
                if self._scope == ShuttleScope.VERSE:
                    self._verse.insert(0, [[]])
                    self._phrase_idx = 0
                else:
                    self._verse.insert(self._phrase_idx + 1, [[]])
                    self._phrase_idx += 1
                self._neem_idx = 0
                self._scope = ShuttleScope.PHRASE

            case _:
                pass

    def _swerve(self, glyph: Petal) -> None:
        """move or rescope the shuttle (non-time-axis only)"""
        match glyph:
            case SwerveKind.BACK:
                self._swerve_back()
            case SwerveKind.FORWARD:
                self._swerve_forward()
            case SwerveKind.GROW:
                self._swerve_grow()
            case SwerveKind.SHRINK:
                self._swerve_shrink()
            case _:
                pass

    def _swerve_back(self) -> None:
        match self._scope:
            case ShuttleScope.PETAL:
                if self._petal_idx > 0:
                    self._petal_idx -= 1
            case ShuttleScope.NEEM:
                if self._neem_idx > 0:
                    self._neem_idx -= 1
                elif self._phrase_idx > 0:
                    self._phrase_idx -= 1
                    self._neem_idx = len(self._current_phrase) - 1
            case ShuttleScope.PHRASE:
                if self._phrase_idx > 0:
                    self._phrase_idx -= 1
            case ShuttleScope.VERSE:
                pass

    def _swerve_forward(self) -> None:
        match self._scope:
            case ShuttleScope.PETAL:
                neem = self._current_neem
                if self._petal_idx < len(neem) - 1:
                    self._petal_idx += 1
            case ShuttleScope.NEEM:
                phrase = self._current_phrase
                if self._neem_idx < len(phrase) - 1:
                    self._neem_idx += 1
                elif self._phrase_idx < len(self._verse) - 1:
                    self._phrase_idx += 1
                    self._neem_idx = 0
            case ShuttleScope.PHRASE:
                if self._phrase_idx < len(self._verse) - 1:
                    self._phrase_idx += 1
            case ShuttleScope.VERSE:
                pass

    def _swerve_grow(self) -> None:
        match self._scope:
            case ShuttleScope.PETAL:
                self._scope = ShuttleScope.NEEM
            case ShuttleScope.NEEM:
                self._scope = ShuttleScope.PHRASE
            case ShuttleScope.PHRASE:
                self._scope = ShuttleScope.VERSE
            case ShuttleScope.VERSE:
                pass

    def _swerve_shrink(self) -> None:
        match self._scope:
            case ShuttleScope.VERSE:
                self._phrase_idx = len(self._verse) - 1
                self._scope = ShuttleScope.PHRASE
            case ShuttleScope.PHRASE:
                self._neem_idx = len(self._current_phrase) - 1
                self._scope = ShuttleScope.NEEM
            case ShuttleScope.NEEM:
                neem = self._current_neem
                if neem:
                    self._petal_idx = len(neem) - 1
                    self._scope = ShuttleScope.PETAL
            case ShuttleScope.PETAL:
                pass

    def _yank(self, glyph: Petal) -> None:
        match glyph:
            case YankKind.DELETE:
                self._delete_at_shuttle()
            case _:
                pass

    def _delete_at_shuttle(self) -> None:
        match self._scope:
            case ShuttleScope.PETAL:
                self._delete_petal()
            case ShuttleScope.NEEM:
                self._delete_neem()
            case ShuttleScope.PHRASE:
                self._delete_phrase()
            case ShuttleScope.VERSE:
                self._delete_verse()

    def _delete_petal(self) -> None:
        neem = self._current_neem
        if not neem:
            return
        del neem[self._petal_idx]
        if not neem:
            self._petal_idx = 0
            self._scope = ShuttleScope.NEEM
        elif self._petal_idx >= len(neem):
            self._petal_idx = len(neem) - 1

    def _delete_neem(self) -> None:
        phrase = self._current_phrase
        if len(self._verse) == 1 and len(phrase) == 1:
            phrase[0] = []
            return
        del phrase[self._neem_idx]
        if not phrase:
            del self._verse[self._phrase_idx]
            if self._phrase_idx > 0:
                self._phrase_idx -= 1
            self._neem_idx = len(self._current_phrase) - 1
        elif self._neem_idx >= len(phrase):
            self._neem_idx = len(phrase) - 1

    def _delete_phrase(self) -> None:
        if len(self._verse) == 1:
            self._verse[0] = [[]]
            self._neem_idx = 0
            self._scope = ShuttleScope.NEEM
            return
        del self._verse[self._phrase_idx]
        if self._phrase_idx >= len(self._verse):
            self._phrase_idx = len(self._verse) - 1
        self._neem_idx = len(self._current_phrase) - 1

    def _delete_verse(self) -> None:
        self._verse.clear()
        self._verse.append([[]])
        self._phrase_idx = 0
        self._neem_idx = 0
        self._petal_idx = 0
        self._scope = ShuttleScope.NEEM

    # --- rendering ---

    def _render(self) -> Display:
        """render the current state to a Display"""
        frame = self._render_working_frame()

        # collect committed stream frames
        stream_frames: list[Frame] = []
        for tap_screed_id in self._committed_tapestry_ids:
            sf = self._render_committed_tapestry(tap_screed_id)
            if sf is not None:
                stream_frames.append(sf)

        # add the working frame at the bottom
        stream_frames.append(frame)

        panel = Panel(
            x=0,
            y=0,
            width=self.display_width,
            height=self.display_height,
            frames=tuple(stream_frames),
        )

        return Display(
            width=self.display_width,
            height=self.display_height,
            panels=(panel,),
            skein_id=self._last_committed_id,
        )

    def _render_working_frame(self) -> Frame:
        """render the current working copy verse to a Frame"""
        lines: list[str] = []
        phrase_start_lines: list[int] = []

        for phrase in self._verse:
            phrase_start_lines.append(len(lines))
            line = render_phrase(phrase)
            while len(line) > self.display_width:
                lines.append(line[: self.display_width])
                line = line[self.display_width :]
            lines.append(line)

        highlight = self._compute_highlight(phrase_start_lines, lines)

        return Frame(
            screed_id=self._screed_id or Word(0),
            warp_id=self._warp_id or Word(0),
            width=self.display_width,
            lines=tuple(lines),
            highlight=highlight,
        )

    def _render_committed_tapestry(self, tap_screed_id: Word) -> Frame | None:
        """render a committed tapestry's verse as a Frame"""
        # find the tapestry warp by scanning warps for this screed-id
        # (in future: use the document index)
        tap_warp = None
        for warp in self.plaza.warps.values():
            if warp.screed_id == tap_screed_id:
                tap_warp = warp
        if tap_warp is None:
            return None

        # get the verse screed-id from the tapestry's children
        if not tap_warp.children:
            return None
        verse_screed_id = tap_warp.children[0]

        # find the verse warp
        verse_warp = None
        for warp in self.plaza.warps.values():
            if warp.screed_id == verse_screed_id:
                verse_warp = warp
        if verse_warp is None:
            return None

        # decode the verse weft
        glyphs = self.plaza.get_weft(verse_warp.weft_hash)
        if glyphs is None:
            return None

        from tiraz.weft import decode

        verse = decode(glyphs)
        if not isinstance(verse, Verse):
            return None

        # render to lines
        lines: list[str] = []
        for phrase in verse.body:
            rendered = " ".join("".join(neem.petals) for neem in phrase.neems)
            while len(rendered) > self.display_width:
                lines.append(rendered[: self.display_width])
                rendered = rendered[self.display_width :]
            lines.append(rendered)

        return Frame(
            screed_id=verse_screed_id,
            warp_id=Word(verse_warp.weft_hash.as_int),
            width=self.display_width,
            lines=tuple(lines),
            highlight=None,  # no shuttle on committed frames
        )

    # --- highlight computation (ported from PocketLoom) ---

    def _neem_start_col(self) -> int:
        phrase = self._current_phrase
        col = 0
        for n_idx, n in enumerate(phrase):
            if n_idx == self._neem_idx:
                break
            if n:
                col += len(render_neem(n)) + 1
        return col

    def _compute_highlight(
        self,
        phrase_start_lines: list[int],
        rendered_lines: list[str],
    ) -> Highlight:
        match self._scope:
            case ShuttleScope.PETAL:
                segments = self._highlight_petal(phrase_start_lines)
            case ShuttleScope.NEEM:
                segments = self._highlight_neem(phrase_start_lines)
            case ShuttleScope.PHRASE:
                segments = self._highlight_phrase(
                    phrase_start_lines, rendered_lines
                )
            case ShuttleScope.VERSE:
                segments = self._highlight_verse(rendered_lines)
        return Highlight(segments=segments, scope=self._scope)

    def _highlight_petal(
        self, phrase_start_lines: list[int]
    ) -> tuple[tuple[int, int, int], ...]:
        neem = self._current_neem
        col = self._neem_start_col()
        base_line = phrase_start_lines[self._phrase_idx]
        if not neem:
            line = base_line + col // self.display_width
            col_in_line = col % self.display_width
            return ((line, col_in_line, col_in_line),)
        col += self._petal_idx
        line = base_line + col // self.display_width
        col_in_line = col % self.display_width
        return ((line, col_in_line, col_in_line + 1),)

    def _highlight_neem(
        self, phrase_start_lines: list[int]
    ) -> tuple[tuple[int, int, int], ...]:
        neem = self._current_neem
        col = self._neem_start_col()
        neem_len = len(render_neem(neem))
        start = col
        end = col + neem_len
        base_line = phrase_start_lines[self._phrase_idx]
        start_line = base_line + start // self.display_width
        start_col = start % self.display_width
        if end > start:
            end_line = base_line + (end - 1) // self.display_width
            end_col = (end - 1) % self.display_width + 1
        else:
            end_line = start_line
            end_col = start_col
        if start_line == end_line:
            return ((start_line, start_col, end_col),)
        return (
            (start_line, start_col, self.display_width),
            (end_line, 0, end_col),
        )

    def _highlight_phrase(
        self,
        phrase_start_lines: list[int],
        rendered_lines: list[str],
    ) -> tuple[tuple[int, int, int], ...]:
        phrase_line = phrase_start_lines[self._phrase_idx]
        if self._phrase_idx + 1 < len(phrase_start_lines):
            end_line = phrase_start_lines[self._phrase_idx + 1]
        else:
            end_line = len(rendered_lines)
        segments: list[tuple[int, int, int]] = []
        for ln in range(phrase_line, min(end_line, self.display_height)):
            line_len = (
                len(rendered_lines[ln]) if ln < len(rendered_lines) else 0
            )
            segments.append((ln, 0, max(line_len, 0)))
        if not segments:
            return ((phrase_line, 0, 0),)
        return tuple(segments)

    def _highlight_verse(
        self, rendered_lines: list[str]
    ) -> tuple[tuple[int, int, int], ...]:
        segments: list[tuple[int, int, int]] = []
        for ln, line in enumerate(rendered_lines):
            if ln >= self.display_height:
                break
            segments.append((ln, 0, len(line)))
        if not segments:
            return ((0, 0, 0),)
        return tuple(segments)
