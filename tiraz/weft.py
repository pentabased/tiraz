"""
weft AST encoding and parsing for the tape document scheme

a weft is a flat sequence of petal glyphs encoding an abstract syntax
tree — this module provides structured AST node types and functions to
encode them to / decode them from glyph streams

branch nodes (verse, fit, canto, opus, tapestry) use the headed form
with separate head (meta) and body (content) sections

see design/weft-ast.md for the full specification
"""

from collections.abc import Sequence
from dataclasses import dataclass

from tiraz.petal import Petal, count_glyph, count_value

# --- AST node types ---


@dataclass(frozen=True)
class Neem:
    """a sequence of 1-32 petals evoking a single word"""

    petals: tuple[Petal, ...]

    def __post_init__(self) -> None:
        if not 1 <= len(self.petals) <= 32:
            raise ValueError(
                f"neem must have 1-32 petals, got {len(self.petals)}"
            )


@dataclass(frozen=True)
class Phrase:
    """a sequence of neems evoking a thought"""

    neems: tuple[Neem, ...]

    def __post_init__(self) -> None:
        if not 1 <= len(self.neems) <= 32:
            raise ValueError(
                f"phrase must have 1-32 neems, got {len(self.neems)}"
            )


@dataclass(frozen=True)
class Link:
    """a link slot that consumes one warp entry

    the kind glyph records what type of linked screed this is
    """

    kind: Petal


# --- headed branch nodes (head/body split) ---

# head: tuple of meta links (may be empty)
# body: tuple of content children (1-32)


@dataclass(frozen=True)
class Verse:
    """a verse develops a theme from phrases

    head: meta links (banners, notes, etc.)
    body: inline phrases (1-32)
    """

    head: tuple[Link, ...]
    body: tuple[Phrase, ...]

    def __post_init__(self) -> None:
        if len(self.head) > 32:
            raise ValueError(
                f"verse head must have 0-32 meta links, got {len(self.head)}"
            )
        if not 1 <= len(self.body) <= 32:
            raise ValueError(
                f"verse body must have 1-32 phrases, got {len(self.body)}"
            )


@dataclass(frozen=True)
class Fit:
    """a fit traces a narrative arc across verses

    head: meta links
    body: verse links (1-32)
    """

    head: tuple[Link, ...]
    body: tuple[Link, ...]

    def __post_init__(self) -> None:
        if len(self.head) > 32:
            raise ValueError(
                f"fit head must have 0-32 meta links, got {len(self.head)}"
            )
        if not 1 <= len(self.body) <= 32:
            raise ValueError(
                f"fit body must have 1-32 links, got {len(self.body)}"
            )


@dataclass(frozen=True)
class Canto:
    """a canto portrays a slice of the world across fits

    head: meta links
    body: fit links (1-32)
    """

    head: tuple[Link, ...]
    body: tuple[Link, ...]

    def __post_init__(self) -> None:
        if len(self.head) > 32:
            raise ValueError(
                f"canto head must have 0-32 meta links, got {len(self.head)}"
            )
        if not 1 <= len(self.body) <= 32:
            raise ValueError(
                f"canto body must have 1-32 links, got {len(self.body)}"
            )


@dataclass(frozen=True)
class Opus:
    """an opus provides a comprehensive view across cantos

    head: meta links
    body: canto links (1-32)
    """

    head: tuple[Link, ...]
    body: tuple[Link, ...]

    def __post_init__(self) -> None:
        if len(self.head) > 32:
            raise ValueError(
                f"opus head must have 0-32 meta links, got {len(self.head)}"
            )
        if not 1 <= len(self.body) <= 32:
            raise ValueError(
                f"opus body must have 1-32 links, got {len(self.body)}"
            )


@dataclass(frozen=True)
class Tapestry:
    """the document root: metadata head + branch body

    head: meta links (banner, at, dex, etc.)
    body: branch links — typically one (verse/fit/canto/opus)
    """

    head: tuple[Link, ...]
    body: tuple[Link, ...]

    def __post_init__(self) -> None:
        if len(self.head) > 32:
            raise ValueError(
                f"tapestry head must have 0-32 meta links, got {len(self.head)}"
            )
        if not 1 <= len(self.body) <= 32:
            raise ValueError(
                f"tapestry body must have 1-32 links, got {len(self.body)}"
            )


# --- meta screed types ---


@dataclass(frozen=True)
class Banner:
    """title and optional summary — children(2): title phrase, summary phrase

    either child can be None (null node) for intentional absence
    """

    title: Phrase | None
    summary: Phrase | None


