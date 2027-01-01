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
zeigt die Adresse. Es fragt, ob andere Geräte im Netz das Dashboard öffnen dürfen (Vorgabe: ja).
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

- Betrieb ohne Bedienung: eine Seite ohne Scrollen, quer (auch 21:9) oder hochkant, jede Minute auf dem neuesten Stand
- Lagebericht für die Ybbstaler Alpen: Gefahrenstufen, Probleme, Expositionen und der volle Text. Ein
  langer Text läuft auf dem Infoscreen langsam und endlos um.
- 3 gleiche Kacheln mit den aktuellen Werten beliebiger Stationen im Umkreis von 20 km. Die Auswahl in den
  Einstellungen gilt für alle Bildschirme und Geräte.
- Sommeransicht mit amtlichen Wetterwarnungen, Niederschlag und gefühlter Temperatur. Sie erscheint von selbst,
  wenn die Saison der Lageberichte vorbei ist.
- Windchill, berechnet aus Temperatur und mittlerem Wind (bis 10 °C)
- Farbskalen: Temperatur von Blau (kalt) bis Orange (warm), Wind und Böen von schwach bis stark in Violett
- Schneehöhen und Neuschnee im Vergleich, Tabelle aller Stationen
- Webcams der Gemeindealpe und des Hüttenkogels im Wechsel, 5 bis 60 Sekunden pro Bild
- Keine veralteten Daten: Eine rote Warnung ersetzt den Lagebericht nach 24 Stunden, Stationswerte und
  Webcam-Bilder nach 2 Stunden, Wetterwarnungen nach 1 Stunde.
- Anzeige auf jedem HDMI-Bildschirm des Raspberry Pi, behebt Störungen von selbst
- Automatische Updates der App und Sicherheitsupdates des Systems in der Nacht, einzeln abschaltbar
- Im Heimnetz auf anderen Geräten abrufbar, der Bildschirm am Gerät zeigt die Adresse
- Zusätzliche Webcams über eine Textdatei
- Telegram-Nachricht bei Problemen, zum Beispiel wenn eine Quelle oder ein Update ausfällt
- Deutsch und Englisch, helle und dunkle Darstellung

Der Browser speichert Webcam-Wechsel und Sprache 400 Tage lang in Cookies und erneuert sie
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
| `BRD_NAME` | leer | Name der Installation auf der Seite und in Telegram-Nachrichten; leer: Ortsname auf der Seite, Gerätename in Nachrichten |
| `BRD_FETCH_BULLETIN` | `on` | Lagebericht: Abruf stündlich, öfter, sobald der nächste fällig ist |
| `BRD_FETCH_STATIONS` | `on` | Stationswerte: Abruf alle 10 Minuten |
| `BRD_FETCH_WEBCAMS` | `on` | Webcam-Bilder: Abruf alle 10 Minuten |
| `BRD_FETCH_WARNINGS` | `on` | Wetterwarnungen für die Sommeransicht: Abruf alle 5 Minuten |
| `BRD_TELEGRAM` | `on` | Telegram-Nachrichten; wirkt erst mit Token und Chat-ID |
| `BRD_TELEGRAM_TOKEN` | leer | Token des Telegram-Bots, geheim halten |
| `BRD_TELEGRAM_CHAT_IDS` | leer | Chat-IDs, durch Kommas getrennt |

### Zugriff von anderen Geräten

In `.env` `BRD_BIND=0.0.0.0` setzen und `docker compose up -d` ausführen. Andere Geräte im Netz öffnen
das Dashboard dann unter `http://<IP-Adresse>:8020`. Die Bildschirme am Gerät zeigen diese Adresse unten
rechts, sobald sie erreichbar ist.

Die Verbindung ist nicht verschlüsselt und hat keine Anmeldung. Den Port nicht im Router für das Internet
freigeben ([ADR 0017](docs/adr/0017-open-in-the-home-network.md)).

### Winter und Sommer

