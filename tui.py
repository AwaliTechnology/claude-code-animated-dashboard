#!/usr/bin/env python3
"""3-column curses TUI dashboard with braille-pixel animation.

Each terminal cell = 2x4 braille dots = 8 sub-pixels.
This gives smooth, Phaser-like rendering in the terminal.

Layout: [Stats Left] | [Animation Center] | [Activity Log Right]
"""
import curses
import json
import math
import random
import time

STATE_FILE = "/tmp/claude-dashboard-state.json"

STATE_INFO = {
    "idle":      ("IDLE",      8),
    "thinking":  ("THINKING",  6),
    "reading":   ("READING",   4),
    "writing":   ("WRITING",   2),
    "searching": ("SEARCHING", 3),
    "executing": ("EXECUTING", 1),
    "browsing":  ("BROWSING",  5),
    "planning":  ("PLANNING",  6),
}

TOOL_COLORS = {
    "Read": 4, "Edit": 2, "Write": 2, "Grep": 3,
    "Glob": 3, "Bash": 1, "Agent": 6, "Stop": 8,
}

# ═══════════════════════════════════════════════════════════
#  Braille Canvas — each char cell is 2 wide x 4 tall dots
# ═══════════════════════════════════════════════════════════
BRAILLE_BASE = 0x2800
BRAILLE_MAP = [
    [0x01, 0x08],
    [0x02, 0x10],
    [0x04, 0x20],
    [0x40, 0x80],
]


class BrailleCanvas:
    """Sub-pixel canvas using Unicode braille characters."""

    def __init__(self, char_w, char_h):
        self.char_w = char_w
        self.char_h = char_h
        self.px_w = char_w * 2
        self.px_h = char_h * 4
        self.pixels = set()

    def clear(self):
        self.pixels.clear()

    def set(self, x, y):
        ix, iy = int(round(x)), int(round(y))
        if 0 <= ix < self.px_w and 0 <= iy < self.px_h:
            self.pixels.add((ix, iy))

    def line(self, x0, y0, x1, y1):
        dx = x1 - x0
        dy = y1 - y0
        steps = max(int(math.sqrt(dx * dx + dy * dy) * 1.5), 1)
        for i in range(steps + 1):
            t = i / steps
            self.set(x0 + dx * t, y0 + dy * t)

    def circle(self, cx, cy, r, start=0, end=2 * math.pi):
        steps = max(int(abs(end - start) * r * 0.8), 20)
        for i in range(steps + 1):
            a = start + (end - start) * i / steps
            self.set(cx + math.cos(a) * r, cy + math.sin(a) * r)

    def polygon(self, cx, cy, r, sides, angle):
        pts = []
        for i in range(sides):
            a = angle + i * 2 * math.pi / sides
            pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        for i in range(sides):
            self.line(pts[i][0], pts[i][1], pts[(i + 1) % sides][0], pts[(i + 1) % sides][1])

    def filled_circle(self, cx, cy, r):
        for dy in range(int(-r) - 1, int(r) + 2):
            for dx in range(int(-r) - 1, int(r) + 2):
                if dx * dx + dy * dy <= r * r:
                    self.set(cx + dx, cy + dy)

    def render(self):
        rows = []
        for cr in range(self.char_h):
            chars = []
            for cc in range(self.char_w):
                code = BRAILLE_BASE
                px_x = cc * 2
                px_y = cr * 4
                for dy in range(4):
                    for dx in range(2):
                        if (px_x + dx, px_y + dy) in self.pixels:
                            code |= BRAILLE_MAP[dy][dx]
                chars.append(chr(code))
            rows.append("".join(chars))
        return rows


class Star:
    """A single star in the starfield, moving outward from center."""
    __slots__ = ('x', 'y', 'z', 'speed')

    def __init__(self, px_w, px_h):
        self.x = random.uniform(-0.5, 0.5)
        self.y = random.uniform(-0.5, 0.5)
        self.z = random.uniform(0.01, 1.0)
        self.speed = random.uniform(0.3, 1.0)

    def update(self, dt, speed_mult):
        self.z -= dt * self.speed * speed_mult
        if self.z <= 0.005:
            self.x = random.uniform(-0.5, 0.5)
            self.y = random.uniform(-0.5, 0.5)
            self.z = random.uniform(0.8, 1.0)
            self.speed = random.uniform(0.3, 1.0)

    def project(self, cx, cy, scale):
        """Project 3D position to 2D pixel coords."""
        sx = cx + (self.x / self.z) * scale
        sy = cy + (self.y / self.z) * scale * 0.5  # aspect ratio correction
        return sx, sy


