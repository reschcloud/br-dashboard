# 0006 – Eine statische Seite liest Dateien aus `data/`

- Status: angenommen, ergänzt durch 0011
- Datum: 2026-12-25

## Kontext

Das Dashboard verbindet drei öffentliche Quellen. Der Browser darf nichts von Dritten laden
(STANDARD.md, Abschnitt 11), und der Webcam-Server sendet keine CORS-Kopfzeilen. Die App läuft auf
einem Raspberry Pi. Die Gestaltung soll vor dem Bau des Backends erprobt werden.

## Entscheidung

- Die Seite (`web/`) ist statisch: HTML, CSS und JavaScript-Module, kein Build-Schritt, kein
  Framework.
- Sie liest nur `data/snapshot.json` und `data/webcams/*.jpg`. Diese Dateien sind die Schnittstelle
  zwischen der Seite und dem Programm, das die Daten holt.
- `scripts/snapshot.py` schreibt sie einmal pro Aufruf. Das Skript vertritt das Backend.
- Eine Quelle, die ausfällt, behält ihre bisherigen Daten und wird mit `ok: false` markiert. Dateien
  werden atomar ersetzt.
- Der Container enthält nur nginx. Er bindet `data/` nur lesend ein und liefert nur diese Dateien aus.

## Folgen

Das Backend kann das Skript ersetzen, ohne dass sich die Seite ändert. Bis dahin holt nichts die Daten
von selbst: Die Seite sucht jede Minute nach neuen Dateien, aber das Skript muss laufen. Die
abgerufenen Dateien, auch die Webcam-Bilder, bleiben außerhalb von Git.

## Verworfene Alternativen

- **Der Browser fragt die Quellen direkt ab** – verletzt die Netzregel, funktioniert bei den Webcams
  nicht, und jeder Bildschirm würde die Quellen belasten.
- **Zuerst das Backend** – das Layout entscheidet, welche Daten das Backend braucht.
