"""tests for tiraz.loom — the document synthesizer"""

import asyncio

from tiraz.bend import Bend, BendKind, LoopKind, SwerveKind, YankKind
from tiraz.loom import Loom, MutableVerse, freeze_verse
from tiraz.petal import Petal, Word
from tiraz.plaza import Bobbin, Plaza, ShuttleScope
from tiraz.weft import Verse, decode

# --- helpers ---


def run(coro):
    """run an async coroutine synchronously for testing"""
    return asyncio.run(coro)


def bloom(glyph: Petal) -> Bend:
    return Bend(BendKind.BLOOM.value, glyph)


def loop_neem() -> Bend:
    return Bend(BendKind.LOOP.value, LoopKind.NEEM.value)


def loop_phrase() -> Bend:
    return Bend(BendKind.LOOP.value, LoopKind.PHRASE.value)


def swerve(kind: SwerveKind) -> Bend:
    return Bend(BendKind.SWERVE.value, kind.value)


def yank_delete() -> Bend:
    return Bend(BendKind.YANK.value, YankKind.DELETE.value)


def make_loom() -> Loom:
    return Loom(
        plaza=Plaza(), author="alice", display_width=40, display_height=10
    )


# --- freeze ---


class TestFreeze:
    def test_freeze_simple(self) -> None:
        verse: MutableVerse = [
            [["m", "a", "6"], ["h", "5", "4"]],
            [["k", "a", "t"]],
        ]
        frozen = freeze_verse(verse)
        assert isinstance(frozen, Verse)
        assert len(frozen.body) == 2
        assert frozen.body[0].neems[0].petals == ("m", "a", "6")

    def test_freeze_empty_verse(self) -> None:
        """empty verse gets a placeholder neem"""
        verse: MutableVerse = [[[]]]
        frozen = freeze_verse(verse)
        assert len(frozen.body) == 1
        assert frozen.body[0].neems[0].petals == ("-",)

    def test_freeze_skips_empty_neems(self) -> None:
        verse: MutableVerse = [[["a", "7"], [], ["m", "a", "6"]]]
        frozen = freeze_verse(verse)
        assert len(frozen.body[0].neems) == 2


# --- bloom ---


class TestBloom:
    def test_type_word(self) -> None:
        """type 'kat' (K-AE-T)"""
        loom = make_loom()
        run(loom.push(bloom("k")))
        run(loom.push(bloom("a")))
        display = run(loom.push(bloom("t")))
        # working frame is the last frame in the stream panel
        frame = display.panels[0].frames[-1]
        assert "kat" in frame.lines[0]

    def test_type_two_neems(self) -> None:
        """type 'a7 ma6' (all mad)"""
        loom = make_loom()
        run(loom.push(bloom("a")))
        run(loom.push(bloom("7")))
        run(loom.push(loop_neem()))
        run(loom.push(bloom("m")))
        run(loom.push(bloom("a")))
        display = run(loom.push(bloom("6")))
        frame = display.panels[0].frames[-1]
        assert "a7 ma6" in frame.lines[0]


# --- loop ---


class TestLoop:
    def test_new_phrase(self) -> None:
        loom = make_loom()
        run(loom.push(bloom("a")))
        run(loom.push(bloom("7")))
        run(loom.push(loop_phrase()))
        run(loom.push(bloom("m")))
        run(loom.push(bloom("a")))
        display = run(loom.push(bloom("6")))
        frame = display.panels[0].frames[-1]
        assert len([ln for ln in frame.lines if ln]) == 2


# --- swerve ---


class TestSwerve:
    def test_grow_shrink(self) -> None:
        loom = make_loom()
        run(loom.push(bloom("a")))
        # at petal scope after bloom
        assert loom._scope == ShuttleScope.PETAL
        run(loom.push(swerve(SwerveKind.GROW)))
        assert loom._scope == ShuttleScope.NEEM
        run(loom.push(swerve(SwerveKind.GROW)))
        assert loom._scope == ShuttleScope.PHRASE
        run(loom.push(swerve(SwerveKind.SHRINK)))
        assert loom._scope == ShuttleScope.NEEM


# --- yank ---


class TestYank:
    def test_delete_petal(self) -> None:
        loom = make_loom()
        run(loom.push(bloom("k")))
        run(loom.push(bloom("a")))
        run(loom.push(bloom("t")))
        # delete 't'
        run(loom.push(yank_delete()))
        display = run(loom.push(bloom("t")))  # retype
        frame = display.panels[0].frames[-1]
        assert "kat" in frame.lines[0]


# --- skein/pass commit pipeline ---


