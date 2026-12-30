# 0019 – Telegram meldet Probleme, die Zugangsdaten stehen in `.env`

- Status: angenommen
- Datum: 2026-12-30

## Kontext

Das Gerät läuft unbeaufsichtigt. Fällt eine Quelle oder ein Update aus, sieht das nur, wer vor dem
Bildschirm steht. Der Projektstandard (Abschnitt 12) sieht dafür Telegram vor. Die Seite hat keine
Anmeldung.

## Entscheidung

- Bot-Token und Chat-IDs stehen in `.env`. Ohne beide sendet die App nichts. `BRD_TELEGRAM=off` schaltet
  die Meldungen aus.
- Der Fetcher prüft jede Minute und meldet:

| Problem | Status |
|---|---|
| Lagebericht, Stationswerte oder alle Webcams veraltet oder ohne Daten (Grenzen aus ADR 0010) | ❌ |
| einzelne Webcam ohne aktuelles Bild | ⚠️ |
| Update der App oder Sicherheitsupdates fehlgeschlagen | ❌ |
| zu wenig Speicherplatz, Neustart des Geräts nötig | ⚠️ |

- Ein Problem muss 30 Minuten bestehen. Es wird einmal gemeldet, sein Ende ebenso (✅). `data/notified.json`
  merkt sich gemeldete Probleme über einen Neustart hinweg.
- Kommt eine Meldung nicht an, versucht die App es erneut, höchstens stündlich.
- Format und Sprache (Englisch) folgen dem Projektstandard. In der ersten Zeile steht `BRD_NAME`, sonst
  der Name des Geräts. Dafür nutzt der Fetcher `uts: host`.
- Der Token erscheint nie in Seite, Log oder Fehlertext. Fehler nennen nur HTTP-Status oder Art.
- `python3 -m backend --test-telegram` sendet eine Testnachricht.

## Folgen

- Fallen Strom, Internet oder das ganze Gerät aus, kommt keine Meldung. Das kann nur ein Dienst von außen.
- Dunkle Bildschirme meldet die App nicht: Der Anzeigeteil läuft außerhalb des Containers (ADR 0012).
- Backups enthalten `.env` und damit den Token. Sie sind nur für den Besitzer lesbar.
- Einzelne veraltete Stationen meldet die App nicht, einige liefern oft tagelang nichts.

## Verworfene Alternativen

- **Token und Testknopf in den Einstellungen der Seite** – so sieht es der Standard für Apps mit Anmeldung
  vor. Hier könnte jeder im Netz den Bot umstellen oder Nachrichten auslösen.
- **Meldung bei jedem fehlgeschlagenen Abruf** – zu viele Nachrichten, die meisten erledigen sich selbst.
