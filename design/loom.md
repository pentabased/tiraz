# loom synthesis

the loom is the mutable heart of tiraz — it accepts bends from
wheels, synthesizes them into document changes, and commits those
changes to the plaza as immutable skeins

this document describes how bends become skeins, warps, and wefts,
how state is layered to keep ephemeral editor state separate from
document history, and how skeins and passes capture different kinds
of change

## skeins and passes

shuttle wheels produce two kinds of bend: **document bends** (bloom,
loop, yank) that mutate the document, and **shuttle bends** (swerve)
that only move the shuttle cursor without changing document content

these two kinds of bend are recorded in two kinds of history node:

**skein** — records document-mutating bends along with the warps and
wefts they produce — the primary history of the document itself

**pass** — records shuttle bends that change only the bobbin
(shuttle position, scope, current screed) without mutating document
content — the name evokes the shuttle passing across the loom without
leaving thread, and also the sense of skipping over something

both skeins and passes are immutable plaza objects, both form
per-author trees, both carry a **bobbin** (the shuttle's state at
commit time) — but they serve different reconstruction purposes:

- **reconstructing a document** requires walking only skeins — passes
  can be ignored entirely because they contain no document changes
- **reconstructing a shuttle wheel's editing experience** requires
  walking both skeins and passes interleaved in time order — this
  restores not just what the document looked like but where the
  author was looking and how they navigated

splice wheels are stateless — they produce only skeins (containing
splices + resulting warps/wefts), never passes, because splices
directly describe document mutations with no intermediate cursor
state

### interleaving

skeins and passes from the same author share a single parent chain
in time order:

```
 pass₁ → skein₁ → pass₂ → pass₃ → skein₂ → pass₄ → skein₃
  (nav)   (edit)   (nav)   (nav)   (edit)   (nav)   (edit)
```

each node's parent is the previous node of either type — this
preserves the complete temporal sequence of the author's actions

when reconstructing the document, the walker skips passes:

```
 skein₁ ──────────────────→ skein₂ ──────────→ skein₃
```

when reconstructing the editing experience, everything is traversed:

```
 pass₁ → skein₁ → pass₂ → pass₃ → skein₂ → pass₄ → skein₃
```

### branching

the swerve time axis provides two undo modes for shuttle wheels:

**skein-step** (swerve undo / redo-left / redo-right) — navigates
only the skein tree, skipping passes, undoing and redoing document
changes — this is what users typically expect from "undo"

**full-step** (a separate swerve pair, TBD) — navigates every node
in the combined skein/pass timeline, stepping through shuttle state
changes as well as document changes — this restores the full editing
experience including where the author was looking

branching always forces a commit boundary (of whichever type is
accumulating), so the combined tree never has forks inside a single
node

when undoing to a pass, the bobbin is restored but the document
state is unchanged (inherited from the most recent ancestor skein) —
when undoing to a skein, both bobbin and document state are restored

### commit limits

skeins are capped at **32 bends** — if the uncommitted skein reaches
32 document bends, it is committed and a new one begins

skeins are also capped by a **time window** — if too much wall-clock
time passes since the first bend in the uncommitted skein, it is
committed even if under 32 bends (exact window TBD, likely seconds
to low tens of seconds)

these caps serve two purposes: they keep skeins small enough to be
useful history atoms, and they ensure that complete skeins are
available to share with other authors in collaborative spaces (only
committed skeins are shared, never uncommitted state)

passes follow the same 32-bend and time-window caps

## bobbin

the **bobbin** is the shuttle's state snapshotted into a skein or
pass at commit time — named for the small spool that sits inside a
weaving shuttle and holds its thread

the bobbin captures:

- shuttle position (phrase_idx, neem_idx, petal_idx)
- shuttle scope level
- the screed-id being edited
- the warp-id of the working version (for skeins, this is the newly
  committed warp; for passes, this is the current warp unchanged)

the bobbin allows any point in history to be fully restored: the
document state (from warps/wefts in ancestor skeins) plus the
shuttle context (from the bobbin) together reconstruct exactly what
the author was seeing and doing

for splice wheels, the bobbin is minimal: just the current screed-id
(splice wheels have no shuttle)

the bobbin is a document-layer concept stored in the plaza — it is
distinct from **frames** which are display-layer elements (rendered
screed views within panels, see display.md)

## state layers

there are three layers of state in tiraz, each with different
mutability and lifetime:

### plaza state (immutable, append-only)

the plaza stores immutable objects (see store.md):

- **wefts** — content-addressed AST glyph sequences
- **warps** — immutable screed snapshots (screed-id, weft-hash,
  child screed-ids)
- **skeins** — document history atoms (parent-id, author, document
  bends, change list, bobbin)
- **passes** — shuttle history atoms (parent-id, author, shuttle
  bends, bobbin, no change list)

once written, plaza objects never change — all history is preserved

### loom state (mutable, per-space)

the loom holds mutable state that has not yet been committed to the
plaza:

**document index** — screed-id → current warp-id, derived from
walking committed skeins, gives the current version of every screed
in the space

**per-wheel editing context (shuttle wheels):**

- **working copy** — the mutable AST of the screed being edited,
  a structured tree of nodes (tapestry, verse, phrase, neem, etc.)
  that maps directly to weft encoding — richer than PocketLoom's
  raw python lists
- **bobbin** — the live shuttle state: position (phrase_idx,
  neem_idx, petal_idx), scope level, the screed-id and warp-id
  being worked on — mutated by shuttle bends, snapshotted into
  skeins and passes at commit
- **uncommitted node** — either an accumulating skein (if the most
  recent bend was a document bend) or an accumulating pass (if the
  most recent bend was a shuttle bend)

