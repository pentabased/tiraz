# plaza object store

the plaza is an append-only store of immutable objects — wefts, warps,
skeins, and passes

see [README.md](README.md) for the tiraz architecture overview and
collaborative spaces

see [loom.md](loom.md) for how the loom synthesizes bends into these
objects and the three layers of state

## objects

four kinds of immutable objects are stored in the plaza:

### wefts

a weft is a sequence of petal glyphs encoding an abstract syntax tree
with abstract link slots

wefts are content-addressed: stored under a 64-bit Word hash of their
glyph content

hash collisions are resolved by prepending a no-op glyph (`-`, 0x00)
to the weft and rehashing — the no-op prefix does not change the
semantic meaning of the weft and the process repeats until a free hash
is found

collision risk is negligible for local development (thousands to
millions of wefts) and the scheme degrades gracefully at larger scales
(birthday-problem threshold is ~4 billion wefts for 64-bit hashes)

### warps

a warp is an immutable snapshot of a screed at a moment in time

each warp contains:
- the **screed-id** (Word) — the stable identity of the screed this
  warp belongs to, like a jj change-id
- the **weft hash** (Word) — the content address of the AST content
- an ordered list of **child screed-ids** (Words) that fill the link
  slots in the weft, in the order the links occur

warps are keyed by a Word ID from the monotonic ID generator

a screed's "current version" is not stored in the warp — it is
determined by walking the skein timeline

### skeins

a skein is the unit of document history, bundling document bends
(bloom, loop, yank for shuttle wheels; splices for splice wheels)
with the resulting changes to plaza objects

each skein contains:
- **skein-id** (Word) — from the monotonic ID generator
- **parent-id** (Word) — forming a per-author timeline tree (the
  parent may be a skein or a pass)
- **author/wheel identifier**
- **document bend data** — the input bends that mutated the document
- **change list** — which warp-ids and weft-hashes were created by
  this skein (linking to the actual objects in the plaza)
- **bobbin** — the shuttle's state at commit time (position, scope,
  screed-id, warp-id); minimal for splice wheels (just screed-id)

skeins are capped at 32 bends and a time window — see loom.md for
commit boundary details

skeins are committed at: type transition (shuttle wheels switching
from editing to navigating), bend cap (32 bends), time window,
screed change, and history branch (undo + diverge)

### passes

a pass is the shuttle counterpart to a skein — it records shuttle
bends (swerves) that change the bobbin without mutating document
content

each pass contains:
- **pass-id** (Word) — from the monotonic ID generator
- **parent-id** (Word) — forming a combined per-author timeline with
  skeins (the parent may be a skein or another pass)
- **author/wheel identifier**
- **shuttle bend data** — swerve bends only
- **bobbin** — shuttle position, scope, current screed-id and
  warp-id at commit time

passes have no change list — they carry no warps or wefts

passes follow the same 32-bend and time-window caps as skeins

splice wheels never produce passes — they are stateless and produce
only skeins

future work may compact or prune old passes without affecting
document history, since passes and skeins are cleanly separated

## bobbin

the **bobbin** is the shuttle's state snapshotted into a skein or
pass at commit time — named for the small spool that sits inside a
weaving shuttle and holds its thread

the bobbin is a document-layer concept stored in the plaza — it is
distinct from **frames** which are display-layer elements (rendered
screed views within panels, see display.md)

bobbin contents:
- shuttle position (phrase_idx, neem_idx, petal_idx)
- shuttle scope level
- the screed-id being edited
- the warp-id of the working version

for splice wheels, the bobbin is minimal: just the current screed-id

## ID generation

all IDs are 13-petal Words (64 bits):

```
┌─────────────────────────────┬──────────────────┐
│ petals 0-7 (40 bits)        │ petals 8-12      │
│ Stamp timestamp             │ (25 bits)        │
│ (seconds since epoch)       │ loom-id + counter│
└─────────────────────────────┴──────────────────┘
```

the same generator produces screed-ids, warp-ids, skein-ids, and
pass-ids

all IDs are globally ordered by creation time

## loom state

the loom maintains mutable state built from the immutable plaza —
see loom.md for the full state layer model

**document index** (screed-id → warp-id) — the current version of
each screed, built by walking skein timelines (passes skipped)

**per-wheel bobbin** — the live shuttle state, mutated by bends,
snapshotted into skeins and passes at commit

**uncommitted node** — either an accumulating skein or pass, held
in memory until a commit boundary is reached

## collaboration

each wheel has its own skein/pass timeline in the plaza

in a yard or atelier all authors' timelines track changes to the same
shared tapestry — the loom merges their skeins to produce a unified
document index

bobbins are private to each author's timeline — each author sees
their own shuttle position and editing state

passes are per-author and are not merged — they only matter for
reconstructing an individual shuttle wheel's editing experience

walking all authors' committed skeins reconstructs the full document
state at any point in time

## storage

the plaza uses LMDB as its backing store with five sub-databases
within a single environment:

| sub-database | key              | value                                     |
|:-------------|:-----------------|:------------------------------------------|
| `wefts`      | Word hash        | petal glyph bytes                         |
| `warps`      | Word ID          | screed-id + weft-hash + child screed-ids  |
| `skeins`     | Word ID          | parent-id + author + bends + change list + bobbin |
| `passes`     | Word ID          | parent-id + author + bends + bobbin       |
| `roots`      | Word ID (time-ordered) | tapestry screed-id                  |

the `roots` sub-database provides a flat time-ordered index of
tapestry entry points for document discovery — future work may add
walls (named collections) for organizing tapestries within the plaza

## open questions

- exact bit allocation for loom-id vs counter in the 25-bit ID suffix
- weft binary encoding: how AST nodes and link slots are represented
  in the petal glyph stream (to be designed next)
- binary encoding for bobbin, change list, and bend data within
  skein and pass values (format TBD)
