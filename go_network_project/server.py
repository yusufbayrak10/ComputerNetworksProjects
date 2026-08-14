import json
import socket
import threading
from typing import Dict, Optional

from game_logic import GoGame


HOST = "0.0.0.0"
PORT = 5555
ENCODING = "utf-8"


def send_json(conn: socket.socket, payload: Dict) -> None:
    data = (json.dumps(payload, ensure_ascii=False) + "\n").encode(ENCODING)
    conn.sendall(data)


class GoServer:
    def __init__(self, host: str = HOST, port: int = PORT) -> None:
        self.host = host
        self.port = port

        self.game = GoGame()

        self._lock = threading.Lock()
        self._server_socket: Optional[socket.socket] = None

        self._clients: Dict[socket.socket, Dict] = {}
        self._client_order: list[socket.socket] = []

    def start(self) -> None:
        self._server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server_socket.bind((self.host, self.port))
        self._server_socket.listen(2)

        print(f"[SERVER] Listening on {self.host}:{self.port}", flush=True)

        try:
            while True:
                conn, addr = self._server_socket.accept()
                conn.settimeout(None)
                print(f"[SERVER] Client connected: {addr}", flush=True)

                with self._lock:
                    if len(self._clients) >= 2:
                        send_json(conn, {"type": "ERROR", "message": "Server already has 2 players."})
                        conn.close()
                        continue

                    self._clients[conn] = {"addr": addr, "role": None}
                    self._client_order.append(conn)
                    self._reassign_roles_locked()

                    t = threading.Thread(target=self._handle_client, args=(conn,), daemon=True)
                    t.start()

                    self._broadcast_info_locked()
        except KeyboardInterrupt:
            print("\n[SERVER] Shutting down...", flush=True)
        finally:
            self._shutdown()

    def _shutdown(self) -> None:
        with self._lock:
            for c in list(self._clients.keys()):
                try:
                    c.close()
                except Exception:
                    pass
            self._clients.clear()
            self._client_order.clear()

        if self._server_socket:
            try:
                self._server_socket.close()
            except Exception:
                pass

    def _broadcast_locked(self, payload: Dict) -> None:
        dead = []
        for c in self._clients.keys():
            try:
                send_json(c, payload)
            except Exception:
                dead.append(c)
        for c in dead:
            self._remove_client_locked(c, reason="Send failed")

    def _broadcast_state_locked(self) -> None:
        payload = {"type": "STATE", "state": self.game.serialize_state()}
        self._broadcast_locked(payload)

    def _broadcast_info_locked(self) -> None:
        if len(self._clients) < 2:
            msg = "Waiting for 2nd player to connect..."
        else:
            msg = "Game ready. BLACK starts."
        self._broadcast_locked({"type": "INFO", "message": msg})
        self._broadcast_state_locked()

    def _reassign_roles_locked(self) -> None:
        # Roles are assigned by current connection order.
        for c in self._client_order:
            if c not in self._clients:
                continue
            self._clients[c]["role"] = None

        if len(self._client_order) >= 1:
            c0 = self._client_order[0]
            if c0 in self._clients:
                self._clients[c0]["role"] = "BLACK"
                send_json(c0, {"type": "ASSIGN", "role": "BLACK"})

        if len(self._client_order) >= 2:
            c1 = self._client_order[1]
            if c1 in self._clients:
                self._clients[c1]["role"] = "WHITE"
                send_json(c1, {"type": "ASSIGN", "role": "WHITE"})

        # Reset the game unless exactly 2 players are present and game already in progress.
        # Simpler + more robust for disconnect/reconnect scenarios.
        if len(self._clients) != 2:
            self.game.reset_game()

    def _remove_client_locked(self, conn: socket.socket, reason: str) -> None:
        meta = self._clients.pop(conn, None)
        if conn in self._client_order:
            self._client_order.remove(conn)

        try:
            conn.close()
        except Exception:
            pass

        if meta:
            print(f"[SERVER] Client removed ({meta.get('addr')}): {reason}", flush=True)
        else:
            print(f"[SERVER] Client removed: {reason}", flush=True)

        self._reassign_roles_locked()
        self._broadcast_info_locked()

    def _player_from_role(self, role: str) -> int:
        return GoGame.BLACK if role == "BLACK" else GoGame.WHITE

    def _handle_client(self, conn: socket.socket) -> None:
        buf = ""
        try:
            # Send initial state.
            with self._lock:
                role = self._clients.get(conn, {}).get("role")
                if role:
                    send_json(conn, {"type": "ASSIGN", "role": role})
                send_json(conn, {"type": "STATE", "state": self.game.serialize_state()})

            while True:
                data = conn.recv(4096)
                if not data:
                    break
                buf += data.decode(ENCODING, errors="replace")

                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    line = line.strip()
                    if not line:
                        continue
                    self._process_message(conn, line)
        except (ConnectionResetError, OSError):
            pass
        finally:
            with self._lock:
                if conn in self._clients:
                    self._remove_client_locked(conn, reason="Disconnected")

    def _process_message(self, conn: socket.socket, raw: str) -> None:
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            with self._lock:
                send_json(conn, {"type": "ERROR", "message": "Invalid JSON message."})
            return

        mtype = msg.get("type")
        if not isinstance(mtype, str):
            with self._lock:
                send_json(conn, {"type": "ERROR", "message": "Message missing 'type'."})
            return

        with self._lock:
            if conn not in self._clients:
                return
            role = self._clients[conn].get("role")
            if role not in ("BLACK", "WHITE"):
                send_json(conn, {"type": "ERROR", "message": "Role not assigned yet."})
                return

            if len(self._clients) < 2:
                send_json(conn, {"type": "ERROR", "message": "Waiting for another player."})
                return

            player = self._player_from_role(role)

            if mtype == "MOVE":
                row = msg.get("row")
                col = msg.get("col")
                if not isinstance(row, int) or not isinstance(col, int):
                    send_json(conn, {"type": "ERROR", "message": "MOVE requires integer row/col."})
                    return

                res = self.game.make_move(row, col, player)
                if not res.ok:
                    send_json(conn, {"type": "ERROR", "message": res.error or "Invalid move."})
                    return

                if self.game.game_over:
                    self._broadcast_locked(
                        {
                            "type": "GAME_OVER",
                            "state": self.game.serialize_state(),
                            "winner": self.game.get_winner(),
                            "score": self.game.get_score(),
                        }
                    )
                else:
                    self._broadcast_state_locked()

            elif mtype == "PASS":
                ok, err = self.game.pass_turn(player)
                if not ok:
                    send_json(conn, {"type": "ERROR", "message": err or "PASS failed."})
                    return

                if self.game.game_over:
                    self._broadcast_locked(
                        {
                            "type": "GAME_OVER",
                            "state": self.game.serialize_state(),
                            "winner": self.game.get_winner(),
                            "score": self.game.get_score(),
                        }
                    )
                else:
                    self._broadcast_state_locked()

            elif mtype == "RESTART":
                self.game.reset_game()
                self._broadcast_locked({"type": "INFO", "message": "Game restarted."})
                self._broadcast_state_locked()

            elif mtype == "DISCONNECT":
                self._remove_client_locked(conn, reason="Client requested disconnect")

            else:
                send_json(conn, {"type": "ERROR", "message": f"Unknown message type: {mtype}"})


if __name__ == "__main__":
    GoServer().start()

