# 0004 – Detect new releases and inform the user

- Status: accepted
- Date: 2026-12-25

## Context

Self-hosted apps are rarely updated if nobody notices new releases. An automatic update
would be convenient but takes control away from the operator and can break an
installation unattended.

## Decision

BR Dashboard follows STANDARD.md, section 4:

- At most once every 24 hours it asks
  `https://api.github.com/repos/reschcloud/br-dashboard/releases/latest`
  (on the server). Timeout 5 s; offline it stays silent.
- It sends nothing except the standard headers and `User-Agent: br-dashboard/<version>`.
- Off switch: `BRD_UPDATE_CHECK=false`.
- The installed version is always shown in the footer. A newer release adds a dot there and
  a hint with a link to the release notes and the command `./setup.sh update`. The hint can
  be dismissed per version.
- Development builds (no `X.Y.Z` version) do not check. Nothing is installed automatically.

## Consequences

The check needs the backend and is not implemented yet (docs/backlog.md). `BRD_UPDATE_CHECK`
comes into `.env.example` together with it. The footer already shows the version.

The release workflow must publish the GitHub release only after the artifacts exist.

## Alternatives considered

- **Automatic updates** (Watchtower and similar) – unattended schema migrations and no
  backup before the update.
- **No check** – operators miss security fixes.
