#!/bin/sh
set -eu
set -f # Split selections on whitespace without expanding filename patterns.

if [ "$#" -ne 0 ]; then
  printf '%s\n' 'Run ./setup.sh without arguments and choose from the menu.' >&2
  exit 2
fi

script=$(readlink -f -- "$0")
dir=${script%/*}
action=add

run_component() {
  "$dir/$action-craft.sh" "$app" "$1"
}

while :; do
  if [ "$action" = add ]; then
    printf '\nWhich apps would you like to set up?\n'
  else
    printf '\nWhich apps would you like to remove components from?\n'
  fi
  cat <<'MENU'
  1) FigCraft
  2) MaterialCraft
  3) TextureCraft
  A) All three apps
MENU
  if [ "$action" = add ]; then
    printf '%s\n' '  R) Remove components'
  else
    printf '%s\n' '  B) Back to installation'
  fi
  printf '%s\n' '  Q) Quit'
  printf 'Choose a letter or enter app numbers separated by spaces > '
  read -r choices || exit 0
  case "$choices" in
    ''|q|Q) exit 0 ;;
    a|A) choices='1 2 3' ;;
    r|R) action=remove; continue ;;
    b|B) action=add; continue ;;
  esac

  apps=
  names=
  for choice in $choices; do
    case "$choice" in
      1) app=figcraft; name=FigCraft ;;
      2) app=materialcraft; name=MaterialCraft ;;
      3) app=texturecraft; name=TextureCraft ;;
      *) printf 'Invalid app. Please try again.\n' >&2; continue 2 ;;
    esac
    case " $apps " in
      *" $app "*) continue ;;
    esac
    apps="${apps:+$apps }$app"
    names="${names:+$names, }$name"
  done

  while :; do
    if [ "$action" = add ]; then
      printf '\nWhat would you like to set up for %s?\n' "$names"
    else
      printf '\nWhat would you like to remove for %s?\n' "$names"
    fi
    printf '%s\n' '  1) CLI' '  2) Codex MCP server' '  3) Claude Code MCP server'
    if [ "$action" = add ]; then
      printf '%s\n' '  4) Let AI agents use open windows (requires confirmation)'
      printf '%s\n' '  5) Automatically refresh the CLI when its AppImage changes'
    else
      printf '%s\n' '  4) Turn off AI agent access to open windows'
      printf '%s\n' '  5) Stop automatic CLI refresh'
    fi
    printf '%s\n' '  A) CLI and both MCP servers (1 2 3)' '  B) Back to app selection' '  Q) Quit'
    if [ "$action" = add ]; then
      printf '\nMCP and automatic refresh require the CLI. Include 1 if needed.\n'
      printf 'Option 5 runs the selected AppImages on change. Enable it only for trusted updates.\n'
    fi
    printf 'Choose a letter or enter component numbers separated by spaces > '
    read -r choices || exit 0
    case "$choices" in
      ''|q|Q) exit 0 ;;
      a|A) choices='1 2 3' ;;
      b|B) continue 2 ;;
    esac

    cli=false
    clients=
    windows=false
    sync=false
    for choice in $choices; do
      case "$choice" in
        1) cli=true; continue ;;
        2) client=codex ;;
        3) client=claude ;;
        4) windows=true; continue ;;
        5) sync=true; continue ;;
        *) printf 'Invalid component. Please try again.\n' >&2; continue 2 ;;
      esac
      case " $clients " in
        *" $client "*) continue ;;
      esac
      clients="${clients:+$clients }$client"
    done
    break 2
  done
done

if [ "$action" = remove ]; then
  printf 'Remove components %s for %s? [y/N] ' "$choices" "$names"
  read -r confirm || exit 0
  case "$confirm" in
    y|Y|[Yy][Ee][Ss]) ;;
    *) exit 0 ;;
  esac
fi

# Check dependencies before changing any of the selected apps.
if [ -n "$clients" ] && ! python3 -c 'import tomllib' 2>/dev/null; then
  printf '%s\n' 'MCP setup and removal require Python 3.11 or newer.' >&2
  exit 1
fi
for client in $clients; do
  if ! command -v "$client" >/dev/null 2>&1; then
    printf '%s is required for the selected MCP registration.\n' "$client" >&2
    exit 1
  fi
done
if [ "$action" = add ]; then
  if "$sync" && ! systemctl --user show -p Version >/dev/null; then
    printf 'Automatic refresh requires a running systemd user session.\n' >&2
    exit 1
  fi
  for app in $apps; do
    image="$HOME/AppImages/$app.appimage"
    if "$sync" && [ -L "$image" ]; then
      printf 'Automatic refresh requires a regular AppImage. Found a symlink at %s.\n' "$image" >&2
      exit 1
    fi
    if { "$cli" || "$sync"; } && { [ ! -f "$image" ] || [ ! -x "$image" ]; }; then
      printf 'Missing or non-executable AppImage: %s\n' "$image" >&2
      exit 1
    fi
    if ! "$cli" && [ -n "$clients" ] && [ ! -x "$HOME/.local/bin/$app-cli" ]; then
      printf 'Missing %s-cli. Include component 1 to install it.\n' "$app" >&2
      exit 1
    fi
  done
fi

# Pass only the validated app names, one per argument.
for app in $apps; do set -- "$@" "$app"; done
if "$windows"; then
  python3 "$dir/window-access.py" "$action" "$@"
fi

# Stop pending refreshes before uninstalling any watched CLI.
if [ "$action" = remove ] && { "$sync" || "$cli"; }; then
  "$dir/manage-sync.sh" remove "$@"
fi

if "$cli" || [ -n "$clients" ]; then
  for app in $apps; do
    printf '\n%s\n' "$app"
    if [ "$action" = add ] && "$cli"; then run_component cli; fi
    for client in $clients; do run_component "$client"; done
    if [ "$action" = remove ] && "$cli"; then run_component cli; fi
  done
fi
if [ "$action" = add ] && "$sync"; then
  "$dir/manage-sync.sh" add "$@"
fi
if [ "$action" = add ] && [ -n "$clients" ] && ! "$windows"; then
  printf '%s\n' 'For live editing, choose component 4 or enable access in the AI Agents settings of each app.'
fi
printf '%s\n' 'Done.'
