#!/bin/sh

exec claude mcp add --scope user --transport stdio figcraft -- \
  "$HOME/.local/bin/figcraft-cli" mcp --attach 7979
