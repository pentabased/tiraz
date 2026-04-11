# wheel input formats

wheels stream input to the loom over WebTransport

there are two kinds of wheel distinguished by input granularity:

- **shuttle wheels** stream bends one petal at a time — suited to
  physical keyboards, touch surfaces, gestural input
- **splice wheels** stream splices at neem or phrase granularity —
  suited to computational agents, dictation systems, or any input
  source that naturally produces words and sentences

see [glyphs.md](glyphs.md) for the petal glyph table and numeric
values

## shuttle bends

a bend is the atomic unit of shuttle wheel input: a mode glyph plus
an action glyph (2 petals, 10 bits)

bends are sent as **2-byte WebTransport datagrams** with one petal
per byte (values 0-31 in the low 5 bits of each byte)

bends are emitted on the falling edge of a keypress and sent
immediately — low latency matters more than reliability for
individual keystrokes

### bend modes

| mode glyph | name | chord key | description |
|:--|:--|:--|:--|
| `8` (B) | bloom | none | spin petals into the current neem |
| `7` (L) | loop | space | spin new loops into the document |
| `y` (Y) | yank | left-shift | remove or manipulate content |
| `c` (S) | swerve | right-shift | move the shuttle |
| `k` (K) | cant | enter | commands to the loom |

### bloom

no chord key — the glyph is the petal to insert at the shuttle
position

any of the 32 petal glyphs is valid as a bloom glyph

### loop

space chord — create a new empty node

| glyph | name | description |
|:--|:--|:--|
| `-` | neem | new neem (null glyph — space alone) |
| `p` | phrase | new phrase |
| `v` | verse | new verse |

### yank

left-shift chord — remove or manipulate content

| glyph | name | description |
|:--|:--|:--|
| `-` | delete | remove node at shuttle scope (null glyph — shift alone) |

scratch buffer actions (cut, copy, paste) reserved for phase 2

### swerve

right-shift chord — move the shuttle across four axes

| glyph | axis | name | description |
|:--|:--|:--|:--|
| `w` | scope | grow | expand shuttle scope to parent |
| `$` | scope | shrink | reduce shuttle scope to last child |
| `a` | tree | back | previous sibling |
| `6` | tree | forward | next sibling |
| `#` | time | undo | skein-step backward (document changes only) |
| `x` | time | redo-left | skein-step forward, left branch at fork |
| `c` | time | redo-right | skein-step forward, right branch at fork |
| `Q` | time | full-undo | full-step backward (skeins + passes) |
| `e` | time | full-redo | full-step forward (skeins + passes) |

the time axis has two modes (see loom.md):

- **skein-step** (`#`/`x`/`c`) walks only skeins, undoing document
  changes — this is the typical "undo" experience
- **full-step** (`Q`/`e`) walks every node (skeins and passes),
  stepping through shuttle navigation as well as document changes —
  this restores the complete editing experience including where the
  author was looking

full-step redo has no branching (linear forward/back through the
combined timeline) — skein-step redo has left/right branch choice
at forks in the skein tree

### cant

enter chord — commands to the loom

| glyph | name | description |
|:--|:--|:--|
| `-` | suggest | accept loom suggestion (null glyph — enter alone) |
| `2` | thump | no-op |
| `Q` | quit | exit the wheel |

## splice operations

a splice is a tree operation sent by a splice wheel — variable-length
glyph sequences carrying position and content

splices are sent as **WebTransport datagrams in 5-byte increments**
(8 packed glyphs per 5 bytes), padded with leading null glyphs to
align to the 5-byte boundary

the parser skips leading `-` glyphs to find the kind glyph, just as
with weft encoding

### petal packing

for splice datagrams, petals are packed 8 per 5 bytes (40 bits),
most significant first:

```
byte 0    byte 1    byte 2    byte 3    byte 4
76543210  76543210  76543210  76543210  76543210
AAAAAbbb  bbCCCCC d  ddddEEEE  EfffffGG  GGGhhhhh
```

(each letter is one petal, 5 bits each, 8 petals = 40 bits = 5 bytes)

### splice message context

| kind | name | form | description |
|:--|:--|:--|:--|
| `7` (L) | load | word | load screed by ID, set as current screed |
| `c` (S) | splice | addressed | splice content into current screed |
| `t` (T) | time | word | navigate to a skein by ID |

### load `7`

set the current screed and receive its model back from the loom

form: the kind glyph followed by a 13-petal word (screed-id)

```
7 [13 petals: screed-id]
```

total: 14 glyphs = 2 datagrams (16 glyph slots, 2 leading nulls)

the loom responds with the screed model: weft content + warp
(screed-id, weft-hash, child screed-ids)

a typical navigation session: load the tapestry root, read its warp
to discover child screed-ids, load a child, descend until reaching
the screed to edit

### time `t`

navigate the skein timeline — jump to a point in edit history

form: the kind glyph followed by a 13-petal word (skein-id)

```
t [13 petals: skein-id]
```

total: 14 glyphs = 2 datagrams (16 glyph slots, 2 leading nulls)