class Starfield:
    """Parallax starfield that flies toward the viewer."""

    def __init__(self, count, px_w, px_h):
        self.stars = [Star(px_w, px_h) for _ in range(count)]
        self.px_w = px_w
        self.px_h = px_h

    def resize(self, px_w, px_h):
        self.px_w = px_w
        self.px_h = px_h

    def update_and_draw(self, canvas, dt, speed_mult=1.0):
        cx = canvas.px_w / 2
        cy = canvas.px_h / 2
        scale = min(canvas.px_w, canvas.px_h) * 0.4

        for star in self.stars:
            star.update(dt, speed_mult)
            sx, sy = star.project(cx, cy, scale)

            # Only draw if on screen
            if 0 <= sx < canvas.px_w and 0 <= sy < canvas.px_h:
                # Brighter (bigger) when closer
                if star.z < 0.3:
                    # Draw a small streak for close stars
                    dx = (star.x / star.z) * scale * 0.02 * speed_mult
                    dy = (star.y / star.z) * scale * 0.01 * speed_mult
                    canvas.line(sx, sy, sx + dx, sy + dy)
                else:
                    canvas.set(sx, sy)


def read_state():
    try:
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, IOError):
        return {}


def gauge_bar(pct, width):
    filled = max(0, min(width, int(pct / 100 * width)))
    return "█" * filled + "░" * (width - filled)


def safe_addstr(win, row, col, text, attr=0):
    try:
        win.addstr(row, col, text, attr)
    except curses.error:
        pass


