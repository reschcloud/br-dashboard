# 0016 – Ein langer Text des Lageberichts läuft endlos um

- Status: angenommen
- Datum: 2026-12-26

Ersetzt einen Punkt von ADR 0008: Der Text ruht nicht mehr am Anfang und am Ende. Alles andere darin
gilt weiter.

## Kontext

Der Text stand am Anfang und am Ende je 10 Sekunden still und sprang dann zurück. Das wirkt wie eine
hängende Anzeige.

## Entscheidung

- Auf dem Wandbildschirm läuft ein Text, der nicht in das Feld passt, ohne Pause um. Passt er ganz
  hinein, steht er still.
- Auf das Ende folgt ohne Lücke wieder der Anfang. Eine Linie trennt beide.
- Die Seite hängt dafür Kopien des Textes an. Vorleseprogramme lesen nur die erste.
- Bei reduzierter Bewegung im System wechselt der Text weiter abschnittweise.
- Kleinere Fenster zeigen den ganzen Text ohne Bewegung. Dort scrollt man selbst.

## Folgen

Es gibt keine Stelle mehr, an der der Text zum Lesen ruht. Die Geschwindigkeit bleibt daher niedrig
(6 px pro Sekunde).

## Verworfene Alternativen

- **Auch kurze Texte bewegen** – sie sind ganz lesbar, die Bewegung stört nur.
