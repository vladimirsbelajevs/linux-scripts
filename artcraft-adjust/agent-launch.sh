#!/bin/sh
# Installed beside each native CLI under the desktop app's name.
set -eu

app=${0##*/}
case "$app" in
  figcraft) integration=FIGCRAFT_NO_DESKTOP_INTEGRATION ;;
  materialcraft) integration=MATERIALCRAFT_NO_DESKTOP_INTEGRATION ;;
  texturecraft) integration=TEXTURECRAFT_NO_DESKTOP_INTEGRATION ;;
  *) printf 'Use the agent launcher installed by ./setup.sh (component 1).\n' >&2; exit 2 ;;
esac

image="$HOME/AppImages/$app.appimage"
if [ ! -f "$image" ] || [ ! -x "$image" ]; then
  printf 'Missing or non-executable AppImage: %s\n' "$image" >&2
  exit 1
fi

# Give only the GUI its own lifetime. Its environment comes from the user
# manager, so pass the AppImage settings explicitly to the transient service.
exec systemd-run --user --collect --quiet --service-type=exec \
  --setenv=APPIMAGE_EXTRACT_AND_RUN=1 --setenv="$integration=1" \
  --expand-environment=no --same-dir -- "$image" "$@"
