# Architekturentscheidungen (ADR)

Die Entscheidungen hinter BR Dashboard mit ihren Gründen. Format und Regeln stehen in
[template.md](template.md) und in AGENTS.md („Architecture decisions“). Angenommene ADRs werden
nicht umgeschrieben. Eine geänderte Entscheidung erhält ein neues ADR, das das alte ersetzt.

| ADR | Entscheidung | Status |
|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Architekturentscheidungen als ADR festhalten | angenommen |
| [0002](0002-license-eupl-1-2.md) | Lizenz EUPL-1.2 | angenommen |
| [0003](0003-install-and-update.md) | Installation und Update nach dem gemeinsamen setup.sh-Vertrag | angenommen |
| [0004](0004-update-check.md) | Neue Releases erkennen und melden | angenommen, ergänzt durch 0014 |
| [0005](0005-design-principles.md) | Gemeinsame Gestaltungsgrundsätze | angenommen |
| [0006](0006-static-page-reads-snapshot-files.md) | Eine statische Seite liest Dateien aus `data/` | angenommen, ergänzt durch 0011 |
| [0007](0007-unattended-single-screen.md) | Unbeaufsichtigter Betrieb auf einem Bildschirm, nur der aktuelle Stand | angenommen |
| [0008](0008-long-bulletins-scroll.md) | Lange Lageberichte laufen von selbst durch | angenommen, ergänzt durch 0016 |
| [0009](0009-fixed-16-9-page.md) | Festes Seitenformat 16:9 oder 9:16 auf dem Wandbildschirm | ersetzt durch 0021 |
| [0010](0010-never-show-old-data.md) | **Nie veraltete Daten zeigen, nur eine Warnung** | angenommen |
| [0011](0011-fetcher-container.md) | Ein zweiter Container aus demselben Image holt die Daten | angenommen, ergänzt durch 0014 |
| [0012](0012-display-on-the-device.md) | Das Gerät zeigt das Dashboard auf jedem angeschlossenen Bildschirm | angenommen, ergänzt durch 0017 |
| [0013](0013-documentation-in-german.md) | Dokumentation auf Deutsch | angenommen |
| [0014](0014-self-update.md) | Die App aktualisiert sich nachts selbst (Ausnahme vom Projektstandard) | angenommen |
| [0015](0015-os-security-updates.md) | Das Gerät installiert Sicherheitsupdates des Systems nachts selbst | angenommen |
| [0016](0016-bulletin-text-runs-endlessly.md) | Ein langer Text des Lageberichts läuft endlos um | angenommen |
| [0017](0017-open-in-the-home-network.md) | Andere Geräte im Netz öffnen das Dashboard, der Bildschirm zeigt die Adresse | angenommen |
| [0018](0018-own-sources-file.md) | Webcams kommen von der Seite der Gemeindealpe, eigene aus `data/sources.toml` | angenommen |
| [0019](0019-telegram-notifications.md) | Telegram meldet Probleme, die Zugangsdaten stehen in `.env` | angenommen |
| [0020](0020-one-bar-and-own-logo.md) | Eine Leiste am unteren Rand, eigenes Logo, Quellenangaben klein | angenommen |
| [0021](0021-page-fills-the-window.md) | Die Seite füllt jedes Fenster | angenommen |
