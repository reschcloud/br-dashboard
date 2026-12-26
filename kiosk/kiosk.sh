#!/bin/sh
# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
#
# Installs the display part of BR Dashboard on this device (ADR 0012). Called by setup.sh:
#   ./setup.sh kiosk             install, or renew the files and the settings
#   ./setup.sh kiosk status      state, screens and the last messages
#   ./setup.sh kiosk uninstall   remove it
# Environment: KIOSK_URL, and optionally KIOSK_LANG and KIOSK_ROTATE.
set -eu

UNIT=br-dashboard-kiosk.service
RECOVER=br-dashboard-kiosk-recover.service
LIB=/usr/local/lib/br-dashboard-kiosk
CONF=/etc/br-dashboard-kiosk.conf
STATE=/var/lib/br-dashboard-kiosk
SYSTEM_CONF=/etc/systemd/system.conf.d/br-dashboard-kiosk.conf
SYSCTL_CONF=/etc/sysctl.d/90-br-dashboard-kiosk.conf
POLICY=/etc/chromium/policies/managed/br-dashboard-kiosk.json
KIOSK_USER=br-kiosk
HERE=$(cd "$(dirname "$0")" && pwd)

info() { printf '› %s\n' "$*"; }
die()  { printf '\n✗ %s\n' "$*" >&2; exit 1; }

conf_set() {  # conf_set KEY VALUE
  if grep -q "^$1=" "$CONF"; then
    tmp="$CONF.new"; cp -p "$CONF" "$tmp"   # never leave an empty file
    awk -v k="$1" -v v="$2" 'index($0, k "=") == 1 { print k "=" v; next } { print }' "$CONF" >"$tmp"
    mv -f "$tmp" "$CONF"
  else
    printf '%s=%s\n' "$1" "$2" >>"$CONF"
  fi
}

kiosk_install() {
  command -v apt-get >/dev/null 2>&1 || die "The display part needs Raspberry Pi OS or Debian (apt-get)."
  [ -d /run/systemd/system ] || die "The display part needs systemd."
  info "Installing the compositor and the browser …"
  export DEBIAN_FRONTEND=noninteractive
  apt-get clean || true   # every new browser would leave its packages on the disk
  apt-get update -q >/dev/null || die "apt-get update failed."
  browser=chromium
  apt-cache show chromium >/dev/null 2>&1 || browser=chromium-browser
  apt-get install -y -q --no-install-recommends sway "$browser" python3 fonts-noto-core \
    libgl1-mesa-dri libegl1 libpam-systemd dbus procps >/dev/null || die "apt-get install failed."
  apt-get clean || true

  id "$KIOSK_USER" >/dev/null 2>&1 \
    || useradd --system --home-dir "$STATE" --shell /usr/sbin/nologin "$KIOSK_USER"
  for group in video render; do
    ! getent group "$group" >/dev/null || usermod -aG "$group" "$KIOSK_USER"
  done
  install -d -o "$KIOSK_USER" -g "$KIOSK_USER" -m 700 "$STATE"
  install -d -m 755 "$LIB" "$(dirname "$SYSTEM_CONF")" "$(dirname "$SYSCTL_CONF")" "$(dirname "$POLICY")"
  install -m 644 "$HERE/kiosk.py" "$HERE/sway.conf" "$LIB/"
  install -m 755 "$HERE/kiosk.sh" "$LIB/"
  install -m 644 "$HERE/$UNIT" "$HERE/$RECOVER" /etc/systemd/system/
  [ -f "$CONF" ] || install -m 644 "$HERE/kiosk.conf" "$CONF"
  conf_set BRD_KIOSK_URL "${KIOSK_URL:-http://127.0.0.1:8020}"
  [ -z "${KIOSK_LANG:-}" ] || conf_set BRD_KIOSK_LANG "$KIOSK_LANG"
  [ -z "${KIOSK_ROTATE:-}" ] || conf_set BRD_KIOSK_ROTATE "$KIOSK_ROTATE"

  # With a keyboard, too, the browser of this device shows only the dashboard.
  printf '{ "URLBlocklist": ["*"], "URLAllowlist": ["%s"], "DeveloperToolsAvailability": 2, "TranslateEnabled": false }\n' \
    "$(sed -n 's/^BRD_KIOSK_URL=//p' "$CONF")" >"$POLICY"

  # A device that hangs restarts by itself.
  printf '# BR Dashboard: hardware watchdog\n[Manager]\nRuntimeWatchdogSec=15\n' >"$SYSTEM_CONF"
  printf '# BR Dashboard: restart 10 s after a kernel panic\nkernel.panic = 10\n' >"$SYSCTL_CONF"
  sysctl -q -p "$SYSCTL_CONF" 2>/dev/null || true

  # A desktop would hold the screens.
  if systemctl is-enabled --quiet display-manager.service 2>/dev/null; then
    [ -f "$LIB/desktop" ] || systemctl show -p Id --value display-manager.service >"$LIB/desktop"
    info "The desktop no longer starts ($(cat "$LIB/desktop")); uninstalling the display part brings it back."
    systemctl disable --now "$(cat "$LIB/desktop")" >/dev/null 2>&1 || true
  fi
  systemctl daemon-reexec
  systemctl reset-failed "$UNIT" 2>/dev/null || true
  systemctl enable --quiet "$UNIT"
  systemctl restart "$UNIT"
  info "The dashboard appears on every connected screen. Settings: $CONF"
}

