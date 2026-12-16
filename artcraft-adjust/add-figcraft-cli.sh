#!/bin/sh
set -e

mkdir -p "$HOME/.local/bin"

cat > "$HOME/.local/bin/figcraft-cli" <<'EOF'
#!/bin/sh
exec "$HOME/AppImages/figcraft.appimage" cli "$@"
EOF

chmod +x "$HOME/.local/bin/figcraft-cli"
