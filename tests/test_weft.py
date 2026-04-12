"""tests for tiraz.weft — weft AST encoding and parsing"""

from tiraz.petal import Petal
from tiraz.weft import (
    At,
    Banner,
    Canto,
    Check,
    Dex,
    Fit,
    Link,
    Neem,
    Note,
    Opus,
    Phrase,
    Shib,
    Tapestry,
    Verse,
    decode,
    encode,
)

# --- helpers ---


def n(*petals: Petal) -> Neem:
    """shorthand neem constructor"""
    return Neem(petals)


def p(*neems: Neem) -> Phrase:
    """shorthand phrase constructor"""
    return Phrase(neems)


# --- spec examples (updated for head/body encoding) ---


class TestSpecExamples:
    """verify encoding matches examples from weft-ast.md"""

    def test_cheshire_cat_verse(self) -> None:
        """'we're all mad here / said the cat' — no meta"""
        verse = Verse(
            head=(),
            body=(
                p(
                    n("w", "5", "4"),
                    n("a", "7"),
                    n("m", "a", "6"),
                    n("h", "5", "4"),
                ),
                p(
                    n("c", "e", "6"),
                    n("3", "µ"),
                    n("k", "a", "t"),
                ),
            ),
        )
        # v + - (empty head) + 2 (body count) + phrases
        expected = "v-2p4N3w54N2a7N3ma6N3h54p3N3ce6N23µN3kat"
        assert "".join(encode(verse)) == expected

    def test_verse_with_banner(self) -> None:
        """verse with one meta link and one phrase"""
        verse = Verse(
            head=(Link("m"),),
            body=(p(n("h", "5", "7"), n("w", "4", "r", "7", "6")),),
        )
        # v + * (head count 1) + m + * (body count 1) + phrase
        expected = "v*m*p2N3h57N?w4r76"
        assert "".join(encode(verse)) == expected

    def test_fit_with_banner(self) -> None:
        """fit with a banner and 3 verses"""
        fit = Fit(
            head=(Link("m"),),
            body=(Link("v"), Link("v"), Link("v")),
        )
        # f + * (head 1) + m + 3 (body 3) + vvv
        assert "".join(encode(fit)) == "f*m3vvv"

    def test_canto(self) -> None:
        """canto with a banner and 2 fits"""
        canto = Canto(
            head=(Link("m"),),
            body=(Link("f"), Link("f")),
        )
        assert "".join(encode(canto)) == "c*m2ff"

    def test_opus(self) -> None:
        """opus with a banner and 3 cantos"""
        opus = Opus(
            head=(Link("m"),),
            body=(Link("c"), Link("c"), Link("c")),
        )
        assert "".join(encode(opus)) == "0*m3ccc"

    def test_tapestry(self) -> None:
        """tapestry with banner, author, settings, and a fit"""
        tap = Tapestry(
            head=(Link("m"), Link("m"), Link("m")),
            body=(Link("f"),),
        )
        # t + 3 (head 3) + mmm + * (body 1) + f
        assert "".join(encode(tap)) == "t3mmm*f"

    def test_tapestry_no_meta(self) -> None:
        """tapestry with no meta, just a verse"""
        tap = Tapestry(head=(), body=(Link("v"),))
        assert "".join(encode(tap)) == "t-*v"

    def test_banner_title_only(self) -> None:
        """'down the rabbit hole' with no summary"""
        banner = Banner(
            title=p(
                n("6", "µ", "0", "N"),
                n("3", "µ"),
                n("r", "a", "8", "5", "t"),
                n("h", "0", "7"),
            ),
            summary=None,
        )
        expected = "8p4N46µ0NN23µN?ra85tN3h07-"
        assert "".join(encode(banner)) == expected

    def test_banner_summary_only(self) -> None:
        """summary only (title absent): 'mad tea party'"""
        banner = Banner(
            title=None,
            summary=p(
                n("m", "a", "6"),
                n("t", "5", "y"),
                n("p", "a", "r", "t", "5", "y"),
            ),
        )
        encoded = "".join(encode(banner))
        assert encoded.startswith("8-p3")

    def test_note(self) -> None:
        """'curiouser and curiouser'"""
        note = Note(
            (
                p(
                    n("k", "y", "4", "5", "µ", "c", "4"),
                    n("a", "N", "6"),
                    n("k", "y", "4", "5", "µ", "c", "4"),
                ),
            )
        )
        expected = "#*p3N8ky45µc4N3aN6N8ky45µc4"
        assert "".join(encode(note)) == expected

    def test_check_with_anchor(self) -> None:
        """check with anchor 'rabbit hole'"""
        check = Check(anchor=p(n("r", "a", "8", "5", "t"), n("h", "0", "7")))
        expected = "Qp2N?ra85tN3h07"
        assert "".join(encode(check)) == expected

    def test_check_no_anchor(self) -> None:
        check = Check(anchor=None)
        assert "".join(encode(check)) == "Q-"

    def test_at(self) -> None:
        """author 'alice'"""
        at = At((n("a", "7", "5", "c"),))
        expected = "a*N4a75c"
        assert "".join(encode(at)) == expected

    def test_dex(self) -> None:
        """dex setting phonetic encoding to say-glish"""
        dex = Dex(
            (
                Shib(
                    key=n("N"),
                    value=n("c", "e", "y", "G", "7", "5", "x"),
                ),
            )
        )
        expected = "6*xN*NN8ceyG75x"
        assert "".join(encode(dex)) == expected


# --- round-trip tests ---


