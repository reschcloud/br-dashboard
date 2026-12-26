# 0011 – Ein zweiter Container aus demselben Image holt die Daten

- Status: angenommen, ergänzt durch 0014
- Datum: 2026-12-25

Ergänzt ADR 0006 und ersetzt das vorläufige Skript. Die Seite und die Dateien in `data/` bleiben die
Schnittstelle. Der Punkt „Der Container enthält nur nginx“ aus ADR 0006 gilt nicht mehr.

## Kontext

Die Daten müssen den ganzen Tag ohne Bedienung erneuert werden, auf einem Raspberry Pi mit SD-Karte.
Seit ADR 0010 blendet die Seite veraltete Daten aus. Bleibt der Abruf stehen, ist der Bildschirm nach
2 Stunden fast leer.

## Entscheidung

- Ein Image mit nginx und Python (nur Standardbibliothek), zwei Dienste: `app` ist nginx und bindet
  `data/` nur lesend ein. `fetcher` führt `python3 -m backend` aus, schreibt `data/` und hat keinen Port.
- Abstände: Stationen und Webcams 10 Minuten. Lagebericht 1 Stunde, und 5 Minuten, sobald der
  gespeicherte 23 Stunden alt ist, weil dann der nächste fällig ist.
- Eine Quelle, die ausfällt, behält ihre Daten. Der nächste Versuch folgt nach 30 Sekunden, dann in
  wachsenden Abständen (beim Lagebericht höchstens 5 Minuten). Die anderen Quellen sind davon unabhängig. Hängt ein Abruf 15 Minuten, endet
  der Prozess, und Docker startet ihn neu.
- `BRD_FETCH_BULLETIN`, `BRD_FETCH_STATIONS` und `BRD_FETCH_WEBCAMS` schalten eine Quelle aus.
- Der Fetcher startet nur als root, um als Eigentümer von `data/` weiterzulaufen. Gehört der Ordner
  root, übergibt er ihn an uid 101. Beide Container haben ein schreibgeschütztes Dateisystem.
- `restart: always`: Ein Stromausfall während eines Backups lässt die App nicht gestoppt zurück.
- Quellen gelten als nicht vertrauenswürdig: Größe und Dauer jeder Antwort sind begrenzt,
  Weiterleitungen ins eigene Netz werden abgelehnt, eine fehlerhafte Station wird übersprungen.
- Der Healthcheck des Fetchers sagt, dass seine Schleife läuft, nicht dass die Quellen antworten.
- Nur 64-Bit-Systeme (amd64, arm64). `setup.sh` prüft das vor der Installation der App.

## Folgen

Es gibt nur ein Image zu bauen und zu aktualisieren. Der Dienst, der im Netz erreichbar ist, kann
keine Daten ändern. Zum Schutz der SD-Karte werden unveränderte Bilder nicht neu geschrieben, und die
Protokolle der Container sind begrenzt.

## Verworfene Alternativen

- **Python liefert auch die Seite aus** – ein Container weniger, aber der Webserver von Python ist nicht
  für den Dauerbetrieb gemacht, und der erreichbare Prozess könnte schreiben.
- **Ein Timer auf dem Host** – braucht Python und eine Einrichtung außerhalb von Docker, die `setup.sh`
  nicht aktualisieren könnte.
- **Zwei Images** – zwei Builds und Versionen, die zusammenpassen müssen.
