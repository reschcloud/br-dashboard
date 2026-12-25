# 0007 – Unattended operation on one screen, current state only

- Status: accepted
- Date: 2026-12-25

## Context

The dashboard runs on a display without a keyboard or mouse. Nobody scrolls, opens details or
notices quietly that the data has stopped.

## Decision

- From 1500 × 850 px the page fits the screen without scrolling. Smaller windows scroll.
- The page shows the current state only: no history, no forecast charts.
- The bulletin text is always open and shrinks to fit. Webcams change by themselves.
- Data older than the limit (bulletin 24 h, stations 2 h) gets a red banner, tag or frame.
- The page tries again when the server is not there, and reloads when `version.json` changes.
- Settings are made once and stay in cookies; an open settings dialog closes after a minute.

## Consequences

Every new element must fit at 1920 × 1080 and work without a pointer. Browsers limit cookies to
400 days; the page renews them at every start. A kiosk browser must keep its profile.

## Alternatives considered

- **Settings on the server** – the same for all displays, but needs the backend. Possible later.