@dataclass(frozen=True)
class Note:
    """a footnote or aside — counted sequence of phrases"""

    phrases: tuple[Phrase, ...]

    def __post_init__(self) -> None:
        if not 1 <= len(self.phrases) <= 32:
            raise ValueError(
                f"note must have 1-32 phrases, got {len(self.phrases)}"
            )


@dataclass(frozen=True)
class Check:
    """a hyperlink to another tapestry — children(1): anchor phrase or None"""

    anchor: Phrase | None


@dataclass(frozen=True)
class At:
    """author attribution — counted sequence of handle neems"""

    handles: tuple[Neem, ...]

    def __post_init__(self) -> None:
        if not 1 <= len(self.handles) <= 32:
            raise ValueError(
                f"at must have 1-32 handles, got {len(self.handles)}"
            )


@dataclass(frozen=True)
class Shib:
    """a key-value pair within a dex — children(2): key neem, value neem"""

    key: Neem
    value: Neem


@dataclass(frozen=True)
class Dex:
    """a collection of key-value metadata pairs — counted sequence of shibs"""

    shibs: tuple[Shib, ...]

    def __post_init__(self) -> None:
        if not 1 <= len(self.shibs) <= 32:
            raise ValueError(f"dex must have 1-32 shibs, got {len(self.shibs)}")


# union of all screed root types
type Screed = (
    Verse | Fit | Canto | Opus | Tapestry | Banner | Note | Check | At | Dex
)


# --- kind glyph constants ---

VERSE: Petal = "v"
PHRASE: Petal = "p"
NEEM: Petal = "N"
META: Petal = "m"
FIT: Petal = "f"
CANTO: Petal = "c"
OPUS: Petal = "0"
TAPESTRY: Petal = "t"
BANNER: Petal = "8"
NOTE: Petal = "#"
CHECK: Petal = "Q"
AT: Petal = "a"
DEX: Petal = "6"
SHIB: Petal = "x"
NULL: Petal = "-"


# --- valid body child kinds per context ---

FIT_BODY_KINDS: frozenset[Petal] = frozenset({VERSE})
CANTO_BODY_KINDS: frozenset[Petal] = frozenset({FIT})
OPUS_BODY_KINDS: frozenset[Petal] = frozenset({CANTO})
TAPESTRY_BODY_KINDS: frozenset[Petal] = frozenset({VERSE, FIT, CANTO, OPUS})


# --- encoder ---


def _encode_head(head: tuple[Link, ...]) -> list[Petal]:
    """encode a head section: `-` if empty, or count + meta links"""
    if not head:
        return [NULL]
    glyphs: list[Petal] = [count_glyph(len(head))]
    for link in head:
        glyphs.append(link.kind)
    return glyphs


def encode_neem(neem: Neem) -> list[Petal]:
    """encode a neem as kind + count + petals"""
    return [NEEM, count_glyph(len(neem.petals)), *neem.petals]


def encode_phrase(phrase: Phrase) -> list[Petal]:
    """encode a phrase as kind + count + neems"""
    glyphs: list[Petal] = [PHRASE, count_glyph(len(phrase.neems))]
    for neem in phrase.neems:
        glyphs.extend(encode_neem(neem))
    return glyphs


def encode_verse(verse: Verse) -> list[Petal]:
    """encode a verse as kind + head + body_count + phrases"""
    glyphs: list[Petal] = [VERSE]
    glyphs.extend(_encode_head(verse.head))
    glyphs.append(count_glyph(len(verse.body)))
    for phrase in verse.body:
        glyphs.extend(encode_phrase(phrase))
    return glyphs


def _encode_headed_link_screed(
    kind: Petal,
    head: tuple[Link, ...],
    body: tuple[Link, ...],
) -> list[Petal]:
    """encode a headed link-only screed (fit, canto, opus, tapestry)"""
    glyphs: list[Petal] = [kind]
    glyphs.extend(_encode_head(head))
    glyphs.append(count_glyph(len(body)))
    for link in body:
        glyphs.append(link.kind)
    return glyphs


def encode_fit(fit: Fit) -> list[Petal]:
    return _encode_headed_link_screed(FIT, fit.head, fit.body)


def encode_canto(canto: Canto) -> list[Petal]:
    return _encode_headed_link_screed(CANTO, canto.head, canto.body)


def encode_opus(opus: Opus) -> list[Petal]:
    return _encode_headed_link_screed(OPUS, opus.head, opus.body)


def encode_tapestry(tapestry: Tapestry) -> list[Petal]:
    return _encode_headed_link_screed(TAPESTRY, tapestry.head, tapestry.body)


