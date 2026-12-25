# 0010 – Nie veraltete Daten zeigen, nur eine Warnung

- Status: angenommen
- Datum: 2026-12-25

**Wichtig: Dies ist eine Sicherheitsregel. Sie hat Vorrang vor Layout und Vollständigkeit.**

Ersetzt einen Punkt von ADR 0007: Veraltete Daten bleiben nicht mehr neben einer roten Markierung
sichtbar.

## Kontext

Menschen entscheiden eventuell anhand der Werte auf diesem Bildschirm über eine Tour. Alte Lawinen-
oder Wetterdaten können gefährlich falsch sein. Eine Markierung neben dem alten Wert reicht nicht:
Aus der Entfernung liest man die große Zahl und nicht die Markierung.

## Entscheidung

- Daten über ihrer Altersgrenze werden nicht gezeigt. An ihre Stelle tritt eine rote Warnung mit dem
  Alter.
- Grenzen: Lagebericht 24 h nach der Veröffentlichung, Stationswerte 2 h, Webcam-Bilder 2 h. Daten
  ohne lesbare Zeitangabe gelten als veraltet.
- Liegt die Zeit der Daten in der Zukunft, stimmt eine Uhr nicht, und das Alter ist unbekannt. Solche
  Daten gelten als veraltet (Toleranz 15 Minuten, beim Lagebericht 3 Stunden).
- Nach einem Start veröffentlicht der Fetcher nur Daten, die er selbst geholt hat. Grund: Der Raspberry
  Pi hat keine Uhr mit Batterie. Nach einem Stromausfall sähen gespeicherte Daten aktuell aus.
- Ein Fehler beim Zeichnen einer Karte leert diese Karte und lässt die anderen weiterlaufen.
- Lagebericht und Stationskacheln zeigen nur die Warnung. In den Tabellen behält eine Station mit
  veralteten Daten Namen und Lage und zeigt die Warnung, aber keine Messwerte. Im Webcam-Wechsel
  ersetzt die Warnung das Bild.
- Die Seite prüft das Alter jede Minute gegen die aktuelle Zeit, auch wenn der Server nicht
  erreichbar ist. Daten verschwinden also auch ohne neuen Abruf.
- Das Wort der Warnung nutzt die große Schrift `--fs-key` (Ergänzung zu ADR 0005).
- Die Regel gilt für jedes neue Element, auch für Tooltips und Benachrichtigungen.

## Folgen

Fällt eine Quelle aus, zeigen Teile des Bildschirms nur Warnungen. Das ist gewollt: Keine Daten sind
besser als falsche. Die Uhr des Anzeigegeräts muss stimmen.

## Verworfene Alternativen

- **Alte Daten mit roter Markierung** – die vorherige Lösung. Die alten Werte bleiben lesbar und können
  für aktuelle gehalten werden.
- **Alte Daten ohne Warnung ausblenden** – niemand würde den Ausfall bemerken.
