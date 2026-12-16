#!/bin/sh
# Install only path instances. The matching services have no login target.
set -eu

script=$(readlink -f -- "$0")
dir=${script%/*}
units="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
wants="$units/default.target.wants"
lib="$HOME/.local/lib/artcraft-adjust"
helper="$lib/cli-sync.sh"
path="$units/artcraft-sync@.path"
service="$units/artcraft-sync@.service"

case "${1-}" in
  add|remove) action=$1; shift ;;
  *) exit 2 ;;
esac
[ "$#" -gt 0 ] || exit 2
paths=
services=
for app in "$@"; do
  case "$app" in figcraft|materialcraft|texturecraft) ;; *) exit 2 ;; esac
  unit="artcraft-sync@$app"
  if [ "$action" = add ]; then
    cli="$HOME/.local/bin/$app-cli"
    if [ "$(readlink -- "$cli")" != "$lib/$app-cli" ] || [ -L "$lib/$app-cli" ] ||
       [ ! -f "$cli" ] || [ ! -x "$cli" ]; then
      printf 'Automatic refresh requires the managed %s-cli. Include component 1 to install it.\n' "$app" >&2
      exit 1
    fi
  elif [ ! -L "$wants/$unit.path" ]; then
    continue
  fi
  paths="${paths:+$paths }$unit.path"
  services="${services:+$services }$unit.service"
done

# Removing an unwatched CLI needs no running systemd session.
[ -n "$paths" ] || exit 0
for file in "$path" "$service" "$helper"; do
  if [ -L "$file" ] || { [ -e "$file" ] && ! head -n 2 "$file" | grep -Fxq '# Managed by artcraft-adjust'; }; then
    printf 'Refusing to change an unrelated file at %s.\n' "$file" >&2
    exit 1
  fi
done

install_if_changed() {
  if ! cmp -s -- "$1" "$2" || { [ "$3" = 755 ] && [ ! -x "$2" ]; }; then
    install -m "$3" -- "$1" "$2"
  fi
}

# Both lists contain only unit names built from the allowlisted app names.
if [ "$action" = add ]; then
  mkdir -p "$units" "$lib"
  install_if_changed "$dir/craft-cli.sh" "$helper" 755
  install_if_changed "$dir/systemd/artcraft-sync@.service" "$service" 644
  install_if_changed "$dir/systemd/artcraft-sync@.path" "$path" 644
  systemctl --user daemon-reload
  # shellcheck disable=SC2086
  systemctl --user enable --now $paths
  printf 'Watching for AppImage changes for %s.\n' "$*"
else
  # shellcheck disable=SC2086
  systemctl --user disable --now $paths
  # shellcheck disable=SC2086
  systemctl --user stop $services
  for link in "$wants"/artcraft-sync@*.path; do
    if [ -L "$link" ]; then exit 0; fi
  done
  rm -f -- "$path" "$service" "$helper"
  systemctl --user daemon-reload
fi
