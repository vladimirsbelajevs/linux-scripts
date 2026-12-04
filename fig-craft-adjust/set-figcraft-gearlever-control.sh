#!/bin/sh
set -eu

launcher="${XDG_DATA_HOME:-$HOME/.local/share}/applications/figcraft.desktop"
if [ ! -f "$launcher" ]; then
  printf 'Gear Lever launcher not found: %s\n' "$launcher" >&2
  exit 1
fi

launcher=$(readlink -f -- "$launcher")
updated=$(mktemp -- "$launcher.XXXXXXXX")
trap 'rm -f -- "$updated"' 0
trap 'exit 1' HUP INT TERM

if ! awk '
  BEGIN {
    quote = sprintf("%c", 39)
    integration = "FIGCRAFT_NO_DESKTOP_INTEGRATION=1"
    argument = "^([^[:space:]\"\\\\" quote "]+|\"([^\"\\\\]|\\\\.)*\"|" \
      quote "[^" quote "]*" quote "|\\\\.)+"
  }

  /^\[/ { in_main = ($0 ~ /^\[Desktop Entry\]\r?$/) }

  in_main && /^Exec=/ {
    if (found++) exit 1
    ending = ($0 ~ /\r$/ ? "\r" : "")
    command = substr($0, 6)
    result = "Exec="
    while (length(command)) {
      sub(/^[[:space:]]+/, "", command)
      if (!length(command)) break
      if (!match(command, argument)) exit 1
      raw = substr(command, 1, RLENGTH)
      command = substr(command, RLENGTH + 1)
      token = raw
      if (token ~ /^".*"$/ || (substr(token, 1, 1) == quote && substr(token, length(token)) == quote)) {
        token = substr(token, 2, length(token) - 2)
      }

      if (result == "Exec=") {
        uses_env = (token ~ /(^|\/)env$/)
        if (!uses_env) result = result "env " integration
      }
      if (!app && uses_env && token ~ /^FIGCRAFT_NO_DESKTOP_INTEGRATION=/) continue

      if (skip_port) {
        skip_port = 0
        if (token ~ /^[0-9]+$/) continue
      }
      if (app && token == "--") {
        result = result " " raw command
        break
      }
      if (app && token == "--control") {
        skip_port = 1
        continue
      }
      if (app && token ~ /^--control=/) continue

      if (!app && token ~ /\/figcraft\.appimage$/) {
        if (uses_env) result = result " " integration
        app = 1
        result = result " " raw " --control 7979"
      } else {
        result = result (result == "Exec=" ? "" : " ") raw
      }
    }
    if (!app) exit 1
    $0 = result ending
  }

  { print }
  END { if (!found) exit 1 }
' "$launcher" > "$updated"; then
  printf 'Could not update the Figcraft launch command in %s\n' "$launcher" >&2
  exit 1
fi

if ! cmp -s -- "$launcher" "$updated"; then
  chmod --reference="$launcher" -- "$updated"
  mv -f -- "$updated" "$launcher"
fi
printf 'FigCraft will launch with --control 7979 and skip its own desktop registration via %s\n' "$launcher"
