# 0009 – Festes Seitenformat 16:9 oder 9:16 auf dem Wandbildschirm

- Status: ersetzt durch 0021
- Datum: 2026-12-25

## Kontext

Die Seite läuft im Vollbild auf einem privaten Infoscreen. Der Bildschirm hat immer 16:9, kann aber
quer oder hochkant hängen. Das Layout für einen Bildschirm (ADR 0007) füllte bisher jedes Fenster,
gleich welcher Form, und hatte keine Fassung für das Hochformat.

## Entscheidung

- Querformat, ab 1500 × 850 px: Die Seite ist mit 1920 × 1080 px aufgebaut.
- Hochformat, ab 850 × 1500 px: Die Seite ist mit 1080 × 1920 px aufgebaut und hat eine eigene
  Reihenfolge der Karten. Die Ausrichtung des Fensters wählt das Layout, es gibt keine Einstellung.
- Die Seite wird als Ganzes auf die größte Fläche skaliert, die ins Fenster passt, und zentriert. Auf
  einem 16:9-Bildschirm füllt sie ihn aus. Sonst zeigt der Rest die Hintergrundfarbe.
- Kleinere Fenster, zum Beispiel auf Telefonen, behalten das scrollende Layout.
- Webcam-Bilder behalten ihr Originalformat und werden nicht beschnitten.

## Folgen

Jede Änderung ist in 2 Größen zu prüfen: 1920 × 1080 und 1080 × 1920. Text wird auf kleinen
Bildschirmen kleiner und auf großen größer.
