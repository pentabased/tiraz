"""tests for tiraz.plaza — the append-only object store"""

from tiraz.petal import Word
from tiraz.plaza import (
    Bobbin,
    Change,
    IdGen,
    Pass,
    Plaza,
    ShuttleScope,
    Skein,
    SpliceBobbin,
    Warp,
    weft_hash,
    weft_hash_with_padding,
)
from tiraz.weft import Link, Neem, Phrase, Verse, encode

# --- helpers ---


def make_verse() -> Verse:
    """a simple test verse: 'all mad'"""
    return Verse(
        head=(),
        body=(
            Phrase(
                (
                    Neem(("a", "7")),
                    Neem(("m", "a", "6")),
                )
            ),
        ),
    )


def make_bobbin(plaza: Plaza) -> Bobbin:
    """create a bobbin with fresh IDs"""
    return Bobbin(
        screed_id=plaza.next_id(),
        warp_id=plaza.next_id(),
    )


# --- content hashing ---


class TestWeftHash:
    def test_deterministic(self) -> None:
        glyphs = encode(make_verse())
        h1 = weft_hash(glyphs)
        h2 = weft_hash(glyphs)
        assert h1 == h2

    def test_different_content_different_hash(self) -> None:
        v1 = Verse(head=(), body=(Phrase((Neem(("a", "7")),)),))
        v2 = Verse(head=(), body=(Phrase((Neem(("k", "a", "t")),)),))
        assert weft_hash(encode(v1)) != weft_hash(encode(v2))

    def test_hash_is_word(self) -> None:
        glyphs = encode(make_verse())
        h = weft_hash(glyphs)
        assert isinstance(h, Word)
        assert -(2**63) <= h.as_int < 2**63

    def test_collision_padding(self) -> None:
        glyphs = encode(make_verse())
        h1 = weft_hash(glyphs)
        # pretend h1 already exists
        h2, padded = weft_hash_with_padding(glyphs, {h1.as_int})
        assert h2 != h1
        assert padded[0] == "-"  # at least one null prepended
        assert padded[1:] == glyphs  # original content preserved


# --- ID generation ---


class TestIdGen:
    def test_monotonic(self) -> None:
        gen = IdGen()
        ids = [gen.next() for _ in range(100)]
        values = [w.as_int for w in ids]
        assert values == sorted(values)

    def test_unique(self) -> None:
        gen = IdGen()
        ids = [gen.next().as_int for _ in range(100)]
        assert len(set(ids)) == 100

    def test_is_word(self) -> None:
        gen = IdGen()
        w = gen.next()
        assert isinstance(w, Word)


# --- bobbin ---


class TestBobbin:
    def test_default_values(self) -> None:
        b = Bobbin(screed_id=Word(1), warp_id=Word(2))
        assert b.phrase_idx == 0
        assert b.neem_idx == 0
        assert b.petal_idx == 0
        assert b.scope == ShuttleScope.NEEM

    def test_custom_position(self) -> None:
        b = Bobbin(
            screed_id=Word(1),
            warp_id=Word(2),
            phrase_idx=3,
            neem_idx=1,
            petal_idx=5,
            scope=ShuttleScope.PETAL,
        )
        assert b.phrase_idx == 3
        assert b.scope == ShuttleScope.PETAL

    def test_splice_bobbin(self) -> None:
        sb = SpliceBobbin(screed_id=Word(1))
        assert sb.screed_id == Word(1)


# --- plaza data types ---


class TestSkein:
    def test_32_bends_ok(self) -> None:
        bends = tuple(("8", "a") for _ in range(32))
        s = Skein(
            parent_id=None,
            author="alice",
            duration_ms=0,
            bends=bends,
            changes=(),
            bobbin=Bobbin(screed_id=Word(1), warp_id=Word(2)),
        )
        assert len(s.bends) == 32

    def test_33_bends_raises(self) -> None:
        bends = tuple(("8", "a") for _ in range(33))
        try:
            Skein(
                parent_id=None,
                author="alice",
                duration_ms=0,
                bends=bends,
                changes=(),
                bobbin=Bobbin(screed_id=Word(1), warp_id=Word(2)),
            )
            assert False, "should have raised"
        except ValueError:
            pass


