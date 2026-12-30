# 0017 – Andere Geräte im Netz öffnen das Dashboard, der Bildschirm zeigt die Adresse

- Status: angenommen
- Datum: 2026-12-30

Ergänzt ADR 0012.

## Kontext

Das Dashboard soll auch auf anderen Rechnern und auf Handys im Heimnetz zu sehen sein. Dafür muss man
die Adresse des Geräts kennen. Sie kommt meist vom Router und kann sich ändern. Die App im Container
kennt sie nicht.

## Entscheidung

- `setup.sh` fragt bei der Installation, ob andere Geräte das Dashboard öffnen dürfen. Die Vorgabe ist
  jetzt „ja“ (`BRD_BIND=0.0.0.0`), auch mit `--yes`. Bestehende Installationen ändert ein Update nicht.
- Die Verbindung im Heimnetz nutzt HTTP ohne Zertifikat und ohne Anmeldung.
- `kiosk.py` ermittelt die Adresse auf dem Host und gibt sie der Seite im Parameter `address` mit. Die
  Seite zeigt sie klein in der Fußzeile, nur auf den Bildschirmen am Gerät.
- `kiosk.py` prüft vorher, ob die App unter dieser Adresse antwortet. Mit `BRD_BIND=127.0.0.1` steht
  daher keine Adresse auf dem Bildschirm.
- Bleibt eine neue Adresse etwa 30 Sekunden bestehen, startet der Browser neu und zeigt sie. Fällt das
  Netz aus, bleibt die bisherige Adresse stehen.

## Folgen

- Jeder im Netz kann die Seite öffnen und die Schalter für automatische Updates ändern (ADR 0014).
- Das Gerät gehört nicht ungeschützt ins Internet. Dafür gibt es den Reverse Proxy mit TLS.
- Die Adresse ist eine IPv4-Adresse. Eine feste Zuordnung im Router hält sie gleich.

## Verworfene Alternativen

- **Adresse bei der Installation in `.env` schreiben** – falsch, sobald der Router eine neue vergibt.
- **Name wie `raspberrypi.local`** – funktioniert nicht auf jedem Gerät und in jedem Netz.
- **`BRD_BIND` beim Update umstellen** – öffnet bestehende Installationen ohne Wissen des Betreibers.
