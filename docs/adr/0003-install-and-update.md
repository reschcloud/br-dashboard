# 0003 – Installation und Update nach dem gemeinsamen setup.sh-Vertrag

- Status: angenommen
- Datum: 2026-12-25

## Kontext

Betreiber nutzen mehrere reschcloud-Apps. Läuft die Installation oder das Update jeder App anders,
muss man jeden Schritt nachschlagen, und beim Update passieren Fehler (alte Images, fehlende
`.env`-Schlüssel, kein Backup).

## Entscheidung

BR Dashboard folgt dem Vertrag in STANDARD.md, Abschnitt 3:

- Installation mit
  `curl -fsSL https://raw.githubusercontent.com/reschcloud/br-dashboard/main/setup.sh | sh`, danach
  `./setup.sh update | rollback | status | backup` im Installationsordner.
- Kein Git auf dem Server. Die Version des Images steht fest als `BRD_VERSION` in `.env`.
- `compose.yaml` mit dem Dienst `app`, Daten unter `./data`, Healthcheck auf `/healthz`.
- Ein Update zeigt die Hinweise aller übersprungenen Releases, macht ein Backup, ergänzt neue
  `.env`-Schlüssel, erneuert `setup.sh` und wartet, bis die App gesund ist. Ein Rollback stellt die
  vorherige Version mit den Daten von vor dem Update wieder her.
- Die App hat keine Geheimnisse und keine Datenbank. `data/` enthält nur abgerufene öffentliche Daten.
- Bis das Backend existiert (ADR 0006), zeigt eine Installation ohne Checkout keine Daten. Das erste
  Release wartet daher auf das Backend.

## Folgen

`compose.yaml`, `.env.example` und `setup.sh` gehören zu jedem Release und müssen auch beim Update
von älteren Releases funktionieren. Änderungen, bei denen Betreiber handeln müssen, stehen in den
Update-Hinweisen.