def encode_banner(banner: Banner) -> list[Petal]:
    """encode a banner as kind + title phrase + summary phrase"""
    glyphs: list[Petal] = [BANNER]
    if banner.title is None:
        glyphs.append(NULL)
    else:
        glyphs.extend(encode_phrase(banner.title))
    if banner.summary is None:
        glyphs.append(NULL)
    else:
        glyphs.extend(encode_phrase(banner.summary))
    return glyphs


def encode_note(note: Note) -> list[Petal]:
    """encode a note as kind + count + phrases"""
    glyphs: list[Petal] = [NOTE, count_glyph(len(note.phrases))]
    for phrase in note.phrases:
        glyphs.extend(encode_phrase(phrase))
    return glyphs


def encode_check(check: Check) -> list[Petal]:
    """encode a check as kind + anchor phrase or null"""
    glyphs: list[Petal] = [CHECK]
    if check.anchor is None:
        glyphs.append(NULL)
    else:
        glyphs.extend(encode_phrase(check.anchor))
    return glyphs


def encode_at(at: At) -> list[Petal]:
    """encode an at as kind + count + handle neems"""
    glyphs: list[Petal] = [AT, count_glyph(len(at.handles))]
    for neem in at.handles:
        glyphs.extend(encode_neem(neem))
    return glyphs


def encode_shib(shib: Shib) -> list[Petal]:
    """encode a shib as kind + key neem + value neem"""
    glyphs: list[Petal] = [SHIB]
    glyphs.extend(encode_neem(shib.key))
    glyphs.extend(encode_neem(shib.value))
    return glyphs


def encode_dex(dex: Dex) -> list[Petal]:
    """encode a dex as kind + count + shibs"""
    glyphs: list[Petal] = [DEX, count_glyph(len(dex.shibs))]
    for shib in dex.shibs:
        glyphs.extend(encode_shib(shib))
    return glyphs


def encode(screed: Screed) -> tuple[Petal, ...]:
    """encode any screed type to a weft glyph sequence"""
    match screed:
        case Verse():
            return tuple(encode_verse(screed))
        case Fit():
            return tuple(encode_fit(screed))
        case Canto():
            return tuple(encode_canto(screed))
        case Opus():
            return tuple(encode_opus(screed))
        case Tapestry():
            return tuple(encode_tapestry(screed))
        case Banner():
            return tuple(encode_banner(screed))
        case Note():
            return tuple(encode_note(screed))
        case Check():
            return tuple(encode_check(screed))
        case At():
            return tuple(encode_at(screed))
        case Dex():
            return tuple(encode_dex(screed))
        case _:
            raise TypeError(f"unknown screed type: {type(screed)}")


# --- parser ---


