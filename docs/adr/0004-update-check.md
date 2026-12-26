# 0004 – Neue Releases erkennen und melden

- Status: angenommen, ergänzt durch 0014
- Datum: 2026-12-25

## Kontext

Selbst betriebene Apps werden selten aktualisiert, wenn niemand neue Releases bemerkt. Ein
automatisches Update wäre bequem, nimmt dem Betreiber aber die Kontrolle und kann eine Installation
unbemerkt beschädigen.

## Entscheidung

BR Dashboard folgt STANDARD.md, Abschnitt 4:

- Der Server fragt höchstens einmal in 24 Stunden
  `https://api.github.com/repos/reschcloud/br-dashboard/releases/latest` ab. Zeitlimit 5 s, ohne
  Internet bleibt er still.
- Er sendet nur die üblichen Kopfzeilen und `User-Agent: br-dashboard/<version>`.
- Ausschalter: `BRD_UPDATE_CHECK=false`.
- Die Fußzeile zeigt immer die installierte Version. Bei einem neueren Release kommen ein Punkt und
  ein Hinweis mit Link zu den Release Notes und dem Befehl `./setup.sh update` dazu. Der Hinweis
  lässt sich pro Version ausblenden.
- Entwicklungsstände (keine Version `X.Y.Z`) fragen nicht. Nichts wird automatisch installiert.

## Folgen

Die Prüfung braucht das Backend und ist noch nicht umgesetzt (docs/backlog.md). `BRD_UPDATE_CHECK`
kommt zusammen mit ihr in `.env.example`. Die Fußzeile zeigt die Version schon jetzt.

Der Release-Workflow darf das GitHub-Release erst veröffentlichen, wenn die Artefakte existieren.

## Verworfene Alternativen

- **Automatische Updates** (Watchtower und ähnliche) – unbeaufsichtigte Änderungen am Datenschema und
  kein Backup vor dem Update.
- **Keine Prüfung** – Betreiber verpassen Sicherheitskorrekturen.
