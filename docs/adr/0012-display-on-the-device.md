# 0012 – Das Gerät zeigt das Dashboard auf jedem angeschlossenen Bildschirm

- Status: angenommen, ergänzt durch 0017
- Datum: 2026-12-25

## Kontext

Der Raspberry Pi, auf dem die App läuft, versorgt auch die Infoscreens an 1 oder 2 HDMI-Ports. Niemand
bedient ihn, also muss sich jede Störung von selbst beheben. Die Bildschirme können verschieden groß
sein, und einer kann hochkant neben einem im Querformat hängen.

## Entscheidung

- Der Anzeigeteil (`kiosk/`) läuft auf dem Host, nicht in Docker: `kiosk.py` startet sway als Compositor
  ohne Desktop und einen Chromium pro angeschlossenem Ausgang. Eine systemd-Unit führt es unter dem
  eigenen Benutzer `br-kiosk` aus. `setup.sh` bietet die Einrichtung an. Die Dateien kommen aus dem
  Image, daher passen die Versionen immer zusammen, auch nach einem Rollback.
- Bildschirme lassen sich jederzeit an- und abstecken. Drehung, Sprache, Darstellung und Stationen sind
  pro Ausgang in `/etc/br-dashboard-kiosk.conf` einstellbar. 4K-Bildschirme laufen mit 1920 × 1080.
- Mit `?kiosk` nutzt die Seite immer das Layout für den Wandbildschirm und erneuert jede Minute ihren
  Titel. Das ist das Lebenszeichen: Es bleibt aus, wenn Seite, Browser oder Grafik hängen.
- Die Maßnahmen werden stufenweise stärker:

| Störung | Erkannt nach | Maßnahme |
|---|---|---|
| Browser beendet | 5 s | neuer Browser |
| Seite hängt, Fehlerseite | 3,5 min | neuer Browser, beim 3. Mal in Folge mit neuem Profil |
| 6 Fehler in Folge, sway beendet oder ohne Antwort | bis 1 min | neuer Start des ganzen Anzeigeteils |
| `kiosk.py` hängt | 3 min | Watchdog von systemd: neuer Start des Anzeigeteils |
| 60 Fehlstarts in 1 Stunde | mindestens 10 min | Neustart des Geräts, höchstens 1-mal am Tag |
| System hängt, Kernel-Panic | 15 s | Hardware-Watchdog, Neustart des Geräts |

- `kiosk.py` ist der Hauptprozess der Unit. Mit `PAMName=` liegen Kindprozesse außerhalb der Unit, und
  systemd nimmt ihr Watchdog-Signal nicht an.
- Jede Nacht startet ein frischer Browser gegen Speicherlecks. Der Browser-Cache liegt im
  Arbeitsspeicher.
- Der Browser erreicht nur die App: Andere Namen löst er nicht auf, andere Adressen sperrt eine
  Richtlinie.

## Folgen

Der Anzeigeteil braucht Raspberry Pi OS oder Debian mit 64 Bit, am besten die Lite-Version. Er ändert
den Host: Pakete, ein Benutzer, 2 Units, der Watchdog und eine Chromium-Richtlinie. Ein Desktop startet
nicht mehr. `./setup.sh kiosk uninstall` nimmt alles außer den Paketen zurück. Ein neues Profil löscht
Einstellungen, die am Bildschirm gemacht wurden, dann gilt wieder die Konfigurationsdatei.

`setup.sh` weicht an 4 Stellen vom gemeinsamen Teil der Projektvorlage ab: Befehl `kiosk`, Hook
`hook_before_uninstall`, `hook_after_update` auch nach einem Rollback und Neustart der Container, wenn
ein Backup abgebrochen wird. Die letzten beiden gehören auch in die Vorlage.

## Verworfene Alternativen

- **Browser im Container** – braucht Zugriff auf Grafik, Eingabe und Konsole. Das hebt die Isolation auf,
  und die GPU-Bibliotheken müssten zum Host passen.
- **cage** – einfacher, zeigt aber ein Fenster über alle Bildschirme oder nur auf einem.
- **Ein gespiegeltes Bild auf allen Bildschirmen** – keine gemischten Formate.
- **Überwachung über den DevTools-Port** – ein offener Steuerport, der Titel reicht aus.
