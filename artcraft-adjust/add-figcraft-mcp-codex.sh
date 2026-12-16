#!/bin/sh

exec codex mcp add figcraft --env APPIMAGE_EXTRACT_AND_RUN=1 -- \
  "$HOME/.local/bin/figcraft-cli" mcp --attach 7979
