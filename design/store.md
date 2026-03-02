# tiraz document store

tiraz bundles a loom and a plaza for local development

the plaza is an append-only store of immutable objects

the loom maintains mutable state on top of the plaza and synthesizes
documents from wheel input

## spaces

tiraz hosts three kinds of space:

**plaza** — the public store where finished tapestries are displayed on
its walls for all to see

**yard** — a public real-time stream backed by a loom where anyone can
write to a shared tapestry, like a courtyard where people gather and
talk

**atelier** — an invite-only collaborative editing space backed by a
loom where a small group of authors work together on a tapestry, then
bring the finished work back to display on the walls of the plaza

each yard and atelier is backed by its own loom instance

## plaza objects

three kinds of immutable objects are stored in the plaza:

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

a skein is the unit of document history, bundling raw wheel input with
the resulting changes to plaza objects

each skein contains:
- **skein-id** (Word) — from the monotonic ID generator
- **parent skein-id** (Word) — forming a per-author timeline tree
- **author/wheel identifier**
- **raw bend data** — the input from the wheel, opaque to the store;
  shuttle bends and splice bends are different types
- **change list** — which warp-ids and weft-hashes were created by
  this skein (linking to the actual objects in the plaza)

skeins are committed to the plaza at two boundaries:
- when the author moves to a new screed
- when the author branches the edit history (undo + diverge)

branching always forces a skein boundary so that there is no branching
within a single skein — the binary undo tree from the tape scheme maps
onto the skein tree, where left/right at a fork means choosing between
child skeins

some skeins represent pure navigation around the plaza without
modifying any screed — these are still recorded in the author's
timeline

per-author editing frame state (shuttle position, scope, working
warp/weft) is captured in the skein on commit

## ID generation

all IDs are 13-petal Words (64 bits):

```
┌─────────────────────────────┬──────────────────┐
│ petals 0-7 (40 bits)        │ petals 8-12      │
│ Stamp timestamp             │ (25 bits)        │
│ (seconds since epoch)       │ loom-id + counter│
└─────────────────────────────┴──────────────────┘
```

the same generator produces screed-ids, warp-ids, and skein-ids

all IDs are globally ordered by creation time

## loom state

the loom maintains mutable state built from the immutable plaza:

**screed-id → warp-id index** — the current version of each screed in
the document, built by walking the skein timelines of all authors

**uncommitted skein per active wheel** — held in memory, accumulating
bends and changes until a commit boundary is reached (screed change or
history branch)

**per-author editing frames** — each wheel's current editing context
(shuttle position, scope, working warp/weft), persisted to the plaza
when the skein is committed

## collaboration

each wheel has its own skein timeline in the plaza

in a yard or atelier all authors' timelines track changes to the same
shared tapestry — the loom weaves their concurrent edits together

editing frames are private to each author's timeline — each author
sees their own shuttle position and editing state

walking all authors' committed skeins reconstructs the full document
state at any point in time

## storage

the plaza uses LMDB as its backing store with four sub-databases
within a single environment:

| sub-database | key              | value                                     |
|:-------------|:-----------------|:------------------------------------------|
| `wefts`      | Word hash        | petal glyph bytes                         |
| `warps`      | Word ID          | screed-id + weft-hash + child screed-ids  |
| `skeins`     | Word ID          | parent-id + author + bends + change list  |
| `roots`      | Word ID (time-ordered) | tapestry screed-id                  |

the `roots` sub-database provides a flat time-ordered index of
tapestry entry points for document discovery — future work may add
walls (named collections) for organizing tapestries within the plaza

## networking

wheels connect to tiraz via WebTransport (pywebtransport) over
QUIC/HTTP3

WebTransport provides:
- bidirectional streams for wheel ↔ loom communication
- datagrams for low-overhead real-time bend events
- multiplexing so many wheels share a single transport
- TLS security (self-signed certificates for local development)

## open questions

- exact bit allocation for loom-id vs counter in the 25-bit ID suffix
- weft binary encoding: how AST nodes and link slots are represented
  in the petal glyph stream (to be designed next)
- wall organization for tapestries beyond a flat time-ordered list
- yard and atelier lifecycle: how they are created, joined, and closed
