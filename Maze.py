import sys
import random
import time
from collections import deque
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QComboBox, QFrame
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont,
    QRadialGradient, QKeyEvent
)

COUNTDOWN_SECS = 180   # 3 minutes


# ── Maze Generator ────────────────────────────────────────────────────────────

def generate_maze(rows, cols):
    maze = [[{"N": True, "S": True, "E": True, "W": True} for _ in range(cols)]
            for _ in range(rows)]
    visited = [[False] * cols for _ in range(rows)]

    def carve(r, c):
        visited[r][c] = True
        dirs = [("N", -1, 0), ("S", 1, 0), ("E", 0, 1), ("W", 0, -1)]
        random.shuffle(dirs)
        for d, dr, dc in dirs:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and not visited[nr][nc]:
                opp = {"N": "S", "S": "N", "E": "W", "W": "E"}
                maze[r][c][d] = False
                maze[nr][nc][opp[d]] = False
                carve(nr, nc)

    carve(0, 0)
    return maze


def solve_maze(maze, rows, cols, start=(0, 0)):
    end = (rows - 1, cols - 1)
    queue = deque([(start, [start])])
    visited = {start}
    dirs = {"N": (-1, 0), "S": (1, 0), "E": (0, 1), "W": (0, -1)}
    while queue:
        (r, c), path = queue.popleft()
        if (r, c) == end:
            return path
        for d, (dr, dc) in dirs.items():
            if not maze[r][c][d]:
                nr, nc = r + dr, c + dc
                if (nr, nc) not in visited:
                    visited.add((nr, nc))
                    queue.append(((nr, nc), path + [(nr, nc)]))
    return []


# ── Maze Widget ───────────────────────────────────────────────────────────────

