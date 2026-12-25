# 0001 – Architekturentscheidungen als ADR festhalten

- Status: angenommen
- Datum: 2026-12-25

## Kontext

Entscheidungen mit echten Alternativen gehen in Commit-Nachrichten und Chats verloren. Spätere
Änderungen durch Menschen oder Coding-Agenten machen sie dann rückgängig, ohne den Grund zu kennen.

## Entscheidung

- Entscheidungen mit echten Alternativen oder einem nicht offensichtlichen Grund stehen als ADR in
  `docs/adr/NNNN-kebab-title.md`. Vorlage ist `template.md`, das Verzeichnis ist `README.md`.
- Statuswerte: vorgeschlagen, angenommen, ersetzt durch NNNN, überholt.
- Angenommene ADRs werden nicht umgeschrieben. Eine geänderte Entscheidung erhält ein neues ADR,
  das alte wird als ersetzt markiert.
- `AGENTS.md` und die README beschreiben den aktuellen Stand und verweisen auf die ADRs.

## Folgen

Jede größere Änderung beginnt mit dem Lesen der ADRs zum betroffenen Bereich. Kleine,
offensichtliche Entscheidungen brauchen kein ADR.
