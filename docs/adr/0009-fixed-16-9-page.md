# 0009 – The page has a fixed 16:9 or 9:16 format on the wall display

- Status: accepted
- Date: 2026-12-25

## Context

The page runs full screen on a private info screen. The screen is always 16:9, but it can hang
in landscape or portrait format. The one-screen layout (ADR 0007) filled the window, whatever
its shape, and had no portrait version.

## Decision

- Landscape, from 1500 × 850 px: the page is laid out at 1920 × 1080 px.
- Portrait, from 850 × 1500 px: the page is laid out at 1080 × 1920 px, with its own order of
  the cards. The orientation of the window selects the layout; there is no setting.
- The page is scaled as a whole to the largest area that fits the window, in the center.
  On a 16:9 screen it fills the screen; elsewhere the rest shows the background color.
- Smaller windows, such as phones, keep the scrolling layout.
- Webcam images keep their original format and are not cropped.

## Consequences

Every change has to be checked in two sizes, 1920 × 1080 and 1080 × 1920. Text gets smaller on
small displays and larger on large ones.
