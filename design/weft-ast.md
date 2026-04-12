# tape document weft AST

this document describes the abstract syntax tree encoded in weft petal
glyph streams for the tape (tapestry) document scheme

examples throughout this document draw from alice in wonderland and
through the looking glass

see [glyphs.md](glyphs.md) for the petal glyph table, numeric values,
and count mappings

## encoding

a weft is a flat sequence of petal glyphs encoding a tree of nodes

each node begins with a **kind glyph** whose meaning is determined by
the parent context

the kind glyph determines the node's **form**:

| form | encoding | meaning |
|:--|:--|:--|
| headed | kind + head + body count + body children | branch node with separate meta and content sections |
| counted | kind + count glyph + children | count glyph gives 1-32 children (where `-` = 32) |
| children(N) | kind + N children | exactly N children, no count glyph |
| link | kind only | no inline content; consumes one warp entry |

children are either further nodes (parsed in a named child context)
or raw petals (leaf data)

in the initial tape scheme, neems are the only bloom type — all leaf
content is neem petals evoking phonetic tokens

future document schemes may add other bloom types for quantities,
magnitudes, matrices, and other structured data

the 13-petal word is used for IDs in warps and skeins but does not
appear in weft ASTs

### headed form

branch nodes (verse, fit, canto, opus, tapestry) use the **headed**
form, which separates metadata from content:

```
kind + head + body_count + body_children
```

the **head** is either:
- `-` — no metadata (absent)
- count glyph + meta link children — a counted section of meta links

the **body** is a counted section of content children

this separation ensures that metadata (banners, author attribution,
settings, notes, hyperlinks) is structurally distinct from the
content it describes — a banner is always "at the top" because it
lives in the head section, not interleaved with body content

the overhead is one glyph per node: either `-` (no meta) or a count
glyph (meta count)

### null node `-`

wherever a kind glyph is expected within the AST, `-` means
**intentionally absent** — a null node that occupies its position but
contains no data

this is how optional children work: positional slots are always
present in the tree structure, but any slot can hold `-` to indicate
it was intentionally left empty

this is the other side of the "no zero-length nodes" rule — you can
represent absence, but only as the explicit null node, never as a
node with zero children

### leading null padding

leading `-` glyphs at the very start of a weft (before the root kind
glyph) are collision resolution padding for content-addressed storage
and are skipped by the parser

this is distinct from `-` appearing within the AST as a null node —
once the root kind glyph is found, `-` in a child position means
intentionally absent

## contexts

### petal (leaf)

raw 5-bit glyph values — no kind glyph, no count, just data

neems are the only node in the tape scheme whose children are petals

the `-` (beat) glyph within a neem acts as a compound-word separator
(e.g. `ra85t-h07` for "rabbit-hole")

### phrase context

parsed within a verse body — children of a phrase

| kind | name | form | children |
|:--|:--|:--|:--|
| `N` | neem | counted | petal |

a neem is a bloom: a sequence of 1-32 petals evoking a single word

### verse context

root of a verse screed — a verse develops a theme from phrases

form: headed

| section | valid kinds | form |
|:--|:--|:--|
| head | `m` (meta) | link |
| body | `p` (phrase) | counted (phrase context) |

example — a verse encoding two phrases with no metadata:
"we're all mad here / said the cat"

```
v - 2 p4N3w54N2a7N3ma6N3h54 p3N3ce6N23µN3kat
```

(spaces added for clarity)

parsed:
- `v` — verse (headed)
  - `-` — head absent (no meta)
  - `2` — body count: 2 phrases
    - `p4` — phrase, 4 neems
      - `N3` `w54` — we're (W-IH-ER)
      - `N2` `a7` — all (AE-L)
      - `N3` `ma6` — mad (M-AE-D)
      - `N3` `h54` — here (H-IH-ER)
    - `p3` — phrase, 3 neems
      - `N3` `ce6` — said (S-EH-D)
      - `N2` `3µ` — the (DH-AH)
      - `N3` `kat` — cat (K-AE-T)

