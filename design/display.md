# display model

the loom renders document state for connected wheels as a hierarchy
of display elements: displays contain panels, panels contain frames

## hierarchy

### display

the full screen or window belonging to a single connected wheel

a display is a rectangular region with a width and height in
character cells — the loom knows these dimensions and renders to fit

each wheel gets its own display — two wheels connected to the same
loom see independent displays (different shuttle positions, different
panel arrangements, potentially different screeds in focus)

### panel

a rectangular sub-region within a display presenting a coherent view

panels are arranged within the display by the loom — the layout
depends on the space and context

example — an atelier display with three panels:

```
┌─────────────┬──────────────┬─────────────┐
│             │              │             │
│  document   │   author     │   chat      │
│  overview   │   editing    │   stream    │
│             │   panes      │             │
│  (the full  │              │  (stream of │
│   tapestry  │  (one frame  │   single-   │
│   with the  │   per active │   verse     │
│   focused   │   author)    │   tapes)    │
│   frame     │              │             │
│   highlit)  │              │             │
│             │              │             │
└─────────────┴──────────────┴─────────────┘
```

### frame

a single screed rendered within a panel

each frame presents:
- the rendered content of one screed (verse, fit, etc.)
- shuttle highlight if this wheel is editing that screed
- the warp-id (version) being shown

frames are stacked within panels — a chat panel stacks verse frames
vertically, a document overview panel stacks frames according to
document structure

## streams

a stream is a time-ordered sequence of independent tapestries
displayed together in a panel

streams are the display model for open-ended conversation — each
message is a single-verse tapestry authored independently, not a
verse within a shared document

this distinction matters: co-authorship of a tapestry is a consent
and consensus based process (you are putting your work alongside
someone else's under a shared roof) while a stream is anarchic
(anyone present can post, and each post belongs entirely to its
author)

streams appear in several contexts:
- **wall discussion** — visitors to a wall can post responses to a
  displayed tapestry, forming a stream of commentary
- **atelier chat** — authors collaborating on a document have a side
  channel for discussion that is separate from the document itself
- **yard conversation** — in a public yard the main activity may be
  the stream itself, with people dropping in and out

a stream panel renders as a vertical stack of verse frames, most
recent at the bottom, scrolling upward as new tapestries arrive

each tapestry in a stream is stored in the plaza as a normal
tapestry — it has its own screed-id, its own author (at meta), its
own skein history — it just happens to be displayed alongside others
in the stream panel

## skein position

each wheel tracks a position in the skein history tree

the current skein-id determines which version (warp) of each screed
the wheel sees — navigating history (undo/redo/branch) changes the
skein-id, which may change which warps are current, which updates
the frames

the display carries:
- the wheel's current **skein-id**
- per-frame: the **screed-id** and **warp-id** being shown
- shuttle highlight for the frame being edited (if any)

when the wheel navigates history, the loom walks the skein tree to
determine the document state at that point and re-renders affected
frames

## rendering

for the initial single-user prototype the loom renders frames as
flat text (like PocketLoom does now) — each frame is a block of
rendered character cells with shuttle highlight coordinates

this keeps charkha thin: it receives pre-rendered frames and just
paints them to the terminal

in the future, the loom could send structured screed data instead
and let more capable displays handle their own rendering — but
rendered text is the right starting point

## open questions

- panel layout: how does the loom decide panel arrangement? fixed
  layouts per space type, or something configurable?
- stream ordering: purely chronological, or can streams be threaded
  (reply-to relationships between tapestries)?
- frame scrolling: how does a panel scroll when its frames exceed the
  panel height? who controls the scroll position?
- stream pagination: how far back does the loom render? does the
  wheel request more history?
