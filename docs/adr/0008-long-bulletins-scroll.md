# 0008 – Long bulletins scroll by themselves

- Status: accepted
- Date: 2026-12-25

Replaces one point of ADR 0005 and ADR 0007: the bulletin text no longer gets smaller to fit.
Everything else in them stays valid.

## Context

The length of the bulletin changes every day. Text of 10px cannot be read from a distance, and
nobody scrolls on the wall display.

## Decision

- The bulletin text always has the normal size. Lines have at most about 70 characters (45 to 75
  read best); in portrait format the sections stand in two columns.
- On the wall display, text that does not fit moves up slowly, rests at the end and starts
  again. Danger levels, problems and the red mark for old data stay in place.
- The text does not stop under the pointer: a pointer left on the display would stop it forever.
- With reduced motion set in the system, the text changes a page at a time.

## Consequences

A reader may have to wait for a part of the text. Smaller windows show the full text.

## Alternatives considered

- **Smaller text** – the previous solution; too small for long bulletins.