class TestRoundTrip:
    """encode → decode should produce identical AST nodes"""

    def test_verse_no_meta(self) -> None:
        verse = Verse(
            head=(),
            body=(p(n("w", "5", "4"), n("a", "7")), p(n("k", "a", "t"))),
        )
        assert decode(encode(verse)) == verse

    def test_verse_with_meta(self) -> None:
        verse = Verse(
            head=(Link("m"), Link("m")),
            body=(p(n("h", "5")),),
        )
        assert decode(encode(verse)) == verse

    def test_fit_no_meta(self) -> None:
        fit = Fit(head=(), body=(Link("v"), Link("v")))
        assert decode(encode(fit)) == fit

    def test_fit_with_meta(self) -> None:
        fit = Fit(
            head=(Link("m"),),
            body=(Link("v"), Link("v"), Link("v")),
        )
        assert decode(encode(fit)) == fit

    def test_canto_round_trip(self) -> None:
        canto = Canto(
            head=(Link("m"),),
            body=(Link("f"), Link("f")),
        )
        assert decode(encode(canto)) == canto

    def test_opus_round_trip(self) -> None:
        opus = Opus(head=(), body=(Link("c"), Link("c")))
        assert decode(encode(opus)) == opus

    def test_tapestry_round_trip(self) -> None:
        tap = Tapestry(
            head=(Link("m"), Link("m")),
            body=(Link("v"),),
        )
        assert decode(encode(tap)) == tap

    def test_tapestry_no_meta(self) -> None:
        tap = Tapestry(head=(), body=(Link("f"),))
        assert decode(encode(tap)) == tap

    def test_banner_round_trip(self) -> None:
        banner = Banner(title=p(n("h", "5")), summary=p(n("8", "y")))
        assert decode(encode(banner)) == banner

    def test_banner_both_null(self) -> None:
        banner = Banner(title=None, summary=None)
        assert decode(encode(banner)) == banner

    def test_note_round_trip(self) -> None:
        note = Note((p(n("a", "7")), p(n("8", "y"))))
        assert decode(encode(note)) == note

    def test_check_round_trip(self) -> None:
        check = Check(anchor=p(n("h", "5")))
        assert decode(encode(check)) == check

    def test_check_null_round_trip(self) -> None:
        check = Check(anchor=None)
        assert decode(encode(check)) == check

    def test_at_round_trip(self) -> None:
        at = At((n("a", "7", "5", "c"), n("8", "0", "8")))
        assert decode(encode(at)) == at

    def test_dex_round_trip(self) -> None:
        dex = Dex(
            (
                Shib(key=n("k", "5"), value=n("v", "a", "7")),
                Shib(key=n("N"), value=n("y")),
            )
        )
        assert decode(encode(dex)) == dex


# --- head/body specific tests ---


class TestHeadBody:
    """test the head/body separation in branch nodes"""

    def test_empty_head_encodes_as_null(self) -> None:
        """empty head produces a single `-` glyph"""
        verse = Verse(head=(), body=(p(n("a", "7")),))
        encoded = encode(verse)
        # v + - + * + ...
        assert encoded[0] == "v"
        assert encoded[1] == "-"  # empty head
        assert encoded[2] == "*"  # body count 1

    def test_head_with_multiple_meta(self) -> None:
        """head with 3 meta links"""
        tap = Tapestry(
            head=(Link("m"), Link("m"), Link("m")),
            body=(Link("f"),),
        )
        encoded = encode(tap)
        assert encoded[0] == "t"
        assert encoded[1] == "3"  # head count 3
        assert encoded[2:5] == ("m", "m", "m")
        assert encoded[5] == "*"  # body count 1
        assert encoded[6] == "f"

    def test_warp_ordering_head_before_body(self) -> None:
        """head links consume warp entries before body links"""
        # a fit with 2 meta links and 3 verse links
        # warp should have: [meta1, meta2, verse1, verse2, verse3]
        fit = Fit(
            head=(Link("m"), Link("m")),
            body=(Link("v"), Link("v"), Link("v")),
        )
        encoded = encode(fit)
        # f + 2 + mm + 3 + vvv
        assert "".join(encoded) == "f2mm3vvv"


# --- padding tests ---


class TestPadding:
    """leading null glyphs are skipped as collision resolution padding"""

    def test_single_pad(self) -> None:
        verse = Verse(head=(), body=(p(n("a", "7")),))
        encoded = encode(verse)
        padded = ("-",) + encoded
        assert decode(padded) == verse

    def test_multiple_pads(self) -> None:
        verse = Verse(head=(), body=(p(n("a", "7")),))
        encoded = encode(verse)
        padded = ("-", "-", "-", "-", "-") + encoded
        assert decode(padded) == verse

    def test_no_padding(self) -> None:
        verse = Verse(head=(), body=(p(n("a", "7")),))
        assert decode(encode(verse)) == verse


# --- error tests ---


class TestErrors:
    def test_empty_weft(self) -> None:
        try:
            decode(())
            assert False, "should have raised"
        except ValueError:
            pass

    def test_trailing_glyphs(self) -> None:
        verse = Verse(head=(), body=(p(n("a", "7")),))
        encoded = encode(verse) + ("x",)
        try:
            decode(encoded)
            assert False, "should have raised"
        except ValueError as e:
            assert "trailing" in str(e)

    def test_unknown_root_kind(self) -> None:
        try:
            decode(("w",))
            assert False, "should have raised"
        except ValueError:
            pass

    def test_neem_too_few_petals(self) -> None:
        try:
            Neem(())
            assert False, "should have raised"
        except ValueError:
            pass

    def test_neem_too_many_petals(self) -> None:
        try:
            Neem(tuple("-" for _ in range(33)))
            assert False, "should have raised"
        except ValueError:
            pass

    def test_verse_empty_body(self) -> None:
        try:
            Verse(head=(), body=())
            assert False, "should have raised"
        except ValueError:
            pass
