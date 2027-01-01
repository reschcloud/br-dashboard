# 0022 – Die Auswahl der Stationen gilt für alle Bildschirme

- Status: angenommen
- Datum: 2027-01-01

Ergänzt ADR 0007: Diese Einstellung liegt auf dem Server, nicht im Cookie. Ergänzt ADR 0014: Die Seite
kann neben den Schaltern für Updates auch die Stationen ändern. Ergänzt ADR 0012: Stationen sind nicht
mehr pro Bildschirm einstellbar.

## Kontext

Jeder Browser hatte eine eigene Auswahl in einem Cookie. Wer am Telefon eine andere Station wählte,
änderte den Infoscreen nicht. Die Auswahllisten standen in den Kacheln, obwohl sie am Infoscreen niemand
bedient.

## Entscheidung

- Die Stationen der 3 Kacheln stehen in den Einstellungen und gelten für die Installation.
- Sie liegen als `stations` in `data/settings.json`. Der Fetcher nimmt über `/api/settings` genau 3 IDs mit
  höchstens 40 Zeichen an.
- Ohne Auswahl gelten die 3 Vorgaben in `web/app.js`.
- Alle Seiten lesen die Auswahl jede Minute. Antwortet der Fetcher nicht, bleibt die letzte Auswahl, und
  die Listen sind gesperrt.
- Der Name der Station ist die Überschrift ihrer Kachel.
- Alte Cookies und `BRD_KIOSK_STATIONS` haben keine Wirkung mehr.
- Darstellung, Sprache und Webcam-Wechsel bleiben pro Gerät.

## Folgen

- Die App hat keine Anmeldung: Wer die Seite öffnen kann, ändert die Stationen für alle.
- Nach dem Update gelten die Vorgaben, bis jemand die Stationen einmal auswählt.
- 2 Bildschirme an einem Gerät zeigen dieselben Stationen.

## Verworfene Alternativen

- **Cookies übernehmen** – bei mehreren Geräten ist unklar, welche Auswahl gilt.
- **Auswahl in `.env`** – braucht SSH und einen Neustart.
- **Abweichung pro Bildschirm behalten** – dann wäre die Auswahl wieder nicht überall gleich.
