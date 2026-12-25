# 0003 – Install and update with the shared setup.sh contract

- Status: accepted
- Date: 2026-12-25

## Context

Operators run several reschcloud apps. If each app is installed and updated differently,
they need to look up every step, and mistakes happen during updates (stale images, missing
`.env` keys, no backup).

## Decision

BR Dashboard follows the contract in STANDARD.md, section 3:

- Install with `curl -fsSL https://raw.githubusercontent.com/reschcloud/br-dashboard/main/setup.sh | sh`;
  then `./setup.sh update | rollback | status | backup` in the installation folder.
- No git on the server; the image version is pinned as `BRD_VERSION` in `.env`.
- `compose.yaml` with the service `app`, data under `./data`, healthcheck on `/healthz`.
- An update shows the upgrade notes of all skipped releases, makes a backup, merges new
  `.env` keys, renews `setup.sh` and waits for the app to be healthy; rollback restores the
  previous version with the data from before the update.
- The app has no secrets and no database. `data/` contains only fetched public data.
- Until the backend exists (ADR 0006), an installation without a checkout shows no data. The
  first release therefore waits for the backend.

## Consequences

`compose.yaml`, `.env.example` and `setup.sh` are part of every release and must work for
upgrades from older releases. Changes that need action from operators go into the upgrade
notes.
