# 0007 – Unbeaufsichtigter Betrieb auf einem Bildschirm, nur der aktuelle Stand

- Status: angenommen
- Datum: 2026-12-25

## Kontext

Das Dashboard läuft auf einem Bildschirm ohne Tastatur und Maus. Niemand scrollt, öffnet Details oder
bemerkt, dass die Daten still stehen geblieben sind.

## Entscheidung

- Ab 1500 × 850 px passt die Seite ohne Scrollen auf den Bildschirm. Kleinere Fenster scrollen.
- Die Seite zeigt nur den aktuellen Stand: keinen Verlauf, keine Vorhersagediagramme.
- Der Text des Lageberichts ist immer offen und wird kleiner, bis er passt. Webcams wechseln von
  selbst.
- Daten über der Altersgrenze (Lagebericht 24 h, Stationen 2 h) erhalten ein rotes Band, eine
  Markierung oder einen Rahmen.
- Die Seite versucht es erneut, wenn der Server fehlt, und lädt neu, wenn sich `version.json` ändert.
- Einstellungen werden einmal gemacht und bleiben in Cookies. Ein offener Einstellungsdialog schließt
  sich nach einer Minute.

## Folgen

Jedes neue Element muss bei 1920 × 1080 passen und ohne Zeigegerät funktionieren. Browser begrenzen
Cookies auf 400 Tage, die Seite erneuert sie bei jedem Start. Ein Kiosk-Browser muss sein Profil
behalten.

## Verworfene Alternativen

- **Einstellungen auf dem Server** – gleich für alle Bildschirme, braucht aber das Backend. Später
  möglich.
