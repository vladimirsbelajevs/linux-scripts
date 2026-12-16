#!/bin/sh
# Managed by artcraft-adjust
# Install or remove the CLI bundled in an ArtCraft AppImage.
set -eu

case "${2-}" in
  figcraft|materialcraft|texturecraft) app=$2 ;;
  *) printf 'Expected figcraft, materialcraft or texturecraft.\n' >&2; exit 2 ;;
esac

image="$HOME/AppImages/$app.appimage"
cli="$HOME/.local/bin/$app-cli"
lib="$HOME/.local/lib/artcraft-adjust"
installed="$lib/$app-cli"
# When asked to launch a closed app, the CLI looks beside its own executable.
launcher="$lib/$app"

points_to() {
  [ -L "$1" ] && [ "$(readlink -- "$1")" = "$2" ]
}

managed_binary() {
  points_to "$cli" "$installed" || points_to "$launcher" "$image"
}

legacy_wrapper() {
  # Only migrate the exact two-line script written by earlier FigCraft setup.
  # shellcheck disable=SC2016
  [ "$app" = figcraft ] && [ ! -L "$cli" ] && [ -f "$cli" ] &&
    printf '%s\n' '#!/bin/sh' 'exec "$HOME/AppImages/figcraft.appimage" cli "$@"' | cmp -s -- "$cli" -
}

# Serialize manual changes and file events without leaving lock files behind.
if [ -d "$lib" ]; then
  exec 9< "$lib"
  flock 9
fi

case "${1-}" in
  remove)
    if managed_binary && [ -f "$installed" ] && [ ! -L "$installed" ]; then
      rm -f -- "$installed"
    fi
    if points_to "$cli" "$installed" || legacy_wrapper; then
      rm -f -- "$cli"
    elif [ -e "$cli" ] || [ -L "$cli" ]; then
      printf 'Leaving the independent installation at %s unchanged.\n' "$cli"
    fi
    if points_to "$launcher" "$image"; then rm -f -- "$launcher"; fi
    exit 0
    ;;
  add)
    if [ ! -x "$image" ]; then
      printf 'Missing or non-executable AppImage: %s\n' "$image" >&2
      exit 1
    fi
    ;;
  sync)
    # A change event must never install a missing CLI or adopt another one.
    if ! points_to "$cli" "$installed" || [ -L "$installed" ] ||
       [ ! -f "$installed" ] || [ ! -x "$installed" ]; then exit 0; fi
    ;;
  *) printf 'Expected add, remove or sync.\n' >&2; exit 2 ;;
esac

check_link() {
  if { [ -e "$1" ] || [ -L "$1" ]; } && ! points_to "$1" "$2"; then
    printf 'Another installation already owns %s. Leaving it unchanged.\n' "$1" >&2
    exit 1
  fi
}

if ! legacy_wrapper; then check_link "$cli" "$installed"; fi
check_link "$launcher" "$image"
if [ -L "$installed" ] || { [ -e "$installed" ] && [ ! -f "$installed" ]; }; then
  printf 'Unexpected file at %s. Leaving it unchanged.\n' "$installed" >&2
  exit 1
fi

image_stamp() {
  stat -c '%d %i %s %y %z' -- "$image" 2>/dev/null || :
}

extract_cli() {
  mkdir "$stage/$1"
  (cd "$stage/$1" && "$image" --appimage-extract "usr/bin/$app-cli") || return 1
  binary="$stage/$1/squashfs-root/usr/bin/$app-cli"
  if [ ! -f "$binary" ] || [ -L "$binary" ] || [ ! -x "$binary" ]; then
    printf 'Could not extract %s-cli from %s\n' "$app" "$image" >&2
    return 1
  fi
  "$binary" --version
}

mkdir -p "$lib" "$HOME/.local/bin"
stage=$(mktemp -d -- "$lib/.install.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
trap 'exit 1' HUP INT TERM
if [ "$1" = sync ]; then
  # Updaters can replace the file in several steps. Only accept a stable copy.
  for attempt in 1 2 3; do
    before=$(image_stamp)
    sleep 1
    if [ ! -f "$image" ] || [ ! -x "$image" ] || [ -L "$image" ] ||
       [ "$before" != "$(image_stamp)" ]; then continue; fi
    result=0
    extract_cli "$attempt" || result=$?
    if [ "$before" = "$(image_stamp)" ]; then
      if [ "$result" -ne 0 ]; then exit "$result"; fi
      if ! cmp -s -- "$binary" "$installed"; then mv -fT -- "$binary" "$installed"; fi
      exit 0
    fi
  done
  printf 'No stable executable at %s. Keeping the current CLI.\n' "$image" >&2
  exit 0
fi
extract_cli manual
if cmp -s -- "$binary" "$installed"; then
  if [ ! -x "$installed" ]; then chmod +x -- "$installed"; fi
elif [ -e "$installed" ] && ! managed_binary; then
  printf 'Unrecognized CLI at %s. Leaving it unchanged.\n' "$installed" >&2
  exit 1
else
  mv -fT -- "$binary" "$installed"
fi
if [ ! -L "$launcher" ]; then ln -sT -- "$image" "$launcher"; fi
if legacy_wrapper; then
  # Replace the wrapper only after the standalone CLI passed its version check.
  ln -s -- "$installed" "$stage/link"
  mv -fT -- "$stage/link" "$cli"
elif [ ! -L "$cli" ]; then
  ln -sT -- "$installed" "$cli"
fi
