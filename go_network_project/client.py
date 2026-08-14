import json
import socket
import sys
import threading
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from PyQt5.QtCore import QObject, QPoint, QRect, Qt, QThread, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import (
    QApplication,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


ENCODING = "utf-8"
DEFAULT_PORT = 5555


def safe_int(text: str, fallback: int) -> int:
    try:
        return int(text.strip())
    except Exception:
        return fallback


class NetworkWorker(QObject):
    connected = pyqtSignal()
    disconnected = pyqtSignal()
    error = pyqtSignal(str)
    message = pyqtSignal(dict)

    def __init__(self) -> None:
        super().__init__()
        self._sock: Optional[socket.socket] = None
        self._stop_event = threading.Event()
        self._send_lock = threading.Lock()
        self._reader_thread: Optional[threading.Thread] = None

    def connect_to(self, host: str, port: int) -> None:
        # Ensure a clean previous session.
        self.stop()
        self._stop_event.clear()
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(8.0)
            s.connect((host, port))
            s.settimeout(None)
            self._sock = s
        except Exception as e:
            self._sock = None
            self.error.emit(f"Connection failed: {e}")
            self.disconnected.emit()
            return

        self.connected.emit()
        self._reader_thread = threading.Thread(target=self._read_loop, daemon=True)
        self._reader_thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        try:
            if self._sock:
                self._sock.shutdown(socket.SHUT_RDWR)
        except Exception:
            pass
        try:
            if self._sock:
                self._sock.close()
        except Exception:
            pass
        self._sock = None

        t = self._reader_thread
        self._reader_thread = None
        if t and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=1.0)

    def send(self, payload: Dict[str, Any]) -> None:
        if not self._sock:
            self.error.emit("Not connected.")
            return
        try:
            data = (json.dumps(payload, ensure_ascii=False) + "\n").encode(ENCODING)
            with self._send_lock:
                self._sock.sendall(data)
        except Exception as e:
            self.error.emit(f"Send failed: {e}")
            self.stop()
            self.disconnected.emit()

    def _read_loop(self) -> None:
        buf = ""
        try:
            while not self._stop_event.is_set() and self._sock:
                data = self._sock.recv(4096)
                if not data:
                    break
                buf += data.decode(ENCODING, errors="replace")
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        msg = json.loads(line)
                        if isinstance(msg, dict):
                            self.message.emit(msg)
                        else:
                            self.error.emit("Invalid message format from server.")
                    except json.JSONDecodeError:
                        self.error.emit("Invalid JSON received from server.")
        except Exception as e:
            if not self._stop_event.is_set():
                self.error.emit(f"Disconnected: {e}")
        finally:
            self.stop()
            self.disconnected.emit()


class BoardWidget(QWidget):
    clicked = pyqtSignal(int, int)

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(520, 520)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self.board_size = 9
        self.board: List[List[int]] = [[0 for _ in range(self.board_size)] for _ in range(self.board_size)]
        self.enabled_for_input = False

        self._bg = QColor("#d9b57b")
        self._line = QColor("#3a2a1a")
        self._black = QColor("#111111")
        self._white = QColor("#f2f2f2")

    def set_state(self, board: List[List[int]]) -> None:
        self.board = board
        self.update()

    def set_input_enabled(self, enabled: bool) -> None:
        self.enabled_for_input = enabled
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        painter.fillRect(self.rect(), self._bg)

        pad = 30
        size = min(self.width(), self.height())
        board_px = size - 2 * pad
        cell = board_px / (self.board_size - 1)
        left = (self.width() - board_px) / 2
        top = (self.height() - board_px) / 2

        pen = QPen(self._line, 2)
        painter.setPen(pen)

        # Grid lines
        for i in range(self.board_size):
            x = left + i * cell
            y = top + i * cell
            painter.drawLine(int(left), int(y), int(left + board_px), int(y))
            painter.drawLine(int(x), int(top), int(x), int(top + board_px))

        # Star points for 9x9 (3-3, 3-7, 7-3, 7-7, 5-5 in 1-based; convert to 0-based)
        star_points = [(2, 2), (2, 6), (6, 2), (6, 6), (4, 4)]
        painter.setBrush(self._line)
        painter.setPen(Qt.NoPen)
        for r, c in star_points:
            cx = left + c * cell
            cy = top + r * cell
            painter.drawEllipse(QPoint(int(cx), int(cy)), 4, 4)

        # Stones
        painter.setPen(Qt.NoPen)
        radius = int(cell * 0.42)
        for r in range(self.board_size):
            for c in range(self.board_size):
                v = self.board[r][c]
                if v == 0:
                    continue
                cx = left + c * cell
                cy = top + r * cell
                if v == 1:
                    painter.setBrush(self._black)
                    painter.drawEllipse(QPoint(int(cx), int(cy)), radius, radius)
                elif v == 2:
                    painter.setBrush(self._white)
                    painter.drawEllipse(QPoint(int(cx), int(cy)), radius, radius)
                    # outline for visibility
                    painter.setPen(QPen(QColor("#555555"), 1))
                    painter.setBrush(Qt.NoBrush)
                    painter.drawEllipse(QPoint(int(cx), int(cy)), radius, radius)
                    painter.setPen(Qt.NoPen)

        if not self.enabled_for_input:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(0, 0, 0, 25))
            painter.drawRect(self.rect())

    def mousePressEvent(self, event) -> None:
        if not self.enabled_for_input or event.button() != Qt.LeftButton:
            return

        pad = 30
        size = min(self.width(), self.height())
        board_px = size - 2 * pad
        cell = board_px / (self.board_size - 1)
        left = (self.width() - board_px) / 2
        top = (self.height() - board_px) / 2

        x = event.pos().x()
        y = event.pos().y()

        col = int(round((x - left) / cell))
        row = int(round((y - top) / cell))

        if 0 <= row < self.board_size and 0 <= col < self.board_size:
            self.clicked.emit(row, col)


