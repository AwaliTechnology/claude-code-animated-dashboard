#!/usr/bin/env python3
"""Enhanced statusline — outputs to stdout for Claude Code AND writes session
stats to the shared dashboard state file.

Drop-in replacement for ~/.claude/statusline.py with dashboard integration.
"""
import sys
import json
import time
import os
import tempfile

STATE_FILE = "/tmp/claude-dashboard-state.json"

d = json.load(sys.stdin)
cw = d.get("context_window", {})
cost = d.get("cost", {})
model = d.get("model", {})

R = "\033[0m"
DIM = "\033[2m"
BOLD = "\033[1m"
RED = "\033[31m"
GRN = "\033[32m"
YEL = "\033[33m"
CYN = "\033[36m"
MAG = "\033[35m"
BRED = "\033[91m"
BGRN = "\033[92m"
BYEL = "\033[93m"

SEP = f" {DIM}\u2502{R} "

# ── Fuel Gauge ──
r_val = cw.get("remaining_percentage")
if r_val is not None:
    r = int(r_val)
    nc = BGRN if r > 60 else BYEL if r > 30 else BRED
    needle = min(9, max(0, r * 9 // 100))

    if r > 80:   circle = "●"
    elif r > 60: circle = "◕"
    elif r > 40: circle = "◑"
    elif r > 20: circle = "◔"
    else:        circle = "○"

    ticks = []
    for i in range(10):
        if i < 3:   tc = RED
        elif i < 7: tc = YEL
        else:       tc = GRN
        if i == needle:
            ticks.append(f"{nc}{BOLD}◆{R}")
        else:
            ticks.append(f"{tc}━{R}")

    gauge = "".join(ticks)
    ctx = f"{nc}{circle}{R} {DIM}E{R}╶{gauge}╴{DIM}F{R} {nc}{BOLD}{r}%{R}"
else:
    r = None
    ctx = f"{DIM}○ E╶━━━━━━━━━━╴F --%{R}"

# ── Instruments ──
usd = cost.get("total_cost_usd", 0)
add = cost.get("total_lines_added", 0)
rem = cost.get("total_lines_removed", 0)
mname = model.get("display_name", "?")

cost_str = f"{CYN}◈ ${usd:.2f}{R}"
delta = f"{GRN}▲{add}{R} {RED}▼{rem}{R}"
mod = f"{MAG}⚙ {mname}{R}"

# ── Output to Claude Code status bar (stdout) ──
print(f"{ctx}{SEP}{cost_str}{SEP}{delta}{SEP}{mod}")

# ── Write session stats to dashboard state file ──
try:
    try:
        with open(STATE_FILE, "r") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, IOError):
        data = {}

    data["session"] = {
        "context_remaining_pct": r if r is not None else -1,
        "cost_usd": usd,
        "lines_added": add,
        "lines_removed": rem,
        "model": mname,
        "updated_at": time.time(),
    }

    fd, tmp = tempfile.mkstemp(dir="/tmp", prefix="claude-dash-")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    os.replace(tmp, STATE_FILE)
except Exception:
    pass  # Never let dashboard writes break the status line
