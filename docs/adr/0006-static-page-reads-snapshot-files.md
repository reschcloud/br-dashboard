# 0006 – A static page reads snapshot files from `data/`

- Status: accepted
- Date: 2026-12-25

## Context

The dashboard combines three public sources. The browser must not load from third parties
(STANDARD.md, section 11), and the webcam server sends no CORS headers. The app runs on a
Raspberry Pi. The design should be tried out before the backend is built.

## Decision

- The page (`web/`) is static: HTML, CSS and JavaScript modules, no build step, no framework.
- It reads only `data/snapshot.json` and `data/webcams/*.jpg`.
  These files are the interface between the page and whatever fetches the data.
- `scripts/snapshot.py` writes them once per call. It is a stand-in for the backend.
- A source that fails keeps its previous data and is marked `ok: false`. Files are replaced
  atomically.
- The container has nginx only. It mounts `data/` read-only and serves only these files.

## Consequences

The backend can replace the script without changes to the page. Until then nothing fetches
on its own: the page checks for new files every minute, but the script must run. The fetched
files, including the webcam images, stay out of Git.

## Alternatives considered

- **The browser asks the sources directly** – violates the network rule, does not work for
  the webcams, and every display would load the sources.
- **Backend first** – the layout decides which data the backend needs.