@dataclass
class ClientState:
    role: Optional[str] = None  # "BLACK" or "WHITE"
    connected: bool = False
    state: Optional[Dict[str, Any]] = None


class StartPage(QWidget):
    connect_clicked = pyqtSignal(str, int)
    exit_clicked = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 26, 26, 26)
        root.setSpacing(16)

        title = QLabel("Ağ Tabanlı Go (9x9) — Client")
        title.setFont(QFont("Segoe UI", 20, QFont.Bold))
        root.addWidget(title)

        subtitle = QLabel("Server IP ve Port girip bağlanın. İlk bağlanan BLACK, ikinci WHITE olur.")
        subtitle.setStyleSheet("color: #444;")
        root.addWidget(subtitle)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft)

        self.ip_input = QLineEdit()
        self.ip_input.setPlaceholderText("Örn: 127.0.0.1 veya EC2_PUBLIC_IP")

        self.port_input = QLineEdit()
        self.port_input.setPlaceholderText("5555")

        form.addRow("Server IP:", self.ip_input)
        form.addRow("Port:", self.port_input)
        root.addLayout(form)

        btn_row = QHBoxLayout()
        self.connect_btn = QPushButton("Connect")
        self.exit_btn = QPushButton("Exit")
        self.connect_btn.setMinimumHeight(36)
        self.exit_btn.setMinimumHeight(36)
        btn_row.addWidget(self.connect_btn)
        btn_row.addWidget(self.exit_btn)
        root.addLayout(btn_row)

        self.status_label = QLabel("Durum: Bağlı değil")
        self.status_label.setStyleSheet("color: #aa0000; font-weight: 600;")
        root.addWidget(self.status_label)

        root.addItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))

        self.connect_btn.clicked.connect(self._on_connect)
        self.exit_btn.clicked.connect(self.exit_clicked.emit)

        self.setStyleSheet(
            """
            QWidget { background: #f7f7f7; }
            QLineEdit { padding: 8px; border: 1px solid #ccc; border-radius: 8px; background: white; }
            QPushButton { border-radius: 10px; padding: 10px 12px; font-weight: 600; }
            QPushButton:hover { background: #efefef; }
            """
        )

    def set_status(self, text: str, ok: bool) -> None:
        self.status_label.setText(f"Durum: {text}")
        self.status_label.setStyleSheet(
            "color: #007a00; font-weight: 600;" if ok else "color: #aa0000; font-weight: 600;"
        )

    def _on_connect(self) -> None:
        host = self.ip_input.text().strip()
        if not host:
            self.set_status("IP adresi gerekli", ok=False)
            return
        port = safe_int(self.port_input.text(), DEFAULT_PORT)
        self.connect_clicked.emit(host, port)


