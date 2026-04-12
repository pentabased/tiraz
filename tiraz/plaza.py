"""
plaza — the append-only immutable object store

stores four kinds of objects:
- wefts: content-addressed AST glyph sequences
- warps: immutable screed snapshots
- skeins: document history atoms
- passes: shuttle history atoms

also provides:
- content hashing for wefts (64-bit Word via blake2b)
- monotonic ID generation (stamp + counter)
- Bobbin type for shuttle state snapshots

see design/store.md for the full data model
"""

import hashlib
import time
from dataclasses import dataclass, field
from enum import StrEnum

from tiraz.petal import Petal, Word

# --- content hashing ---


def weft_hash(glyphs: tuple[Petal, ...]) -> Word:
    """compute the 64-bit content-address hash of a weft glyph sequence

    uses blake2b with an 8-byte digest, interpreted as a signed 64-bit
    integer
    """
    data = "".join(glyphs).encode("utf-8")
    digest = hashlib.blake2b(data, digest_size=8).digest()
    value = int.from_bytes(digest, "big", signed=True)
    return Word(value)


def weft_hash_with_padding(
    glyphs: tuple[Petal, ...],
    existing_hashes: set[int],
) -> tuple[Word, tuple[Petal, ...]]:
    """hash a weft, prepending null padding to resolve collisions

    returns (hash, possibly-padded glyphs) — if no collision, the
    glyphs are returned unchanged
    """
    padded = glyphs
    h = weft_hash(padded)
    while h.as_int in existing_hashes:
        padded = ("-", *padded)
        h = weft_hash(padded)
    return h, padded


# --- bobbin ---


class ShuttleScope(StrEnum):
    """scope levels for the shuttle cursor"""

    PETAL = "petal"
    NEEM = "neem"
    PHRASE = "phrase"
    VERSE = "verse"


@dataclass(frozen=True)
class Bobbin:
    """the shuttle's state snapshotted into a skein or pass at commit time

    named for the small spool that sits inside a weaving shuttle —
    it holds the shuttle's internal state, not the thread (document)
    or fabric (display)
    """

    screed_id: Word
    warp_id: Word
    phrase_idx: int = 0
    neem_idx: int = 0
    petal_idx: int = 0
    scope: ShuttleScope = ShuttleScope.NEEM


@dataclass(frozen=True)
class SpliceBobbin:
    """minimal bobbin for stateless splice wheels — just the current screed"""

    screed_id: Word


# --- plaza objects ---


@dataclass(frozen=True)
class Warp:
    """an immutable snapshot of a screed at a moment in time

    the warp is keyed by warp_id in the plaza store
    """

    screed_id: Word
    weft_hash: Word
    children: tuple[Word, ...]  # child screed-ids filling link slots


@dataclass(frozen=True)
class Skein:
    """a document history atom — records document-mutating bends and
    the warps/wefts they produced

    capped at 32 bends
    """

    parent_id: Word | None  # None for the root skein
    author: str
    duration_ms: int  # milliseconds between first bend and commit
    bends: tuple[tuple[Petal, Petal], ...]  # (kind, glyph) pairs
    changes: tuple["Change", ...]
    bobbin: Bobbin | SpliceBobbin

    def __post_init__(self) -> None:
        if len(self.bends) > 32:
            raise ValueError(
                f"skein must have at most 32 bends, got {len(self.bends)}"
            )


@dataclass(frozen=True)
class Change:
    """a single warp/weft created by a skein"""

    warp_id: Word
    weft_hash: Word
    screed_id: Word


@dataclass(frozen=True)
class Pass:
    """a shuttle history atom — records shuttle bends (swerves) that
    change the bobbin without mutating document content

    capped at 32 bends
    """

    parent_id: Word | None  # None for the root pass
    author: str
    duration_ms: int  # milliseconds between first bend and commit
    bends: tuple[tuple[Petal, Petal], ...]  # (kind, glyph) pairs
    bobbin: Bobbin

    def __post_init__(self) -> None:
        if len(self.bends) > 32:
            raise ValueError(
                f"pass must have at most 32 bends, got {len(self.bends)}"
            )


# --- ID generation ---


