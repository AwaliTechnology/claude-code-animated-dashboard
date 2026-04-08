# Claude Code Animated Dashboard

A real-time animated dashboard for [Claude Code](https://claude.com/product/claude-code) that shows what Claude is doing as it works — inspired by ChatDev's visual cockpit.

![Terminal TUI](https://img.shields.io/badge/Terminal-Braille_Animation-00ffcc) ![Browser](https://img.shields.io/badge/Browser-Phaser_3-0088ff) ![Zero Deps](https://img.shields.io/badge/Dependencies-Zero_pip_installs-00ff88)

## What It Does

Every time Claude Code uses a tool (reads a file, edits code, runs a command, searches), hooks fire and update a shared state file. Two dashboards read this state in real time:

**Terminal TUI** (tmux bottom pane) — Braille sub-pixel animation with:
- Rotating hexagon avatar that changes behavior per state (faster when searching, shaking when executing, scan lines when reading)
- Starfield flying toward you — speed varies by activity
- Context gauge arc around the avatar
- Stats panel: context %, cost, lines changed, model
- Scrolling activity log

**Browser Dashboard** (Phaser 3) — Full WebGL canvas with:
- Particle starfield background
- Geometric avatar with state-based animations and particle bursts
- Smooth color transitions between states
- Radial context gauge with tick marks
- Dark cyberpunk/mission control aesthetic

## Architecture

```
Claude Code (top tmux pane)
    │
    ├── PreToolUse hook ──→ hook_event.py ──→ writes ──╮
    ├── PostToolUse hook ─→ hook_event.py ──→ writes ──┤
    ├── Stop hook ────────→ hook_event.py ──→ writes ──┤
    │                                                   ▼
    ├── statusline ───→ statusline_enhanced.py ──→ /tmp/claude-dashboard-state.json
    │                                                   ▲
    │                                          reads every 80-200ms
    │                                                   │
    ├── TUI (bottom tmux pane) ◄────────────────────────┤
    └── Browser (localhost:3000) ◄──────────────────────╯
```

## Install

```bash
git clone https://github.com/AwaliTechnology/claude-code-animated-dashboard.git
cd claude-code-animated-dashboard
chmod +x install.sh
./install.sh
source ~/.zshrc  # or ~/.bashrc
```

## Usage

```bash
# Launch Claude Code with terminal dashboard below + browser dashboard
adash

# Pass args through to Claude Code
adash --resume
adash --model sonnet

# Just the browser dashboard (if server is running)
open http://127.0.0.1:3000
```

## Files

| File | Purpose |
|------|---------|
| `hook_event.py` | Receives hook JSON on stdin, writes activity state to shared state file |
| `statusline_enhanced.py` | Drop-in statusline replacement — ANSI fuel gauge + writes session stats |
| `server.py` | Zero-dep Python HTTP server (`localhost:3000`) for the browser dashboard |
| `index.html` | Phaser 3 browser dashboard — dark theme, animated canvas, 3-column layout |
| `tui.py` | Braille-pixel curses TUI — starfield, rotating hexagon, activity log |
| `launch.sh` | tmux orchestrator — splits panes, starts server, opens browser |
| `install.sh` | One-command installer — copies files, updates settings, adds alias |

## Requirements

- **Claude Code** (CLI)
- **Python 3** (built-in on macOS/Linux)
- **tmux** (installed automatically by `install.sh` via brew)
- No pip installs needed — zero external Python dependencies

## Activity States

The dashboard visualizes these states based on which tool Claude is using:

| State | Tools | Animation |
|-------|-------|-----------|
| Reading | Read | Scan line sweeps through hexagon |
| Writing | Edit, Write | Spark particles, fast pulse |
| Searching | Grep, Glob | Fast rotation, expanding rings |
| Executing | Bash | Shake/vibrate effect |
| Thinking | Agent, Skill | Medium rotation, expanding rings |
| Browsing | WebFetch, WebSearch | Horizontal stretch oscillation |
| Planning | EnterPlanMode, Tasks | Slow rotation, nested shapes |
| Idle | (5s timeout) | Slow drift, dim starfield |

## License

MIT