example — a verse with a banner and one phrase:

```
v *m *p2N3h57N0w4r76
```

parsed:
- `v` — verse (headed)
  - `*` — head count: 1 meta link
    - `m` — meta link (banner, consumes one warp entry)
  - `*` — body count: 1 phrase
    - `p2` — phrase, 2 neems
      - `N3` `h57` — hello (H-IH-L... approximate)
      - `N0` `w4r76` — world (W-ER-L-D... approximate)

### fit context

root of a fit screed — a fit traces a narrative arc across verses

form: headed

| section | valid kinds | form |
|:--|:--|:--|
| head | `m` (meta) | link |
| body | `v` (verse) | link |

example — a fit with a banner and 3 verses:

```
f *m 3vvv
```

parsed:
- `f` — fit (headed)
  - `*` — head count: 1 meta link
    - `m` — banner meta link
  - `3` — body count: 3 verse links
    - `v` `v` `v` — three verse links

warp: [screed-id, weft-hash, banner-screed-id, verse-1-screed-id,
verse-2-screed-id, verse-3-screed-id]

note: warp link entries are ordered head-first then body — all head
meta links appear before body links in the warp's child screed-id
list

### canto context

root of a canto screed — a canto portrays a slice of the world
across fits

form: headed

| section | valid kinds | form |
|:--|:--|:--|
| head | `m` (meta) | link |
| body | `f` (fit) | link |

example: `c*m2ff` — canto with a banner and 2 fits

### opus context

root of an opus screed — an opus provides a comprehensive view
across cantos

form: headed

| section | valid kinds | form |
|:--|:--|:--|
| head | `m` (meta) | link |
| body | `c` (canto) | link |

example: `0*m3ccc` — opus with a banner and 3 cantos

### tapestry context

root of a tapestry screed — the entry point for a document

form: headed

| section | valid kinds | form |
|:--|:--|:--|
| head | `m` (meta) | link |
| body | `v` (verse), `f` (fit), `c` (canto), `0` (opus) | link |

the body typically has exactly one branch child (verse, fit, canto,
or opus) but the counted form allows for future flexibility

example — a tapestry with banner, author, settings, and a fit:

```
t 3mmm *f
```

parsed:
- `t` — tapestry (headed)
  - `3` — head count: 3 meta links
    - `m` `m` `m` — banner, at, dex meta links
  - `*` — body count: 1 branch link
    - `f` — fit link

warp: [screed-id, weft-hash, banner-screed-id, at-screed-id,
dex-screed-id, fit-screed-id]

## meta contexts

meta screeds each describe a single kind of metadata attached to a
branch or root node — they are linked from the head section of their
parent node

the first glyph of a meta screed's weft is the meta type — this
determines how the rest of the weft is parsed

### banner `8`

a title and optional summary introducing the parent node

form: children(2) — title phrase then summary phrase

| kind | name | form | children |
|:--|:--|:--|:--|
| `p` | phrase | counted | phrase |

position 1 is the title, position 2 is the summary — either can be
`-` (null node) to indicate intentional absence

section numbers are auto-generated by the loom from document structure
and are not encoded in the banner

example — chapter 1 title with no summary:

```
8 p4 N4 6µ0N N2 3µ N? ra85t N3 h07 -
```

(spaces added for clarity — not present in actual weft)

parsed:
- `8` — banner, 2 positional children
  - `p4` — title phrase, 4 neems ("down the rabbit hole")
    - `N4` `6µ0N` — down (D-AH-OW-N)
    - `N2` `3µ` — the (DH-AH)
    - `N?` `ra85t` — rabbit (R-AE-B-IH-T, glyph `?` = count 5)
    - `N3` `h07` — hole (H-OW-L)
  - `-` — summary absent

example — summary only (title absent):

```
8 - p3 N3 ma6 N3 t5y Na part5y
```

