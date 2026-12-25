# 0005 – Follow the shared design principles

- Status: accepted
- Date: 2026-12-25

## Context

The reschcloud apps share users. A shared visual language and shared interaction rules
make each app easier to learn and save design work.

## Decision

- The UI follows DESIGN.md of the project template
  (<https://github.com/reschcloud/project-template/blob/main/DESIGN.md>): calm main view,
  one text size, one accent, status colors only for state, Auto/Light/Dark, Material
  Design Icons as the icon set (shipped as inline SVG), no third-party resources, German
  and English.
- Deviations of this app:
  - A second text size, `--fs-key: 30px`, for key figures and danger levels only. Reason: they
    must be readable from a distance on a wall display.
  - The colors of the European avalanche danger scale (`--dl1` to `--dl5`) are fixed by the
    warning services and the same in both themes. The level number is always next to the color.
  - Old data gets a filled red banner and a red frame instead of the quiet badge. Reason: nobody
    may take old avalanche or weather data for current data.
  - The bulletin text gets smaller (down to 10px) until it fits its card (ADR 0007).
  - Avalanche problems use MDI icons: the official pictograms are CC BY-ND.

## Consequences

New UI elements use the existing tokens; a new color needs a token for both themes.