class TestPass:
    def test_32_bends_ok(self) -> None:
        bends = tuple(("c", "a") for _ in range(32))
        p = Pass(
            parent_id=None,
            author="alice",
            duration_ms=0,
            bends=bends,
            bobbin=Bobbin(screed_id=Word(1), warp_id=Word(2)),
        )
        assert len(p.bends) == 32

    def test_33_bends_raises(self) -> None:
        bends = tuple(("c", "a") for _ in range(33))
        try:
            Pass(
                parent_id=None,
                author="alice",
                duration_ms=0,
                bends=bends,
                bobbin=Bobbin(screed_id=Word(1), warp_id=Word(2)),
            )
            assert False, "should have raised"
        except ValueError:
            pass


# --- plaza store ---


class TestPlazaWefts:
    def test_put_and_get(self) -> None:
        plaza = Plaza()
        glyphs = encode(make_verse())
        h = plaza.put_weft(glyphs)
        assert plaza.get_weft(h) == glyphs

    def test_content_addressing(self) -> None:
        """same content → same hash"""
        plaza = Plaza()
        glyphs = encode(make_verse())
        h1 = plaza.put_weft(glyphs)
        # putting the same content again would collide, but the hash
        # should be the same as the first time
        h2 = weft_hash(glyphs)
        assert h1 == h2

    def test_get_missing_returns_none(self) -> None:
        plaza = Plaza()
        assert plaza.get_weft(Word(999)) is None

    def test_collision_resolution(self) -> None:
        """two different wefts that happen to collide get different hashes"""
        plaza = Plaza()
        glyphs = encode(make_verse())
        h1 = plaza.put_weft(glyphs)
        # force a "collision" by putting the same glyphs again
        # (this exercises the padding path)
        h2 = plaza.put_weft(glyphs)
        assert h1 != h2
        # both are retrievable
        assert plaza.get_weft(h1) is not None
        assert plaza.get_weft(h2) is not None


class TestPlazaWarps:
    def test_put_and_get(self) -> None:
        plaza = Plaza()
        warp = Warp(
            screed_id=Word(1),
            weft_hash=Word(42),
            children=(Word(10), Word(11)),
        )
        warp_id = plaza.put_warp(warp)
        assert plaza.get_warp(warp_id) == warp

    def test_get_missing_returns_none(self) -> None:
        plaza = Plaza()
        assert plaza.get_warp(Word(999)) is None


class TestPlazaSkeins:
    def test_put_and_get(self) -> None:
        plaza = Plaza()
        skein = Skein(
            parent_id=None,
            author="alice",
            duration_ms=0,
            bends=(("8", "a"), ("8", "7")),
            changes=(),
            bobbin=Bobbin(screed_id=Word(1), warp_id=Word(2)),
        )
        skein_id = plaza.put_skein(skein)
        assert plaza.get_skein(skein_id) == skein

    def test_skein_with_changes(self) -> None:
        plaza = Plaza()
        change = Change(
            warp_id=Word(10),
            weft_hash=Word(42),
            screed_id=Word(1),
        )
        skein = Skein(
            parent_id=None,
            author="alice",
            duration_ms=0,
            bends=(("8", "a"),),
            changes=(change,),
            bobbin=Bobbin(screed_id=Word(1), warp_id=Word(2)),
        )
        skein_id = plaza.put_skein(skein)
        retrieved = plaza.get_skein(skein_id)
        assert retrieved is not None
        assert len(retrieved.changes) == 1
        assert retrieved.changes[0].weft_hash == Word(42)


