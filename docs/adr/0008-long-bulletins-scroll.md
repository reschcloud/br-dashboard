# 0008 – Lange Lageberichte laufen von selbst durch

- Status: angenommen, ergänzt durch 0016
- Datum: 2026-12-25

Ersetzt einen Punkt von ADR 0005 und ADR 0007: Der Text des Lageberichts wird nicht mehr kleiner, bis
er passt. Alles andere darin gilt weiter.

## Kontext

Die Länge des Lageberichts ändert sich täglich. Text mit 10px ist aus der Entfernung nicht lesbar, und
am Wandbildschirm scrollt niemand.

## Entscheidung

- Der Text des Lageberichts hat immer die normale Größe. Zeilen haben höchstens etwa 70 Zeichen (am
  besten lesbar sind 45 bis 75). Im Hochformat stehen die Abschnitte in 2 Spalten.
- Auf dem Wandbildschirm wandert Text, der nicht passt, langsam nach oben, ruht am Ende und beginnt
  von vorn. Gefahrenstufen, Probleme und die Warnung bei veralteten Daten bleiben stehen.
- Der Text hält unter dem Mauszeiger nicht an: Ein liegen gebliebener Zeiger würde ihn für immer
  anhalten.
- Ist im System reduzierte Bewegung eingestellt, wechselt der Text seitenweise.

## Folgen

Wer liest, muss auf einen Teil des Textes eventuell warten. Kleinere Fenster zeigen den ganzen Text.

## Verworfene Alternativen

- **Kleinerer Text** – die vorherige Lösung, bei langen Berichten zu klein.