("mad tea party" - spaces added for clarity)

### note `#`

a footnote or aside commenting on the parent node — `#` like a
python comment

form: counted

| kind | name | form | children |
|:--|:--|:--|:--|
| `p` | phrase | counted | phrase |

example — a note with one phrase:

```
#*p3N8ky45µc4N3aN6N8ky45µc4
```

parsed:
- `#*` — note, 1 phrase (glyph `*` = count 1)
  - `p3` — phrase, 3 neems ("curiouser and curiouser")
    - `N8` `ky45µc4` — curiouser (K-Y-ER-IH-AH-S-ER,
      glyph `8` = count 7)
    - `N3` `aN6` — and (AE-N-D)
    - `N8` `ky45µc4` — curiouser

### check `Q`

a hyperlink referencing another tapestry in the plaza

form: children(1) — an anchor phrase or `-` for no anchor

| kind | name | form | children |
|:--|:--|:--|:--|
| `p` | phrase | counted | phrase |

the warp contains one entry: the screed-id of the referenced tapestry

when the anchor is `-` the renderer may pull the title and summary
from the linked tapestry's banner

examples:
- `Qp2N?ra85tN3h07` — check with anchor phrase ("rabbit hole")
- `Q-` — check with no anchor (renderer fills from linked tapestry)

### at `a`

an author attribution referencing a participant

form: counted

| kind | name | form | children |
|:--|:--|:--|:--|
| `N` | neem | counted | petal |

the at contains one or more handle neems identifying the author

example: `a*N4a75c` — at with 1 handle neem ("alice",
glyph `*` = count 1, glyph `4` = count 4)

### dex `6`

a collection of key-value metadata pairs

form: counted

| kind | name | form | children |
|:--|:--|:--|:--|
| `x` | shib | children(2) | shib |

each shib holds exactly 2 neems: a key and a value

dexes serve as the general-purpose settings mechanism for tapestry
documents — document-level configuration is expressed as dex meta
attached to the tapestry root

### shib context

parsed within a dex — each shib is a key-value pair

| kind | name | form | children |
|:--|:--|:--|:--|
| `N` | neem | counted | petal |

the first neem is the key, the second is the value

example — a dex setting the phonetic encoding to say-glish:

```
6* x N* N  N8 ceyG75x
```

(spaces added for clarity)

parsed:
- `6*` — dex, 1 shib (glyph `*` = count 1)
  - `x` — shib (2 neems)
    - `N*` `N` — key: 1 petal (the neem kind glyph, meaning
      "neem encoding" — in a different encoding the word for
      neem/phoneme would be spelled differently)
    - `N8` `ceyG75x` — value: 7 petals (say-glish: S-EH-Y-G-L-IH-SH,
      the phonetic encoding for english speakers of the salish sea,
      glyph `8` = count 7)

## summary

### kind glyph reference

| glyph | name | contexts |
|:--|:--|:--|
| `t` | tapestry | — (root of tapestry screed) |
| `0` | opus | tapestry body |
| `c` | canto | opus body |
| `f` | fit | canto body, tapestry body |
| `v` | verse | tapestry body, fit body |
| `p` | phrase | verse body, banner, note, check |
| `N` | neem | phrase, at, shib |
| `m` | meta | head section of any headed node |
| `8` | banner | — (root of banner meta screed) |
| `#` | note | — (root of note meta screed) |
| `Q` | check | — (root of check meta screed) |
| `a` | at | — (root of at meta screed) |
| `6` | dex | — (root of dex meta screed) |
| `x` | shib | dex |
| `-` | null | any (intentionally absent) |

### form reference

| form | used by | encoding |
|:--|:--|:--|
| headed | tapestry, opus, canto, fit, verse | kind + head + body count + body children |
| counted | phrase, neem, note, at, dex | kind + count + children |
| children(N) | banner (2), check (1), shib (2) | kind + N children |
| link | meta, verse, fit, canto, opus (in warp) | kind only |
