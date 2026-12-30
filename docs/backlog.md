# Backlog

Offene Punkte und Ideen. Erledigtes wird entfernt (es steht in den Release Notes), Entscheidungen
kommen in ein ADR.

## Als Nächstes

- [ ] Test auf dem Raspberry Pi (arm64, HDMI, Watchdog)
- [ ] Release 0.2.0 auf dem Raspberry Pi prüfen: `./setup.sh update`, dann `./setup.sh autoupdate`. Den Lauf mit
      `sudo systemctl start br-dashboard-update` starten und das Ergebnis in den Einstellungen ansehen.
- [ ] Automatisches Update der App mit dem nächsten Release auf dem Raspberry Pi prüfen (ADR 0014)
- [ ] Adresse in der Fußzeile auf dem Raspberry Pi prüfen, auch nach einem Wechsel der IP-Adresse (ADR 0017)
- [ ] Telegram auf dem Raspberry Pi einrichten und Testnachricht senden (ADR 0019)
- [ ] Prüfung auf neue Releases (ADR 0004)

## Später

- [ ] Telegram-Meldung, wenn die Gefahrenstufe steigt (ADR 0019)

## Ideen, nicht entschieden

- Einstellungen auf dem Server statt in Cookies (ADR 0007)
- Lagebericht der Steiermark (AT-06) für das Gebiet südlich von Mitterbach
