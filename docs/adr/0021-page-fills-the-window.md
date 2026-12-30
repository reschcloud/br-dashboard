# 0021 – Die Seite füllt jedes Fenster

- Status: angenommen
- Datum: 2026-12-30

Ersetzt ADR 0009.

## Kontext

Die Seite hatte immer 16:9 oder 9:16. Andere Geräte im Netz öffnen sie jetzt ebenfalls (ADR 0017), zum
Beispiel mit 21:9. Dort blieben breite Ränder leer.

## Entscheidung

- Die Seite passt sich der Form des Fensters an und füllt es aus.
- Wandbildschirm im Querformat ab 1500 × 850 px, im Hochformat ab 850 × 1500 px, im Kiosk immer: Alles
  steht ohne Scrollen auf einem Bildschirm. Der Platz entspricht mindestens 1920 × 1080 oder
  1080 × 1920 px. Dafür wird die Schrift mit dem Fenster größer oder kleiner.
- Ab einem Verhältnis von 2,2 zu 1 stehen Lagebericht, Webcam, Schneehöhen und Stationen in 4 Spalten
  nebeneinander.
- Kleinere Fenster scrollen und behalten die normale Schriftgröße.
- Webcam-Bilder behalten ihr Originalformat und werden nicht beschnitten.

## Folgen

Jede Änderung ist in 16:9, 19:9, 21:9 und 9:16 zu prüfen, dazu kurz bei 390 px Breite.

## Verworfene Alternativen

- **Festes Format mit Rand** – die vorherige Lösung, verschenkt Platz.
- **Feste Schriftgröße** – auf einem 4K-Bildschirm zu klein, auf kleinen Bildschirmen passt nicht alles.
