#!/bin/sh
set -eu

script=$(readlink -f -- "$0")
case "${2-}" in
  cli) exec "${script%/*}/craft-cli.sh" remove "$1" ;;
  codex|claude) exec python3 "${script%/*}/craft-mcp.py" remove "$@" ;;
  *) printf 'Choose an app and component through ./setup.sh.\n' >&2; exit 2 ;;
esac
