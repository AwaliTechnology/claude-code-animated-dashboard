#!/usr/bin/env bash
set -euo pipefail

DASHBOARD_DIR="$HOME/.claude/dashboard"
SETTINGS_FILE="$HOME/.claude/settings.json"

echo "Installing Claude Code Animated Dashboard..."
echo ""

# Create dashboard directory
mkdir -p "$DASHBOARD_DIR"

# Copy files
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cp "$SCRIPT_DIR/hook_event.py" "$DASHBOARD_DIR/"
cp "$SCRIPT_DIR/statusline_enhanced.py" "$DASHBOARD_DIR/"
cp "$SCRIPT_DIR/server.py" "$DASHBOARD_DIR/"
cp "$SCRIPT_DIR/index.html" "$DASHBOARD_DIR/"
cp "$SCRIPT_DIR/tui.py" "$DASHBOARD_DIR/"
cp "$SCRIPT_DIR/launch.sh" "$DASHBOARD_DIR/"
chmod +x "$DASHBOARD_DIR/launch.sh"

echo "Dashboard files installed to $DASHBOARD_DIR"

# Check for tmux
if ! command -v tmux &>/dev/null; then
    echo ""
    echo "tmux not found. Installing via brew..."
    if command -v brew &>/dev/null; then
        brew install tmux
    else
        echo "ERROR: brew not found. Please install tmux manually."
        exit 1
    fi
fi

# Update settings.json with hooks + enhanced statusline
if [ -f "$SETTINGS_FILE" ]; then
    echo ""
    echo "Updating $SETTINGS_FILE..."
    # Use Python to merge settings safely
    python3 -c "
import json, sys

with open('$SETTINGS_FILE', 'r') as f:
    settings = json.load(f)

hook_cmd = 'python3 $DASHBOARD_DIR/hook_event.py'
hook_entry = {'hooks': [{'type': 'command', 'command': hook_cmd, 'timeout': 10000}]}

settings['statusLine'] = {
    'type': 'command',
    'command': 'python3 $DASHBOARD_DIR/statusline_enhanced.py'
}
settings['hooks'] = {
    'PreToolUse': [hook_entry],
    'PostToolUse': [hook_entry],
    'Stop': [hook_entry],
}

with open('$SETTINGS_FILE', 'w') as f:
    json.dump(settings, f, indent=2)
    f.write('\n')

print('Settings updated successfully.')
"
else
    echo ""
    echo "WARNING: $SETTINGS_FILE not found. Creating with dashboard config..."
    python3 -c "
import json

hook_cmd = 'python3 $DASHBOARD_DIR/hook_event.py'
hook_entry = {'hooks': [{'type': 'command', 'command': hook_cmd, 'timeout': 10000}]}

settings = {
    'statusLine': {
        'type': 'command',
        'command': 'python3 $DASHBOARD_DIR/statusline_enhanced.py'
    },
    'hooks': {
        'PreToolUse': [hook_entry],
        'PostToolUse': [hook_entry],
        'Stop': [hook_entry],
    }
}

with open('$SETTINGS_FILE', 'w') as f:
    json.dump(settings, f, indent=2)
    f.write('\n')

print('Settings file created.')
"
fi

# Add alias to shell rc
SHELL_RC=""
if [ -f "$HOME/.zshrc" ]; then
    SHELL_RC="$HOME/.zshrc"
elif [ -f "$HOME/.bashrc" ]; then
    SHELL_RC="$HOME/.bashrc"
fi

if [ -n "$SHELL_RC" ]; then
    if ! grep -q "alias adash=" "$SHELL_RC" 2>/dev/null; then
        echo "" >> "$SHELL_RC"
        echo "# Claude Code Dashboard" >> "$SHELL_RC"
        echo "alias adash='~/.claude/dashboard/launch.sh --browser --continue'" >> "$SHELL_RC"
        echo "Added 'adash' alias to $SHELL_RC"
    else
        echo "'adash' alias already exists in $SHELL_RC"
    fi
fi

echo ""
echo "Installation complete!"
echo ""
echo "Usage:"
echo "  adash                  # Launch with dashboard + continue last session"
echo "  adash --browser        # Also open browser dashboard"
echo "  ~/.claude/dashboard/launch.sh   # Direct launch"
echo ""
echo "Run 'source $SHELL_RC' then 'adash' to get started."
