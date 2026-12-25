# 0005 – Gemeinsame Gestaltungsgrundsätze

- Status: angenommen
- Datum: 2026-12-25

## Kontext

Die reschcloud-Apps haben gemeinsame Nutzer. Eine gemeinsame Bildsprache und gemeinsame
Bedienregeln machen jede App leichter erlernbar und sparen Gestaltungsarbeit.

## Entscheidung

- Die Oberfläche folgt DESIGN.md der Projektvorlage: ruhige Hauptansicht, eine Schriftgröße, eine
  Akzentfarbe, Statusfarben nur für Zustände, Automatisch/Hell/Dunkel, Material Design Icons als
  mitgeliefertes Inline-SVG, keine fremden Ressourcen, Deutsch und Englisch.
- Abweichungen dieser App:
  - Eine zweite Schriftgröße, `--fs-key: 30px`, nur für Kennzahlen und Gefahrenstufen. Grund: Sie
    müssen auf einem Wandbildschirm aus der Entfernung lesbar sein.
  - Die Farben der europäischen Lawinengefahrenskala (`--dl1` bis `--dl5`) geben die Warndienste vor.
    Sie sind in beiden Darstellungen gleich. Die Zahl der Stufe steht immer neben der Farbe.
  - Veraltete Daten erhalten ein gefülltes rotes Band und einen roten Rahmen statt des ruhigen
    Abzeichens. Grund: Niemand darf alte Lawinen- oder Wetterdaten für aktuelle halten.
  - Der Text des Lageberichts wird kleiner (bis 10px), bis er in seine Karte passt (ADR 0007).
  - Lawinenprobleme nutzen MDI-Icons: Die offiziellen Piktogramme stehen unter CC BY-ND.

## Folgen

Neue Elemente nutzen die vorhandenen Tokens. Eine neue Farbe braucht ein Token für beide
Darstellungen.