class TestCommitPipeline:
    def test_document_bends_create_skein(self) -> None:
        loom = make_loom()
        run(loom.push(bloom("a")))
        # should have an uncommitted skein
        assert loom._uncommitted is not None
        assert len(loom._uncommitted.bends) == 1

    def test_swerve_creates_pass(self) -> None:
        loom = make_loom()
        run(loom.push(bloom("a")))
        run(loom.push(bloom("7")))
        # now swerve — should flush skein and start pass
        run(loom.push(swerve(SwerveKind.GROW)))
        assert len(loom.plaza.skeins) == 1  # skein was committed
        assert loom._uncommitted is not None
        assert len(loom._uncommitted.bends) == 1  # pass has one bend

    def test_type_transition_flushes(self) -> None:
        """switching from edit to navigate flushes skein, then back flushes pass"""
        loom = make_loom()
        run(loom.push(bloom("a")))
        run(loom.push(bloom("7")))
        # edit → navigate: flushes skein
        run(loom.push(swerve(SwerveKind.GROW)))
        assert len(loom.plaza.skeins) == 1
        assert len(loom.plaza.passes) == 0
        # navigate → edit: flushes pass
        run(loom.push(bloom("m")))
        assert len(loom.plaza.skeins) == 1
        assert len(loom.plaza.passes) == 1

    def test_bend_cap_forces_commit(self) -> None:
        """32 blooms should trigger a skein commit"""
        loom = make_loom()
        for i in range(33):
            run(loom.push(bloom("a")))
        # first 32 bends committed as one skein, 33rd in new skein
        assert len(loom.plaza.skeins) == 1
        assert loom._uncommitted is not None
        assert len(loom._uncommitted.bends) == 1

    def test_skein_has_bobbin(self) -> None:
        loom = make_loom()
        run(loom.push(bloom("a")))
        run(loom.push(bloom("7")))
        # flush by switching to swerve
        run(loom.push(swerve(SwerveKind.GROW)))
        skein = list(loom.plaza.skeins.values())[0]
        assert isinstance(skein.bobbin, Bobbin)
        assert skein.bobbin.scope == ShuttleScope.PETAL
        assert skein.bobbin.phrase_idx == 0

    def test_skein_has_changes(self) -> None:
        loom = make_loom()
        run(loom.push(bloom("k")))
        run(loom.push(bloom("a")))
        run(loom.push(bloom("t")))
        # flush
        run(loom.push(swerve(SwerveKind.GROW)))
        skein = list(loom.plaza.skeins.values())[0]
        assert len(skein.changes) == 1
        # the weft should be retrievable
        weft_glyphs = loom.plaza.get_weft(skein.changes[0].weft_hash)
        assert weft_glyphs is not None
        verse = decode(weft_glyphs)
        assert isinstance(verse, Verse)

    def test_parent_chain(self) -> None:
        """committed nodes should form a parent chain"""
        loom = make_loom()
        run(loom.push(bloom("a")))
        run(loom.push(swerve(SwerveKind.GROW)))  # flush skein 1
        run(loom.push(swerve(SwerveKind.SHRINK)))
        run(loom.push(bloom("7")))  # flush pass 1, start skein 2
        run(loom.push(swerve(SwerveKind.GROW)))  # flush skein 2

        assert len(loom.plaza.skeins) == 2
        assert len(loom.plaza.passes) == 1

        # check parent chain
        all_nodes = {}
        for k, v in loom.plaza.skeins.items():
            all_nodes[k] = v
        for k, v in loom.plaza.passes.items():
            all_nodes[k] = v

        # find the root (parent_id is None)
        roots = [v for v in all_nodes.values() if v.parent_id is None]
        assert len(roots) == 1


# --- submit verse (chat stream) ---


class TestSubmitVerse:
    def test_submit_creates_tapestry(self) -> None:
        loom = make_loom()
        run(loom.push(bloom("k")))
        run(loom.push(bloom("a")))
        run(loom.push(bloom("t")))
        tap_id = run(loom.submit_verse())
        assert isinstance(tap_id, Word)
        # tapestry registered as root
        roots = loom.plaza.list_roots()
        assert len(roots) == 1
        assert roots[0][1] == tap_id

    def test_submit_resets_working_copy(self) -> None:
        loom = make_loom()
        run(loom.push(bloom("k")))
        run(loom.push(bloom("a")))
        run(loom.push(bloom("t")))
        run(loom.submit_verse())
        # working copy should be empty
        assert loom._verse == [[[]]]
        assert loom._scope == ShuttleScope.NEEM

    def test_submit_verse_round_trip(self) -> None:
        """submitted verse should be decodable from the plaza"""
        loom = make_loom()
        run(loom.push(bloom("k")))
        run(loom.push(bloom("a")))
        run(loom.push(bloom("t")))
        run(loom.push(loop_neem()))
        run(loom.push(bloom("h")))
        run(loom.push(bloom("5")))
        run(loom.push(bloom("4")))
        tap_id = run(loom.submit_verse())

        # find the verse through the tapestry
        tap_warp = None
        for warp in loom.plaza.warps.values():
            if warp.screed_id == tap_id:
                tap_warp = warp
                break
        assert tap_warp is not None
        assert len(tap_warp.children) == 1

        verse_screed_id = tap_warp.children[0]
        verse_warp = None
        for warp in loom.plaza.warps.values():
            if warp.screed_id == verse_screed_id:
                verse_warp = warp
                break
        assert verse_warp is not None

        glyphs = loom.plaza.get_weft(verse_warp.weft_hash)
        assert glyphs is not None
        verse = decode(glyphs)
        assert isinstance(verse, Verse)
        assert len(verse.body) == 1
        assert len(verse.body[0].neems) == 2
        assert verse.body[0].neems[0].petals == ("k", "a", "t")
        assert verse.body[0].neems[1].petals == ("h", "5", "4")

    def test_stream_display(self) -> None:
        """submitted verses should appear in the stream panel"""
        loom = make_loom()

        # type and submit first verse
        run(loom.push(bloom("k")))
        run(loom.push(bloom("a")))
        run(loom.push(bloom("t")))
        run(loom.submit_verse())

        # type second verse
        run(loom.push(bloom("h")))
        run(loom.push(bloom("5")))
        display = run(loom.push(bloom("4")))

        # stream panel should have 2 frames: committed + working
        panel = display.panels[0]
        assert len(panel.frames) == 2
        # first frame is the committed verse (no highlight)
        assert panel.frames[0].highlight is None
        assert "kat" in panel.frames[0].lines[0]
        # second frame is the working verse (has highlight)
        assert panel.frames[1].highlight is not None
        assert "h54" in panel.frames[1].lines[0]
