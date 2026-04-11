# tiraz status

last updated: 2026-04-11

## current goal

single-user tiraz: a local loom + plaza server that charkha can
connect to, replacing the in-process PocketLoom

one author, one chat stream (a sequence of single-verse tapestries),
no collaboration yet — the simplest thing that lets charkha become a
thin client talking to a real loom over the network

the display model is a single panel containing a stream of verse
frames — the same building block that will later appear as wall
discussion, atelier side-chat, and yard conversation

## design decisions

resolved during this session:

- **lazy weft encoding** — defer encoding to commit time, not per-bend
- **32-bend skein cap** + time window — keeps skeins small and ensures
  sharing boundaries for future collaboration
- **passes compactable later** — cleanly separated from skeins so
  future pruning won't affect document history
- **structured working copy** — richer AST types than PocketLoom's
  raw lists, mapping directly to weft encoding
- **two undo modes** — skein-step (document changes only) and
  full-step (skeins + passes) for shuttle wheels
- **bobbin** — the shuttle state snapshot stored in skeins and passes,
  distinct from frames (display-layer)
- **wall** (not gallery/plaza) — the public read-only viewing space
- **streams** — chat as sequences of independent single-verse
  tapestries, not co-authored documents

## step-by-step plan

### step 1: petal and glyph foundation

port `Petal`, `Bloom`, `Word` from charkha.petal and `Time`, `Stamp`
from charkha.time into tiraz — these are the shared primitives both
sides need

also port `Bend`, `BendKind`, and sub-kind enums from charkha.bend —
the loom needs to understand bend input

(these types should eventually live in a shared package, but for now
a straightforward copy gets us moving)

### step 2: weft encoding and parsing

implement weft glyph stream encoder and parser for the tape AST as
described in weft-ast.md

- encode a verse (phrases + neems) as a flat petal glyph sequence
- parse a petal glyph sequence back into a verse AST
- handle null nodes (`-`) and leading null padding
- round-trip tests: build a verse, encode, parse, compare

this is the serialization layer that sits between the mutable loom
state and the immutable plaza store

### step 3: plaza store (in-memory first)

implement the plaza object model from store.md:

- `Weft` — content-addressed glyph sequence (Word hash → petal bytes)
- `Warp` — immutable screed snapshot (screed-id, weft-hash, child
  screed-ids)
- `Skein` — document history atom (parent-id, author, document bends,
  change list, bobbin) — capped at 32 bends + time window
- `Pass` — shuttle history atom (parent-id, author, shuttle bends,
  bobbin, no change list) — same caps as skeins
- `Bobbin` — shuttle state snapshot (position, scope, screed-id,
  warp-id)
- Word ID generator (stamp + counter, no loom-id splitting needed
  for single-user)

start with an in-memory dict-based store (same interface as LMDB but
simpler to test) — swap in LMDB once the interface is proven

### step 4: display model

implement the display/panel/frame hierarchy from display.md:

- `Frame` — rendered content of a single screed (text lines, shuttle
  highlight, screed-id, warp-id)
- `Panel` — a rectangular region containing an ordered stack of frames
- `Display` — the full screen layout sent to the wheel

for the initial prototype: one panel, one stream of verse frames
(a chat-like thread where each post is a single-verse tapestry)

### step 5: loom core

implement the loom synthesizer that replaces PocketLoom:

- classifies shuttle wheel bends as document bends (bloom, loop,
  yank) or shuttle bends (swerve) and routes to skein or pass
- flushes the current node on type transition (edit → navigate or
  vice versa)
- maintains structured working copy AST and live bobbin per wheel
- lazy weft encoding: defers to commit time
- commits skeins (with warps/wefts) and passes (bobbin-only) to the
  plaza at commit boundaries (type transition, 32-bend cap, time
  window, screed change, history branch)
- two undo modes: skein-step (document changes) and full-step
  (skeins + passes)
- renders displays (panel + frames) for the wheel

### step 6: LMDB storage

swap the in-memory plaza store for LMDB with five sub-databases
(wefts, warps, skeins, passes, roots) as described in store.md

the interface from step 3 should make this a drop-in replacement

### step 7: WebTransport server

stand up a WebTransport server (pywebtransport) that:

- accepts a shuttle wheel connection
- receives bend datagrams (2 bytes each)
- feeds bends to the loom
- streams display updates back to the wheel
- self-signed certificates for local development

### step 8: charkha thin client

modify charkha to connect to tiraz instead of using PocketLoom:

- charkha.hexes sends bends over WebTransport datagrams
- receives display updates from tiraz
- renders frames to curses as before
- PocketLoom becomes unused (keep for reference / offline mode)

### milestone

`just run` in tiraz starts a local loom + plaza server

`just run` in charkha connects to tiraz, and the experience is
identical to phase 1 — type a verse, see it rendered — but the
document state lives in tiraz and persists in LMDB

## what exists so far

- empty python package (`tiraz/__init__.py`)
- design docs: README, store, loom, display, wheels, weft-ast, glyphs
- no implementation code yet

## open questions

- should petal/bend types be a shared package or copied?
- panel rendering: loom renders frames as flat text for now (matching
  PocketLoom), but structured data may be needed for richer displays
- exact LMDB value encoding for warps, skeins, passes, bobbins
  (binary format TBD)
- full-step swerve mapping: which glyphs for full-step undo/redo?
- time window duration for auto-commit (likely 5-30 seconds)