**per-wheel editing context (splice wheels):**

- **working copy** — same structured AST as shuttle wheels
- **current screed** — which screed is loaded (minimal bobbin)
- **uncommitted skein** — accumulating splices and staged warps/wefts
  (splice wheels never produce passes)

### display state (ephemeral, per-wheel)

purely client-side state that never touches the plaza:

- panel layout and arrangement
- scroll positions within panels
- frame assignments (which screed is shown in which frame)
- any TUI-specific rendering state

display state is managed by the wheel (charkha) not the loom — the
loom sends structured display data (see display.md) and the wheel
decides how to arrange and scroll it

display state is lost when the wheel disconnects — reconnecting
rebuilds it from the loom's current document state

## bend processing

when a shuttle wheel sends a bend, the loom classifies and routes it:

### document bends (bloom, loop, yank)

1. **flush** — if a pass is accumulating, commit it first (the
   author has switched from navigating to editing)
2. **apply** — mutate the working copy:
   - bloom → insert a petal at the shuttle position
   - loop → create a new node (neem, phrase, verse)
   - yank → remove content at the shuttle scope
3. **record** — append the bend to the uncommitted skein (if this
   is the 33rd bend, commit the current skein first and start a new
   one)
4. **render** — re-render affected frame(s), send to wheel

### shuttle bends (swerve)

excluding time-axis swerves (undo/redo), which trigger history
navigation instead:

1. **flush** — if a skein is accumulating, commit it first (the
   author has switched from editing to navigating)
2. **apply** — mutate the bobbin:
   - swerve grow/shrink → change scope level
   - swerve back/forward → move shuttle position
3. **record** — append the bend to the uncommitted pass (same
   32-bend cap as skeins)
4. **render** — re-render affected frame(s), send to wheel

no staging step — passes have no change list

### flush on transition

when the author alternates between editing and navigating, the loom
commits the current node before starting a new one of the other type:

```
bloom → bloom → [flush skein] → swerve → swerve → [flush pass] → bloom → ...
```

this keeps skeins pure (only document bends) and passes pure (only
shuttle bends) while preserving temporal order through the parent
chain

### cant bends

cants (commands to the loom) are handled separately — they may
trigger commit boundaries (e.g. quit commits whatever is
accumulating) but are not recorded in skeins or passes

### splice processing

splice wheels skip the classification step — all splices are
document mutations:

1. **apply** — execute the splice on the working copy (address +
   content, as described in wheels.md)
2. **record** — append the splice to the uncommitted skein (same
   32-bend cap)
3. **render** — send updated frame(s)

## staging

weft encoding is **lazy** — the loom keeps only the mutable working
copy in memory during editing and defers weft encoding to commit time

at commit, the loom:
1. encodes the working copy as a weft (flat petal glyph sequence)
2. content-addresses the weft (Word hash)
3. creates a warp pointing to the weft hash
4. writes weft, warp, and skein to the plaza

this avoids throwaway weft encoding for rapidly changing content —
during a burst of bloom bends the working copy may change with every
keystroke, but only the final state at commit needs to be encoded

the skein's change list at commit time contains:
- all new **weft hashes** created during this skein
- all new **warp-ids** created during this skein
- the mapping from each new warp to its weft and screed

passes have no change list — they only carry the bobbin at commit
time

## commit boundaries

both skeins and passes are committed at these boundaries:

### type transition (shuttle wheels only)

switching from document bends to shuttle bends (or vice versa)
commits the current node and begins one of the other type — this is
the flush mechanism described above

### bend cap

reaching 32 bends in the uncommitted node triggers a commit and
begins a new node of the same type

### time window

exceeding the time window since the first bend in the uncommitted
node triggers a commit (exact duration TBD)

### screed change

navigating to a different screed commits whatever is accumulating
(skein or pass) and begins a new node for the new screed context

### history branch (undo + diverge)

undo commits the current node, then walks back through the timeline
to the target node, restoring the bobbin from that node

**skein-step undo** walks back to the previous skein (skipping
passes), restoring both document state and bobbin

**full-step undo** walks back to the previous node of either type,
restoring the bobbin (and document state if the target is a skein)

new edits after undo create a branch in the tree

### no branching within a node

branching always forces a commit boundary — there is never a fork
inside a single skein or pass

## document index

the document index maps screed-id → current warp-id for every screed
in the space

it is derived state, built by walking committed skeins only (passes
are skipped):

- start from the root skein
- for each skein in order, apply its change list: update the index
  for every screed that got a new warp
- the result is the current version of every screed

in the single-user prototype, there is one author timeline and one
document index

in the future with multiple authors, each author has their own
timeline, and the loom merges their skeins to produce a unified
document index — passes remain per-author and are not merged

## single-user simplifications

for the initial prototype:

- one wheel, one editing context, one uncommitted node (skein or
  pass)
- document index is a simple dict rebuilt from the skein chain
- no merge logic needed
- parent chain is linear except at undo branch points
- the stream space (chat thread) means mostly creating new
  tapestries rather than editing existing ones — each "post" is a
  fresh verse tapestry committed as a single skein

## open questions

- time window duration: how many seconds before auto-commit? likely
  in the range of 5-30 seconds, needs experimentation
- full-step swerve mapping: which swerve glyphs for full-step
  undo/redo? candidates: repurpose scoop/stretch (Q/E, currently
  reserved for selection in phase 2) or add new cant commands
- pass compaction: passes will accumulate rapidly over long sessions
  — future work may compact or prune old passes, but the separate
  pass/skein design gives us space to pursue this without affecting
  document history
- collaboration sharing: only committed skeins and passes are shared
  with other authors — the 32-bend cap and time window ensure
  reasonably frequent sharing boundaries
