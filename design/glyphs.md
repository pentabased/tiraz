# petal glyphs

pentabased encodes information in 5-bit petal glyphs (32 values)

each glyph maps to a utf-8 character and a phoneme in the say-glish
encoding (S-EH-Y-G-L-IH-SH — the phonetic encoding for english
speakers of the salish sea)

## glyph table

| value | glyph | phoneme | | value | glyph | phoneme |
|:--|:--|:--|:--|:--|:--|:--|
| 0 | `-` | beat | | 16 | `k` | K |
| 1 | `*` | belonging | | 17 | `7` | L |
| 2 | `2` | TH | | 18 | `m` | M |
| 3 | `3` | DH | | 19 | `N` | N |
| 4 | `4` | ER | | 20 | `0` | OW |
| 5 | `?` | NG | | 21 | `p` | P |
| 6 | `a` | AE | | 22 | `Q` | CH |
| 7 | `8` | B | | 23 | `r` | R |
| 8 | `c` | S | | 24 | `$` | ZH |
| 9 | `6` | D | | 25 | `t` | T |
| 10 | `e` | EH | | 26 | `µ` | AH |
| 11 | `f` | F | | 27 | `v` | V |
| 12 | `G` | G | | 28 | `w` | W |
| 13 | `h` | H | | 29 | `x` | SH |
| 14 | `5` | IH | | 30 | `y` | Y |
| 15 | `j` | JH | | 31 | `#` | Z |

## glyphs as counts

when a glyph appears as a count (e.g. child count in a counted weft
node), its numeric value is the count, with `-` (value 0) meaning 32

this gives a range of 1-32:

| count | glyph | | count | glyph | | count | glyph |
|:--|:--|:--|:--|:--|:--|:--|:--|
| 1 | `*` | | 12 | `G` | | 23 | `r` |
| 2 | `2` | | 13 | `h` | | 24 | `$` |
| 3 | `3` | | 14 | `5` | | 25 | `t` |
| 4 | `4` | | 15 | `j` | | 26 | `µ` |
| 5 | `?` | | 16 | `k` | | 27 | `v` |
| 6 | `a` | | 17 | `7` | | 28 | `w` |
| 7 | `8` | | 18 | `m` | | 29 | `x` |
| 8 | `c` | | 19 | `N` | | 30 | `y` |
| 9 | `6` | | 20 | `0` | | 31 | `#` |
| 10 | `e` | | 21 | `p` | | 32 | `-` |
| 11 | `f` | | 22 | `Q` | | | |

**caution**: glyphs that look like digits do not always match their
numeric values — only `2`, `3`, `4` happen to coincide

| glyph | looks like | actual value |
|:--|:--|:--|
| `0` | 0 | 20 |
| `2` | 2 | 2 |
| `3` | 3 | 3 |
| `4` | 4 | 4 |
| `5` | 5 | 14 |
| `6` | 6 | 9 |
| `7` | 7 | 17 |
| `8` | 8 | 7 |

## bit packing

each petal glyph is a 5-bit value (0-31)

glyphs are packed into bytes for storage and transmission — packing
details TBD

## word

a word is a fixed-length bloom of exactly 13 petals (65 bits, with
the first petal's high bit constrained to 0, giving 64 effective bits
for signed integer representation)

words are used for IDs (screed-ids, warp-ids, skein-ids) and
timestamps but do not appear in weft ASTs

### word ID layout

```
┌─────────────────────────────┬──────────────────┐
│ petals 0-7 (40 bits)        │ petals 8-12      │
│ stamp timestamp              │ (25 bits)        │
│ (seconds since epoch)       │ loom-id + counter│
└─────────────────────────────┴──────────────────┘
```

### stamp

a stamp is a fixed-length bloom of 8 petals (40 bits, first petal
high bit constrained to 0, giving 39 effective bits)

represents seconds since the unix epoch

range: -(2^38) to (2^38)-1 (~6700 BCE to ~10000 CE)