class GamePage(QWidget):
    move_requested = pyqtSignal(int, int)
    pass_requested = pyqtSignal()
    restart_requested = pyqtSignal()
    exit_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.role_label = QLabel("Rol: -")
        self.turn_label = QLabel("Sıra: -")
        self.score_label = QLabel("Skor: -")
        self.msg_label = QLabel("")
        self.board_widget = BoardWidget()

        self.pass_btn = QPushButton("Pass")
        self.restart_btn = QPushButton("Restart")
        self.exit_btn = QPushButton("Exit")

        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        header = QHBoxLayout()
        left = QVBoxLayout()
        self.role_label.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self.turn_label.setFont(QFont("Segoe UI", 11))
        self.score_label.setFont(QFont("Segoe UI", 11))
        self.msg_label.setStyleSheet("color: #333;")
        left.addWidget(self.role_label)
        left.addWidget(self.turn_label)
        left.addWidget(self.score_label)
        left.addWidget(self.msg_label)
        header.addLayout(left)
        header.addItem(QSpacerItem(10, 10, QSizePolicy.Expanding, QSizePolicy.Minimum))

        actions = QVBoxLayout()
        for b in (self.pass_btn, self.restart_btn, self.exit_btn):
            b.setMinimumHeight(36)
            actions.addWidget(b)
        header.addLayout(actions)

        root.addLayout(header)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("color: #ddd;")
        root.addWidget(sep)

        root.addWidget(self.board_widget, 1)

        self.board_widget.clicked.connect(self.move_requested.emit)
        self.pass_btn.clicked.connect(self.pass_requested.emit)
        self.restart_btn.clicked.connect(self.restart_requested.emit)
        self.exit_btn.clicked.connect(self.exit_requested.emit)

        self.setStyleSheet(
            """
            QWidget { background: #ffffff; }
            QPushButton { border-radius: 10px; padding: 10px 12px; font-weight: 600; }
            QPushButton:hover { background: #f3f3f3; }
            """
        )

    def set_role(self, role: Optional[str]) -> None:
        self.role_label.setText(f"Rol: {role or '-'}")

    def set_message(self, text: str) -> None:
        self.msg_label.setText(text)

    def set_state(self, state: Dict[str, Any], my_role: Optional[str]) -> None:
        board = state.get("board")
        if isinstance(board, list):
            self.board_widget.set_state(board)

        current_player = state.get("current_player")
        self.turn_label.setText(f"Sıra: {current_player or '-'}")

        score = state.get("score") or {}
        if isinstance(score, dict):
            b = score.get("BLACK", 0)
            w = score.get("WHITE", 0)
            self.score_label.setText(f"Skor — BLACK: {b} | WHITE: {w}")

        game_over = bool(state.get("game_over", False))
        can_input = (not game_over) and (my_role is not None) and (current_player == my_role)
        self.board_widget.set_input_enabled(can_input)


class EndPage(QWidget):
    restart_clicked = pyqtSignal()
    exit_clicked = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.winner_label = QLabel("Kazanan: -")
        self.score_label = QLabel("Skor: -")
        self.restart_btn = QPushButton("Restart")
        self.exit_btn = QPushButton("Exit")
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 26, 26, 26)
        root.setSpacing(14)

        title = QLabel("Oyun Bitti")
        title.setFont(QFont("Segoe UI", 20, QFont.Bold))
        root.addWidget(title)

        self.winner_label.setFont(QFont("Segoe UI", 14, QFont.Bold))
        self.score_label.setFont(QFont("Segoe UI", 12))
        root.addWidget(self.winner_label)
        root.addWidget(self.score_label)

        btns = QHBoxLayout()
        self.restart_btn.setMinimumHeight(36)
        self.exit_btn.setMinimumHeight(36)
        btns.addWidget(self.restart_btn)
        btns.addWidget(self.exit_btn)
        root.addLayout(btns)
        root.addItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))

        self.restart_btn.clicked.connect(self.restart_clicked.emit)
        self.exit_btn.clicked.connect(self.exit_clicked.emit)

        self.setStyleSheet(
            """
            QWidget { background: #f7f7f7; }
            QPushButton { border-radius: 10px; padding: 10px 12px; font-weight: 600; }
            QPushButton:hover { background: #efefef; }
            """
        )

    def set_result(self, winner: str, score: Dict[str, int]) -> None:
        self.winner_label.setText(f"Kazanan: {winner}")
        self.score_label.setText(f"Final Skor — BLACK: {score.get('BLACK', 0)} | WHITE: {score.get('WHITE', 0)}")


class MainWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Go Network Client (PyQt5)")
        self.resize(920, 740)

        self.client_state = ClientState()

        self.stack = QStackedWidget()
        self.start_page = StartPage()
        self.game_page = GamePage()
        self.end_page = EndPage()

        self.stack.addWidget(self.start_page)
        self.stack.addWidget(self.game_page)
        self.stack.addWidget(self.end_page)

        root = QVBoxLayout(self)
        root.addWidget(self.stack)

        self._net = NetworkWorker()

        # UI events
        self.start_page.connect_clicked.connect(self._connect)
        self.start_page.exit_clicked.connect(self.close)

        self.game_page.move_requested.connect(self._send_move)
        self.game_page.pass_requested.connect(self._send_pass)
        self.game_page.restart_requested.connect(self._send_restart)
        self.game_page.exit_requested.connect(self.close)

        self.end_page.restart_clicked.connect(self._send_restart)
        self.end_page.exit_clicked.connect(self.close)

        # Network signals
        self._net.connected.connect(self._on_connected)
        self._net.disconnected.connect(self._on_disconnected)
        self._net.error.connect(self._on_error)
        self._net.message.connect(self._on_message)

    def closeEvent(self, event) -> None:
        try:
            self._net.send({"type": "DISCONNECT"})
        except Exception:
            pass
        self._net.stop()
        event.accept()

    def _connect(self, host: str, port: int) -> None:
        self.start_page.set_status("Bağlanıyor...", ok=False)
        self.client_state = ClientState(role=None, connected=False, state=None)
        self._net.connect_to(host, port)

    def _on_connected(self) -> None:
        self.client_state.connected = True
        self.start_page.set_status("Bağlandı", ok=True)
        self.stack.setCurrentWidget(self.game_page)
        self.game_page.set_message("Sunucudan rol ve oyun durumu bekleniyor...")

    def _on_disconnected(self) -> None:
        self.client_state.connected = False
        self.client_state.role = None
        self.client_state.state = None
        self.start_page.set_status("Bağlantı yok", ok=False)
        self.stack.setCurrentWidget(self.start_page)

    def _on_error(self, msg: str) -> None:
        # Non-blocking: show in current page + popup
        if self.stack.currentWidget() == self.game_page:
            self.game_page.set_message(msg)
        self.start_page.set_status(msg, ok=False)
        QMessageBox.warning(self, "Hata", msg)

    def _on_message(self, msg: Dict[str, Any]) -> None:
        mtype = msg.get("type")
        if mtype == "ASSIGN":
            role = msg.get("role")
            if role in ("BLACK", "WHITE"):
                self.client_state.role = role
                self.game_page.set_role(role)
                self.game_page.set_message(f"Rol atandı: {role}")

        elif mtype == "STATE":
            state = msg.get("state")
            if isinstance(state, dict):
                self.client_state.state = state
                self.game_page.set_state(state, self.client_state.role)
                if state.get("game_over"):
                    winner = state.get("winner") or "UNKNOWN"
                    score = state.get("score") or {}
                    if isinstance(score, dict):
                        self.end_page.set_result(str(winner), score)  # type: ignore[arg-type]
                    self.stack.setCurrentWidget(self.end_page)

        elif mtype == "INFO":
            text = msg.get("message", "")
            if isinstance(text, str):
                self.game_page.set_message(text)

        elif mtype == "ERROR":
            text = msg.get("message", "Unknown error.")
            if isinstance(text, str):
                self._on_error(text)

        elif mtype == "GAME_OVER":
            winner = msg.get("winner") or "UNKNOWN"
            score = msg.get("score") or {}
            if not isinstance(score, dict):
                score = {}
            self.end_page.set_result(str(winner), score)  # type: ignore[arg-type]
            self.stack.setCurrentWidget(self.end_page)

        else:
            # Unknown messages shouldn't crash the client.
            pass

    def _send_move(self, row: int, col: int) -> None:
        if not self.client_state.connected:
            self._on_error("Not connected.")
            return
        self._net.send({"type": "MOVE", "row": row, "col": col})

    def _send_pass(self) -> None:
        if not self.client_state.connected:
            self._on_error("Not connected.")
            return
        self._net.send({"type": "PASS"})

    def _send_restart(self) -> None:
        if not self.client_state.connected:
            self._on_error("Not connected.")
            return
        self._net.send({"type": "RESTART"})
        self.stack.setCurrentWidget(self.game_page)


def main() -> int:
    app = QApplication(sys.argv)
    w = MainWindow()
    w.show()
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())