class MazeWidget(QWidget):
    game_over   = pyqtSignal(int)   # 1=P1 wins, 2=AI wins, 0=timeout
    tick_second = pyqtSignal(int)   # remaining seconds

    DIFFICULTIES = {
        "Easy":   (10, 10),
        "Medium": (18, 18),
        "Hard":   (28, 28),
    }
    AI_SPEEDS = {"Slow": 600, "Normal": 330, "Fast": 60}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(520, 520)

        self.C_BG         = QColor("#0d0d1a")
        self.C_WALL       = QColor("#4a9eff")
        self.C_FLOOR      = QColor("#111128")
        self.C_VISITED_P1 = QColor("#1a2a3a")
        self.C_VISITED_AI = QColor("#1a1a2e")
        self.C_P1         = QColor("#ff6b6b")
        self.C_AI         = QColor("#00e5ff")
        self.C_GOAL       = QColor("#ffd700")
        self.C_HINT       = QColor("#00ffaa")

        self.maze = []
        self.rows = self.cols = 0
        self.p1 = (0, 0)
        self.ai = (0, 0)
        self.p1_visited: set = set()
        self.ai_visited: set = set()
        self.solution: list = []
        self.ai_step_idx = 0
        self.show_hint = False
        self.winner = 0          # 0=none/timeout, 1=P1, 2=AI
        self.game_active = False

        # countdown
        self.remaining = COUNTDOWN_SECS
        self._countdown_timer = QTimer(self)
        self._countdown_timer.timeout.connect(self._tick_countdown)

        # AI timer
        self._ai_timer = QTimer(self)
        self._ai_timer.timeout.connect(self._ai_step)

        # pulse
        self._pulse = 0
        self._pulse_timer = QTimer(self)
        self._pulse_timer.timeout.connect(self._tick_pulse)
        self._pulse_timer.start(50)

        self.new_game("Medium", "Normal")

    # ── public API ────────────────────────────────────────────────────────────

    def new_game(self, difficulty="Medium", ai_speed="Normal"):
        self.rows, self.cols = self.DIFFICULTIES[difficulty]
        self.maze = generate_maze(self.rows, self.cols)
        self.solution = solve_maze(self.maze, self.rows, self.cols)

        self.p1 = (0, 0)
        self.ai = (0, 0)
        self.p1_visited = {(0, 0)}
        self.ai_visited = {(0, 0)}
        self.ai_step_idx = 0
        self.show_hint = False
        self.winner = 0
        self.game_active = True
        self.remaining = COUNTDOWN_SECS

        self._ai_timer.stop()
        self._ai_timer.start(self.AI_SPEEDS.get(ai_speed, 220))

        self._countdown_timer.stop()
        self._countdown_timer.start(1000)

        self.tick_second.emit(self.remaining)
        self.setFocus()
        self.update()

    def set_ai_speed(self, speed):
        if self.game_active and not self.winner:
            self._ai_timer.setInterval(self.AI_SPEEDS.get(speed, 220))

    def toggle_hint(self):
        self.show_hint = not self.show_hint
        self.update()

    # ── countdown ─────────────────────────────────────────────────────────────

    def _tick_countdown(self):
        if not self.game_active or self.winner:
            self._countdown_timer.stop()
            return
        self.remaining -= 1
        self.tick_second.emit(self.remaining)
        if self.remaining <= 0:
            self._end_game(0)   # timeout — nobody wins
        self.update()

    # ── AI ────────────────────────────────────────────────────────────────────

    def _ai_step(self):
        if not self.game_active or self.winner:
            return
        if self.ai_step_idx < len(self.solution) - 1:
            self.ai_step_idx += 1
            self.ai = self.solution[self.ai_step_idx]
            self.ai_visited.add(self.ai)
            if self.ai == (self.rows - 1, self.cols - 1):
                self._end_game(2)
        self.update()

    def _end_game(self, who):
        self.winner = who
        self.game_active = False
        self._ai_timer.stop()
        self._countdown_timer.stop()
        self.game_over.emit(who)

    # ── internals ─────────────────────────────────────────────────────────────

    def _tick_pulse(self):
        self._pulse = (self._pulse + 1) % 60
        self.update()

    def _cell_size(self):
        return max(min(self.width() // self.cols, self.height() // self.rows), 4)

    def _draw_offset(self):
        cs = self._cell_size()
        return (self.width() - cs * self.cols) // 2, (self.height() - cs * self.rows) // 2

    # ── paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cs = self._cell_size()
        ox, oy = self._draw_offset()

        p.fillRect(self.rect(), self.C_BG)
        if not self.maze:
            return

        wall_w = max(2, cs // 8)

        # floors
        for r in range(self.rows):
            for c in range(self.cols):
                x, y = ox + c * cs, oy + r * cs
                both = (r, c) in self.p1_visited and (r, c) in self.ai_visited
                if both:
                    p.fillRect(x, y, cs, cs, QColor("#1a263a"))
                elif (r, c) in self.p1_visited:
                    p.fillRect(x, y, cs, cs, self.C_VISITED_P1)
                elif (r, c) in self.ai_visited:
                    p.fillRect(x, y, cs, cs, self.C_VISITED_AI)
                else:
                    p.fillRect(x, y, cs, cs, self.C_FLOOR)

                if self.show_hint and self.solution and (r, c) in self.solution:
                    hc = QColor(self.C_HINT); hc.setAlpha(55)
                    p.fillRect(x + 2, y + 2, cs - 4, cs - 4, hc)

        # walls
        pen = QPen(self.C_WALL, wall_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap)
        p.setPen(pen)
        for r in range(self.rows):
            for c in range(self.cols):
                x, y = ox + c * cs, oy + r * cs
                cell = self.maze[r][c]
                if cell["N"]: p.drawLine(x, y, x + cs, y)
                if cell["S"]: p.drawLine(x, y + cs, x + cs, y + cs)
                if cell["W"]: p.drawLine(x, y, x, y + cs)
                if cell["E"]: p.drawLine(x + cs, y, x + cs, y + cs)

        # goal
        gr, gc = self.rows - 1, self.cols - 1
        gx = ox + gc * cs + cs // 2
        gy = oy + gr * cs + cs // 2
        pr = cs * 0.35 + 4 * abs((self._pulse % 30) / 30 - 0.5)
        glow = QRadialGradient(gx, gy, pr * 2)
        glow.setColorAt(0, QColor(255, 215, 0, 180))
        glow.setColorAt(1, QColor(255, 215, 0, 0))
        p.setBrush(QBrush(glow)); p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(int(gx - pr*2), int(gy - pr*2), int(pr*4), int(pr*4))
        p.setBrush(QBrush(self.C_GOAL))
        p.drawEllipse(int(gx - pr), int(gy - pr), int(pr*2), int(pr*2))

        # players
        self._draw_player(p, self.ai, self.C_AI, cs, ox, oy, "AI")
        self._draw_player(p, self.p1, self.C_P1, cs, ox, oy, "P1")

        # overlay
        if self.winner or (self.game_active is False and self.remaining <= 0):
            overlay = QColor(0, 0, 0, 170)
            p.fillRect(self.rect(), overlay)
            if self.winner == 1:
                msg, col = "🏆  PLAYER 1 WINS!", QColor("#ff6b6b")
            elif self.winner == 2:
                msg, col = "🤖  AI WINS!", QColor("#00e5ff")
            else:
                msg, col = "⏰  TIME'S UP!", QColor("#ff9933")
            p.setPen(col)
            p.setFont(QFont("Consolas", 30, QFont.Weight.Bold))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, msg)

    def _draw_player(self, p, pos, color, cs, ox, oy, label=""):
        r, c = pos
        px = ox + c * cs + cs // 2
        py = oy + r * cs + cs // 2
        pr = cs * 0.30 + 2 * abs((self._pulse % 20) / 20 - 0.5)

        glow = QRadialGradient(px, py, pr * 2.8)
        gc = QColor(color); gc.setAlpha(130)
        glow.setColorAt(0, gc); glow.setColorAt(1, QColor(0, 0, 0, 0))
        p.setBrush(QBrush(glow)); p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(int(px - pr*2.8), int(py - pr*2.8), int(pr*5.6), int(pr*5.6))

        p.setBrush(QBrush(color))
        p.setPen(QPen(QColor("#ffffff"), max(1, cs // 16)))
        p.drawEllipse(int(px - pr), int(py - pr), int(pr*2), int(pr*2))

        if cs >= 18 and label:
            p.setPen(QColor("#0d0d1a"))
            p.setFont(QFont("Consolas", max(6, int(pr * 0.85)), QFont.Weight.Bold))
            p.drawText(int(px - pr), int(py - pr), int(pr*2), int(pr*2),
                       Qt.AlignmentFlag.AlignCenter, label)

    def keyPressEvent(self, event: QKeyEvent):
        if not self.game_active or self.winner:
            return
        r, c = self.p1
        move_map = {
            Qt.Key.Key_Up:    ("N", -1,  0), Qt.Key.Key_W: ("N", -1,  0),
            Qt.Key.Key_Down:  ("S",  1,  0), Qt.Key.Key_S: ("S",  1,  0),
            Qt.Key.Key_Left:  ("W",  0, -1), Qt.Key.Key_A: ("W",  0, -1),
            Qt.Key.Key_Right: ("E",  0,  1), Qt.Key.Key_D: ("E",  0,  1),
        }
        if event.key() not in move_map:
            return
        d, dr, dc = move_map[event.key()]
        if not self.maze[r][c][d]:
            nr, nc = r + dr, c + dc
            self.p1 = (nr, nc)
            self.p1_visited.add((nr, nc))
            if (nr, nc) == (self.rows - 1, self.cols - 1):
                self._end_game(1)
        self.update()


# ── Score Panel ───────────────────────────────────────────────────────────────

class ScorePanel(QFrame):
    def __init__(self, label, color, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"""
            QFrame {{ background: #111128; border: 2px solid {color}; border-radius: 10px; }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(2)
        lbl = QLabel(label)
        lbl.setFont(QFont("Courier New", 11, QFont.Weight.Bold))
        lbl.setStyleSheet(f"color: {color}; border: none;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)
        self.wins_label = QLabel("Wins: 0")
        self.wins_label.setFont(QFont("Courier New", 10))
        self.wins_label.setStyleSheet(f"color: {color}; border: none;")
        self.wins_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.wins_label)
        self.wins = 0

    def add_win(self):
        self.wins += 1
        self.wins_label.setText(f"Wins: {self.wins}")


# ── Countdown Display ─────────────────────────────────────────────────────────

class CountdownLabel(QLabel):
    """Big MM:SS label that pulses red when ≤ 30 s."""

    def __init__(self, parent=None):
        super().__init__("03:00", parent)
        self.setFont(QFont("Courier New", 28, QFont.Weight.Bold))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._urgent = False
        self._flash = False
        self._flash_timer = QTimer(self)
        self._flash_timer.timeout.connect(self._toggle_flash)
        self._set_normal()

    def set_remaining(self, secs: int):
        m, s = divmod(max(secs, 0), 60)
        self.setText(f"{m:02d}:{s:02d}")
        if secs <= 30 and not self._urgent:
            self._urgent = True
            self._flash_timer.start(500)
        elif secs > 30 and self._urgent:
            self._urgent = False
            self._flash_timer.stop()
            self._set_normal()

    def reset(self):
        self._urgent = False
        self._flash = False
        self._flash_timer.stop()
        self._set_normal()
        self.setText("03:00")

    def _toggle_flash(self):
        self._flash = not self._flash
        if self._flash:
            self.setStyleSheet("color: #ff3333; background: transparent;")
        else:
            self.setStyleSheet("color: #ff9933; background: transparent;")

    def _set_normal(self):
        self.setStyleSheet("color: #ffd700; background: transparent;")


# ── Main Window ───────────────────────────────────────────────────────────────

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Maze Challenge — Human vs AI")
        self.setMinimumSize(740, 880)
        self.setStyleSheet("""
            QMainWindow { background: #0d0d1a; }
            QWidget     { background: #0d0d1a; color: #e0e8ff; }
        """)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 14, 20, 14)
        root.setSpacing(10)

        # ── header ──────────────────────────────────────────────────────────
        header = QHBoxLayout()
        title = QLabel("MAZE  CHALLENGE")
        title.setFont(QFont("Courier New", 20, QFont.Weight.Bold))
        title.setStyleSheet("color: #4a9eff; letter-spacing: 4px;")
        header.addWidget(title)
        header.addStretch()

        # countdown in header
        self.countdown = CountdownLabel()
        header.addWidget(self.countdown)
        root.addLayout(header)

        # ── progress bar (visual countdown strip) ────────────────────────────
        self.time_bar = QFrame()
        self.time_bar.setFixedHeight(6)
        self.time_bar.setStyleSheet("background: #ffd700; border-radius: 3px;")
        root.addWidget(self.time_bar)

        # ── score panels ────────────────────────────────────────────────────
        scores = QHBoxLayout()
        scores.setSpacing(12)
        self.p1_panel = ScorePanel("🎮  PLAYER 1  (WASD / ↑↓←→)", "#ff6b6b")
        self.ai_panel = ScorePanel("🤖  AI  (BFS Solver)", "#00e5ff")
        scores.addWidget(self.p1_panel)
        scores.addWidget(self.ai_panel)
        root.addLayout(scores)

        # ── maze ────────────────────────────────────────────────────────────
        self.maze_widget = MazeWidget()
        self.maze_widget.game_over.connect(self._on_game_over)
        self.maze_widget.tick_second.connect(self._on_tick)
        root.addWidget(self.maze_widget, stretch=1)

        # ── controls ────────────────────────────────────────────────────────
        ctrl = QHBoxLayout()
        ctrl.setSpacing(10)

        self.diff_combo = QComboBox()
        self.diff_combo.addItems(["Easy", "Medium", "Hard"])
        self.diff_combo.setCurrentText("Medium")
        self.diff_combo.setFont(QFont("Courier New", 11))
        self.diff_combo.setFixedHeight(40)
        self.diff_combo.setStyleSheet(self._btn_style("#1a2a4a", "#4a9eff"))

        self.speed_combo = QComboBox()
        self.speed_combo.addItems(["Slow", "Normal", "Fast"])
        self.speed_combo.setCurrentText("Normal")
        self.speed_combo.setFont(QFont("Courier New", 11))
        self.speed_combo.setFixedHeight(40)
        self.speed_combo.setStyleSheet(self._btn_style("#1a1a2e", "#00e5ff"))
        self.speed_combo.currentTextChanged.connect(
            lambda s: self.maze_widget.set_ai_speed(s))

        new_btn = self._make_btn("⟳  New Game", "#1a2a4a", "#4a9eff")
        new_btn.clicked.connect(self._new_game)

        hint_btn = self._make_btn("💡  Hint", "#1a2a2a", "#00ffaa")
        hint_btn.clicked.connect(self.maze_widget.toggle_hint)

        for w in (self.diff_combo, self.speed_combo, new_btn, hint_btn):
            ctrl.addWidget(w)
        root.addLayout(ctrl)

        # ── status ──────────────────────────────────────────────────────────
        self.status_label = QLabel(
            "🎮 WASD / arrows  ·  🤖 AI BFS  ·  ⏰ 3 minutes  ·  First to 🏆 wins!")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setFont(QFont("Courier New", 9))
        self.status_label.setStyleSheet("color: #445566;")
        root.addWidget(self.status_label)

        self._bar_full_width = None   # resolved on first resize

    # ── timer bar ─────────────────────────────────────────────────────────────

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._bar_full_width = self.time_bar.parent().width() - 40
        self._refresh_bar(self.maze_widget.remaining)

    def _refresh_bar(self, remaining: int):
        if self._bar_full_width is None:
            return
        frac = max(remaining / COUNTDOWN_SECS, 0)
        w = int(self._bar_full_width * frac)
        if frac > 0.5:
            col = "#ffd700"
        elif frac > 0.25:
            col = "#ff9933"
        else:
            col = "#ff3333"
        self.time_bar.setFixedWidth(max(w, 0))
        self.time_bar.setStyleSheet(f"background: {col}; border-radius: 3px;")

    # ── slots ─────────────────────────────────────────────────────────────────

    def _on_tick(self, remaining: int):
        self.countdown.set_remaining(remaining)
        self._refresh_bar(remaining)

    def _on_game_over(self, winner: int):
        if winner == 1:
            self.p1_panel.add_win()
            self.status_label.setText("🏆  Player 1 wins!  Press ⟳ New Game to rematch.")
            self.status_label.setStyleSheet("color: #ff6b6b; font-weight: bold;")
        elif winner == 2:
            self.ai_panel.add_win()
            self.status_label.setText("🤖  AI wins!  Press ⟳ New Game to rematch.")
            self.status_label.setStyleSheet("color: #00e5ff; font-weight: bold;")
        else:
            self.status_label.setText("⏰  Time's up — nobody reached the goal!  Press ⟳ to retry.")
            self.status_label.setStyleSheet("color: #ff9933; font-weight: bold;")

    def _new_game(self):
        diff  = self.diff_combo.currentText()
        speed = self.speed_combo.currentText()
        self.countdown.reset()
        self.maze_widget.new_game(diff, speed)
        self._refresh_bar(COUNTDOWN_SECS)
        self.status_label.setText(
            "🎮 WASD / arrows  ·  🤖 AI BFS  ·  ⏰ 3 minutes  ·  First to 🏆 wins!")
        self.status_label.setStyleSheet("color: #445566;")

    # ── style helpers ─────────────────────────────────────────────────────────

    def _btn_style(self, bg, border):
        return f"""
            QPushButton, QComboBox {{
                background: {bg}; border: 2px solid {border}; border-radius: 8px;
                color: {border}; padding: 6px 14px;
                font-family: 'Courier New'; font-size: 11px;
                font-weight: bold; letter-spacing: 1px;
            }}
            QPushButton:hover, QComboBox:hover {{ background: {border}; color: #0d0d1a; }}
            QComboBox::drop-down {{ border: none; width: 0px; }}
            QComboBox QAbstractItemView {{
                background: #111128; color: {border}; border: 2px solid {border};
                selection-background-color: {border}; selection-color: #0d0d1a;
            }}
        """

    def _make_btn(self, text, bg, border):
        btn = QPushButton(text)
        btn.setFont(QFont("Courier New", 11, QFont.Weight.Bold))
        btn.setFixedHeight(40)
        btn.setStyleSheet(self._btn_style(bg, border))
        return btn


# ── Entry ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    win = MainWindow()
    win.show()
    sys.exit(app.exec())