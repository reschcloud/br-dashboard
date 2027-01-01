# 0023 – Windchill und Farbskalen für Temperatur und Wind

- Status: angenommen
- Datum: 2027-01-01

Ergänzt ADR 0005: Farben stehen nicht mehr nur für Zustände.

## Kontext

Kälte und Wind zusammen entscheiden über die Gefahr von Erfrierungen. Die Stationen liefern keinen
Windchill. Aus der Entfernung sind hohe Werte zwischen den anderen Zahlen schwer zu finden.

## Entscheidung

- Der Fetcher berechnet den Windchill nach der Formel der Wetterdienste Kanadas und der USA, aus
  Temperatur und mittlerem Wind (nicht aus den Böen), gerundet auf ganze Grad. Unter 5 km/h gilt die
  kanadische Formel für schwachen Wind.
- Über 10 °C oder ohne Windmessung gibt es keinen Windchill, sondern einen Strich.
- Temperatur und Windchill haben eine Skala von Blau über Grau (−1 bis 1 °C) nach Orange. Grenzen: −15,
  −10, −5, −1, 1, 10, 20, 30 °C.
- Wind und Böen haben eine Skala in Violett. Grenzen: 20, 40, 60, 80, 100 km/h.
- Die Farbe ist eine Marke: ein Strich unter der Kennzahl, ein Quadrat in der Tabelle. Die Zahl behält die
  Textfarbe und steht immer dabei.
- Beide Skalen haben eigene Tokens für helle und dunkle Darstellung (`--t0` bis `--t8`, `--w0` bis `--w5`).
- Werte über der Altersgrenze haben weder Zahl noch Farbe (ADR 0010).

## Folgen

- Die Formel gilt für Wind in 10 m Höhe über freiem Gelände. Stationen am Berg messen oft tiefer, der Wert
  ist daher ein Anhaltspunkt.
- Die Stufen sind Lesehilfen, keine amtlichen Warnstufen.

## Verworfene Alternativen

- **Grün, Gelb, Rot** – verwechselbar mit der Gefahrenstufe und dem roten Band für veraltete Daten.
- **Gefärbte Zahlen oder Flächen** – schlechter Kontrast, bei Flächen zu unruhig.
- **Berechnung auf der Seite** – dort gibt es keine automatischen Tests.