def main(stdscr):
    curses.curs_set(0)
    stdscr.timeout(80)  # ~12fps
    stdscr.nodelay(True)

    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_RED, -1)
    curses.init_pair(2, curses.COLOR_GREEN, -1)
    curses.init_pair(3, curses.COLOR_YELLOW, -1)
    curses.init_pair(4, curses.COLOR_BLUE, -1)
    curses.init_pair(5, curses.COLOR_MAGENTA, -1)
    curses.init_pair(6, curses.COLOR_CYAN, -1)
    curses.init_pair(7, curses.COLOR_WHITE, -1)
    curses.init_pair(8, 8, -1)

    frame = 0
    last_activity_ts = 0
    canvas = None
    starfield = None
    prev_center_w = 0
    prev_center_h = 0
    last_time = time.time()

    LEFT_W = 22
    RIGHT_W = 34

    while True:
        key = stdscr.getch()
        if key == ord('q') or key == ord('Q'):
            break

        frame += 1
        t = time.time()

        data = read_state()
        session = data.get("session", {})
        activity = data.get("activity", {})
        log = data.get("log", [])

        h, w = stdscr.getmaxyx()
        if h < 5 or w < 60:
            stdscr.erase()
            safe_addstr(stdscr, 0, 0, "Terminal too small (60x5+)")
            stdscr.refresh()
            continue

        stdscr.erase()

        state = activity.get("state", "idle")
        tool = activity.get("tool_name", "")
        detail = activity.get("detail", "")
        act_ts = activity.get("updated_at", 0)

        if act_ts != last_activity_ts:
            last_activity_ts = act_ts
        if time.time() - last_activity_ts > 5:
            state = "idle"

        state_label, state_color = STATE_INFO.get(state, STATE_INFO["idle"])

        center_start = LEFT_W + 1
        center_w = w - LEFT_W - RIGHT_W - 2
        center_end = center_start + center_w
        right_start = center_end + 1
        anim_h = h - 1

        # ═══════════════════════════════════════
        # Header
        # ═══════════════════════════════════════
        header = " CLAUDE CODE DASHBOARD "
        pad = "═" * ((w - len(header)) // 2)
        hline = (pad + header + pad)[:w]
        if len(hline) < w:
            hline += "═" * (w - len(hline))
        safe_addstr(stdscr, 0, 0, hline[:w - 1], curses.color_pair(6) | curses.A_BOLD)

        # Vertical separators
        for row in range(1, h):
            safe_addstr(stdscr, row, LEFT_W, "│", curses.color_pair(8))
            if center_end < w:
                safe_addstr(stdscr, row, center_end, "│", curses.color_pair(8))

        # ═══════════════════════════════════════
        # LEFT: Stats
        # ═══════════════════════════════════════
        pct = session.get("context_remaining_pct", -1)
        cost = session.get("cost_usd", 0)
        lines_a = session.get("lines_added", 0)
        lines_r = session.get("lines_removed", 0)
        model = session.get("model", "")

        row = 1
        if row < h:
            safe_addstr(stdscr, row, 1, "CONTEXT", curses.color_pair(8))
            row += 1
        if row < h:
            if pct >= 0:
                gc = curses.color_pair(2) if pct > 60 else curses.color_pair(3) if pct > 30 else curses.color_pair(1)
                if pct <= 30 and frame % 4 < 2:
                    gc |= curses.A_BOLD
                safe_addstr(stdscr, row, 1, f"{pct:.0f}%", gc | curses.A_BOLD)
            else:
                safe_addstr(stdscr, row, 1, "--%", curses.color_pair(8))
            row += 1
        if row < h:
            gw = min(18, LEFT_W - 2)
            gc = curses.color_pair(2) if pct > 60 else curses.color_pair(3) if pct > 30 else curses.color_pair(1)
            safe_addstr(stdscr, row, 1, gauge_bar(max(0, pct), gw) if pct >= 0 else "░" * gw, gc if pct >= 0 else curses.color_pair(8))
            row += 2

        if row < h:
            safe_addstr(stdscr, row, 1, "COST", curses.color_pair(8))
            row += 1
        if row < h:
            safe_addstr(stdscr, row, 1, f"${cost:.2f}", curses.color_pair(6) | curses.A_BOLD)
            row += 2

        if row < h:
            safe_addstr(stdscr, row, 1, "LINES", curses.color_pair(8))
            row += 1
        if row < h:
            safe_addstr(stdscr, row, 1, f"+{lines_a}", curses.color_pair(2) | curses.A_BOLD)
            off = len(f"+{lines_a}") + 1
            safe_addstr(stdscr, row, 1 + off, f"-{lines_r}", curses.color_pair(1) | curses.A_BOLD)
            row += 2

        if row < h:
            safe_addstr(stdscr, row, 1, "MODEL", curses.color_pair(8))
            row += 1
        if row < h and model:
            safe_addstr(stdscr, row, 1, model[:LEFT_W - 2], curses.color_pair(5))
            row += 2

        if row < h:
            safe_addstr(stdscr, row, 1, "STATUS", curses.color_pair(8))
            row += 1
        if row < h:
            safe_addstr(stdscr, row, 1, state_label, curses.color_pair(state_color) | curses.A_BOLD)

        # ═══════════════════════════════════════
        # CENTER: Braille animation
        # ═══════════════════════════════════════
        # Delta time for smooth animation
        now = time.time()
        dt = min(now - last_time, 0.2)  # cap to avoid jumps
        last_time = now

        if center_w > 8 and anim_h > 3:
            if center_w != prev_center_w or anim_h != prev_center_h:
                canvas = BrailleCanvas(center_w, anim_h)
                starfield = Starfield(120, canvas.px_w, canvas.px_h)
                prev_center_w = center_w
                prev_center_h = anim_h

            canvas.clear()

            # Star speed varies by state — faster when active
            star_speed = 0.5
            if state in ("searching", "executing"):
                star_speed = 2.5
            elif state in ("thinking", "writing", "reading"):
                star_speed = 1.2
            elif state == "idle":
                star_speed = 0.3

            # Draw starfield FIRST (behind everything)
            if starfield:
                starfield.update_and_draw(canvas, dt, star_speed)

            pcx = canvas.px_w / 2
            pcy = canvas.px_h / 2
            max_r = min(canvas.px_w / 2, canvas.px_h / 2) * 0.6

            rot_speed = 0.3
            pulse_amp = 0.08
            pulse_freq = 1.5
            show_rings = False
            shake = 0
            n_inner = 1

            if state == "idle":
                rot_speed = 0.15; pulse_amp = 0.04; pulse_freq = 0.8
            elif state == "thinking":
                rot_speed = 0.8; pulse_amp = 0.15; pulse_freq = 2; show_rings = True; n_inner = 2
            elif state == "reading":
                rot_speed = 0.3; pulse_amp = 0.06
            elif state == "writing":
                rot_speed = 0.5; pulse_amp = 0.2; pulse_freq = 3
            elif state == "searching":
                rot_speed = 1.5; pulse_amp = 0.12; pulse_freq = 2.5; show_rings = True; n_inner = 2
            elif state == "executing":
                rot_speed = 0.6; shake = 1.5; pulse_amp = 0.15
            elif state == "browsing":
                rot_speed = 0.4; pulse_amp = 0.1
            elif state == "planning":
                rot_speed = 0.2; pulse_amp = 0.06; n_inner = 3

            angle = t * rot_speed
            pulse = 1 + math.sin(t * pulse_freq * math.pi) * pulse_amp
            sx = pcx + (shake * math.sin(t * 37) * 2 if shake else 0)
            sy = pcy + (shake * math.cos(t * 41) * 2 if shake else 0)

            # Outer glow rings
            for i in range(3):
                r = (max_r + (i + 1) * 6) * pulse
                canvas.polygon(sx, sy, r, 6, angle * (1 if i % 2 == 0 else -1))

            # Main hexagon
            canvas.polygon(sx, sy, max_r * pulse, 6, angle)

            # Inner shapes
            for i in range(n_inner):
                sides = 3 + i
                r = (max_r * (0.55 - i * 0.15)) * pulse
                ia = -angle * (1 + i * 0.5)
                canvas.polygon(sx, sy, r, sides, ia)

            # Core circle
            core_r = (max_r * 0.15 + math.sin(t * pulse_freq * 2 * math.pi) * max_r * 0.06) * pulse
            canvas.filled_circle(sx, sy, core_r)

            # Reading scan line
            if state == "reading":
                scan_y = pcy - max_r * 0.6 + ((t * 20) % (max_r * 1.2))
                canvas.line(sx - max_r * 0.7, scan_y, sx + max_r * 0.7, scan_y)

            # Expanding rings
            if show_rings:
                for i in range(3):
                    ring_t = (t + i * 0.7) % 2.5
                    ring_r = ring_t / 2.5 * max_r * 1.2
                    if ring_r > 2:
                        canvas.circle(sx, sy, ring_r)

            # Context arc
            if pct >= 0:
                arc_r = max_r * 1.35
                arc_start = -math.pi / 2
                arc_end = arc_start + (pct / 100) * 2 * math.pi
                canvas.circle(sx, sy, arc_r, arc_start, arc_end)
                for i in range(10):
                    tick_a = arc_start + i * 2 * math.pi / 10
                    inner = arc_r - 3
                    outer = arc_r + 3
                    canvas.line(
                        sx + math.cos(tick_a) * inner, sy + math.sin(tick_a) * inner,
                        sx + math.cos(tick_a) * outer, sy + math.sin(tick_a) * outer,
                    )

            # Render braille
            rows = canvas.render()
            for ry, row_str in enumerate(rows):
                sy_screen = 1 + ry
                if sy_screen >= h:
                    break
                safe_addstr(stdscr, sy_screen, center_start, row_str[:center_w], curses.color_pair(state_color) | curses.A_BOLD)

            # State label above
            sl_x = center_start + (center_w - len(state_label)) // 2
            safe_addstr(stdscr, 1, sl_x, state_label, curses.color_pair(state_color) | curses.A_BOLD)

            # Tool + detail below
            bot = min(h - 2, 1 + anim_h - 2)
            if tool and bot > 2:
                tl = tool[:center_w]
                tx = center_start + (center_w - len(tl)) // 2
                safe_addstr(stdscr, bot, tx, tl, curses.color_pair(7) | curses.A_BOLD)
            if detail and bot + 1 < h:
                dl = detail[:center_w]
                dx = center_start + (center_w - len(dl)) // 2
                safe_addstr(stdscr, bot + 1, dx, dl, curses.color_pair(8))

        # ═══════════════════════════════════════
        # RIGHT: Activity Log
        # ═══════════════════════════════════════
        if right_start < w:
            rw = w - right_start - 1
            safe_addstr(stdscr, 1, right_start + 1, "ACTIVITY LOG", curses.color_pair(8))
            safe_addstr(stdscr, 2, right_start + 1, "─" * min(rw, 12), curses.color_pair(8))

            if log:
                log_rows = h - 3
                recent = log[-log_rows:]
                recent.reverse()
                for i, entry in enumerate(recent):
                    row = 3 + i
                    if row >= h:
                        break
                    ts = time.strftime("%H:%M:%S", time.localtime(entry.get("ts", 0)))
                    etool = entry.get("tool", "?")
                    edetail = entry.get("detail", "")
                    ephase = "▶" if entry.get("phase") == "pre" else "■" if entry.get("phase") == "post" else "●"
                    tc = TOOL_COLORS.get(etool, 7)

                    col = right_start + 1
                    safe_addstr(stdscr, row, col, ts, curses.color_pair(8))
                    col += 9
                    if col < w - 1:
                        safe_addstr(stdscr, row, col, ephase, curses.color_pair(tc))
                        col += 2
                    if col < w - 1:
                        safe_addstr(stdscr, row, col, f"{etool[:6]:<6}", curses.color_pair(tc) | curses.A_BOLD)
                        col += 7
                    remaining = w - col - 1
                    if remaining > 0 and edetail:
                        safe_addstr(stdscr, row, col, edetail[:remaining], curses.color_pair(7))

        stdscr.refresh()


if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass
