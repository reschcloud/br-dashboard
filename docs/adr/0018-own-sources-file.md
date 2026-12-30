# 0018 – Webcams kommen von der Seite der Gemeindealpe, eigene aus `data/sources.toml`

- Status: angenommen
- Datum: 2026-12-30

## Kontext

Die Adressen der Webcams standen nur im Code. Ändert die Gemeindealpe ihre Kameras, brauchte es ein neues
Release. Außerdem wollen Betreiber zusätzliche Webcams einbinden. Updates dürfen diese nicht überschreiben.

## Entscheidung

- Der Fetcher liest bei jedem Abruf die Kameras von `gemeindealpe.at/webcams`. Es zählen nur Bilder von
  `*.noevog.at` mit `/Kamerastream/` in der Adresse. Neue Kameras erscheinen mit dem Namen von dort,
  entfernte verschwinden samt Bild.
- Antwortet die Seite nicht oder nennt sie keine Kamera, gilt die letzte Liste, nach einem Start die
  eingebaute. Der Hüttenkogel bleibt fest eingebaut.
- Der Fetcher liest beim Start `data/sources.toml`. `[webcams]` ergänzt die Kameras. `bulletin` und
  `stations` ersetzen die eingebaute Quelle, falls sich deren Adresse ändert.
- Der Fetcher legt daneben die Vorlage `sources.example.toml` ab und
  erneuert sie nach einem Update. `sources.toml` selbst schreibt er nie.
- Ein Fehler in der Datei hält die App nicht an: Unbrauchbares wird übersprungen und steht im
  Log.
- Erlaubt sind `http` und `https`, auch Kameras im Heimnetz, höchstens 15 eigene Webcams.
- Eine Webcam muss ein JPEG mit Zeitangabe (`Last-Modified`) liefern. Sonst ist das Alter unbekannt, und
  ihr Bild erscheint nicht (ADR 0010).
- Name und Host einer eigenen Webcam stehen in `snapshot.json`. Die Fußzeile nennt die Hosts als Quelle.
  Die ganze Adresse bleibt auf dem Server, denn sie kann einen Zugangsschlüssel enthalten.

## Folgen

- Baut die Gemeindealpe ihre Seite oder ihren Bildserver grundlegend um, bleibt die letzte Liste. Dann
  braucht es weiter ein neues Release.
- Die Datei liegt in `data/` und ist daher im Backup. Ein Rollback holt den Stand von vor dem Update.
- Für die Rechte an eigenen Quellen ist der Betreiber verantwortlich.
- Region und Umkreis bleiben fest. Lagebericht und Stationen brauchen das Format der eingebauten Quellen.

## Verworfene Alternativen

- **Eigene Liste ersetzt die eingebaute** – sie bekäme Änderungen der Gemeindealpe nicht mit.
- **Adressen in `.env`** – Listen mit Namen sind dort unlesbar.
- **JSON** – keine Kommentare, ein fehlendes Komma macht die Datei ungültig.
- **Bearbeiten in der Seite** – ohne Anmeldung könnte jeder im Netz den Server beliebige Adressen abrufen
  lassen.
