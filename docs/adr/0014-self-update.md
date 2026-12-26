# 0014 – Die App aktualisiert sich nachts selbst

- Status: angenommen
- Datum: 2026-12-26

Ergänzt ADR 0004: „Nichts wird automatisch installiert“ gilt nur noch, solange der Schalter aus ist.
Ergänzt ADR 0011: Die Seite kann über den Fetcher die Schalter für Updates ändern, sonst nichts.

**Ausdrückliche Ausnahme vom Projektstandard:** STANDARD.md, Abschnitt 4, schließt automatische Updates
aus. BR Dashboard installiert neue Releases trotzdem selbst, und zwar in der Vorgabe.

## Kontext

Der Infoscreen läuft ohne Bedienung. Ein Update braucht bisher SSH und `./setup.sh update`, also
bleiben Korrekturen liegen. `pishow` aktualisiert sich ebenfalls selbst, dort aber erst nach dem
Einschalten. Ein Infoscreen, den niemand bedient, soll ohne diesen Schritt aktuell bleiben.

Ein Container kann sich nicht selbst ersetzen. Mit Zugriff auf Docker hätte er root-Rechte auf dem Host.

## Entscheidung

- Schalter „Neue Releases automatisch installieren“ in den Einstellungen der Seite, Vorgabe: ein. Er gilt
  für die Installation, nicht für den Browser, und steht in `data/settings.json`.
- nginx reicht nur `/api/settings` an den Fetcher weiter, über den Socket `data/api.sock`. Der Fetcher
  nimmt nur `auto_update` und `os_update` mit `true` oder `false` als `application/json` an. So kann keine fremde Website den
  Schalter ändern. `app` bindet `data/` weiter nur lesend ein.
- `./setup.sh autoupdate` richtet einen systemd-Timer auf dem Host ein, `setup.sh` fragt bei der
  Installation danach (Vorgabe: ja). Ohne den Timer aktualisiert sich nichts. Der Timer startet jede Nacht zwischen 3 und 4 Uhr `setup.sh autoupdate run` als root.
- Ist der Schalter ein und ein neueres Release da, lädt der Lauf zuerst das Image. Schlägt das fehl,
  ändert er nichts und versucht es in der nächsten Nacht erneut. Dann führt er das normale
  `./setup.sh update` mit Backup, Gesundheitsprüfung und Rollback aus.
- Ein Update gilt erst als gelungen, wenn auch der Fetcher gesund ist. Das gilt auch für Updates von Hand.
- Nach einem Fehler oder einer Unterbrechung startet wieder die vorherige Version aus dem lokalen Image.
  Jedes Release wird nur einmal automatisch versucht.
- **Erst aufräumen, dann schreiben:** Jeder Lauf löscht zuerst abgebrochene Backups, überzählige Backups
  und alle Images dieser App außer dem installierten, auch wenn beide Schalter aus sind. Ein Update von
  Hand räumt ebenso auf. Images anderer Apps bleiben unberührt.
- Es bleiben höchstens 7 Backups. Das neueste Backup für den Rollback bleibt immer.
- Ist weniger als 1 GB frei, fällt das Update aus und steht als Warnung in den Einstellungen. Das zählt
  nicht als Versuch, in der nächsten Nacht folgt der nächste. Von Hand reichen 500 MB.
- Der Lauf meldet sein Ergebnis in `data/update.json`. Die Seite zeigt es in den Einstellungen. Ohne
  Timer und bei Entwicklungsständen ist der Schalter gesperrt.

## Folgen

- Die App hat keine Anmeldung: Wer die Seite öffnen kann, kann den Schalter ändern. Er kann aber nicht
  wählen, was installiert wird. Wer das nicht will, richtet den Timer nicht ein.
- Der Timer führt `setup.sh` aus dem Installationsordner als root aus. Wer dort schreiben darf, hat
  damit root-Rechte, wie schon bisher über `compose.yaml` und Docker.
- Niemand liest nachts die Hinweise zum Update. Ein Release muss ohne Handgriffe funktionieren.
- `autoupdate run` und die Schlüssel in `settings.json` müssen in allen künftigen Releases gleich bleiben.
- Installationen von vor 0.2.0 brauchen einmal `./setup.sh autoupdate`.

## Verworfene Alternativen

- **Watchtower oder Docker-Socket im Container** – root-Rechte für einen Container, kein Backup, kein
  Rollback.
- **Schalter in `.env`** – braucht SSH, der Schalter soll in den Einstellungen stehen.
- **Port statt Socket** – nginx startet nicht, wenn der Name des Fetchers noch unbekannt ist.
- **Vorgabe „aus“ wie bei `pishow`** – der Schalter bliebe auf einem Infoscreen meist unentdeckt.
- **Update sofort beim Erscheinen** – der Bildschirm wäre tagsüber kurz ohne Bild.
