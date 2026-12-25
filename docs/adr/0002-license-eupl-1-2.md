# 0002 – Lizenz EUPL-1.2

- Status: angenommen
- Datum: 2026-12-25

## Kontext

Alle reschcloud-Apps nutzen dieselbe Lizenz, damit Code zwischen ihnen wandern kann. Die Lizenz
soll Copyleft haben (Änderungen bleiben offen, auch bei Nutzung über ein Netz), in allen
EU-Sprachen rechtsgültig sein und zu verbreiteten Open-Source-Lizenzen passen.

## Entscheidung

- BR Dashboard steht unter der EUPL-1.2.
- `LICENSE` und `LICENSES/EUPL-1.2.txt` enthalten den vollen Text. Quelldateien tragen
  SPDX-Kopfzeilen. `REUSE.toml` deckt Dateien ohne Kopfzeile ab. Die CI führt `reuse lint` aus.
- Mitgelieferter fremder Code steht in `THIRD_PARTY_NOTICES.md`. Seine Lizenztexte sind Teil jedes
  Release-Artefakts.

## Folgen

Neue Abhängigkeiten müssen zur EUPL-1.2 passen. Das gilt für freizügige Lizenzen, LGPL, MPL und die
Lizenzen im Anhang der EUPL. Reiner GPL-Code kann nicht übernommen werden.

## Verworfene Alternativen

- **AGPL-3.0** – ähnliches Copyleft, aber nur ein englischer Lizenztext, und die Apps würden vom Rest
  der Organisation abweichen.
- **MIT** – kein Copyleft.
