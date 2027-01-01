# 0024 – Im Sommer stehen Wetterwarnungen statt Lawinengefahr auf der Seite

- Status: angenommen
- Datum: 2027-01-01

Ergänzt ADR 0007, ADR 0010 und ADR 0022.

## Kontext

Außerhalb der Saison erscheint kein Lagebericht. Die Seite zeigte dann monatelang eine rote Warnung, leere
Schneewerte und Telegram meldete eine Störung. Im Sommer sind Gewitter, Starkregen und Sturm die
wichtigsten Gefahren.

## Entscheidung

- Die Sommeransicht ersetzt den Lagebericht durch amtliche Wetterwarnungen, die Schneehöhen durch den
  Niederschlag in 24 h und die Schneewerte der Kacheln durch die gefühlte Temperatur.
- Die Warnungen kommen von GeoSphere Austria (Warn API, CC BY 4.0), alle 5 Minuten. Texte gibt es
  für die Gemeinde der Gemeindealpe. Die Liste für ganz Österreich ergänzt kurzfristige Gewitterwarnungen.
- „Keine Wetterwarnung“ steht nur da, wenn die letzte erfolgreiche Abfrage höchstens 1 Stunde alt ist. Sonst
  steht dort die rote Warnung (ADR 0010). Lässt sich eine Warnung nicht lesen, gilt die ganze Abfrage als
  fehlgeschlagen.
- Die gefühlte Temperatur ist bis 10 °C der Windchill (ADR 0023), ab 27 °C der Hitzeindex des
  US-Wetterdienstes, dazwischen die Temperatur selbst.
- Die Einstellung „Jahreszeit“ (Automatisch, Winter, Sommer) gilt für alle Bildschirme und steht als `season`
  in `data/settings.json`. Vorgabe: Automatisch.
- „Automatisch“ entscheidet der Fetcher und schreibt das Ergebnis in `snapshot.json`. Sommer gilt nur, wenn
  alles zutrifft:
  - Es ist Mai bis Oktober.
  - Die Quelle antwortet, und der letzte Lagebericht ist älter als 48 Stunden oder es gibt keinen.
  - Der Median der aktuellen Schneehöhen liegt unter 20 cm.
- Ein neuer Lagebericht schaltet sofort auf Winter. Ist eine Quelle gestört, bleibt die bisherige Ansicht.
  Nach einem Start gilt Winter, bis die Daten da sind.
- Telegram und die Zustandsanzeige beachten nur die Quellen der aktuellen Ansicht.

## Folgen

- Zwischen dem letzten Lagebericht der Saison und dem Wechsel steht etwa 1 Tag lang „VERALTET“.
- Wer „Sommer“ fest einstellt, sieht auch bei Lawinengefahr keinen Lagebericht.
- Wie sich die Quelle des Lageberichts im Sommer verhält, ist noch nicht beobachtet. Abgedeckt sind ein alter
  Lagebericht, eine leere Liste und HTTP 404.

## Verworfene Alternativen

- **Umschalten nach Datum** – Schnee und Lageberichte halten sich nicht an den Kalender.
- **Umschalten, sobald der Lagebericht fehlt** – eine Störung im Winter sähe wie Sommer aus.
- **Höchste statt mittlere Schneehöhe** – manche Sensoren messen im Sommer das Gras.
- **Waldbrandgefahr und Regenradar** – brauchen weitere Quellen, später möglich.
