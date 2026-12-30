# 0020 – Eine Leiste am unteren Rand, eigenes Logo, Quellenangaben klein

- Status: angenommen
- Datum: 2026-12-30

Ergänzt ADR 0005.

## Kontext

Titelleiste und Fußzeile brauchten zusammen etwa 90 px Höhe. Der Platz fehlt dem Lagebericht und den
Webcams. Betreiber wollen ihr Logo zeigen.

## Entscheidung

- Es gibt keine Titelleiste. Eine Leiste am unteren Rand enthält Logo, Name, Zustand, Quellenangaben,
  Adresse, Version und Einstellungen.
- Quellenangaben und Version haben 10px (`--fs-fine`), Einheiten in Tabellenköpfen 12px. Das sind Ausnahmen
  von der einen Schriftgröße. Alle anderen Texte bleiben bei 15px.
- Der Name ist `BRD_NAME` aus `.env`, wie in den Telegram-Nachrichten (ADR 0019). Ist er leer, steht der
  Ortsname da.
- Liegt in `data/` eine Datei `logo.svg`, `logo.png`, `logo.webp` oder `logo.jpg`, steht sie vor dem Namen.
  Gibt es mehrere, zählt die erste in dieser Reihenfolge. Der Fetcher trägt sie in `snapshot.json` ein.
- Lässt sich das Logo nicht laden, steht nur der Name da.

## Folgen

- Die Quellenangaben sind nur aus der Nähe lesbar. Für die Namensnennung (CC BY 4.0) reicht das.
- Auf Telefonen stehen Zustand und Einstellungen am Ende der Seite. Die Warnung vor veralteten Daten steht
  weiter in jeder Karte (ADR 0010).
- Das Logo ist gleich für helle und dunkle Darstellung und liegt im Backup.

## Verworfene Alternativen

- **Logo in den Einstellungen hochladen** – ohne Anmeldung könnte jeder im Netz es ändern.