the loom responds with:
- the skein's parent skein-id
- the skein's child skein-ids (branches in the timeline)
- the document state at that point (screed-id → warp-id mappings)

from there the splice wheel can load screeds with `7` to see what
they looked like at that point in history, or start splicing to
create a new branch in the skein tree

this is how splice wheels interact with undo/redo — instead of
swerve time axis bends, they navigate the skein tree directly

### splice `c`

splice content into the current screed at an addressed position

form: kind + parent depth + parent path + start + end + content

```
c [parent_depth] [parent_path...] [start] [end] [content]
```

- **parent_depth** (1 glyph): count of parent path indices — how
  deep in the tree to find the parent node
- **parent_path** (parent_depth glyphs): index at each level
  addressing the parent node
- **start** (1 glyph): start child index (inclusive)
- **end** (1 glyph): end child index (exclusive)
- **content**: `-` for delete, or a weft fragment for insert/replace

this single operation subsumes insert, delete, and replace:

- **insert** at position N: start = N, end = N, content = weft
  fragment
- **delete** children N through M: start = N, end = M+1,
  content = `-`
- **replace** children N through M: start = N, end = M+1,
  content = weft fragment

### splice examples

**insert neem "rabbit" as 3rd neem in 1st phrase of a verse:**

the 1st phrase is at index 0 in the verse (parent), inserting before
child 2:

```
-- c * - 2 2 N? ra85t
```

- `c` — splice
- `*` — parent depth 1 (glyph `*` = value 1)
- `-` — parent path: phrase at index 0 (glyph `-` = value 0)
- `2` — start: neem index 2
- `2` — end: neem index 2 (start == end → insert)
- `N?` `ra85t` — content: neem with 5 petals

total: 14 glyphs = 2 datagrams (16 slots, 2 leading nulls)

**delete 2nd phrase from a verse:**

the parent is the verse root (depth 0), deleting child at index 1:

```
------- c - * 2 -
```

- `c` — splice
- `-` — parent depth 0 (root level, no parent path)
- `*` — start: child index 1
- `2` — end: child index 2 (exclusive)
- `-` — null content (delete)

total: 5 glyphs = 1 datagram (8 slots, 3 leading nulls)

**replace 2nd neem in 1st phrase with "cheshire cat":**

```
c * - * 2 N4Qexh54N3kat
```

- `c` — splice
- `*` — parent depth 1
- `-` — parent path: phrase index 0
- `*` — start: neem index 1
- `2` — end: neem index 2 (exclusive, replacing 1 neem)
- `N4` `Qexh54` — cheshire (CH-EH-SH-H-IH-ER... approximate!)
- `N3` `kat` — cat (K-AE-T)

note: the replacement content has 2 neems replacing 1 — splices can
change the child count

total: 17 glyphs = 3 datagrams (24 slots, 7 leading nulls)

**insert a new verse link in a fit:**

operating on the fit screed (loaded as current), inserting a verse
at index 2:

```
------- c - 2 2 v
```

- `c` — splice
- `-` — parent depth 0
- `2` — start: child index 2
- `2` — end: child index 2 (insert)
- `v` — content: verse link (loom creates a new verse screed)

the loom creates a new empty verse screed, assigns it a screed-id,
and adds the link to the fit's warp

## event streams

in addition to request-response operations (load, splice), the loom
pushes event streams to connected wheels:

### peer changes

when a wheel loads a screed, the loom begins streaming changes made
by other authors to screeds in the same tapestry

this lets each wheel maintain awareness of what other authors are
doing — shuttle wheel authors can see splice wheel edits appearing
and vice versa

### diagnostics

read-only annotation streams from tools attached to the loom:
spellcheck, linter, type checker, AI writing assistant

diagnostics are tagged with screed-id and position path so the wheel
can display inline annotations

diagnostic tools connect to the loom as observers — they see
document state but cannot modify it directly

## cants as command interface

cants (enter chord for shuttle, `k` kind glyph for splice) are the
command interface for both wheel types — like vim's `:` command mode

shuttle wheel cants are currently minimal (suggest, thump, quit) but
splice wheels will want a richer set of commands for workspace
management and loom interaction

anticipated cant operations (details TBD):
- join or leave an atelier or yard
- create a new tapestry
- list tapestries in the plaza
- subscribe to or mute diagnostic streams
- request spellcheck, lint, or other tool feedback
- session management (connect, disconnect)

for shuttle wheels, cants are 2-byte bends (mode `k` + glyph)

for splice wheels, cants could follow the same datagram format as
other splice operations: kind `k` + a command glyph + optional
packed payload (e.g. a word ID for the atelier to join)

this gives both wheel types access to the same command vocabulary,
with splice wheels able to carry richer payloads when needed

## open questions

- cant vocabulary: which commands need to be defined for the initial
  implementation?
- event stream encoding: glyph-encoded or a separate format?
- skein signing: wheels validating committed skeins (post phase 2)
- skein discovery: how does a splice wheel find interesting skeins
  to navigate to? list all skeins for a screed? for an author?
- loom response format: what does the model look like that the loom
  sends back after load/splice/time operations?