class TestPlazaPasses:
    def test_put_and_get(self) -> None:
        plaza = Plaza()
        pas = Pass(
            parent_id=None,
            author="alice",
            duration_ms=0,
            bends=(("c", "a"), ("c", "6")),
            bobbin=Bobbin(screed_id=Word(1), warp_id=Word(2)),
        )
        pass_id = plaza.put_pass(pas)
        assert plaza.get_pass(pass_id) == pas


class TestPlazaRoots:
    def test_put_and_list(self) -> None:
        plaza = Plaza()
        screed1 = Word(100)
        screed2 = Word(200)
        plaza.put_root(screed1)
        plaza.put_root(screed2)
        roots = plaza.list_roots()
        assert len(roots) == 2
        assert roots[0][1] == screed1
        assert roots[1][1] == screed2

    def test_roots_time_ordered(self) -> None:
        plaza = Plaza()
        ids = []
        for i in range(5):
            ids.append(plaza.put_root(Word(i)))
        roots = plaza.list_roots()
        root_ids = [r[0].as_int for r in roots]
        assert root_ids == sorted(root_ids)


# --- end-to-end: encode a verse, store it, retrieve it ---


class TestEndToEnd:
    def test_verse_round_trip_through_plaza(self) -> None:
        """encode a verse → store weft → create warp → retrieve and decode"""
        from tiraz.weft import decode

        plaza = Plaza()
        verse = make_verse()

        # encode and store the weft
        glyphs = encode(verse)
        h = plaza.put_weft(glyphs)

        # create a screed-id and warp
        screed_id = plaza.next_id()
        warp = Warp(screed_id=screed_id, weft_hash=h, children=())
        warp_id = plaza.put_warp(warp)

        # retrieve
        retrieved_warp = plaza.get_warp(warp_id)
        assert retrieved_warp is not None
        retrieved_glyphs = plaza.get_weft(retrieved_warp.weft_hash)
        assert retrieved_glyphs is not None
        retrieved_verse = decode(retrieved_glyphs)
        assert retrieved_verse == verse

    def test_tapestry_with_verse_through_plaza(self) -> None:
        """store a tapestry linking to a verse screed"""
        from tiraz.weft import Tapestry, decode

        plaza = Plaza()

        # create and store the verse
        verse = make_verse()
        verse_glyphs = encode(verse)
        verse_hash = plaza.put_weft(verse_glyphs)
        verse_screed_id = plaza.next_id()
        verse_warp = Warp(
            screed_id=verse_screed_id,
            weft_hash=verse_hash,
            children=(),
        )
        plaza.put_warp(verse_warp)

        # create and store the tapestry
        tapestry = Tapestry(head=(), body=(Link("v"),))
        tap_glyphs = encode(tapestry)
        tap_hash = plaza.put_weft(tap_glyphs)
        tap_screed_id = plaza.next_id()
        tap_warp = Warp(
            screed_id=tap_screed_id,
            weft_hash=tap_hash,
            children=(verse_screed_id,),  # link to the verse
        )
        tap_warp_id = plaza.put_warp(tap_warp)

        # register as a root
        plaza.put_root(tap_screed_id)

        # verify: walk from root → tapestry → verse
        roots = plaza.list_roots()
        assert len(roots) == 1
        root_screed_id = roots[0][1]
        assert root_screed_id == tap_screed_id

        # retrieve tapestry
        tap_w = plaza.get_warp(tap_warp_id)
        assert tap_w is not None
        tap_glyphs_retrieved = plaza.get_weft(tap_w.weft_hash)
        assert tap_glyphs_retrieved is not None
        tap_ast = decode(tap_glyphs_retrieved)
        assert isinstance(tap_ast, Tapestry)
        assert len(tap_ast.body) == 1

        # follow the link to the verse
        linked_screed_id = tap_w.children[0]
        assert linked_screed_id == verse_screed_id