kiosk_uninstall() {
  systemctl disable --now "$UNIT" >/dev/null 2>&1 || true
  desktop=$(cat "$LIB/desktop" 2>/dev/null) || desktop=""
  rm -f "/etc/systemd/system/$UNIT" "/etc/systemd/system/$RECOVER" "$CONF" "$SYSTEM_CONF" "$SYSCTL_CONF" "$POLICY"
  rm -rf "$LIB"
  ! id "$KIOSK_USER" >/dev/null 2>&1 || userdel "$KIOSK_USER"
  rm -rf "$STATE"
  systemctl daemon-reexec
  if [ -n "$desktop" ]; then
    systemctl enable "$desktop" >/dev/null 2>&1 || true
    systemctl start "$desktop" >/dev/null 2>&1 || true
  else
    systemctl start getty@tty1.service >/dev/null 2>&1 || true
  fi
  info "Display part removed. The packages stay: sway, chromium, fonts-noto-core."
}

kiosk_status() {
  [ -f "/etc/systemd/system/$UNIT" ] || { info "The display part is not installed."; return 0; }
  printf 'Display: %s\nConnected outputs:\n' "$(systemctl is-active "$UNIT" || true)"
  for f in /sys/class/drm/card*-*/status; do
    [ -f "$f" ] && [ "$(cat "$f")" = connected ] || continue
    name=$(basename "$(dirname "$f")"); printf '  %s\n' "${name#card*-}"
  done
  journalctl -t br-dashboard-kiosk -n 15 --no-pager 2>/dev/null || true
}

kiosk_recover() {  # called by systemd when the display part has failed for good
  # systemd 254 and later calls this after every failure, not only after the last one: an
  # automatic restart that is still to come is no reason to restart the device.
  sleep 3
  [ "$(systemctl show -p ActiveState --value "$UNIT")" = failed ] || return 0
  last=$(cat "$LIB/last-restart" 2>/dev/null) || last=0
  if [ $(($(date +%s) - last)) -ge 86400 ]; then
    date +%s >"$LIB/last-restart"; sync
    info "The screens stay dark: restarting the device."
    systemctl reboot
  else
    info "The device was restarted less than a day ago. Next try of the display in 10 minutes."
    sleep 600
    systemctl reset-failed "$UNIT"
    systemctl start --no-block "$UNIT"
  fi
}

[ "$(id -u)" -eq 0 ] || die "Run it with root rights."
case "${1:-install}" in
  install) kiosk_install ;;
  uninstall) kiosk_uninstall ;;
  status) kiosk_status ;;
  recover) kiosk_recover ;;
  *) die "unknown command: $1 (install, status, uninstall)" ;;
esac