class IdGen:
    """monotonic Word ID generator: stamp (40 bits) + counter (25 bits)

    for single-user local development the full 25-bit suffix is a
    counter (no loom-id splitting needed)

    IDs are globally ordered by creation time
    """

    def __init__(self) -> None:
        self._last_stamp: int = 0
        self._counter: int = 0

    def next(self) -> Word:
        """generate the next monotonic Word ID"""
        now = int(time.time())

        if now != self._last_stamp:
            self._last_stamp = now
            self._counter = 0
        else:
            self._counter += 1
            if self._counter >= (1 << 25):
                raise OverflowError(
                    "ID counter overflow — more than 33 million IDs "
                    "in one second"
                )

        # pack: stamp in high 40 bits, counter in low 25 bits
        # but Word is 65 bits (13 petals * 5 bits) with high bit = 0
        # so we use bits 63..24 for stamp (40 bits) and 23..0 for
        # counter (24 bits, leaving bit 24 as 0 for safety)
        stamp = now & 0xFF_FFFF_FFFF  # 40 bits
        value = (stamp << 24) | (self._counter & 0xFF_FFFF)

        # ensure it fits in signed 64-bit
        if value & (1 << 63):
            value -= 1 << 64

        return Word(value)


# --- plaza store ---


@dataclass
class Plaza:
    """in-memory plaza store with dict-based sub-databases

    this is a prototype implementation — same interface as the future
    LMDB-backed store but simpler to test
    """

    wefts: dict[int, tuple[Petal, ...]] = field(default_factory=dict)
    warps: dict[int, Warp] = field(default_factory=dict)
    skeins: dict[int, Skein] = field(default_factory=dict)
    passes: dict[int, Pass] = field(default_factory=dict)
    roots: dict[int, Word] = field(default_factory=dict)

    _id_gen: IdGen = field(default_factory=IdGen, repr=False)

    def next_id(self) -> Word:
        """generate the next monotonic Word ID"""
        return self._id_gen.next()

    # --- weft operations ---

    def put_weft(self, glyphs: tuple[Petal, ...]) -> Word:
        """store a weft, returning its content-address hash

        handles collision resolution by prepending null padding
        """
        h, padded = weft_hash_with_padding(glyphs, set(self.wefts.keys()))
        self.wefts[h.as_int] = padded
        return h

    def get_weft(self, h: Word) -> tuple[Petal, ...] | None:
        """retrieve a weft by its hash, or None if not found"""
        return self.wefts.get(h.as_int)

    # --- warp operations ---

    def put_warp(self, warp: Warp) -> Word:
        """store a warp, returning its generated ID"""
        warp_id = self.next_id()
        self.warps[warp_id.as_int] = warp
        return warp_id

    def get_warp(self, warp_id: Word) -> Warp | None:
        """retrieve a warp by its ID, or None if not found"""
        return self.warps.get(warp_id.as_int)

    # --- skein operations ---

    def put_skein(self, skein: Skein) -> Word:
        """store a skein, returning its generated ID"""
        skein_id = self.next_id()
        self.skeins[skein_id.as_int] = skein
        return skein_id

    def get_skein(self, skein_id: Word) -> Skein | None:
        """retrieve a skein by its ID, or None if not found"""
        return self.skeins.get(skein_id.as_int)

    # --- pass operations ---

    def put_pass(self, p: Pass) -> Word:
        """store a pass, returning its generated ID"""
        pass_id = self.next_id()
        self.passes[pass_id.as_int] = p
        return pass_id

    def get_pass(self, pass_id: Word) -> Pass | None:
        """retrieve a pass by its ID, or None if not found"""
        return self.passes.get(pass_id.as_int)

    # --- root operations ---

    def put_root(self, screed_id: Word) -> Word:
        """register a tapestry root, returning a time-ordered root ID"""
        root_id = self.next_id()
        self.roots[root_id.as_int] = screed_id
        return root_id

    def get_root(self, root_id: Word) -> Word | None:
        """retrieve a tapestry screed-id by its root ID"""
        return self.roots.get(root_id.as_int)

    def list_roots(self) -> list[tuple[Word, Word]]:
        """list all roots in time order as (root_id, screed_id) pairs"""
        return [(Word(k), v) for k, v in sorted(self.roots.items())]
