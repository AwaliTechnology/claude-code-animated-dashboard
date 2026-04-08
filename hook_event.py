#!/usr/bin/env python3
"""Claude Code hook handler — writes activity state to shared dashboard file.

Called by PreToolUse, PostToolUse, and Stop hooks via stdin JSON.
Must complete in < 20ms to avoid slowing Claude Code.
"""
import sys
import json
import time
import os
import tempfile

STATE_FILE = "/tmp/claude-dashboard-state.json"
MAX_LOG = 20

TOOL_STATE_MAP = {
    "Read": "reading",
    "Edit": "writing",
    "Write": "writing",
    "Grep": "searching",
    "Glob": "searching",
    "Bash": "executing",
    "Agent": "thinking",
    "WebFetch": "browsing",
    "WebSearch": "browsing",
    "EnterPlanMode": "planning",
    "ExitPlanMode": "planning",
    "NotebookEdit": "writing",
    "Skill": "thinking",
    "TaskCreate": "planning",
    "TaskUpdate": "planning",
}


def extract_detail(tool_name, tool_input):
    """Extract a human-readable detail string from tool input."""
    if not tool_input:
        return ""
    if isinstance(tool_input, str):
        try:
            tool_input = json.loads(tool_input)
        except (json.JSONDecodeError, TypeError):
            return tool_input[:60]
    if not isinstance(tool_input, dict):
        return str(tool_input)[:60]

    if tool_name in ("Read", "Write"):
        return tool_input.get("file_path", "")
    if tool_name == "Edit":
        return tool_input.get("file_path", "")
    if tool_name == "Grep":
        pat = tool_input.get("pattern", "")
        return f"/{pat}/" if pat else ""
    if tool_name == "Glob":
        return tool_input.get("pattern", "")
    if tool_name == "Bash":
        cmd = tool_input.get("command", "")
        return cmd[:80] if cmd else ""
    if tool_name == "Agent":
        return tool_input.get("description", tool_input.get("prompt", ""))[:60]
    if tool_name in ("WebFetch", "WebSearch"):
        return tool_input.get("url", tool_input.get("query", ""))[:60]
    # fallback: first string value
    for v in tool_input.values():
        if isinstance(v, str) and v:
            return v[:60]
    return ""


def main():
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            return
        event = json.loads(raw)
    except (json.JSONDecodeError, IOError):
        return

    hook_name = event.get("hook_event_name", "")
    tool_name = event.get("tool_name", "")
    tool_input = event.get("tool_input", {})

    # Determine phase
    if "PreToolUse" in hook_name:
        phase = "pre"
    elif "PostToolUse" in hook_name:
        phase = "post"
    elif "Stop" in hook_name:
        phase = "stop"
        tool_name = "Stop"
    else:
        phase = "unknown"

    state = TOOL_STATE_MAP.get(tool_name, "thinking")
    if phase == "stop":
        state = "idle"

    detail = extract_detail(tool_name, tool_input)
    now = time.time()

    # Read existing state
    try:
        with open(STATE_FILE, "r") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, IOError):
        data = {}

    # Update activity
    data["activity"] = {
        "state": state,
        "tool_name": tool_name,
        "detail": detail,
        "phase": phase,
        "updated_at": now,
    }

    # Append to log
    log = data.get("log", [])
    log.append({
        "ts": now,
        "tool": tool_name,
        "detail": detail,
        "phase": phase,
    })
    data["log"] = log[-MAX_LOG:]

    # Atomic write
    try:
        fd, tmp = tempfile.mkstemp(dir="/tmp", prefix="claude-dash-")
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)
        os.replace(tmp, STATE_FILE)
    except IOError:
        pass


if __name__ == "__main__":
    main()