Die Seite wechselt von selbst zwischen 2 Ansichten. Die Sommeransicht erscheint nur von Mai bis Oktober, wenn
es seit 48 Stunden keinen neuen Lagebericht gibt und wenig Schnee liegt. Ein neuer Lagebericht schaltet
sofort zurück. In den Einstellungen der Seite lässt sich unter „Jahreszeit“ eine Ansicht fest wählen
([ADR 0024](docs/adr/0024-summer-view.md)).

### Telegram-Nachrichten bei Problemen

1. In Telegram bei `@BotFather` mit `/newbot` einen Bot anlegen und den Token kopieren.
2. Dem neuen Bot eine beliebige Nachricht senden. Sonst darf er nicht schreiben.
3. Die eigene Chat-ID ermitteln, zum Beispiel mit dem Bot `@userinfobot`.
4. In `.env` `BRD_TELEGRAM_TOKEN` und `BRD_TELEGRAM_CHAT_IDS` eintragen.
5. Übernehmen und testen:

```sh
docker compose up -d
docker compose exec fetcher python3 -m backend --test-telegram
```

Die App meldet veraltete oder fehlende Daten, fehlgeschlagene Updates, wenig Speicherplatz und einen
nötigen Neustart. Jedes Problem meldet sie nach 30 Minuten einmal, sein Ende ebenso. Fällt das Gerät, der
Strom oder das Internet aus, kommt keine Nachricht ([ADR 0019](docs/adr/0019-telegram-notifications.md)).

### Eigenes Logo

Das Logo als `logo.svg`, `logo.png`, `logo.webp` oder `logo.jpg` in den Ordner `data/` legen. Es steht
spätestens nach 10 Minuten unten links vor dem Namen. Die Höhe ist 32 px, die Breite höchstens 280 px. Das
Logo muss auf hellem oder dunklem Grund lesbar sein, je nach Darstellung. Ohne die Datei steht dort nur
der Name ([ADR 0020](docs/adr/0020-one-bar-and-own-logo.md)).

### Zusätzliche Webcams

Die Kameras der Gemeindealpe liest die App selbst von deren Webcam-Seite. Neue Kameras erscheinen, entfernte
verschwinden. Weitere Webcams stehen in `data/sources.toml`. Updates ändern diese Datei nicht.

1. Die Vorlage kopieren: `cp data/sources.example.toml data/sources.toml`
2. In `data/sources.toml` unter `[webcams]` eine Zeile pro Webcam eintragen, höchstens 15.
3. `docker compose restart fetcher` ausführen.
4. Mit `docker compose logs --tail 30 fetcher` prüfen, ob alle Webcams funktionieren.

```toml
[webcams]
"Name auf der Seite" = "https://example.org/webcam.jpg"
```

Die Adresse muss ein JPEG-Bild liefern, keine Webseite und kein Video. Der Server muss die Zeit des Bildes
mitsenden (`Last-Modified`). Ohne sie ist das Alter unbekannt, und die Seite zeigt das Bild nicht. Gehört
`data/` nicht dem eigenen Benutzer, `sudo` verwenden ([ADR 0018](docs/adr/0018-own-sources-file.md)).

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
- Drehung, Sprache und Darstellung stehen in `/etc/br-dashboard-kiosk.conf`, auch getrennt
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
- Das gilt auch für eigene Quellen in `data/sources.toml`.
- Quellen ausschalten, die nicht genutzt werden dürfen (`BRD_FETCH_…=off`).

| Quelle | Anbieter | Bekannte Bedingungen |
|---|---|---|
| Lagebericht | Lawinenwarndienst Niederösterreich | CC BY 4.0, Quelle nennen |
| Wetterwarnungen | GeoSphere Austria | CC BY 4.0, Quelle nennen |
| Stationswerte | Stationsbetreiber, über lawinen.at | nicht bekannt |
| Webcams Gemeindealpe | Gemeindealpe / NÖVOG | keine Lizenz bekannt |
| Webcam Hüttenkogel | Feratel, über wetter.com | keine Lizenz bekannt |

Dieses Projekt steht in keiner Verbindung zu den Anbietern. Maßgeblich sind der Lagebericht und die
Wetterwarnungen auf den offiziellen Websites der Warndienste. Entscheidungen über eine Tour nie allein auf diese Anzeige stützen.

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
