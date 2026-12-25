# 0010 – Never show old data, only a warning

- Status: accepted
- Date: 2026-12-25

**Important: this is a safety rule. It has priority over layout and completeness.**

Replaces one point of ADR 0007: old data no longer stays visible next to a red mark.

## Context

People may decide on a tour with the values on this screen. Old avalanche or weather data can be
dangerously wrong. A mark next to the old value is not enough: from a distance, people read the
large number and not the mark.

## Decision

- Data older than its limit is not shown. A red warning with the age takes its place.
- Limits: bulletin 24 h after publication, station values 2 h, webcam images 2 h. Data without
  a time counts as old.
- Bulletin and station tiles show only the warning. In the tables, an old station keeps its name
  and position and shows the warning, but no measured values. In the webcam rotation, the
  warning replaces the image.
- The page checks the age against the current time every minute, also when the server is not
  reachable. Data therefore disappears without a new fetch.
- The rule applies to every new element, including tooltips and notifications.

## Consequences

If a source fails, parts of the screen show nothing but warnings. This is intended: no data is
better than wrong data. The clock of the display must be correct.

## Alternatives considered

- **Old data with a red mark** – the previous solution; the old values stay readable and can be
  taken for current ones.
- **Hide old data without a warning** – nobody would notice the failure.