class WeftParser:
    """parse a weft glyph sequence into an AST node"""

    def __init__(self, glyphs: Sequence[Petal]) -> None:
        self._glyphs = glyphs
        self._pos = 0

    @property
    def remaining(self) -> int:
        return len(self._glyphs) - self._pos

    def _peek(self) -> Petal:
        if self._pos >= len(self._glyphs):
            raise ValueError("unexpected end of weft")
        return self._glyphs[self._pos]

    def _next(self) -> Petal:
        if self._pos >= len(self._glyphs):
            raise ValueError("unexpected end of weft")
        g = self._glyphs[self._pos]
        self._pos += 1
        return g

    def _expect(self, expected: Petal) -> None:
        g = self._next()
        if g != expected:
            raise ValueError(
                f"expected '{expected}' at position {self._pos - 1}, got '{g}'"
            )

    def skip_padding(self) -> None:
        """skip leading null glyphs (collision resolution padding)"""
        while self._pos < len(self._glyphs) and self._glyphs[self._pos] == NULL:
            self._pos += 1

    def _parse_head(self) -> tuple[Link, ...]:
        """parse a head section: `-` (empty) or count + meta links"""
        g = self._next()
        if g == NULL:
            return ()
        count = count_value(g)
        links: list[Link] = []
        for _ in range(count):
            kind = self._next()
            if kind != META:
                raise ValueError(
                    f"expected meta link 'm' in head at position "
                    f"{self._pos - 1}, got '{kind}'"
                )
            links.append(Link(META))
        return tuple(links)

    def _parse_body_links(
        self, valid_kinds: frozenset[Petal], count: int
    ) -> tuple[Link, ...]:
        """parse a counted sequence of body link children"""
        links: list[Link] = []
        for _ in range(count):
            g = self._next()
            if g not in valid_kinds:
                raise ValueError(
                    f"unexpected body link kind '{g}' at position "
                    f"{self._pos - 1}"
                )
            links.append(Link(g))
        return tuple(links)

    def parse_neem(self) -> Neem:
        """parse a neem: kind `N` + count + petals"""
        self._expect(NEEM)
        count = count_value(self._next())
        petals = tuple(self._next() for _ in range(count))
        return Neem(petals)

    def parse_phrase(self) -> Phrase:
        """parse a phrase: kind `p` + count + neems"""
        self._expect(PHRASE)
        count = count_value(self._next())
        neems = tuple(self.parse_neem() for _ in range(count))
        return Phrase(neems)

    def _parse_phrase_or_null(self) -> Phrase | None:
        """parse a phrase or null node in a position expecting a phrase"""
        if self._peek() == NULL:
            self._next()
            return None
        return self.parse_phrase()

    def parse_verse(self) -> Verse:
        """parse a verse: kind + head + body_count + phrases"""
        self._expect(VERSE)
        head = self._parse_head()
        body_count = count_value(self._next())
        body = tuple(self.parse_phrase() for _ in range(body_count))
        return Verse(head, body)

    def parse_fit(self) -> Fit:
        """parse a fit: kind + head + body_count + verse links"""
        self._expect(FIT)
        head = self._parse_head()
        body_count = count_value(self._next())
        body = self._parse_body_links(FIT_BODY_KINDS, body_count)
        return Fit(head, body)

    def parse_canto(self) -> Canto:
        """parse a canto: kind + head + body_count + fit links"""
        self._expect(CANTO)
        head = self._parse_head()
        body_count = count_value(self._next())
        body = self._parse_body_links(CANTO_BODY_KINDS, body_count)
        return Canto(head, body)

    def parse_opus(self) -> Opus:
        """parse an opus: kind + head + body_count + canto links"""
        self._expect(OPUS)
        head = self._parse_head()
        body_count = count_value(self._next())
        body = self._parse_body_links(OPUS_BODY_KINDS, body_count)
        return Opus(head, body)

    def parse_tapestry(self) -> Tapestry:
        """parse a tapestry: kind + head + body_count + branch links"""
        self._expect(TAPESTRY)
        head = self._parse_head()
        body_count = count_value(self._next())
        body = self._parse_body_links(TAPESTRY_BODY_KINDS, body_count)
        return Tapestry(head, body)

    def parse_banner(self) -> Banner:
        """parse a banner: kind `8` + title phrase + summary phrase"""
        self._expect(BANNER)
        title = self._parse_phrase_or_null()
        summary = self._parse_phrase_or_null()
        return Banner(title, summary)

    def parse_note(self) -> Note:
        """parse a note: kind `#` + count + phrases"""
        self._expect(NOTE)
        count = count_value(self._next())
        phrases = tuple(self.parse_phrase() for _ in range(count))
        return Note(phrases)

    def parse_check(self) -> Check:
        """parse a check: kind `Q` + anchor phrase or null"""
        self._expect(CHECK)
        anchor = self._parse_phrase_or_null()
        return Check(anchor)

    def parse_at(self) -> At:
        """parse an at: kind `a` + count + handle neems"""
        self._expect(AT)
        count = count_value(self._next())
        handles = tuple(self.parse_neem() for _ in range(count))
        return At(handles)

    def parse_shib(self) -> Shib:
        """parse a shib: kind `x` + key neem + value neem"""
        self._expect(SHIB)
        key = self.parse_neem()
        value = self.parse_neem()
        return Shib(key, value)

    def parse_dex(self) -> Dex:
        """parse a dex: kind `6` + count + shibs"""
        self._expect(DEX)
        count = count_value(self._next())
        shibs = tuple(self.parse_shib() for _ in range(count))
        return Dex(shibs)

    def parse(self) -> Screed:
        """parse any screed type based on the root kind glyph"""
        self.skip_padding()
        g = self._peek()
        match g:
            case "v":
                return self.parse_verse()
            case "f":
                return self.parse_fit()
            case "c":
                return self.parse_canto()
            case "0":
                return self.parse_opus()
            case "t":
                return self.parse_tapestry()
            case "8":
                return self.parse_banner()
            case "#":
                return self.parse_note()
            case "Q":
                return self.parse_check()
            case "a":
                return self.parse_at()
            case "6":
                return self.parse_dex()
            case _:
                raise ValueError(
                    f"unknown root kind glyph '{g}' at position {self._pos}"
                )


def decode(glyphs: Sequence[Petal]) -> Screed:
    """decode a weft glyph sequence into a screed AST node"""
    parser = WeftParser(glyphs)
    result = parser.parse()
    if parser.remaining > 0:
        raise ValueError(
            f"trailing glyphs after screed: {parser.remaining} remaining"
        )
    return result
