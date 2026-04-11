# tiraz design

tiraz is a local development server bundling a loom and a plaza

the **loom** is a mutable document synthesizer — it accepts input from
wheels, weaves bends into documents, and renders panels for displays

the **plaza** is an append-only immutable object store — it persists
screeds (wefts, warps, skeins) and serves them to looms

see [loom.md](loom.md) for how the loom synthesizes bends into
skeins, warps, and wefts, and the three layers of state

see [display.md](display.md) for the display/panel/frame hierarchy
and the stream model for conversation

see [store.md](store.md) for the plaza object model, ID generation,
and storage layout

see [wheels.md](wheels.md) for wheel input formats and the
loom ↔ wheel protocol

see [weft-ast.md](weft-ast.md) for the tape document AST encoded in
weft glyph streams

see [glyphs.md](glyphs.md) for the petal glyph table and numeric
values

## spaces

tiraz hosts three kinds of collaborative space, each combining loom
and plaza roles differently:

**wall** — a public read-only view of finished tapestries stored in
the plaza, like murals displayed on the walls of a public square

anyone can browse and read works on the wall — no loom is needed
for viewing, only the plaza store

**yard** — a public real-time collaborative space backed by a loom
where anyone can write to a shared tapestry, like a courtyard where
people gather and talk

**atelier** — an invite-only collaborative editing space backed by a
loom where a small group of authors work together on a tapestry, then
bring the finished work to display on the wall

each yard and atelier is backed by its own loom instance; the wall
draws directly from the plaza

### wall curation

in the longer term the wall should support participatory curation —
not upvotes or numeric scores, but **threading**: anyone can respond
to a work on the wall with a new tapestry, and the visibility of a
work emerges from the density and richness of the conversation around
it

this makes curation feel like discussion rather than voting — a work
becomes prominent because people are engaging with it, not because
they clicked an arrow

different walls could develop different threading cultures — some
quiet and contemplative, others bustling

(details TBD — noting the intent here for future design work)

## networking

wheels connect to tiraz via WebTransport (pywebtransport) over
QUIC/HTTP3

WebTransport provides:
- bidirectional streams for wheel ↔ loom communication
- datagrams for low-overhead real-time bend events
- multiplexing so many wheels share a single transport
- TLS security (self-signed certificates for local development)
