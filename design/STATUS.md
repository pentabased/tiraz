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

- **head/body split** — branch nodes (verse thru tapestry) encode
  with separate meta head and content body sections in the weft AST
- **lazy weft encoding** — defer encoding to commit time, not per-bend
- **32-bend skein cap** + time window — keeps skeins small and ensures
  sharing boundaries for future collaboration
- **skeins and passes** — document bends go in skeins, shuttle bends
  go in passes, sharing an interleaved parent chain per author
- **passes compactable later** — cleanly separated from skeins so
  future pruning won't affect document history
- **two undo modes** — skein-step (document changes only) and
  full-step (skeins + passes) for shuttle wheels
- **bobbin** — the shuttle state snapshot stored in skeins and passes,
  distinct from frames (display-layer)
- **duration_ms** — skeins and passes record millisecond duration
  between first bend and commit; commit time is in the ID stamp
- **wall** (not gallery/plaza) — the public read-only viewing space,
  with future threading-based curation (not upvotes)
- **streams** — chat as sequences of independent single-verse
  tapestries, not co-authored documents (anarchic, not consensus)
- **async-native loom** — push() and submit_verse() are async,
  ready for pywebtransport (asyncio)
- **injectable clocks** — Clock (monotonic ms) and WallClock (epoch
  seconds) in tiraz.time, fakeable for testing
- **cants deferred** — current cants (suggest, thump, quit) don't
  need recording; classification of future cants into skeins vs
  passes vs unrecorded to be decided when needed
- **petal-native wire format** — display updates encoded as petal
  glyph streams (not JSON), using kind glyphs and counted integers,
  matching the same encoding approach as weft ASTs
- **counted integers** — numeric counterpart to neems: count glyph +
  N value petals (5 bits each, big-endian). 0-31 in 1 petal, 32-1023
  in 2, scales to 160 bits
- **kind glyphs imply form** — every AST node (weft, wire, future
  protocols) is prefixed by a kind glyph that determines what follows.
  The kind glyph IS the schema — no ambiguity.
- **schema as test suite** — instead of sharing a petal library between
  components, each component (tiraz, charkha, pirn) independently
  implements the shared schema and proves compliance via test vectors.
  Components can be in different languages — the schema is the
  contract, not the code.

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

## implementation status

steps 1-5, 7, 8 complete — end-to-end working! 129 tiraz tests +
97 charkha tests passing, `just validate` clean in both repos

| module | implements | tests |
|:--|:--|:--|
| `tiraz.petal` | Petal, Bloom, Word, count helpers, counted integers | test_petal.py |
| `tiraz.time` | Time, Stamp, Clock, WallClock | test_petal.py (via charkha tests) |
| `tiraz.bend` | Bend, BendKind, sub-kind enums (updated swerve for two undo modes) | — |
| `tiraz.weft` | full tape AST (head/body split), encode/decode for all screed types | test_weft.py |
| `tiraz.plaza` | Warp, Skein, Pass, Bobbin, Change, IdGen, Plaza (dict-backed) | test_plaza.py |
| `tiraz.display` | Frame, Highlight, Panel, Display | test_display.py |
| `tiraz.loom` | Loom (async bend processing, skein/pass commit, rendering) | test_loom.py |
| `tiraz.wire` | petal-native bend/display encoding, bytes packing | test_wire.py |
| `tiraz.server` | WebTransport server (pywebtransport), wheel session handler | — |
| `tiraz.daemon` | CLI entry point (`just run`) | — |

### what's done

- **step 1**: petal/time/bend ported from charkha (Word sign-extension
  fix, swerve kinds updated for skein-step + full-step)
- **step 2**: weft encoder/parser for all screed types with head/body
  encoding, all spec examples verified, round-trip tests
- **step 3**: in-memory plaza with content-addressed weft hashing
  (blake2b), monotonic ID generator, all five sub-databases
- **step 4**: display/panel/frame data types with Highlight
- **step 5**: async loom with bend classification, flush-on-transition,
  32-bend cap, lazy weft encoding, commit pipeline, chat stream
  rendering with submit_verse()
- **step 7**: petal-native wire protocol for bend datagrams (2 bytes)
  and display glyph streams (kind glyphs + counted integers + Words),
  WebTransport server with pywebtransport, TLS cert generation
  (`just certs`), tested end-to-end
- **step 8**: charkha refactored to async (evdev async_read_loop +
  asyncio main loop + WebTransport client), PocketLoom replaced with
  tiraz network connection, wire module with petal-native display
  decoding, curses drain for terminal input + resize handling

### milestone achieved

`just run` in tiraz starts a local loom + plaza server on
localhost:4433. `just run` in charkha connects via WebTransport,
captures keystrokes with evdev, sends petal-encoded bend datagrams,
receives petal-encoded display updates, and renders to curses.

typing petal glyphs in charkha shows up as rendered verse text
with shuttle cursor highlight — the full round trip works over the
network with a petal-native wire protocol.

### what's next

- **step 6**: LMDB storage — deferred, in-memory plaza works for
  now; swap in when persistence is needed
- **submit_verse**: wire up loop-verse to submit the current verse
  as a tapestry and display the chat stream
- **undo/redo**: skein tree walking in the loom
- **pirn**: splice wheel client for agent-based editing
- **multi-wheel**: connect multiple charkhas to one tiraz

## open questions

- LMDB value encoding for warps, skeins, passes, bobbins (binary
  format TBD — could use petal-native encoding like the wire format)
- time window duration for auto-commit (likely 5-30 seconds)
- undo/redo: skein tree walking not yet implemented in the loom
- formal AST schema: document the kind glyph → form mapping as a
  proper schema that components can implement and test against
