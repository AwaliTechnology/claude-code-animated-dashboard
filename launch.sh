#!/usr/bin/env bash
set -euo pipefail

DASHBOARD_DIR="$(cd "$(dirname "$0")" && pwd)"
PORT="${CLAUDE_DASHBOARD_PORT:-3000}"
STATE_FILE="/tmp/claude-dashboard-state.json"
PID_FILE="/tmp/claude-dashboard-server.pid"
SESSION="claude-dash"

# ── Helpers ──
cleanup() {
    if [ -f "$PID_FILE" ]; then
        kill "$(cat "$PID_FILE")" 2>/dev/null || true
        rm -f "$PID_FILE"
    fi
}

# ── Kill stale dashboard server ──
if [ -f "$PID_FILE" ]; then
    kill "$(cat "$PID_FILE")" 2>/dev/null || true
    rm -f "$PID_FILE"
    sleep 0.3
fi

# ── Ensure tmux is installed ──
if ! command -v tmux &>/dev/null; then
    echo "Installing tmux..."
    brew install tmux
fi

# ── Initialize empty state file ──
echo '{"activity":{"state":"idle","tool_name":"","detail":"","phase":"","updated_at":0},"log":[],"session":{}}' > "$STATE_FILE"

# ── Start browser dashboard server ──
python3 "$DASHBOARD_DIR/server.py" --port "$PORT" &
echo $! > "$PID_FILE"
sleep 0.5

# ── Optionally open browser (pass --browser flag) ──
if [[ "${1:-}" == "--browser" ]]; then
    if command -v open &>/dev/null; then
        open "http://127.0.0.1:${PORT}"
    elif command -v xdg-open &>/dev/null; then
        xdg-open "http://127.0.0.1:${PORT}"
    fi
    shift
fi

# ── Kill any existing session ──
tmux kill-session -t "$SESSION" 2>/dev/null || true

# ── Build the tmux layout ──
# Top pane (75%): Claude Code
# Bottom pane (25%): Terminal dashboard TUI
tmux new-session -d -s "$SESSION" -x "$(tput cols)" -y "$(tput lines)" \
    "claude $*; tmux kill-session -t $SESSION"

tmux split-window -v -t "$SESSION" -p 25 \
    "python3 $DASHBOARD_DIR/tui.py"

# Enable mouse so scroll works correctly in each pane
tmux set-option -t "$SESSION" mouse on

# Focus the top pane (Claude Code) for input
tmux select-pane -t "$SESSION:0.0"

# ── Attach ──
echo "Browser dashboard: http://127.0.0.1:${PORT}"
tmux attach-session -t "$SESSION"

# ── Cleanup on exit ──
cleanup
