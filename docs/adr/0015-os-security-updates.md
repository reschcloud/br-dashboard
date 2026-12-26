# 0015 – Das Gerät installiert Sicherheitsupdates des Systems nachts selbst

- Status: angenommen
- Datum: 2026-12-26

## Kontext

Auf dem Infoscreen meldet sich monatelang niemand an. Dem Betriebssystem fehlen dann
Sicherheitsupdates. `pishow` löst das mit `unattended-upgrades` und einem Schalter in den Einstellungen
(dort ADR 0009). Hier läuft die App in Containern und hat keine Rechte auf dem Host.

## Entscheidung

- Schalter „Sicherheitsupdates des Systems installieren“ in den Einstellungen der Seite, Vorgabe: ein.
- Der Timer aus ADR 0014 führt nachts zuerst `unattended-upgrade` aus, danach das Update der App. Ein
  Fehler beim System hält das Update der App nicht auf.
- `./setup.sh autoupdate` installiert das Paket `unattended-upgrades`, falls es fehlt, mit
  ausgeschaltetem eigenem Zeitplan. Eine vorhandene Konfiguration bleibt unverändert.
- Es gelten die Vorgaben von Debian: nur Sicherheitsupdates, kein automatischer Neustart des Geräts. Ist
  ein Neustart nötig, steht das in den Einstellungen.
- Vor und nach jeder Installation löscht der Lauf die heruntergeladenen Pakete (`apt-get clean`), ebenso
  der Anzeigeteil. Ist weniger als 1 GB frei, fallen die Sicherheitsupdates aus.
- Haben sich Pakete geändert, startet der Anzeigeteil neu, damit der Browser die neuen Dateien nutzt.
- Das Ergebnis steht in `data/os-update.json`. Ohne `apt` ist der Schalter gesperrt.

## Folgen

- Kernel und Firmware aus dem Archiv von Raspberry Pi brauchen weiter `sudo apt full-upgrade`.
- Hat der Betreiber `unattended-upgrades` schon selbst eingeschaltet, läuft es auch dann, wenn der
  Schalter der Seite aus ist.
- Ein Stromausfall während der Installation von Paketen kann das System beschädigen, wie bei einem
  Update von Hand.

## Verworfene Alternativen

- **Zeitplan von Debian ein- und ausschalten** – ändert die Konfiguration des Hosts, und die Seite wüsste
  das Ergebnis nicht.
- **Alle Updates installieren** – dauert länger und ändert mehr, als ohne Aufsicht sinnvoll ist.
- **Automatischer Neustart** – der Bildschirm wäre ohne Vorwarnung dunkel.
