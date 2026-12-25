# BR Dashboard

BR Dashboard shows the current avalanche danger, station values, snow heights and webcams around Mitterbach am Erlaufsee on one screen.

![Dashboard with three station tiles, avalanche bulletin, webcam placeholder, snow heights and station table](docs/screenshots/main.png)

> **Preview:** there is no release and no backend yet. A script fetches the data once per
> call (see [Development](#development)). The install and update commands work from the first
> release.

## Quickstart

You need a Linux server (amd64 or arm64) with Docker and the Compose plugin. If Docker is
missing, the script offers to install it.

```sh
curl -fsSL https://raw.githubusercontent.com/reschcloud/br-dashboard/main/setup.sh | sh
```

The script creates the folder `br-dashboard`, creates `.env`, starts the latest release
and shows the address. Then open
`http://<server>:8020`.

**Update** – in the installation folder: `./setup.sh update` (details: [Update](#update)).

**Uninstall** – in the installation folder: `./setup.sh uninstall`. It stops and removes the
app and asks before it deletes `data/`, `.env` and `backups/`; then delete the folder.

## Update

In the installation folder:

```sh
./setup.sh update
```

Before an update, `setup.sh` shows the upgrade notes and makes a backup; if
something goes wrong, `./setup.sh rollback` returns to the previous version and its data.

## Features

- Runs without operation: one screen in 16:9 or 9:16 (from 1500 × 850 or 850 × 1500 px), no scrolling, new data every minute
- Avalanche bulletin for the Ybbstaler Alpen: levels, problems, aspects and the full text; a long text scrolls slowly by itself
- 3 equal tiles with the current values of any of the stations within 20 km
- Snow heights and new snow in comparison, table of all stations
- Webcams of the Gemeindealpe and the Hüttenkogel, one at a time; the interval can be set (5 to 60 seconds)
- No old data: a red warning replaces the bulletin after 24 hours, station values and webcam images after 2 hours
- German and English; light and dark theme

The browser keeps the stations, the interval and the language in cookies for 400 days and
renews them at every start.

## Configuration

All settings are in `.env`; [`.env.example`](.env.example) explains each one. After a
change: `docker compose up -d`.

| Variable | Default | Meaning |
|---|---|---|
| `BRD_VERSION` | set by `setup.sh` | installed release |
| `BRD_PORT` | `8020` | published port |
| `BRD_BIND` | `127.0.0.1` | published address; `0.0.0.0` exposes the app directly |

## Operation

### Commands

```sh
./setup.sh status          # containers, health, installed and latest version
./setup.sh update [X.Y.Z]  # update to the latest or a given release
./setup.sh rollback        # previous version and the data from before the last update
./setup.sh backup          # backup of data/, .env and compose.yaml into backups/
./setup.sh help
```

Without the script:

```sh
# in .env: BRD_VERSION=X.Y.Z
docker compose pull && docker compose up -d
```

Local changes to the compose setup go into `compose.override.yaml`; updates never touch it.

### Reverse proxy and TLS

Run the app behind a reverse proxy with a certificate. Example for **Caddy**:

```
br-dashboard.example.org {
    reverse_proxy 127.0.0.1:8020
}
```

### Backup and restore

`./setup.sh backup` writes `backups/<app>-<timestamp>.tar.gz` with `data/`, `.env` and
`compose.yaml`. Copy it to another system as well. Restore on a new server: install, stop
with `docker compose down`, unpack the archive in the installation folder, start with
`docker compose up -d`.

### Troubleshooting

```sh
docker compose ps
docker compose logs --tail 100 app
```

## Development

Instructions for development and for coding agents are in [AGENTS.md](AGENTS.md),
decisions with their reasons in [docs/adr/](docs/adr/README.md).

```sh
git clone https://github.com/reschcloud/br-dashboard.git
cd br-dashboard
sed 's/^BRD_VERSION=.*/BRD_VERSION=dev/' .env.example > .env
python3 scripts/snapshot.py      # fetch the data into data/; repeat for new data
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
```

Then open <http://127.0.0.1:8020>.

## License

BR Dashboard is licensed under the [European Union Public Licence 1.2](LICENSE)
(EUPL-1.2). Third-party components and their licenses are listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
