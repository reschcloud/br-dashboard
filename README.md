# BR Dashboard

BR Dashboard zeigt die aktuelle Lawinengefahr, Stationswerte, Schneehöhen und Webcams rund um Mitterbach am Erlaufsee auf einem Bildschirm.

![Dashboard mit drei Stationskacheln, Lagebericht, Platzhalter für die Webcam, Schneehöhen und Stationstabelle](docs/screenshots/main.png)

> **Nur für den privaten Betrieb.** Die App lädt Daten und Bilder von Dritten. Der Betreiber ist
> dafür verantwortlich, die Nutzungsrechte der Quellen einzuhalten:
> [Privater Betrieb und Nutzungsrechte](#privater-betrieb-und-nutzungsrechte).

## Schnellstart

Voraussetzung ist ein 64-Bit-Linux (amd64 oder arm64), zum Beispiel ein Raspberry Pi 4 oder 5 mit
Raspberry Pi OS Lite (64-Bit). Fehlt Docker, installiert das Skript es nach einer Rückfrage.

```sh
curl -fsSL https://raw.githubusercontent.com/reschcloud/br-dashboard/main/setup.sh | sh
```

Das Skript legt den Ordner `br-dashboard` und die Datei `.env` an, startet das neueste Release und
zeigt die Adresse. Es fragt, ob andere Geräte im Netz das Dashboard öffnen dürfen (Vorgabe: nein).
Auf einem Raspberry Pi bietet es an, das Dashboard auf den angeschlossenen Bildschirmen zu zeigen.
Danach `http://<server>:8020` öffnen, auf dem Gerät selbst `http://127.0.0.1:8020`.

**Update** – im Installationsordner: `./setup.sh update` (Einzelheiten: [Update](#update)).

**Deinstallation** – im Installationsordner: `./setup.sh uninstall`. Das Skript stoppt und entfernt
die App. Vor dem Löschen von `data/`, `.env` und `backups/` fragt es nach.

## Update

Im Installationsordner:

```sh
./setup.sh update
```

Vor dem Update zeigt `setup.sh` die Hinweise zum Update und macht ein Backup. Schlägt das Update fehl,
stellt `./setup.sh rollback` die vorherige Version und ihre Daten wieder her.

**Automatisch** – nachts, wenn der Timer bei der Installation eingerichtet wurde. Ausschalten in den
Einstellungen der Seite (Einzelheiten: [Automatische Updates](#automatische-updates)).

## Funktionen

- Betrieb ohne Bedienung: eine Seite in 16:9 oder 9:16 ohne Scrollen, jede Minute auf dem neuesten Stand
- Lagebericht für die Ybbstaler Alpen: Gefahrenstufen, Probleme, Expositionen und der volle Text. Ein
  langer Text läuft auf dem Infoscreen langsam und endlos um.
- 3 gleiche Kacheln mit den aktuellen Werten beliebiger Stationen im Umkreis von 20 km
- Schneehöhen und Neuschnee im Vergleich, Tabelle aller Stationen
- Webcams der Gemeindealpe und des Hüttenkogels im Wechsel, 5 bis 60 Sekunden pro Bild
- Keine veralteten Daten: Eine rote Warnung ersetzt den Lagebericht nach 24 Stunden, Stationswerte und
  Webcam-Bilder nach 2 Stunden.
- Anzeige auf jedem HDMI-Bildschirm des Raspberry Pi, behebt Störungen von selbst
- Automatische Updates der App und Sicherheitsupdates des Systems in der Nacht, einzeln abschaltbar
- Deutsch und Englisch, helle und dunkle Darstellung

Der Browser speichert Stationen, Webcam-Wechsel und Sprache 400 Tage lang in Cookies und erneuert sie
bei jedem Start.

## Konfiguration

Alle Einstellungen stehen in `.env`. [`.env.example`](.env.example) erklärt jede einzelne. Nach einer
Änderung `docker compose up -d` ausführen. Nach einer Änderung von Port oder Adresse zusätzlich
`./setup.sh kiosk` ausführen, falls Bildschirme am Gerät eingerichtet sind.

| Variable | Vorgabe | Bedeutung |
|---|---|---|
| `BRD_VERSION` | setzt `setup.sh` | installiertes Release |
| `BRD_PORT` | `8020` | veröffentlichter Port |
| `BRD_BIND` | `127.0.0.1` | veröffentlichte Adresse; `0.0.0.0` öffnet die App für das Netz |
| `BRD_FETCH_BULLETIN` | `on` | Lagebericht: Abruf stündlich, öfter, sobald der nächste fällig ist |
| `BRD_FETCH_STATIONS` | `on` | Stationswerte: Abruf alle 10 Minuten |
| `BRD_FETCH_WEBCAMS` | `on` | Webcam-Bilder: Abruf alle 10 Minuten |

## Betrieb

### Befehle

```sh
./setup.sh status          # Container, Zustand, installierte und neueste Version
./setup.sh update [X.Y.Z]  # Update auf das neueste oder ein bestimmtes Release
./setup.sh rollback        # vorherige Version mit den Daten von vor dem letzten Update
./setup.sh backup          # Backup von data/, .env und compose.yaml in backups/
./setup.sh autoupdate      # Timer für automatische Updates einrichten
./setup.sh help
```

Ohne das Skript:

```sh
# in .env: BRD_VERSION=X.Y.Z
docker compose pull && docker compose up -d
```

Eigene Änderungen am Compose-Aufbau gehören in `compose.override.yaml`. Updates ändern diese Datei nie.

### Automatische Updates

`setup.sh` fragt bei der Installation, ob das Gerät sich selbst aktualisieren soll (Vorgabe: ja). Ein
Timer startet dann jede Nacht zwischen 3 und 4 Uhr:

- **Sicherheitsupdates des Systems**, nur unter Raspberry Pi OS und Debian. Das Gerät startet danach nicht
  von selbst neu. Ist ein Neustart nötig, steht das in den Einstellungen
  ([ADR 0015](docs/adr/0015-os-security-updates.md)).
- **Neue Releases der App**, mit Backup. Läuft das neue Release nicht, kehrt das Gerät zur vorherigen
  Version zurück und versucht dieses Release nicht noch einmal ([ADR 0014](docs/adr/0014-self-update.md)).

Der Lauf räumt zuerst alte Backups, alte Images dieser App und heruntergeladene Pakete weg. Ist danach
weniger als 1 GB frei, fallen die Updates aus, und die Einstellungen zeigen eine Warnung. Es bleiben
höchstens 7 Backups.

Beides hat einen eigenen Schalter in den Einstellungen der Seite, Vorgabe: ein.

```sh
./setup.sh autoupdate            # Timer einrichten oder erneuern (braucht systemd)
./setup.sh autoupdate status     # Schalter, letztes Ergebnis, nächster Lauf
./setup.sh autoupdate uninstall  # Timer entfernen
journalctl -u br-dashboard-update
```

Die App hat keine Anmeldung: Wer die Seite öffnen kann, kann auch die Schalter ändern.

### Bildschirme am Gerät

Unter Raspberry Pi OS und Debian zeigt die App das Dashboard auf jedem angeschlossenen Bildschirm, beim
Raspberry Pi 4 und 5 an beiden HDMI-Ports. `setup.sh` bietet das bei der Installation an. Später:

```sh
./setup.sh kiosk            # einrichten oder erneuern
./setup.sh kiosk status     # Zustand, Namen der Ausgänge, letzte Meldungen
./setup.sh kiosk uninstall  # entfernen
```

- Raspberry Pi OS Lite (64-Bit) verwenden. Ein Desktop startet nach der Einrichtung nicht mehr.
- Empfohlen ist ein Raspberry Pi 4 oder 5 mit mindestens 2 GB Arbeitsspeicher.
- Drehung, Sprache, Darstellung und Stationen stehen in `/etc/br-dashboard-kiosk.conf`, auch getrennt
  pro Bildschirm. Beispiel für einen Bildschirm im Hochformat: `BRD_KIOSK_ROTATE_HDMI_A_2=90`. Nach
  einer Änderung `sudo systemctl restart br-dashboard-kiosk` ausführen.
- Browser, Anzeige und Gerät starten nach einer Störung von selbst neu
  ([ADR 0012](docs/adr/0012-display-on-the-device.md)).

### Reverse Proxy und TLS

Die App hinter einem Reverse Proxy mit Zertifikat betreiben. Beispiel für **Caddy**:

```
br-dashboard.example.org {
    reverse_proxy 127.0.0.1:8020
}
```

### Backup und Wiederherstellung

`./setup.sh backup` schreibt `backups/br-dashboard-<zeitstempel>.tar.gz` mit `data/`, `.env` und
`compose.yaml`. Das Archiv zusätzlich auf ein anderes System kopieren. Wiederherstellung auf einem neuen
Server:

1. Die App installieren.
2. Die App mit `docker compose down` stoppen.
3. Das Archiv im Installationsordner entpacken.
4. Die App mit `docker compose up -d` starten.

### Fehlersuche

```sh
docker compose ps
docker compose logs --tail 100 app
docker compose logs --tail 100 fetcher   # welche Quelle ausfällt und warum
journalctl -t br-dashboard-kiosk         # Bildschirme am Gerät
```

Die Seite braucht die richtige Uhrzeit, um veraltete Daten zu erkennen. Sind alle Daten veraltet, die
Uhr des Anzeigegeräts prüfen.

## Privater Betrieb und Nutzungsrechte

BR Dashboard ist für den privaten Betrieb gedacht, zum Beispiel auf einem Infoscreen zu Hause. Es ist
nicht für öffentliche Anzeigen, öffentliche Websites oder den gewerblichen Einsatz gedacht.

Die Lizenz dieses Projekts gilt nur für die Software. Die Daten und Bilder gehören ihren Anbietern. Sie
sind nicht Teil dieses Projekts, die App ruft sie erst im Betrieb ab. **Der Betreiber ist dafür
verantwortlich, die Nutzungsrechte einzuhalten:**

- Die Bedingungen der Quellen lesen.
- Wo nötig, eine Erlaubnis einholen.
- Quellen ausschalten, die nicht genutzt werden dürfen (`BRD_FETCH_…=off`).

| Quelle | Anbieter | Bekannte Bedingungen |
|---|---|---|
| Lagebericht | Lawinenwarndienst Niederösterreich | CC BY 4.0, Quelle nennen |
| Stationswerte | Stationsbetreiber, über lawinen.at | nicht bekannt |
| Webcams Gemeindealpe | Gemeindealpe / NÖVOG | keine Lizenz bekannt |
| Webcam Hüttenkogel | Feratel, über wetter.com | keine Lizenz bekannt |

Dieses Projekt steht in keiner Verbindung zu den Anbietern. Maßgeblich ist der Lagebericht auf der
offiziellen Website des Warndienstes. Entscheidungen über eine Tour nie allein auf diese Anzeige stützen.

## Entwicklung

Anweisungen für Entwicklung und Coding-Agenten stehen in [AGENTS.md](AGENTS.md) (Englisch), die
Entscheidungen mit ihren Gründen in [docs/adr/](docs/adr/README.md).

```sh
git clone https://github.com/reschcloud/br-dashboard.git
cd br-dashboard
sed 's/^BRD_VERSION=.*/BRD_VERSION=dev/' .env.example > .env
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
```

Danach <http://127.0.0.1:8020> öffnen.

## Lizenz

BR Dashboard steht unter der [European Union Public Licence 1.2](LICENSE) (EUPL-1.2). Komponenten
Dritter und ihre Lizenzen stehen in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
